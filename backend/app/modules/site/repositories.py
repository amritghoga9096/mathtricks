"""Public site data access (Phase 15, D-059).

Every public read filters to ``status = 'published'`` so drafts can never
leak through a route, the sitemap, or the blog index.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models.site import BlogPost, Page

PUBLISHED = "published"


def get_published_page(db: Session, slug: str) -> Page | None:
    return db.execute(
        select(Page).where(Page.slug == slug, Page.status == PUBLISHED)
    ).scalar_one_or_none()


def get_page(db: Session, slug: str) -> Page | None:
    """Unfiltered lookup for the admin editor."""
    return db.execute(select(Page).where(Page.slug == slug)).scalar_one_or_none()


def list_pages(db: Session, *, include_drafts: bool = False) -> list[Page]:
    stmt = select(Page)
    if not include_drafts:
        stmt = stmt.where(Page.status == PUBLISHED)
    return list(db.execute(stmt.order_by(Page.slug)).scalars().all())


def get_published_post(db: Session, slug: str) -> BlogPost | None:
    return db.execute(
        select(BlogPost).where(
            BlogPost.slug == slug, BlogPost.status == PUBLISHED
        )
    ).scalar_one_or_none()


def get_post(db: Session, slug: str) -> BlogPost | None:
    """Unfiltered lookup for the admin editor."""
    return db.execute(
        select(BlogPost).where(BlogPost.slug == slug)
    ).scalar_one_or_none()


def list_published_posts(db: Session, limit: int = 50) -> list[BlogPost]:
    return list(
        db.execute(
            select(BlogPost)
            .where(BlogPost.status == PUBLISHED)
            .order_by(BlogPost.published_at.desc().nullslast(), BlogPost.slug)
            .limit(limit)
        )
        .scalars()
        .all()
    )


def list_posts(db: Session, *, include_drafts: bool = False) -> list[BlogPost]:
    stmt = select(BlogPost)
    if not include_drafts:
        stmt = stmt.where(BlogPost.status == PUBLISHED)
    return list(
        db.execute(
            stmt.order_by(BlogPost.published_at.desc().nullslast(), BlogPost.slug)
        )
        .scalars()
        .all()
    )


def count_published(db: Session) -> dict[str, int]:
    """Small counts for the admin dashboard tile."""
    pages = db.execute(
        select(func.count()).select_from(Page).where(Page.status == PUBLISHED)
    ).scalar_one()
    posts = db.execute(
        select(func.count())
        .select_from(BlogPost)
        .where(BlogPost.status == PUBLISHED)
    ).scalar_one()
    return {"pages": int(pages), "posts": int(posts)}
