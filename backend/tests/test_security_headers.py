"""Phase 18 (D-085): security headers.

`SYSTEM_ARCHITECTURE.md` §8 listed CSP/HSTS/X-Frame-Options as requirements and
the app sent none of them. These tests pin the behaviour, and the HSTS one pins
a deliberate *non*-behaviour that matters more than it looks: sending HSTS over
plain-HTTP localhost makes the developer's browser force HTTPS on every
localhost project on that machine.
"""

from __future__ import annotations

from app.core.security_headers import CSP
from tests.conftest import requires_db

pytestmark = requires_db

HTML_PAGE = "/admin/login"
JSON_PATH = "/healthz"


def test_html_responses_carry_the_base_headers(client):
    resp = client.get(HTML_PAGE)
    assert resp.status_code == 200
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "camera=()" in resp.headers["Permissions-Policy"]


def test_html_responses_carry_a_csp_without_inline_scripts(client):
    resp = client.get(HTML_PAGE)
    csp = resp.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "object-src 'none'" in csp
    # The whole point: inline *scripts* stay blocked.
    script_src = [p for p in csp.split(";") if p.strip().startswith("script-src")]
    assert script_src, csp
    assert "'unsafe-inline'" not in script_src[0], (
        "script-src must not allow inline scripts — that is the XSS defence"
    )
    assert csp == CSP


def test_json_responses_get_headers_but_no_csp(client):
    resp = client.get(JSON_PATH)
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert "Content-Security-Policy" not in resp.headers


def test_hsts_is_not_sent_over_plain_http(client):
    """Guards a deliberate omission: HSTS here would poison localhost."""
    resp = client.get(HTML_PAGE)
    assert "Strict-Transport-Security" not in resp.headers


def test_hsts_is_sent_when_the_proxy_reports_https(client):
    resp = client.get(HTML_PAGE, headers={"X-Forwarded-Proto": "https"})
    assert "max-age=31536000" in resp.headers["Strict-Transport-Security"]


def test_invite_tokens_are_not_leaked_via_referrer(client):
    """Invite links carry a token in the path; the referrer policy is why."""
    resp = client.get(HTML_PAGE)
    assert resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
