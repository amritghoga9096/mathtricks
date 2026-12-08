"""Rate limiter — memory backend behaviour."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.core import ratelimit


class _Req:
    def __init__(self, ip: str):
        self.client = SimpleNamespace(host=ip)


def test_rate_limit_allows_up_to_limit(monkeypatch):
    monkeypatch.setattr(ratelimit, "_resolve_backend", lambda: "memory")
    for _ in range(3):
        ratelimit.rate_limit(_Req("10.0.0.1"), "unit", limit=3, window_seconds=60)


def test_rate_limit_blocks_over_limit(monkeypatch):
    monkeypatch.setattr(ratelimit, "_resolve_backend", lambda: "memory")
    for _ in range(3):
        ratelimit.rate_limit(_Req("10.0.0.2"), "unit", limit=3, window_seconds=60)
    with pytest.raises(HTTPException) as exc:
        ratelimit.rate_limit(_Req("10.0.0.2"), "unit", limit=3, window_seconds=60)
    assert exc.value.status_code == 429
    assert "Retry-After" in exc.value.headers


def test_rate_limit_scoped_per_ip(monkeypatch):
    monkeypatch.setattr(ratelimit, "_resolve_backend", lambda: "memory")
    for _ in range(3):
        ratelimit.rate_limit(_Req("10.0.0.3"), "unit", limit=3, window_seconds=60)
    # different IP still allowed
    ratelimit.rate_limit(_Req("10.0.0.4"), "unit", limit=3, window_seconds=60)


def test_rate_limit_window_resets(monkeypatch):
    monkeypatch.setattr(ratelimit, "_resolve_backend", lambda: "memory")
    req = _Req("10.0.0.5")
    for _ in range(3):
        ratelimit.rate_limit(req, "unit", limit=3, window_seconds=0)  # window already elapsed
    # window_seconds=0 → every call starts a new window → never blocks
    ratelimit.rate_limit(req, "unit", limit=3, window_seconds=0)
