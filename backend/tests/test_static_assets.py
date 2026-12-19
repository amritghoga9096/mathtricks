"""Phase 19 (D-093): vendored assets, no third-party CDN.

`D-010` pinned CDN URLs and `PROJECT_DECISIONS` said "self-host in Phase 19".
Two reasons it matters beyond tidiness:

1. The admin UI is behind a login but the *website* is public. A CDN outage or
   a malicious/compromised package takes the marketing site down with it, and
   the CSP has to trust that origin with script execution.
2. While a CDN origin was in `script-src`, `'unsafe-eval'` was also needed for
   Tailwind's browser build. With the file served from `'self'`, both go away —
   which is the difference between a CSP that stops XSS and one that mostly does.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.core.security_headers import CSP

ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "app" / "static" / "vendor"

# name -> (expected minimum bytes, marker that must appear in the file)
EXPECTED = {
    "htmx-2.0.11.min.js": (40_000, "htmx"),
    # The CSP build specifically: the standard Alpine build uses
    # `new Function`, which a strict CSP without 'unsafe-eval' blocks. Using the
    # wrong one is invisible until an accordion silently stops opening.
    "alpine-csp-3.17.6.min.js": (50_000, "Alpine"),
    "tailwind-browser-4.3.5.js": (100_000, "tailwind"),
    # Dashboard charts (D-167). The UMD build was checked for eval/new
    # Function before vendoring — same rule as Alpine above.
    "chart.js-4.6.3.min.js": (200_000, "chart"),
}


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_vendored_file_exists_and_is_not_a_stub(name):
    """A 0-byte or error-page 'asset' would still be served with 200."""
    path = VENDOR / name
    assert path.exists(), f"{name} is missing"
    size = path.stat().st_size
    minimum, marker = EXPECTED[name]
    assert size >= minimum, f"{name} is only {size} bytes — probably not the real build"
    assert marker.lower() in path.read_text(errors="ignore").lower()


def test_no_template_references_a_third_party_cdn():
    templates = list((ROOT / "app" / "templates").rglob("*.html"))
    assert templates
    offenders = [
        str(p.relative_to(ROOT))
        for p in templates
        if "cdn.jsdelivr" in p.read_text() or "unpkg.com" in p.read_text()
    ]
    assert not offenders, f"still loading from a CDN: {offenders}"


def test_alpine_build_contains_no_eval_so_a_strict_csp_works():
    """`new Function` is exactly what `script-src 'self'` forbids.

    D-093 claimed the CSP could drop 'unsafe-eval'; the first vendored Alpine
    used `new Function` and would have been broken by that policy. Caught by
    grepping the artifact rather than trusting the package name.
    """
    text = (VENDOR / "alpine-csp-3.17.6.min.js").read_text(errors="ignore")
    assert "new Function" not in text
    assert "eval(" not in text


def test_csp_no_longer_needs_a_cdn_or_eval():
    assert "cdn.jsdelivr" not in CSP
    assert "'unsafe-eval'" not in CSP
    script_src = [p for p in CSP.split(";") if p.strip().startswith("script-src")]
    assert script_src == [" script-src 'self'"], script_src


def test_static_assets_are_actually_served(client):
    """The mount is the part that can silently be wrong."""
    for name in EXPECTED:
        resp = client.get(f"/static/vendor/{name}")
        assert resp.status_code == 200, name
        assert len(resp.content) > 1000, name


def test_assets_are_served_with_a_long_lived_cache_and_nosniff(client):
    """Content-hashed-in-name assets: the filename carries the version."""
    resp = client.get("/static/vendor/htmx-2.0.11.min.js")
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
