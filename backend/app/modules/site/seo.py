"""SEO helpers — canonical URLs, Open Graph payloads, JSON-LD (D-059)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from app.core.config import get_settings
from app.modules.site.branding import branding_name

DEFAULT_DESCRIPTION = (
    "Practise maths in short, gamified sessions — works offline, "
    "tracks your streak, and keeps parents and teachers in the loop."
)


def site_url() -> str:
    """Absolute base URL for canonicals — never ends with a slash."""
    return get_settings().public_site_url.rstrip("/")


def absolute(path: str) -> str:
    if not path.startswith("/"):
        path = "/" + path
    return site_url() + path


def canonical(path: str) -> str:
    return absolute(path)


def _jsonld(payload: dict[str, Any]) -> str:
    # ensure_ascii keeps the markup ASCII-safe inside a <script> block; the
    # closing-tag escape prevents `</script>` breaking out of it.
    raw = json.dumps(payload, ensure_ascii=True, separators=(",", ":"))
    return raw.replace("</", "<\\/")


def organization_jsonld() -> str:
    return _jsonld(
        {
            "@context": "https://schema.org",
            "@type": "Organization",
            "name": branding_name(),
            "url": site_url(),
            "description": DEFAULT_DESCRIPTION,
        }
    )


def website_jsonld() -> str:
    return _jsonld(
        {
            "@context": "https://schema.org",
            "@type": "WebSite",
            "name": branding_name(),
            "url": site_url(),
            "potentialAction": {
                "@type": "SearchAction",
                "target": absolute("/blog?q={query}"),
                "query-input": "required name=query",
            },
        }
    )


def breadcrumb_jsonld(trail: list[tuple[str, str]]) -> str:
    """trail = [(name, path), …] — the last entry is the current page."""
    return _jsonld(
        {
            "@context": "https://schema.org",
            "@type": "BreadcrumbList",
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": index,
                    "name": name,
                    "item": absolute(path),
                }
                for index, (name, path) in enumerate(trail, start=1)
            ],
        }
    )


def article_jsonld(
    *,
    title: str,
    slug: str,
    description: str,
    published_at: datetime | None,
    updated_at: datetime | None,
    image: str | None,
) -> str:
    payload: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": title,
        "description": description,
        "mainEntityOfPage": {
            "@type": "WebPage",
            "@id": absolute(f"/blog/{slug}"),
        },
        "author": {"@type": "Organization", "name": branding_name()},
        "publisher": {"@type": "Organization", "name": branding_name()},
    }
    if published_at is not None:
        payload["datePublished"] = published_at.isoformat()
    if updated_at is not None:
        payload["dateModified"] = updated_at.isoformat()
    if image:
        payload["image"] = image
    return _jsonld(payload)


def faq_jsonld(items: list[tuple[str, str]]) -> str:
    """items = [(question, answer), …] — answer text, not HTML."""
    return _jsonld(
        {
            "@context": "https://schema.org",
            "@type": "FAQPage",
            "mainEntity": [
                {
                    "@type": "Question",
                    "name": question,
                    "acceptedAnswer": {
                        "@type": "Answer",
                        "text": answer,
                    },
                }
                for question, answer in items
            ],
        }
    )
