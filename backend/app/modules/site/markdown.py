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


# Dangerous URL schemes in generated links (D-094).
#
# Escaping raw HTML was not enough. Markdown's own link syntax produces a real
# `<a href="...">`, so `[click](javascript:alert(1))` came out as a working
# javascript: URL — a stored XSS on a *public* page, executable by any visitor.
# Found by feeding payloads to render_markdown rather than reading it.
#
# Normalisation before matching: browsers ignore tabs/newlines/control
# characters inside a scheme, so `java\tscript:` and `JaVaScRiPt:` both execute.
# Matching the raw string would leave the obvious bypass.
_DANGEROUS_SCHEME_RE = re.compile(
    r"^(?:javascript|vbscript|data|file|blob):", re.IGNORECASE
)
# Both `href` (links) and `src` (images) can carry a scheme. Markdown's image
# syntax produces a real `<img src>`; missing that left
# `![x](javascript:alert(1))` as a live vector after the link fix (D-094).
_URL_ATTR_RE = re.compile(
    r'(<(?:a|img)\s[^>]*?(?:href|src)=")([^"]*)(")', re.IGNORECASE
)


def _is_dangerous_url(url: str) -> bool:
    # Strip characters browsers ignore inside a scheme, then normalise case.
    cleaned = re.sub(r"[\x00-\x20\x7f]", "", url).strip().lower()
    return bool(_DANGEROUS_SCHEME_RE.match(cleaned))


def _sanitise_links(html: str) -> str:
    """Neutralise link/image URLs whose scheme can execute script.

    Rewrites to `#` rather than dropping the element: the text usually carries
    meaning, and a dead link is easier for an author to notice and fix than
    silently missing words.
    """

    def _replace(match: re.Match[str]) -> str:
        prefix, url, suffix = match.groups()
        return f'{prefix}#{suffix}' if _is_dangerous_url(url) else match.group(0)

    return _URL_ATTR_RE.sub(_replace, html)


def render_markdown(text: str | None) -> str:
    """Convert trusted-author markdown to sanitised HTML.

    "Trusted author" means an admin, not that the output is safe: an admin
    account is exactly what an attacker wants, and a CMS body is a stored-XSS
    delivery vehicle on the most public surface in the product (D-094).
    """
    if not text:
        return ""
    html = markdown_lib.markdown(
        _neutralise_raw_html(text),
        extensions=_EXTENSIONS,
        output_format="html",
    )
    return _sanitise_links(html)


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
