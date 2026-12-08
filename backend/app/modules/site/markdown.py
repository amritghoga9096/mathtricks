"""Markdown rendering for CMS bodies (Phase 15, D-059).

Rendering happens at write time (admin save / seed), never per request:
``body_html`` is cached on the row. Raw HTML in markdown is escaped rather
than passed through, so a CMS author cannot inject markup into public pages.

Dependency: ``markdown==3.11.4`` (D-059, verified on PyPI).
"""

import re

import markdown as markdown_lib

# A tag-ish sequence: `<div>`, `</p>`, `<br/>`, `<a href=...>`. Autolinks such
# as `<https://example.com>` do not match (a `:` follows the scheme name), so
# linkify-style input keeps working.
_TAG_RE = re.compile(r"<(?=/?[a-zA-Z][a-zA-Z0-9]*(\s|/?>))")

_EXTENSIONS = ["tables", "sane_lists"]


def _neutralise_raw_html(text: str) -> str:
    return _TAG_RE.sub("&lt;", text)


def render_markdown(text: str | None) -> str:
    """Convert trusted-author markdown to sanitised HTML."""
    if not text:
        return ""
    return markdown_lib.markdown(
        _neutralise_raw_html(text),
        extensions=_EXTENSIONS,
        output_format="html",
    )


def plain_text(text: str | None, limit: int = 200) -> str:
    """Strip markup for excerpts / meta descriptions."""
    html = render_markdown(text)
    if not html:
        return ""
    stripped = re.sub(r"<[^>]+>", " ", html)
    collapsed = " ".join(stripped.split())
    if len(collapsed) <= limit:
        return collapsed
    return collapsed[: limit - 1].rstrip() + "…"
