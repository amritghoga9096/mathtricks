"""Rate limiting — Redis-backed when reachable, in-memory fallback otherwise.

Fail-open policy on Redis errors (availability over strictness); Nginx edge
limits + /readyz gating cover the production posture (documented in
SECURITY_GUIDELINES.md, Phase 18)."""

import logging
import threading
import time
from collections.abc import Callable

from fastapi import HTTPException, Request

from app.db.redis import redis_client

logger = logging.getLogger("app.ratelimit")

_backend: str | None = None
_lock = threading.Lock()

# D-147: account-keyed backoff + owner notification.
# The account budget (D-098) is a fixed window, so before this a determined
# attacker could spend 5 attempts every minute on a victim's account forever —
# a throttle with no escalating cost. Two additions, both keyed to the account:
# each window that trips doubles the next one (capped), and the owner is told.
LOCKOUT_LOCK_SECONDS = 86400  # escalation memory: one day, sliding on each trip
BACKOFF_MAX_SHIFT = 3         # 60s -> 120 -> 240 -> 480, then the cap holds
BACKOFF_MAX_WINDOW = 900      # never longer than 15 minutes, exit stays cheap
NOTIFY_COOLDOWN_SECONDS = 14400  # at most one email per account per 4 hours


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

    def peek(self, key: str, ttl_seconds: int) -> int:
        """Count without writing — escalation state must not bump on a read.

        `hit` is the wrong tool for the read half of backoff: it would
        increment the lock counter on every request, so the window would
        escalate because the *victim* kept trying rather than because the
        attacker kept failing.
        """
        now = time.monotonic()
        with self._lock:
            count, start = self._hits.get(key, (0, now))
            if now - start >= ttl_seconds:
                return 0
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


def _get_locks(key: str, ttl_seconds: int) -> int:
    """How many windows this account has tripped recently (0 if none)."""
    if _resolve_backend() == "redis":
        try:
            raw = redis_client.get(key)
            return int(raw) if raw else 0
        except Exception:  # noqa: BLE001 — a blip costs the escalation, not the throttle
            return 0
    return _memory.peek(key, ttl_seconds)


def _bump_locks(key: str, ttl_seconds: int) -> int:
    """Record one more trip. Sliding TTL: each bump extends the memory."""
    if _resolve_backend() == "redis":
        try:
            count = redis_client.incr(key)
            redis_client.expire(key, ttl_seconds)
            return int(count)
        except Exception:  # noqa: BLE001 — fall back to memory for this bump
            pass
    return _memory.hit(key, ttl_seconds)


def rate_limit(
    request: Request,
    bucket: str,
    limit: int,
    window_seconds: int,
    *,
    subject: str | None = None,
    on_account_lockout: "Callable[[str], None] | None" = None,
) -> None:
    """Count a hit for this IP, and optionally for this account too.

    **IP-only limiting is a lockout weapon** (D-098). Counting per IP means an
    attacker with one address can spend the whole budget on a *victim's*
    account and then the victim's correct password gets 429 — verified: five
    wrong passwords for `victim@example.com` and the real user cannot sign in.

    With `subject` set, the same call also counts against that account, so
    hammering one account from fifty IPs is limited too — and the per-IP budget
    no longer has to be tight enough to be weaponised.

    **D-147, two account-keyed additions:**

    - *Backoff.* Every window that trips doubles the account's next window
      (`2**locks`, capped at `BACKOFF_MAX_WINDOW`). Before this the cost of
      hammering an account was flat — 5 attempts every minute, forever. The
      escalation memory lives one day (`LOCKOUT_LOCK_SECONDS`), sliding, and a
      verified password reset clears it with everything else (`clear` matches
      the `:acct:` suffix, so the D-127 exit covers the longer windows too).
    - *Notification.* On the first trip of a window, `on_account_lockout`
      (if provided) is called with the subject. The hook is injected rather
      than imported: core must not know about the email outbox, and a failing
      notifier must never turn a lockout into a 500 — the raise below happens
      either way.
    """
    ip = request.client.host if request and request.client else "unknown"
    # When an account is being acted on, the *account* is the tight limit and
    # the IP is a loose backstop. Keeping the IP at the same tight number is
    # exactly the lockout weapon: one attacker address burns the budget that
    # belongs to a victim who is not even making the requests.
    norm = subject.strip().lower() if subject else None
    # (key, limit, window) — the account entry carries the escalated window.
    checks: list[tuple[str, int, int]] = [
        (f"rl:{bucket}:{ip}", limit * 4 if subject else limit, window_seconds)
    ]
    lock_key = None
    if subject:
        lock_key = f"rl:{bucket}:lock:acct:{norm}"
        locks = _get_locks(lock_key, LOCKOUT_LOCK_SECONDS)
        effective = min(window_seconds * (2 ** min(locks, BACKOFF_MAX_SHIFT)), BACKOFF_MAX_WINDOW)
        checks.append((f"rl:{bucket}:acct:{norm}", limit, effective))

    for key, key_limit, window in checks:
        count = _hit(key, window)
        if count <= key_limit:
            continue
        if lock_key is not None and key.endswith(f":acct:{norm}"):
            if count == key_limit + 1:
                # First trip of this window: make the next one longer, and
                # tell the owner — once per cooldown, and only on the way
                # *into* the lockout, not on every request inside it.
                _bump_locks(lock_key, LOCKOUT_LOCK_SECONDS)
                notified = _hit(
                    f"rl:{bucket}:notified:acct:{norm}", NOTIFY_COOLDOWN_SECONDS
                )
                if notified == 1 and on_account_lockout is not None:
                    try:
                        on_account_lockout(subject)
                    except Exception:  # noqa: BLE001 — a broken notifier must not eat the lockout
                        logger.warning(
                            "lockout notification could not be queued", exc_info=True
                        )
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please try again later.",
            headers={"Retry-After": str(window)},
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


def clear(subject: str, *, bucket: str | None = None) -> int:
    """Forget the counters for one account. Returns how many keys were dropped.

    D-127: the login limiter counts against an account so that a distributed
    attacker cannot guess forever. That makes a spent budget a *lockout*, and a
    lockout needs a way out for the person it is locking out — otherwise the
    throttle is a free, renewable denial of service against any address an
    attacker knows.

    The way out is proof of mailbox control, i.e. a completed password reset.
    That is strictly stronger evidence than the password it replaces, so it is
    the one event that should clear the budget. Nothing else calls this.

    Clears both the account key and the address keys only when asked to
    (`bucket` narrows it); by default every bucket is cleared for the account,
    because a lockout does not care which bucket noticed.
    """
    needle = f":acct:{subject.strip().lower()}"
    dropped = 0
    with _memory._lock:
        for key in [
            k
            for k in _memory._hits
            if k.endswith(needle) and (bucket is None or f":{bucket}:" in k)
        ]:
            _memory._hits.pop(key, None)
            dropped += 1
    if _resolve_backend() == "redis":
        # Redis keys carry their own TTL; deleting the known key shapes is
        # enough, and an unknown bucket list must not make this best-effort call
        # raise on the reset path.
        try:
            for key in list(_redis_subject_keys(subject, bucket)):
                redis_client.delete(key)
                dropped += 1
        except Exception:  # noqa: BLE001 — never fail a reset because of a cache
            logger.warning("could not clear rate-limit counters for a reset", exc_info=True)
    return dropped


def _redis_subject_keys(subject: str, bucket: str | None):
    """Best-effort enumeration of the Redis keys a subject owns.

    Redis has no "keys by suffix" without SCAN; the bucket names are known, so
    the shapes we create are the shapes we delete. Any new bucket must be added
    here, which is why this list is next to `clear` rather than anywhere else.
    """
    known = [bucket] if bucket else ["auth_login", "admin_ui_login", "auth_mfa"]
    for name in known:
        norm = subject.strip().lower()
        # Every account-keyed shape, not just the counter: D-143's lesson was
        # that a reset hook must target the stores the code actually reads,
        # and D-147 added two more of them (escalation + notification cooldown).
        yield f"rl:{name}:acct:{norm}"
        yield f"rl:{name}:lock:acct:{norm}"
        yield f"rl:{name}:notified:acct:{norm}"


def rate_limit_dependency(
    bucket: str,
    limit: int,
    window_seconds: int = 60,
    *,
    subject_field: str | None = None,
    on_account_lockout: "Callable[[str], None] | None" = None,
):
    """FastAPI dependency factory: Depends(rate_limit_dependency('login', 5)).

    `subject_field` names the JSON body key whose value is the account being
    acted on (e.g. `email`), so the limit applies per account as well as per IP.
    The body is read without consuming it.

    `on_account_lockout` (D-147) is called with that subject the first time its
    budget trips in a window — the routes pass the outbox notifier, keeping
    core free of the email modules.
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
        rate_limit(
            request,
            bucket,
            limit,
            window_seconds,
            subject=subject,
            on_account_lockout=on_account_lockout,
        )

    return _dep


__all__ = [
    "clear",
    "rate_limit",
    "rate_limit_dependency",
    "reset_backend_cache",
]
