"""Admin CMS editor — /admin/pages and /admin/blog (Phase 15, D-058).

Follows the Phase 5/6 admin pattern exactly: permission gate
(``cms.manage``, seeded in 0002), CSRF origin check on writes, audit log
with before/after, 303 redirect after a successful save.
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session
from starlette.templating import Jinja2Templates

from app.db.models.email_outbox import EmailOutbox
from app.db.models.site import BlogPost, ContactMessage, Page
from app.db.models.user import User
from app.db.session import get_db
from app.modules.admin.deps import admin_scope, csrf_origin_check, require_admin_permission
from app.modules.audit.service import write_audit
from app.modules.site import repositories as repo
from app.modules.site import seo
from app.modules.site.branding import install_branding
from app.modules.site.markdown import render_markdown
from app.modules.site.seed import seed_all

router = APIRouter(tags=["admin-cms"])

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "admin"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
install_branding(templates)
# Shared SEO helpers so the editor can link to the public URL of a row.
templates.env.globals["absolute"] = seo.absolute
templates.env.globals["canonical"] = seo.canonical

cms_dep = [Depends(require_admin_permission("cms.manage"))]
cms_post_dep = cms_dep + [Depends(csrf_origin_check)]

NAV = [
    ("dashboard", "/admin/", "Dashboard"),
    ("orgs", "/admin/orgs", "Organizations"),
    ("users", "/admin/users", "Users"),
    ("content", "/admin/content", "Content"),
    ("questions", "/admin/questions", "Questions"),
    ("pages", "/admin/pages", "Pages"),
    ("blog", "/admin/blog", "Blog"),
    ("messages", "/admin/messages", "Messages"),
    ("levels", "/admin/levels", "Levels"),
    ("badges", "/admin/badges", "Rewards"),
    ("roles", "/admin/roles", "Roles"),
    ("audit", "/admin/audit", "Audit log"),
    ("settings", "/admin/settings", "Settings"),
    ("secrets", "/admin/secrets", "Secrets vault"),
    ("flags", "/admin/flags", "Feature flags"),
]

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
MAX_BODY = 200_000


def _page(
    request: Request,
    name: str,
    ctx: dict,
    *,
    active: str,
    status: int = 200,
) -> HTMLResponse:
    payload = {**ctx, **admin_scope(request), "request": request, "nav": NAV, "active": active}
    return templates.TemplateResponse(
        request, name, payload, status_code=status
    )


def _redirect(location: str) -> RedirectResponse:
    return RedirectResponse(location, status_code=303)


def _validate_slug(slug: str) -> str | None:
    if not _SLUG_RE.match(slug):
        return "Slug must be lowercase letters, numbers and single hyphens."
    return None


# --------------------------------------------------------------------------
# Pages
# --------------------------------------------------------------------------


@router.get("/admin/pages", response_class=HTMLResponse, dependencies=cms_dep)
def pages_list(
    request: Request,
    db: Session = Depends(get_db),
    saved: str | None = None,
    error: str | None = None,
) -> HTMLResponse:
    return _page(
        request,
        "pages_list.html",
        {
            "rows": repo.list_pages(db, include_drafts=True),
            "saved": saved,
            "error": error,
        },
        active="pages",
    )


@router.get(
    "/admin/pages/new", response_class=HTMLResponse, dependencies=cms_dep
)
def page_new(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _page(
        request,
        "page_form.html",
        {"row": None, "slug": "", "title": "", "description": "",
         "body_md": "", "status": "draft", "og_image": "", "is_system": False},
        active="pages",
    )


@router.get(
    "/admin/pages/{slug}/edit",
    response_class=HTMLResponse,
    response_model=None,
    dependencies=cms_dep,
)
def page_edit(
    request: Request, slug: str, db: Session = Depends(get_db)
) -> HTMLResponse:
    row = repo.get_page(db, slug)
    if row is None:
        return _page(
            request,
            "pages_list.html",
            {"rows": repo.list_pages(db, include_drafts=True),
             "error": "Unknown page."},
            active="pages",
            status=404,
        )
    return _page(
        request,
        "page_form.html",
        {
            "row": row,
            "slug": row.slug,
            "title": row.title,
            "description": row.meta_description,
            "body_md": row.body_md,
            "status": row.status,
            "og_image": row.og_image_url or "",
            "is_system": row.is_system,
        },
        active="pages",
    )


@router.post(
    "/admin/pages/{slug}/save",
    dependencies=cms_post_dep,
    response_class=RedirectResponse,
    response_model=None,
)
def page_save(
    request: Request,
    slug: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin_permission("cms.manage")),
    new_slug: str = Form(""),
    title: str = Form(""),
    description: str = Form(""),
    body_md: str = Form(""),
    status: str = Form("draft"),
    og_image: str = Form(""),
    is_system: str = Form("false"),
) -> HTMLResponse | RedirectResponse:
    target = (new_slug or slug).strip().lower()
    problem = _validate_slug(target)
    if problem is None and len(body_md) > MAX_BODY:
        problem = "Body is too long (200k character limit)."
    if problem is None and status not in {"draft", "published"}:
        problem = "Status must be draft or published."
    if problem is None and not title.strip():
        problem = "Title is required."

    row = repo.get_page(db, slug) if slug != "new" else None
    if problem is None and row is not None and target != row.slug:
        if repo.get_page(db, target) is not None:
            problem = "That slug is already taken."
    if problem is None and row is None and repo.get_page(db, target) is not None:
        problem = "That slug is already taken."

    if problem is not None:
        return _page(
            request,
            "page_form.html",
            {
                "row": row,
                "slug": target,
                "title": title,
                "description": description,
                "body_md": body_md,
                "status": status,
                "og_image": og_image,
                "is_system": row.is_system if row else is_system == "true",
                "error": problem,
            },
            active="pages",
            status=400,
        )

    before = None
    if row is None:
        row = Page(slug=target)
        db.add(row)
    else:
        before = {
            "slug": row.slug,
            "title": row.title,
            "status": row.status,
            "body_md": row.body_md,
        }
    was_published = row.status == "published"
    row.slug = target
    row.title = title.strip()
    row.meta_description = description.strip()
    row.body_md = body_md
    row.body_html = render_markdown(body_md)
    row.status = status
    row.og_image_url = og_image.strip() or None
    row.is_system = row.is_system if row.id else is_system == "true"
    if status == "published" and not was_published:
        from sqlalchemy import func, select

        row.published_at = db.execute(select(func.now())).scalar_one()

    db.commit()
    write_audit(
        action="cms.page.save",
        actor_user_id=str(user.id),
        actor_ip=request.client.host if request.client else None,
        entity_type="page",
        entity_id=str(row.id),
        before=before,
        after={"slug": row.slug, "title": row.title, "status": row.status},
        request_id=getattr(request.state, "request_id", None),
    )
    return _redirect(f"/admin/pages?saved={row.slug}")


@router.post(
    "/admin/pages/{slug}/delete",
    dependencies=cms_post_dep,
    response_class=RedirectResponse,
    response_model=None,
)
def page_delete(
    request: Request,
    slug: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin_permission("cms.manage")),
) -> HTMLResponse | RedirectResponse:
    row = repo.get_page(db, slug)
    if row is None:
        return _redirect("/admin/pages?error=Unknown+page.")
    if row.is_system:
        # System pages map to routes in the site shell; unpublish instead.
        return _redirect("/admin/pages?error=System+pages+cannot+be+deleted")
    snapshot = {"slug": row.slug, "title": row.title, "status": row.status}
    db.delete(row)
    db.commit()
    write_audit(
        action="cms.page.delete",
        actor_user_id=str(user.id),
        actor_ip=request.client.host if request.client else None,
        entity_type="page",
        entity_id=slug,
        before=snapshot,
        request_id=getattr(request.state, "request_id", None),
    )
    return _redirect("/admin/pages?saved=deleted")


# --------------------------------------------------------------------------
# Blog posts
# --------------------------------------------------------------------------


@router.get("/admin/blog", response_class=HTMLResponse, dependencies=cms_dep)
def blog_list(
    request: Request,
    db: Session = Depends(get_db),
    saved: str | None = None,
    error: str | None = None,
) -> HTMLResponse:
    return _page(
        request,
        "blog_list.html",
        {
            "rows": repo.list_posts(db, include_drafts=True),
            "saved": saved,
            "error": error,
        },
        active="blog",
    )


@router.get(
    "/admin/blog/new", response_class=HTMLResponse, dependencies=cms_dep
)
def blog_new(request: Request) -> HTMLResponse:
    return _page(
        request,
        "blog_form.html",
        {"row": None, "slug": "", "title": "", "excerpt": "",
         "description": "", "body_md": "", "status": "draft", "og_image": ""},
        active="blog",
    )


@router.get(
    "/admin/blog/{slug}/edit",
    response_class=HTMLResponse,
    response_model=None,
    dependencies=cms_dep,
)
def blog_edit(
    request: Request, slug: str, db: Session = Depends(get_db)
) -> HTMLResponse:
    row = repo.get_post(db, slug)
    if row is None:
        return _page(
            request,
            "blog_list.html",
            {"rows": repo.list_posts(db, include_drafts=True),
             "error": "Unknown post."},
            active="blog",
            status=404,
        )
    return _page(
        request,
        "blog_form.html",
        {
            "row": row,
            "slug": row.slug,
            "title": row.title,
            "excerpt": row.excerpt,
            "description": row.meta_description,
            "body_md": row.body_md,
            "status": row.status,
            "og_image": row.og_image_url or "",
        },
        active="blog",
    )


@router.post(
    "/admin/blog/{slug}/save",
    dependencies=cms_post_dep,
    response_class=RedirectResponse,
    response_model=None,
)
def blog_save(
    request: Request,
    slug: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin_permission("cms.manage")),
    new_slug: str = Form(""),
    title: str = Form(""),
    excerpt: str = Form(""),
    description: str = Form(""),
    body_md: str = Form(""),
    status: str = Form("draft"),
    og_image: str = Form(""),
) -> HTMLResponse | RedirectResponse:
    target = (new_slug or slug).strip().lower()
    problem = _validate_slug(target)
    if problem is None and len(body_md) > MAX_BODY:
        problem = "Body is too long (200k character limit)."
    if problem is None and status not in {"draft", "published"}:
        problem = "Status must be draft or published."
    if problem is None and not title.strip():
        problem = "Title is required."

    row = repo.get_post(db, slug) if slug != "new" else None
    if problem is None and row is not None and target != row.slug:
        if repo.get_post(db, target) is not None:
            problem = "That slug is already taken."
    if problem is None and row is None and repo.get_post(db, target) is not None:
        problem = "That slug is already taken."

    if problem is not None:
        return _page(
            request,
            "blog_form.html",
            {
                "row": row,
                "slug": target,
                "title": title,
                "excerpt": excerpt,
                "description": description,
                "body_md": body_md,
                "status": status,
                "og_image": og_image,
                "error": problem,
            },
            active="blog",
            status=400,
        )

    before = None
    if row is None:
        row = BlogPost(slug=target)
        db.add(row)
    else:
        before = {
            "slug": row.slug,
            "title": row.title,
            "status": row.status,
            "body_md": row.body_md,
        }
    was_published = row.status == "published"
    row.slug = target
    row.title = title.strip()
    row.excerpt = excerpt.strip()
    row.meta_description = description.strip()
    row.body_md = body_md
    row.body_html = render_markdown(body_md)
    row.status = status
    row.og_image_url = og_image.strip() or None
    if status == "published" and not was_published:
        from sqlalchemy import func, select

        row.published_at = db.execute(select(func.now())).scalar_one()

    db.commit()
    write_audit(
        action="cms.blog.save",
        actor_user_id=str(user.id),
        actor_ip=request.client.host if request.client else None,
        entity_type="blog_post",
        entity_id=str(row.id),
        before=before,
        after={"slug": row.slug, "title": row.title, "status": row.status},
        request_id=getattr(request.state, "request_id", None),
    )
    return _redirect(f"/admin/blog?saved={row.slug}")


@router.post(
    "/admin/blog/{slug}/delete",
    dependencies=cms_post_dep,
    response_class=RedirectResponse,
    response_model=None,
)
def blog_delete(
    request: Request,
    slug: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin_permission("cms.manage")),
) -> RedirectResponse:
    row = repo.get_post(db, slug)
    if row is None:
        return _redirect("/admin/blog?error=Unknown+post.")
    snapshot = {"slug": row.slug, "title": row.title, "status": row.status}
    db.delete(row)
    db.commit()
    write_audit(
        action="cms.blog.delete",
        actor_user_id=str(user.id),
        actor_ip=request.client.host if request.client else None,
        entity_type="blog_post",
        entity_id=slug,
        before=snapshot,
        request_id=getattr(request.state, "request_id", None),
    )
    return _redirect("/admin/blog?saved=deleted")


@router.post(
    "/admin/cms/seed",
    dependencies=cms_post_dep,
    response_class=RedirectResponse,
    response_model=None,
)
def cms_seed(
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin_permission("cms.manage")),
) -> RedirectResponse:
    """Re-run the markdown seed from the admin UI (idempotent by slug)."""
    counts = seed_all(db)
    db.commit()
    write_audit(
        action="cms.seed",
        actor_user_id=str(user.id),
        actor_ip=request.client.host if request.client else None,
        entity_type="cms",
        after={
            "pages_created": counts["pages"]["created"],
            "pages_updated": counts["pages"]["updated"],
            "posts_created": counts["blog"]["created"],
            "posts_updated": counts["blog"]["updated"],
        },
        request_id=getattr(request.state, "request_id", None),
    )
    summary = (
        f"seed+ok+(pages+{counts['pages']['created']}/"
        f"{counts['pages']['updated']},+posts+{counts['blog']['created']}/"
        f"{counts['blog']['updated']})"
    )
    return _redirect(f"/admin/pages?saved={summary}")


# --------------------------------------------------------------------------
# Contact messages (D-061)
# --------------------------------------------------------------------------


@router.get(
    "/admin/messages", response_class=HTMLResponse, dependencies=cms_dep
)
def messages_list(
    request: Request,
    db: Session = Depends(get_db),
    saved: str | None = None,
    error: str | None = None,
) -> HTMLResponse:
    status = request.query_params.get("status") or "new"
    if status not in {"new", "handled", "spam", "all"}:
        status = "new"
    stmt = select(ContactMessage)
    if status != "all":
        stmt = stmt.where(ContactMessage.status == status)
    rows = list(
        db.execute(
            stmt.order_by(ContactMessage.created_at.desc()).limit(200)
        )
        .scalars()
        .all()
    )
    counts = {
        key: db.execute(
            select(func.count())
            .select_from(ContactMessage)
            .where(ContactMessage.status == key)
        ).scalar_one()
        for key in ("new", "handled", "spam")
    }
    # Delivery state of the notification email for each row (D-063).
    delivery = {
        key: status
        for key, status in db.execute(
            select(EmailOutbox.subject, EmailOutbox.status)
            .where(EmailOutbox.template_key == "contact")
            .order_by(EmailOutbox.created_at)
        ).all()
    }
    return _page(
        request,
        "messages_list.html",
        {
            "rows": rows,
            "counts": counts,
            "status_filter": status,
            "delivery": delivery,
            "saved": saved,
            "error": error,
        },
        active="messages",
    )


@router.post(
    "/admin/messages/{message_id}/status",
    dependencies=cms_post_dep,
    response_class=RedirectResponse,
    response_model=None,
)
def message_set_status(
    request: Request,
    message_id: str,
    db: Session = Depends(get_db),
    user: User = Depends(require_admin_permission("cms.manage")),
    status: str = Form("handled"),
) -> RedirectResponse:
    if status not in {"new", "handled", "spam"}:
        return _redirect("/admin/messages?error=Invalid+status")
    try:
        import uuid as uuid_lib

        target = uuid_lib.UUID(message_id)
    except ValueError:
        return _redirect("/admin/messages?error=Unknown+message")
    db.execute(
        update(ContactMessage)
        .where(ContactMessage.id == target)
        .values(status=status)
    )
    db.commit()
    write_audit(
        action="cms.message.status",
        actor_user_id=str(user.id),
        actor_ip=request.client.host if request.client else None,
        entity_type="contact_message",
        entity_id=message_id,
        after={"status": status},
        request_id=getattr(request.state, "request_id", None),
    )
    return _redirect(f"/admin/messages?saved={status}")
