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


def rate_limit(request: Request, bucket: str, limit: int, window_seconds: int) -> None:
    ip = request.client.host if request and request.client else "unknown"
    key = f"rl:{bucket}:{ip}"
    if _resolve_backend() == "redis":
        count = _redis_hit(key, window_seconds)
        if count is None:
            count = _memory.hit(key, window_seconds)
    else:
        count = _memory.hit(key, window_seconds)
    if count > limit:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please try again later.",
            headers={"Retry-After": str(window_seconds)},
        )


def rate_limit_dependency(bucket: str, limit: int, window_seconds: int = 60):
    """FastAPI dependency factory: Depends(rate_limit_dependency('login', 5))."""

    def _dep(request: Request) -> None:
        rate_limit(request, bucket, limit, window_seconds)

    return _dep
