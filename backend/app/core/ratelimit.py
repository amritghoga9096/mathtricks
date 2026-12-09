"""Rate limiting — Redis-backed when reachable, in-memory fallback otherwise.

Fail-open policy on Redis errors (availability over strictness); Nginx edge
limits + /readyz gating cover the production posture (documented in
SECURITY_GUIDELINES.md, Phase 18)."""

import logging
import threading
import time

from fastapi import HTTPException, Request

from app.db.redis import redis_client

logger = logging.getLogger("app.ratelimit")

_backend: str | None = None
_lock = threading.Lock()


class _MemoryStore:
    """Sliding fixed-window counters, process-local (single-process dev/test)."""

    def __init__(self) -> None:
        self._hits: dict[str, tuple[int, float]] = {}
        self._lock = threading.Lock()

    def hit(self, key: str, window_seconds: int) -> int:
        now = time.monotonic()
        with self._lock:
            count, start = self._hits.get(key, (0, now))
            if now - start >= window_seconds:
                count, start = 0, now
            count += 1
            self._hits[key] = (count, start)
            # opportunistic cleanup
            if len(self._hits) > 10_000:
                self._hits = {k: v for k, v in self._hits.items() if now - v[1] < window_seconds}
            return count


_memory = _MemoryStore()


def reset_backend_cache() -> None:
    """Test hook — re-resolve backend after env changes."""
    global _backend
    with _lock:
        _backend = None


def _resolve_backend() -> str:
    global _backend
    if _backend is not None:
        return _backend
    with _lock:
        if _backend is None:
            try:
                redis_client.ping()
                _backend = "redis"
            except Exception:  # noqa: BLE001 — any failure ⇒ memory fallback
                _backend = "memory"
                logger.warning("rate limiter using in-memory backend (redis unreachable)")
    return _backend


def _redis_hit(key: str, window_seconds: int) -> int | None:
    try:
        count = redis_client.incr(key)
        if count == 1:
            redis_client.expire(key, window_seconds)
        return int(count)
    except Exception:  # noqa: BLE001 — redis blip ⇒ fall back to memory this call
        logger.warning("redis rate-limit failed; using memory for this call")
        return None


def _hit(key: str, window_seconds: int) -> int:
    if _resolve_backend() == "redis":
        count = _redis_hit(key, window_seconds)
        if count is not None:
            return count
    return _memory.hit(key, window_seconds)


def rate_limit(
    request: Request,
    bucket: str,
    limit: int,
    window_seconds: int,
    *,
    subject: str | None = None,
) -> None:
    """Count a hit for this IP, and optionally for this account too.

    **IP-only limiting is a lockout weapon** (D-098). Counting per IP means an
    attacker with one address can spend the whole budget on a *victim's*
    account and then the victim's correct password gets 429 — verified: five
    wrong passwords for `victim@example.com` and the real user cannot sign in.

    With `subject` set, the same call also counts against that account, so
    hammering one account from fifty IPs is limited too — and the per-IP budget
    no longer has to be tight enough to be weaponised.
    """
    ip = request.client.host if request and request.client else "unknown"
    # When an account is being acted on, the *account* is the tight limit and
    # the IP is a loose backstop. Keeping the IP at the same tight number is
    # exactly the lockout weapon: one attacker address burns the budget that
    # belongs to a victim who is not even making the requests.
    checks = [(f"rl:{bucket}:{ip}", limit * 4 if subject else limit)]
    if subject:
        checks.append((f"rl:{bucket}:acct:{subject.strip().lower()}", limit))

    for key, key_limit in checks:
        if _hit(key, window_seconds) > key_limit:
            raise HTTPException(
                status_code=429,
                detail="Too many requests. Please try again later.",
                headers={"Retry-After": str(window_seconds)},
            )


def rate_limit_dependency(
    bucket: str,
    limit: int,
    window_seconds: int = 60,
    *,
    subject_field: str | None = None,
):
    """FastAPI dependency factory: Depends(rate_limit_dependency('login', 5)).

    `subject_field` names the JSON body key whose value is the account being
    acted on (e.g. `email`), so the limit applies per account as well as per IP.
    The body is read without consuming it.
    """

    def _dep(request: Request) -> None:
        subject = None
        if subject_field:
            # Reading the body here is safe: Starlette caches it on the request,
            # so the handler sees the same payload. A body that is not JSON (a
            # form POST) simply yields no subject rather than an error.
            try:
                payload = getattr(request, "_json", None)
                if payload is None:
                    import json as _json

                    raw = getattr(request, "_body", b"") or b""
                    payload = _json.loads(raw) if raw else {}
                subject = str(payload.get(subject_field) or "") or None
            except Exception:  # noqa: BLE001 — never let throttling 500 the request
                subject = None
        rate_limit(request, bucket, limit, window_seconds, subject=subject)

    return _dep
