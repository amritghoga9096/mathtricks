"""Phase 19 (D-094): stored XSS in CMS markdown.

Found by feeding payloads to `render_markdown` instead of reading it. Raw HTML
*fragments* were being escaped correctly (that was D-059), which is why this
looked safe — but markdown's own link syntax produces a real `<a href>`, and
`[click](javascript:alert(1))` came out as a working javascript: URL on a
**public** page. Any visitor clicking it runs script in the site's origin.

Two payloads in six were stopped only by luck of escaping; the six below all
executed.
"""

from __future__ import annotations

import pytest

from app.modules.site.markdown import plain_text, render_markdown

DANGEROUS = {
    "plain javascript": "[x](javascript:alert(1))",
    "mixed case": "[x](JaVaScRiPt:alert(1))",
    "data uri": "[x](data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==)",
    "vbscript": "[x](vbscript:msgbox(1))",
    "tab inside scheme": "[x](java\tscript:alert(1))",
    "newline inside scheme": "[x](java\nscript:alert(1))",
    "leading control char": "[x](\x01javascript:alert(1))",
    "image does not escape either": "![x](javascript:alert(1))",
    "reference style": "[x][1]\n\n[1]: javascript:alert(1)",
}


@pytest.mark.parametrize("label,payload", sorted(DANGEROUS.items()))
def test_dangerous_url_schemes_are_neutralised(label, payload):
    html = render_markdown(payload).lower()
    for scheme in ("javascript:", "vbscript:", "data:text/html"):
        assert scheme not in html, f"{label}: {scheme} survived -> {html}"


@pytest.mark.parametrize("label,payload", sorted(DANGEROUS.items()))
def test_the_link_text_is_kept(label, payload):
    """A dead link is easier to notice and fix than silently missing words."""
    assert "x" in render_markdown(payload)


LEGITIMATE = {
    "https": ("[x](https://example.com/a?b=1)", 'href="https://example.com/a?b=1"'),
    "mailto": ("[x](mailto:hi@example.com)", 'href="mailto:hi@example.com"'),
    "relative path": ("[x](/pricing)", 'href="/pricing"'),
    "anchor": ("[x](#top)", 'href="#top"'),
    "autolink": ("<https://example.com>", 'href="https://example.com"'),
}


@pytest.mark.parametrize("label,case", sorted(LEGITIMATE.items()))
def test_legitimate_links_still_work(label, case):
    """The fix must not break the feature it protects."""
    payload, expected = case
    assert expected in render_markdown(payload)


def test_raw_html_is_still_escaped():
    """D-059 behaviour, guarded so a sanitising change cannot regress it.

    Asserts on *tags*, not on substrings: the escaped output legitimately
    contains the text `onerror=alert(1)` inside `&lt;img ...&gt;`, and a naive
    `"onerror=" not in html` check fails on correctly-escaped output while
    passing on a real `<img onerror>` that happened to be spelled differently.
    """
    html = render_markdown('<script>alert(1)</script><img src=x onerror=alert(1)>')
    lowered = html.lower()
    assert "<script" not in lowered
    assert "<img" not in lowered, "a real img tag means escaping failed"
    assert "&lt;script&gt;" in lowered, "it should be escaped, not dropped"


def test_plain_text_excerpt_has_no_markup():
    excerpt = plain_text("[click](javascript:alert(1)) and **bold**", 80)
    assert "javascript:" not in excerpt
    assert "**" not in excerpt
