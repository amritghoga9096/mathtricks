"""Health endpoint tests — run in every environment (no DB required)."""

from tests.conftest import requires_db


def test_healthz_is_ok(client):
    resp = client.get("/healthz")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "service" in body


def test_readyz_shape(client):
    """readyz must always report per-dependency status (200 or 503)."""
    resp = client.get("/readyz")
    assert resp.status_code in (200, 503)
    body = resp.json()
    assert body["status"] in ("ready", "not_ready")
    assert set(body["checks"].keys()) == {"database", "redis"}
    assert all(v in ("ok", "error") for v in body["checks"].values())
    if body["status"] == "ready":
        assert resp.status_code == 200
    else:
        assert resp.status_code == 503


def test_ping(client):
    resp = client.get("/api/v1/ping")
    assert resp.status_code == 200
    assert resp.json()["status"] == "pong"


@requires_db
def test_readyz_database_reachable(client):
    """With a real PostgreSQL reachable, readyz must report database=ok.

    Overall status may still be 503 when Redis is absent (dev/sandbox) —
    the Redis check is independent and shape-tested above.
    """
    resp = client.get("/readyz")
    body = resp.json()
    assert body["checks"]["database"] == "ok"
    if body["checks"].get("redis") == "ok":
        assert resp.status_code == 200
        assert body["status"] == "ready"


def test_request_id_header_echoed(client):
    resp = client.get("/healthz", headers={"X-Request-ID": "test-rid-1"})
    assert resp.headers.get("X-Request-ID") == "test-rid-1"


def test_request_id_generated_when_missing(client):
    resp = client.get("/healthz")
    assert resp.headers.get("X-Request-ID")
