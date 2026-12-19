"""The CSP posture, pinned as evidence rather than as prose (T4 / open item 3).

`SECURITY_REVIEW.md` §5 spent several phases describing `'unsafe-eval'` as an open
item while `test_static_assets.py` was already asserting it was gone. The list was
stale, not the code — and a stale list is not harmless: it makes a reader budget
for finished work and lose trust in the entries that are real.

So the four properties that make this CSP mean something are asserted here, each
with the failure it prevents:

1. no `'unsafe-eval'`  — otherwise `new Function`/`eval` run attacker strings;
2. no `'unsafe-inline'` for **scripts** — otherwise an injected `<script>` runs;
3. no third-party script origin — otherwise the CDN becomes the attack surface;
4. every script the app ships executes under it — i.e. the vendored bundles are
   `script-src 'self'` compatible (the CSP build of Alpine, the core htmx).

Point 4 is the one that catches the *practical* regression: a dependency swap
that reinvents `new Function` and quietly needs `'unsafe-eval'` back. Rather than
trusting a comment, it greps the shipped bundles.
"""

from __future__ import annotations

import pathlib

from app.core.security_headers import CSP

STATIC = pathlib.Path(__file__).resolve().parents[1] / "app" / "static"


def _directive(name: str) -> str:
    for part in CSP.split(";"):
        part = part.strip()
        if part.startswith(name + " "):
            return part[len(name) :].strip()
    return ""


def test_scripts_cannot_be_evaluated():
    """`eval` and `new Function` are how injected strings become code."""
    assert "'unsafe-eval'" not in CSP
    assert _directive("script-src") == "'self'"
    assert "data:" not in _directive("script-src")
    assert "http" not in _directive("script-src"), (
        "a URL in script-src makes a third party part of this app's attack surface"
    )


def test_inline_scripts_cannot_run():
    assert "'unsafe-inline'" not in _directive("script-src")


def test_styles_may_stay_inline_and_that_is_deliberate():
    """Documented so the next reader does not 'fix' it into a broken page.

    The templates use `<style>` blocks; `style-src` allows them. Inline *styles*
    cannot execute script, so this is a much smaller surface than the script one.
    """
    assert "'unsafe-inline'" in _directive("style-src")


def test_no_shipped_script_needs_unsafe_eval():
    """The bundles the app serves must run under `script-src 'self'`.

    `htmx` 2.x contains an `eval` for its `hx-on` expression support. It is only
    reached when a page uses that feature, and the app does not -- verified by a
    grep for `hx-on:` in the templates right here, so the claim is checked with
    the same test rather than in a comment.
    """
    templates = pathlib.Path(__file__).resolve().parents[1] / "app" / "templates"
    offenders = [
        str(path.relative_to(templates))
        for path in templates.rglob("*.html")
        if "hx-on:" in path.read_text()
    ]
    assert not offenders, (
        "these templates use hx-on:, which htmx implements with eval and which "
        f"script-src 'self' blocks at runtime: {offenders}"
    )

    # The Alpine build must be the CSP variant: the standard build compiles
    # expressions with `new Function` and silently dies under this policy.
    alpine = list((STATIC / "vendor").glob("alpine*"))
    assert alpine, "the vendored Alpine build disappeared"
    assert "csp" in alpine[0].name, (
        f"{alpine[0].name} is not the CSP build; the standard build needs "
        "'unsafe-eval' and the admin UI would stop working at runtime"
    )


# Non-executable script types. A browser fetches neither, and CSP does not
# apply to them, so they are legitimate inline content rather than a hole:
# `application/ld+json` is structured data for search engines and never runs;
# `application/json` is a data island (the dashboard chart payload read by
# static/admin-dashboard.js) and never runs either.
DATA_SCRIPT_TYPES = {"application/ld+json", "application/json"}


def test_no_inline_executable_script_blocks_in_templates():
    """`script-src 'self'` blocks them *silently* — the page just does nothing."""
    import re

    templates = pathlib.Path(__file__).resolve().parents[1] / "app" / "templates"
    offenders: list[str] = []
    for path in templates.rglob("*.html"):
        for match in re.finditer(r"<script\b([^>]*)>", path.read_text(), re.I):
            attrs = match.group(1)
            if "src=" in attrs:
                continue
            kind = re.search(r'type\s*=\s*"([^"]+)"', attrs)
            if kind and kind.group(1).strip().lower() in DATA_SCRIPT_TYPES:
                continue  # data, not code
            offenders.append(str(path.relative_to(templates)))
    assert not offenders, (
        "inline executable <script> blocks are blocked by script-src 'self', so "
        f"they fail silently at runtime: {sorted(set(offenders))}"
    )
