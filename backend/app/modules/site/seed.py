"""Seed the CMS from markdown files (Phase 15, D-057).

Files live in ``backend/content/site/{pages,blog}/*.md`` and start with a
YAML-ish front-matter block:

    ---
    slug: features
    title: Features
    description: …
    status: published
    is_system: true          # pages only
    excerpt: …               # blog only
    ---
    markdown body …

The loader is **idempotent by slug**: re-running updates content in place
and never duplicates rows. It is the fast path to a populated site before
anyone opens the admin editor (D-057).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.site import BlogPost, Page
from app.modules.site.markdown import render_markdown

logger = logging.getLogger("app.site.seed")

CONTENT_DIR = (
    Path(__file__).resolve().parents[3] / "content" / "site"
)
_TRUE = {"true", "yes", "1"}
_FALSE = {"false", "no", "0"}


@dataclass
class ParsedDoc:
    meta: dict[str, str] = field(default_factory=dict)
    body: str = ""


def parse_document(text: str) -> ParsedDoc:
    """Split front matter from body. Front matter is `key: value` lines."""
    if not text.startswith("---"):
        return ParsedDoc(meta={}, body=text)
    parts = text.split("---", 2)
    if len(parts) < 3:
        return ParsedDoc(meta={}, body=text)
    raw_meta, body = parts[1], parts[2]
    meta: dict[str, str] = {}
    for line in raw_meta.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    return ParsedDoc(meta=meta, body=body.lstrip("\n"))


def _flag(value: str | None) -> bool:
    if value is None:
        return False
    low = value.strip().lower()
    if low in _TRUE:
        return True
    if low in _FALSE:
        return False
    return False


def _read(path: Path) -> ParsedDoc:
    return parse_document(path.read_text(encoding="utf-8"))


def seed_pages(db: Session, directory: Path | None = None) -> dict[str, int]:
    """Upsert every page markdown file. Returns created/updated counts."""
    directory = directory or CONTENT_DIR / "pages"
    created = updated = 0
    for path in sorted(directory.glob("*.md")):
        doc = _read(path)
        slug = doc.meta.get("slug") or path.stem
        title = doc.meta.get("title") or slug.replace("-", " ").title()
        html = render_markdown(doc.body)
        row = db.execute(
            select(Page).where(Page.slug == slug)
        ).scalar_one_or_none()
        if row is None:
            row = Page(slug=slug, title=title)
            db.add(row)
            created += 1
        else:
            updated += 1
        row.title = title
        row.meta_description = doc.meta.get("description", "")
        row.og_image_url = doc.meta.get("og_image") or None
        row.body_md = doc.body
        row.body_html = html
        row.status = doc.meta.get("status", "published")
        row.is_system = _flag(doc.meta.get("is_system"))
        if row.status == "published" and row.published_at is None:
            row.published_at = db.execute(select(func.now())).scalar_one()
    return {"created": created, "updated": updated}


def seed_blog(db: Session, directory: Path | None = None) -> dict[str, int]:
    directory = directory or CONTENT_DIR / "blog"
    created = updated = 0
    for path in sorted(directory.glob("*.md")):
        doc = _read(path)
        slug = doc.meta.get("slug") or path.stem
        title = doc.meta.get("title") or slug.replace("-", " ").title()
        row = db.execute(
            select(BlogPost).where(BlogPost.slug == slug)
        ).scalar_one_or_none()
        if row is None:
            row = BlogPost(slug=slug, title=title)
            db.add(row)
            created += 1
        else:
            updated += 1
        row.title = title
        row.excerpt = doc.meta.get("excerpt", "")
        row.meta_description = doc.meta.get("description", "")
        row.og_image_url = doc.meta.get("og_image") or None
        row.body_md = doc.body
        row.body_html = render_markdown(doc.body)
        row.status = doc.meta.get("status", "draft")
        if row.status == "published" and row.published_at is None:
            row.published_at = db.execute(select(func.now())).scalar_one()
    return {"created": created, "updated": updated}


def seed_all(db: Session) -> dict[str, dict[str, int]]:
    result = {"pages": seed_pages(db), "blog": seed_blog(db)}
    logger.info("site_seed_complete %s", result)
    return result
