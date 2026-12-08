"""Error envelope tests — consistent shape, no leak of internals."""

from fastapi import FastAPI, Query
from fastapi.testclient import TestClient

from app.core.errors import register_error_handlers


def test_404_envelope(client):
    """API/admin paths keep the JSON envelope (Phase 15 changed only the
    public-site paths, which now render an HTML 404 page — D-059)."""
    resp = client.get("/api/v1/definitely-missing-route")
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"]["code"] == "not_found"
    assert "message" in body["error"]


def test_public_404_renders_html(client):
    resp = client.get("/definitely-missing-route")
    assert resp.status_code == 404
    assert "text/html" in resp.headers["content-type"]
    assert "does not exist" in resp.text


def _mini_app_with_required_query() -> FastAPI:
    app = FastAPI()

    @app.get("/echo")
    def echo(q: str = Query(...)):  # noqa: B008
        return {"q": q}

    register_error_handlers(app)
    return app


def test_422_validation_envelope():
    client = TestClient(_mini_app_with_required_query())
    resp = client.get("/echo")  # missing required query param
    assert resp.status_code == 422
    body = resp.json()
    assert body["error"]["code"] == "validation_error"
    details = body["error"]["details"]
    assert isinstance(details, list) and details
    assert "loc" in details[0]


def test_unhandled_error_does_not_leak_internals():
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/boom")
    def boom():
        raise ValueError("secret-debug-token-12345")

    client = TestClient(app, raise_server_exceptions=False)
    resp = client.get("/boom")
    assert resp.status_code == 500
    text = resp.text
    assert "secret-debug-token-12345" not in text
    assert "Traceback" not in text
    body = resp.json()
    assert body["error"]["code"] == "internal_error"
