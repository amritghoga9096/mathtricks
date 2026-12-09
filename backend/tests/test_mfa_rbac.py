"""MFA (TOTP) and RBAC enforcement against real PostgreSQL."""

import time

import pyotp
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.errors import register_error_handlers
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.modules.auth import repositories as repo
from app.modules.auth.deps import get_current_user, require_permission
from tests.conftest import requires_db

pytestmark = requires_db

STRONG_PW = "Adm1n-Secure-Pass!"


def _create_user(email: str, role: str) -> None:
    db = SessionLocal()
    try:
        if repo.get_user_by_email(db, email) is None:
            user = repo.create_user(
                db, email=email, password_hash=hash_password(STRONG_PW),
                display_name=email.split("@")[0], email_verified=True,
            )
            repo.assign_role(db, user_id=user.id, role_key=role)
            db.commit()
    finally:
        db.close()


def _login(client, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/admin/login",
        json={"email": email, "password": STRONG_PW},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_admin_login_and_me_shows_roles(client):
    _create_user("admin1@example.com", "platform_admin")
    body = _login(client, "admin1@example.com")
    assert "mfa_required" not in body
    headers = {"Authorization": f"Bearer {body['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=headers).json()
    assert "platform_admin" in me["roles"]
    # seed policy: platform_admin has everything EXCEPT secrets.manage (D-018/§2.4)
    assert "content.manage" in me["permissions"]
    assert "secrets.manage" not in me["permissions"]


def test_mfa_full_cycle(client):
    _create_user("admin2@example.com", "platform_admin")
    body = _login(client, "admin2@example.com")
    headers = {"Authorization": f"Bearer {body['access_token']}"}

    # setup
    setup = client.post("/api/v1/auth/admin/mfa/setup", headers=headers)
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    assert setup.json()["provisioning_uri"].startswith("otpauth://totp/")

    # wrong code rejected
    resp = client.post("/api/v1/auth/admin/mfa/enable", headers=headers,
                       json={"code": "000000"})
    # 000000 could theoretically match — regenerate with far-future window test
    if resp.status_code == 200:
        pytest.skip("TOTP coincidentally matched 000000")
    assert resp.status_code == 400

    # valid code enables
    code = pyotp.TOTP(secret).now()
    resp = client.post("/api/v1/auth/admin/mfa/enable", headers=headers,
                       json={"code": code})
    assert resp.status_code == 200

    # next admin login requires MFA challenge
    resp = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "admin2@example.com", "password": STRONG_PW},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["mfa_required"] is True
    mfa_token = body["mfa_token"]

    # wrong challenge code → 401
    resp = client.post("/api/v1/auth/admin/mfa/challenge",
                       json={"mfa_token": mfa_token, "code": "111111"})
    if resp.status_code == 200:
        pytest.skip("TOTP coincidentally matched 111111")
    assert resp.status_code == 401

    # Valid challenge code -> tokens. It must be a *different* step from the
    # one that enabled MFA (D-124): a code is single-use across every MFA
    # operation now, and this test used to reuse the enrolment code here --
    # which is exactly the replay the guard exists to refuse. A real user
    # enables MFA, reads a new code 30s later, and logs in with that.
    code = pyotp.TOTP(secret).at((int(time.time()) // 30 + 1) * 30)
    resp = client.post("/api/v1/auth/admin/mfa/challenge",
                       json={"mfa_token": mfa_token, "code": code})
    assert resp.status_code == 200, resp.text
    assert "access_token" in resp.json()


def test_rbac_permission_enforcement(client):
    """Real seed data: platform_admin lacks secrets.manage, super_admin has it."""
    _create_user("admin3@example.com", "platform_admin")
    _create_user("super@example.com", "platform_super_admin")
    _create_user("student_rbac@example.com", "student")

    app = FastAPI()
    register_error_handlers(app)

    @app.get("/vault", dependencies=[Depends(require_permission("secrets.manage"))])
    def vault(user=Depends(get_current_user)):
        return {"ok": True}

    api = TestClient(app)

    def bearer(email: str) -> dict:
        body = _login(client, email)
        return {"Authorization": f"Bearer {body['access_token']}"}

    # platform_admin: has many perms but NOT secrets.manage → 403
    resp = api.get("/vault", headers=bearer("admin3@example.com"))
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"

    # super admin: has secrets.manage → 200
    resp = api.get("/vault", headers=bearer("super@example.com"))
    assert resp.status_code == 200

    # student cannot even authenticate into admin flows via /login for admin...
    # and has zero permissions → 403 on protected route
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "student_rbac@example.com", "password": STRONG_PW},
    )
    assert login.status_code == 200
    student_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    resp = api.get("/vault", headers=student_headers)
    assert resp.status_code == 403
