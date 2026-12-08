"""End-to-end auth flows against real PostgreSQL (register → verify → login
→ refresh rotation → reuse detection → logout-all → password reset)."""

import logging
import re

from tests.conftest import requires_db

pytestmark = requires_db

STRONG_PW = "Sup3r-Secur3-Pass!"


def _extract_token_from_outbox(template_key: str | None = None) -> str:
    """Read the newest queued mail body (Phase 16: tokens live in the
    transactional outbox, not in log lines)."""
    from sqlalchemy import select

    from app.db.models.email_outbox import EmailOutbox
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        rows = list(
            db.execute(
                select(EmailOutbox).order_by(EmailOutbox.created_at.desc())
            ).scalars()
        )
    finally:
        db.close()
    for row in rows:
        if template_key is not None and row.template_key != template_key:
            continue
        match = re.search(r"token=(\S+)", row.body_text)
        if match:
            return match.group(1)
    raise AssertionError("no email token found in the outbox")


def test_register_verify_login_me(client, caplog):
    caplog.set_level(logging.INFO, logger="app.email")
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": "learner1@example.com", "password": STRONG_PW,
              "display_name": "Learner One"},
    )
    assert resp.status_code == 201

    # duplicate registration → 409 envelope
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": "learner1@example.com", "password": STRONG_PW,
              "display_name": "Learner One"},
    )
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "email_exists"

    # verification token came through the (log) email backend
    token = _extract_token_from_outbox()
    resp = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert resp.status_code == 200

    # single-use: same token again → 400
    resp = client.post("/api/v1/auth/verify-email", json={"token": token})
    assert resp.status_code == 400

    # wrong password → generic 401 (no user enumeration detail)
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "learner1@example.com", "password": "WrongPass123!"},
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"

    # correct login → tokens + roles
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "learner1@example.com", "password": STRONG_PW},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["token_type"] == "bearer"
    assert "student" in body["user"]["roles"]
    headers = {"Authorization": f"Bearer {body['access_token']}"}

    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "learner1@example.com"
    assert me.json()["email_verified"] is True


def test_refresh_rotation_and_reuse_detection(client, caplog):
    caplog.set_level(logging.INFO, logger="app.email")
    client.post(
        "/api/v1/auth/register",
        json={"email": "rotator@example.com", "password": STRONG_PW,
              "display_name": "Rotator"},
    )
    token = _extract_token_from_outbox()
    client.post("/api/v1/auth/verify-email", json={"token": token})
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "rotator@example.com", "password": STRONG_PW},
    ).json()

    # rotate once
    r1 = client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert r1.status_code == 200
    rotated = r1.json()
    assert rotated["refresh_token"] != login["refresh_token"]

    # new refresh works
    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": rotated["refresh_token"]})
    assert r2.status_code == 200

    # REUSING the old (already rotated) token → 401 + family revoked
    reuse = client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert reuse.status_code == 401

    # …which kills the whole family: even the latest token is now dead
    after = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": r2.json()["refresh_token"]}
    )
    assert after.status_code == 401

    # access token of that family dies immediately too
    dead = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {r2.json()['access_token']}"},
    )
    assert dead.status_code == 401


def test_logout_all_revokes_sessions(client, caplog):
    caplog.set_level(logging.INFO, logger="app.email")
    client.post(
        "/api/v1/auth/register",
        json={"email": "multi@example.com", "password": STRONG_PW,
              "display_name": "Multi Device"},
    )
    token = _extract_token_from_outbox()
    client.post("/api/v1/auth/verify-email", json={"token": token})
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "multi@example.com", "password": STRONG_PW},
    ).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}

    resp = client.post("/api/v1/auth/logout-all", headers=headers)
    assert resp.status_code == 200

    # refresh token dead, access token dead
    assert client.post(
        "/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]}
    ).status_code == 401
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_password_reset_flow(client, caplog):
    caplog.set_level(logging.INFO, logger="app.email")
    client.post(
        "/api/v1/auth/register",
        json={"email": "resetme@example.com", "password": STRONG_PW,
              "display_name": "Reset Me"},
    )
    vtoken = _extract_token_from_outbox()
    client.post("/api/v1/auth/verify-email", json={"token": vtoken})
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@example.com", "password": STRONG_PW},
    ).json()

    # request reset
    resp = client.post("/api/v1/auth/password/forgot",
                       json={"email": "resetme@example.com"})
    assert resp.status_code == 200

    # extract the reset token from the queued mail (Phase 16 outbox)
    reset_token = _extract_token_from_outbox(template_key="password_reset")
    assert reset_token

    # old password still works until reset completes
    new_pw = "N3w-Password-After-Reset!"
    resp = client.post(
        "/api/v1/auth/password/reset",
        json={"token": reset_token, "new_password": new_pw},
    )
    assert resp.status_code == 200

    # old sessions revoked
    assert client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {login['access_token']}"},
    ).status_code == 401

    # old password rejected, new password accepted
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@example.com", "password": STRONG_PW},
    ).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "resetme@example.com", "password": new_pw},
    ).status_code == 200

    # reset token single-use
    resp = client.post(
        "/api/v1/auth/password/reset",
        json={"token": reset_token, "new_password": "Another-Pass-99!"},
    )
    assert resp.status_code == 400


def test_sessions_list_and_revoke(client, caplog):
    caplog.set_level(logging.INFO, logger="app.email")
    client.post(
        "/api/v1/auth/register",
        json={"email": "sessions@example.com", "password": STRONG_PW,
              "display_name": "Sessions"},
    )
    token = _extract_token_from_outbox()
    client.post("/api/v1/auth/verify-email", json={"token": token})
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "sessions@example.com", "password": STRONG_PW},
    ).json()
    headers = {"Authorization": f"Bearer {login['access_token']}"}

    sessions = client.get("/api/v1/auth/sessions", headers=headers)
    assert sessions.status_code == 200
    active = [s for s in sessions.json() if s["active"]]
    assert len(active) == 1
    fam = active[0]["family_id"]

    resp = client.delete(f"/api/v1/auth/sessions/{fam}", headers=headers)
    assert resp.status_code == 200
    # session gone → access + refresh dead
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    assert client.post(
        "/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]}
    ).status_code == 401


def test_admin_login_blocks_students_and_students_use_login(client, caplog):
    caplog.set_level(logging.INFO, logger="app.email")
    client.post(
        "/api/v1/auth/register",
        json={"email": "plain@example.com", "password": STRONG_PW,
              "display_name": "Plain"},
    )
    token = _extract_token_from_outbox()
    client.post("/api/v1/auth/verify-email", json={"token": token})

    # student cannot use admin login
    resp = client.post(
        "/api/v1/auth/admin/login",
        json={"email": "plain@example.com", "password": STRONG_PW},
    )
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "not_privileged"

    # student login works
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "plain@example.com", "password": STRONG_PW},
    ).status_code == 200
