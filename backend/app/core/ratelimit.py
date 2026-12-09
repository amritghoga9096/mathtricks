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


async def _subject_from_request(request: Request, field: str) -> str | None:
    """The account a request acts on, from a JSON body or a form POST.

    D-126: two things this has to get right, both of which failed silently the
    first time it was written.

    **Forms count.** The admin website login is a form POST, not JSON. A
    JSON-only reader returned `subject=None` for it, and a limiter with no
    subject is IP-only — the defect, wearing the costume of a fix.

    **A parsed form eats the stream.** If the route declares `Form(...)`,
    FastAPI has already consumed the body before dependencies run, so
    `await request.body()` raises `Stream consumed` and a broad `except` turns
    that into `subject=None`. `request._form` is the only readable source at
    that point, so it is consulted first.
    """
    parsed_form = getattr(request, "_form", None)
    if parsed_form is not None:
        value = parsed_form.get(field)
        text = str(value or "").strip()
        return text or None

    raw = await request.body()  # cached by Starlette; idempotent for JSON routes
    if not raw:
        return None

    ctype = (request.headers.get("content-type") or "").lower()
    if "application/x-www-form-urlencoded" in ctype or "multipart/form-data" in ctype:
        import urllib.parse

        parsed = urllib.parse.parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True)
        value = (parsed.get(field) or [""])[0]
    else:
        import json as _json

        try:
            payload = _json.loads(raw)
        except ValueError:
            return None
        value = payload.get(field) if isinstance(payload, dict) else None
    text = str(value or "").strip()
    return text or None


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

    async def _dep(request: Request) -> None:
        subject = None
        if subject_field:
            try:
                subject = await _subject_from_request(request, subject_field)
            except Exception:  # noqa: BLE001 — throttling must never 500 a request
                # ...but it must not silently do nothing either. A `None` subject
                # means the limiter falls back to IP-only, which is the defect
                # this parameter exists to fix; so this is logged loudly rather
                # than swallowed on the way past.
                logger.warning(
                    "rate-limit subject could not be read for bucket %r; falling "
                    "back to IP-only for this request",
                    bucket,
                    exc_info=True,
                )
                subject = None
        rate_limit(request, bucket, limit, window_seconds, subject=subject)

    return _dep
