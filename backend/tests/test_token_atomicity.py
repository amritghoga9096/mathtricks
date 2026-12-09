"""Phase 20 (D-099): single-use tokens must die exactly once, under concurrency.

Two separate defects of the same shape, both read-then-write:

* `consume_auth_token` — D-097 (invites, reset, verify, MFA setup).
* `consume_refresh_token` — D-099 (refresh rotation).

The second was found by asking "where else does this pattern live?" rather than
by an attack that failed. Worth stating plainly: a race that a single-threaded
TestClient happens not to lose is not evidence of safety. Both probes below use
**barrier-synchronised, separate DB sessions**, because a thread that starts
after the other has committed tests nothing.
"""

from __future__ import annotations

import datetime
import threading
import uuid

from app.core.exceptions import AppError
from app.core.security import generate_opaque_token, hash_opaque_token
from app.db.session import SessionLocal
from app.modules.auth import repositories as auth_repo
from app.modules.auth import service as auth_service
from app.modules.auth.deps import RequestContext
from tests.conftest import requires_db

pytestmark = requires_db

CTX = RequestContext(ip="127.0.0.1", request_id="test", user_agent="pytest")


def _user():
    from tests.test_tenant_isolation import _grant, _make_org, _make_user

    org = _make_org()
    user_id, _email = _make_user(member_of=org)
    _grant(user_id, "student", org)
    return user_id


def _refresh_token_for(user_id) -> str:
    raw = generate_opaque_token()
    db = SessionLocal()
    try:
        auth_repo.create_refresh_token(
            db,
            user_id=user_id,
            family_id=uuid.uuid4(),
            token_hash=hash_opaque_token(raw),
            expires_at=datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(days=1),
            device_info=None,
        )
        db.commit()
    finally:
        db.close()
    return raw


def _race_consume(call, n: int = 2) -> list[str]:
    """Run `call(db)` in n sessions that start at the same moment."""
    barrier = threading.Barrier(n)
    outcomes: list[str] = []

    def worker() -> None:
        db = SessionLocal()
        try:
            barrier.wait()
            call(db)
            db.commit()
            outcomes.append("ok")
        except AppError:
            db.rollback()
            outcomes.append("refused")
        finally:
            db.close()

    threads = [threading.Thread(target=worker) for _ in range(n)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return outcomes


def test_a_refresh_token_can_only_be_rotated_once():
    """The regression: two sessions both got a fresh token pair.

    A stolen refresh token silently becoming two independent live sessions
    defeats the point of rotation — and rotation is the only thing that makes
    reuse detection meaningful.
    """
    user_id = _user()
    raw = _refresh_token_for(user_id)

    outcomes = _race_consume(
        lambda db: auth_service.refresh(db, raw, CTX)
    )
    assert sorted(outcomes) == ["ok", "refused"], outcomes
