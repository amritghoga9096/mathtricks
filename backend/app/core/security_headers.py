"""Security response headers (Phase 18, D-085).

`SYSTEM_ARCHITECTURE.md` §8 lists CSP, HSTS, X-Frame-Options and friends as
requirements. Auditing the running app showed **no security header at all** on
any response — the table described an intention, not the code.

Design notes, because the easy version of this breaks the admin UI:

* **`script-src` does NOT allow `unsafe-inline`.** The templates use inline
  `<style>` blocks but no inline `<script>` (verified by grep before writing
  this), so scripts can be strict while styles stay permissive. That is the
  half that actually stops XSS.
* **`frame-ancestors 'none'`** and `X-Frame-Options: DENY` — no clickjacking
  surface, and nothing here is meant to be framed.
* **HSTS only when the request already arrived over TLS.** Sending it on
  plain-HTTP localhost teaches the developer's browser to force HTTPS on
  `localhost` for every other project on the machine, which is a genuinely
  hostile debugging experience.
* **`Referrer-Policy: strict-origin-when-cross-origin`** — invite links carry
  tokens in the path, and a full referrer would leak them to any third party
  the page links to.
* CSP is applied to HTML responses only. JSON API replies do not execute
  anything, and a stray CSP on them breaks nothing but tells you nothing.
"""

from __future__ import annotations

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

# Vendored assets (D-093) mean the policy no longer has to trust a third-party
# CDN, and Tailwind 4.3.5's browser build contains no eval/new Function (checked
# in the vendored file), so 'unsafe-eval' is gone too. What remains is
# 'unsafe-inline' for *styles* only, because the templates use <style> blocks;
# scripts stay strict.
CSP = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: https:; "
    "font-src 'self' data:; "
    "connect-src 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "object-src 'none'"
)

BASE_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=()",
    "Cross-Origin-Opener-Policy": "same-origin",
}


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):  # noqa: ANN001, ANN201
        response = await call_next(request)
        for name, value in BASE_HEADERS.items():
            # setdefault: a handler that deliberately overrides one wins.
            response.headers.setdefault(name, value)

        content_type = response.headers.get("content-type", "")
        if "text/html" in content_type:
            response.headers.setdefault("Content-Security-Policy", CSP)

        # Only over TLS. See module docstring: HSTS on plain-HTTP localhost
        # poisons the developer's browser for every local project.
        forwarded_proto = request.headers.get("x-forwarded-proto", "")
        if request.url.scheme == "https" or forwarded_proto == "https":
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response
