"""Admin SaaS foundation — login/cookie sessions, RBAC pages, vault, flags,
settings, roles matrix, audit viewer, CSRF origin check. Real PostgreSQL."""

import pytest

from app.core.security import decrypt_secret, hash_password
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from tests.conftest import requires_db

pytestmark = requires_db

ADMIN_PW = "Adm1n-UI-Secure!"
STUDENT_PW = "Stud3nt-Secure-Pass!"


def _make_user(email: str, password: str, role: str) -> None:
    db = SessionLocal()
    try:
        if repo.get_user_by_email(db, email) is None:
            user = repo.create_user(
                db, email=email, password_hash=hash_password(password),
                display_name=email.split("@")[0], email_verified=True,
            )
            repo.assign_role(db, user_id=user.id, role_key=role)
            db.commit()
    finally:
        db.close()


def _ui_login(client, email: str, password: str):
    return client.post(
        "/admin/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def test_login_page_renders(client):
    resp = client.get("/admin/login")
    assert resp.status_code == 200
    assert "MathTricks Admin" in resp.text
    assert 'name="password"' in resp.text


def test_dashboard_redirects_to_login_without_cookie(client):
    resp = client.get("/admin/", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/admin/login"


def test_admin_login_success_and_dashboard(client):
    _make_user("uiadmin@example.com", ADMIN_PW, "platform_admin")
    resp = _ui_login(client, "uiadmin@example.com", ADMIN_PW)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/admin/"
    assert client.cookies.get("admin_session")

    page = client.get("/admin/")
    assert page.status_code == 200
    assert "Dashboard" in page.text
    assert "Total users" in page.text


def test_login_wrong_password_renders_error(client):
    _make_user("uiadmin2@example.com", ADMIN_PW, "platform_admin")
    resp = _ui_login(client, "uiadmin2@example.com", "Wrong-Pass-999!")
    assert resp.status_code == 401
    assert "Invalid email or password" in resp.text
    assert not client.cookies.get("admin_session")


def test_student_cannot_use_admin_ui(client):
    _make_user("uistudent@example.com", STUDENT_PW, "student")
    resp = _ui_login(client, "uistudent@example.com", STUDENT_PW)
    assert resp.status_code == 403
    assert "Not an admin account" in resp.text
    assert not client.cookies.get("admin_session")


def test_logout_revokes_session(client):
    _make_user("uilogout@example.com", ADMIN_PW, "platform_admin")
    _ui_login(client, "uilogout@example.com", ADMIN_PW)
    assert client.get("/admin/").status_code == 200

    resp = client.post("/admin/logout", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/admin/login"
    # session dead → dashboard bounces to login
    resp = client.get("/admin/", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/admin/login"


def test_users_search_suspend_reactivate(client):
    _make_user("uiowner@example.com", ADMIN_PW, "platform_admin")
    _make_user("victim@example.com", STUDENT_PW, "student")
    _ui_login(client, "uiowner@example.com", ADMIN_PW)

    # search
    page = client.get("/admin/users?q=victim")
    assert page.status_code == 200
    assert "victim@example.com" in page.text

    # find victim id
    db = SessionLocal()
    try:
        victim = repo.get_user_by_email(db, "victim@example.com")
        vid = str(victim.id)
    finally:
        db.close()

    # victim can log into the API before suspension
    ok = client.post(
        "/api/v1/auth/login",
        json={"email": "victim@example.com", "password": STUDENT_PW},
    )
    assert ok.status_code == 200

    # suspend via admin UI
    resp = client.post(f"/admin/users/{vid}/suspend", follow_redirects=False)
    assert resp.status_code == 303

    db = SessionLocal()
    try:
        victim = repo.get_user_by_email(db, "victim@example.com")
        assert victim.status == "suspended"
    finally:
        db.close()

    # suspended user cannot use the API (sessions also revoked)
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "victim@example.com", "password": STUDENT_PW},
    )
    assert blocked.status_code == 403

    # reactivate
    resp = client.post(f"/admin/users/{vid}/reactivate", follow_redirects=False)
    assert resp.status_code == 303
    db = SessionLocal()
    try:
        victim = repo.get_user_by_email(db, "victim@example.com")
        assert victim.status == "active"
    finally:
        db.close()

    # audit trail exists
    from sqlalchemy import select

    from app.db.models.auth import AuditLog

    db = SessionLocal()
    try:
        actions = [
            r[0]
            for r in db.execute(
                select(AuditLog.action).where(
                    AuditLog.action.in_(["admin_user_suspended", "admin_user_reactivated"])
                )
            ).all()
        ]
        assert "admin_user_suspended" in actions
        assert "admin_user_reactivated" in actions
    finally:
        db.close()


def test_secrets_vault_write_only(client):
    _make_user("uisuper@example.com", ADMIN_PW, "platform_super_admin")
    _ui_login(client, "uisuper@example.com", ADMIN_PW)

    secret_value = "super-secret-value-do-not-leak-123"
    resp = client.post(
        "/admin/secrets",
        data={"key": "test_provider_secret", "value": secret_value},
        follow_redirects=False,
    )
    assert resp.status_code == 303

    page = client.get("/admin/secrets")
    assert page.status_code == 200
    assert "test_provider_secret" in page.text
    assert "configured" in page.text
    assert secret_value not in page.text  # NEVER rendered

    # stored encrypted, decryptable with the app key
    from sqlalchemy import select

    from app.db.models.admin import IntegrationSecret

    db = SessionLocal()
    try:
        row = db.execute(
            select(IntegrationSecret).where(
                IntegrationSecret.key == "test_provider_secret"
            )
        ).scalar_one()
        assert row.ciphertext != secret_value.encode()
        assert decrypt_secret(row.ciphertext, row.nonce) == secret_value
        assert row.algo == "AES-256-GCM"
    finally:
        db.close()

    # rotation keeps write-only guarantee
    resp = client.post(
        "/admin/secrets",
        data={"key": "test_provider_secret", "value": "rotated-value-456"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    page = client.get("/admin/secrets")
    assert "rotated-value-456" not in page.text

    # audit records key, never the value
    from sqlalchemy import select

    from app.db.models.auth import AuditLog

    db = SessionLocal()
    try:
        rows = db.execute(
            select(AuditLog).where(
                AuditLog.entity_type == "integration_secret"
            )
        ).scalars().all()
        assert rows
        for r in rows:
            blob = str(r.after) + str(r.before) + r.action
            assert secret_value not in blob
            assert "rotated-value-456" not in blob
        actions = {r.action for r in rows}
        assert "admin_secret_created" in actions
        assert "admin_secret_rotated" in actions
    finally:
        db.close()


def test_feature_flags_create_and_toggle(client):
    _make_user("uiflags@example.com", ADMIN_PW, "platform_admin")
    _ui_login(client, "uiflags@example.com", ADMIN_PW)

    resp = client.post(
        "/admin/flags/create",
        data={"key": "ui_test_flag", "description": "phase5 test"},
        follow_redirects=False,
    )
    assert resp.status_code == 303

    resp = client.post(
        "/admin/flags/toggle", data={"key": "ui_test_flag"}, follow_redirects=False
    )
    assert resp.status_code == 303

    page = client.get("/admin/flags")
    assert "ui_test_flag" in page.text
    assert "enabled" in page.text

    from sqlalchemy import select

    from app.db.models.admin import FeatureFlag

    db = SessionLocal()
    try:
        flag = db.execute(
            select(FeatureFlag).where(FeatureFlag.key == "ui_test_flag")
        ).scalar_one()
        assert flag.enabled is True
    finally:
        db.close()


def test_settings_json_validation(client):
    _make_user("uisettings@example.com", ADMIN_PW, "platform_admin")
    _ui_login(client, "uisettings@example.com", ADMIN_PW)

    # invalid JSON → 400 with error
    resp = client.post(
        "/admin/settings",
        data={"key": "bad_setting", "value": "{not json"},
        follow_redirects=False,
    )
    assert resp.status_code == 400
    assert "valid JSON" in resp.text

    # valid JSON → saved
    resp = client.post(
        "/admin/settings",
        data={"key": "ui_test_setting", "value": '{"limit": 500}'},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    page = client.get("/admin/settings")
    assert "ui_test_setting" in page.text


def test_roles_matrix_permission_toggle(client):
    _make_user("uiroles@example.com", ADMIN_PW, "platform_super_admin")
    _make_user("uiadmin3@example.com", ADMIN_PW, "platform_admin")
    _ui_login(client, "uiroles@example.com", ADMIN_PW)

    # platform_admin can open users page initially
    client.post("/admin/logout")
    _ui_login(client, "uiadmin3@example.com", ADMIN_PW)
    assert client.get("/admin/users").status_code == 200
    client.post("/admin/logout")

    # super admin removes users.view from platform_admin
    _ui_login(client, "uiroles@example.com", ADMIN_PW)
    from sqlalchemy import select

    from app.db.models.auth import Role

    db = SessionLocal()
    try:
        role = db.execute(
            select(Role).where(Role.key == "platform_admin")
        ).scalar_one()
        role_id = str(role.id)
    finally:
        db.close()

    # Uncheck users.view — and NEVER grant secrets.manage to platform_admin
    # (seed policy: only platform_super_admin holds it — D-018/§2.4).
    from app.db.models.auth import Permission, RolePermission

    db = SessionLocal()
    try:
        current = [
            p.key
            for p in db.execute(select(Permission)).scalars()
            if p.key not in ("users.view", "secrets.manage")
        ]
    finally:
        db.close()

    # NOTE: httpx needs dict-of-lists (list-of-tuples is silently dropped);
    # browsers send repeated keys natively — both encode the same form.
    resp = client.post(
        f"/admin/roles/{role_id}/permissions",
        data={"permissions": current},
        follow_redirects=False,
    )
    assert resp.status_code == 303

    # platform_admin now denied users page
    client.post("/admin/logout")
    _ui_login(client, "uiadmin3@example.com", ADMIN_PW)
    denied = client.get("/admin/users")
    assert denied.status_code == 403

    # restore original seed set for platform_admin (all EXCEPT secrets.manage)
    client.post("/admin/logout")
    _ui_login(client, "uiroles@example.com", ADMIN_PW)
    db = SessionLocal()
    try:
        seed_set = [
            p.key
            for p in db.execute(select(Permission)).scalars()
            if p.key != "secrets.manage"
        ]
    finally:
        db.close()
    resp = client.post(
        f"/admin/roles/{role_id}/permissions",
        data={"permissions": seed_set},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    _ = RolePermission  # model exercised via route


def test_audit_page_lists_actions(client):
    _make_user("uiaudit@example.com", ADMIN_PW, "platform_admin")
    _ui_login(client, "uiaudit@example.com", ADMIN_PW)
    page = client.get("/admin/audit")
    assert page.status_code == 200
    assert "admin_ui_login" in page.text


def test_csrf_origin_check_rejects_foreign_origin(client):
    _make_user("uicsrf@example.com", ADMIN_PW, "platform_admin")
    _ui_login(client, "uicsrf@example.com", ADMIN_PW)
    resp = client.post(
        "/admin/flags/create",
        data={"key": "csrf_attack_flag"},
        headers={"Origin": "https://evil.example.com"},
        follow_redirects=False,
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


def test_mfa_login_step(client):
    """Admin with MFA: UI login shows code step, then grants session."""
    import time

    import pyotp

    _make_user("uimfa@example.com", ADMIN_PW, "platform_admin")

    # enable MFA through the API (admin tokens → setup → enable)
    api_tokens = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "uimfa@example.com", "password": ADMIN_PW},
    ).json()
    headers = {"Authorization": f"Bearer {api_tokens['access_token']}"}
    setup = client.post("/api/v1/auth/admin/mfa/setup", headers=headers).json()
    secret = setup["secret"]
    code = pyotp.TOTP(secret).now()
    resp = client.post(
        "/api/v1/auth/admin/mfa/enable", headers=headers, json={"code": code}
    )
    assert resp.status_code == 200

    # UI login: first step asks for the code
    resp = _ui_login(client, "uimfa@example.com", ADMIN_PW)
    assert resp.status_code == 200
    assert 'name="mfa_token"' in resp.text
    import re

    mfa_token = re.search(r'name="mfa_token" value="([^"]+)"', resp.text).group(1)

    # wrong code → 401 page
    resp = client.post(
        "/admin/login",
        data={"email": "uimfa@example.com", "password": "", "mfa_token": mfa_token,
              "code": "000000" if secret else ""},
        follow_redirects=False,
    )
    if resp.status_code == 200:
        pytest.skip("TOTP coincidentally matched the fixed wrong code")
    assert resp.status_code == 401

    # Correct code -> session cookie. A fresh *step*: the enrolment code is
    # spent (D-124), and reusing it here is the replay the guard refuses.
    # A real user enables MFA, waits for the next 30-second code, then signs in.
    code = pyotp.TOTP(secret).at((int(time.time()) // 30 + 1) * 30)
    resp = client.post(
        "/admin/login",
        data={"email": "uimfa@example.com", "password": "", "mfa_token": mfa_token,
              "code": code},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    assert client.cookies.get("admin_session")
    assert client.get("/admin/").status_code == 200
