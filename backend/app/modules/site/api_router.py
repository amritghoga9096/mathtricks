"""Public website routes (Phase 15, D-059).

Paths are clean and crawlable (`/features`, `/blog/{slug}`) — no `/api`
prefix, no JSON. Every read filters to published rows; a draft or unknown
slug returns a real 404 page.

Templates live in ``templates/site/`` and share one ``base.html`` that
carries the SEO head (canonical, Open Graph, Twitter, JSON-LD).
"""

from __future__ import annotations

import hashlib
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from sqlalchemy.orm import Session
from starlette.templating import Jinja2Templates

from app.core.config import get_settings
from app.core.ratelimit import rate_limit
from app.db.models.site import ContactMessage
from app.db.session import get_db
from app.modules.email import outbox
from app.modules.site import repositories as repo
from app.modules.site import seo
from app.modules.site.branding import branding_name, get_branding, install_branding
from app.modules.site.markdown import plain_text

logger = logging.getLogger("app.site.contact")

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "site"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
install_branding(templates)
templates.env.globals["canonical"] = seo.canonical
templates.env.globals["absolute"] = seo.absolute

router = APIRouter(tags=["site"])


@router.get("/api/v1/site/branding")
def public_branding() -> dict[str, object]:
    """Brand name + logo for the app and other public consumers (D-173)."""
    return get_branding()


# Launch pages: (slug, path, nav label). `is_system` is set for all of them.
SYSTEM_PAGES: list[tuple[str, str, str]] = [
    ("home", "/", "Home"),
    ("features", "/features", "Features"),
    ("pricing", "/pricing", "Pricing"),
    ("about", "/about", "About"),
    ("faq", "/faq", "FAQ"),
    ("contact", "/contact", "Contact"),
    ("privacy", "/privacy", "Privacy"),
    ("terms", "/terms", "Terms"),
]
_PAGE_PATHS = {slug: path for slug, path, _ in SYSTEM_PAGES}

NAV_LINKS = [
    ("/features", "Features"),
    ("/pricing", "Pricing"),
    ("/blog", "Blog"),
    ("/about", "About"),
    ("/faq", "FAQ"),
    ("/contact", "Contact"),
]

# FAQ answers are authored in the template; JSON-LD needs them as text.
# The questions name the brand, so they are built per request (D-173).
def faq_items() -> list[tuple[str, str]]:
    name = branding_name()
    return [
        (
            f"Does {name} work offline?",
            "Yes. Practice sessions run entirely on the device and sync back "
            "when you are online again, so a lost connection never loses "
            "progress.",
        ),
        (
            f"What ages is {name} for?",
            "The core loop is built for school-age learners starting with "
            "arithmetic and building up to harder topics at their own pace.",
        ),
        (
            "Is there a free plan?",
            "You can practise for free. Paid plans remove ads and unlock extra "
            "practice modes and progress reports.",
        ),
        (
            "Do parents and teachers get reports?",
            "Yes — streaks, accuracy and topic progress are visible so adults "
            "can see where a learner needs help.",
        ),
    ]


def _render(
    request: Request,
    template: str,
    *,
    status_code: int = 200,
    **ctx: object,
) -> HTMLResponse:
    context = {
        "request": request,
        "nav_links": NAV_LINKS,
        "default_description": seo.DEFAULT_DESCRIPTION,
        **ctx,
    }
    return templates.TemplateResponse(
        request, template, context, status_code=status_code
    )


def _cms_page(
    request: Request,
    db: Session,
    slug: str,
    template: str,
    *,
    extra: dict[str, object] | None = None,
    nav_active: str | None = None,
) -> HTMLResponse:
    page = repo.get_published_page(db, slug)
    if page is None:
        return _not_found(request)
    return _render(
        request,
        template,
        page=page,
        path=_PAGE_PATHS[slug],
        description=page.meta_description or seo.DEFAULT_DESCRIPTION,
        og_image=page.og_image_url,
        jsonld=seo.breadcrumb_jsonld(
            [(branding_name(), "/"), (page.title, _PAGE_PATHS[slug])]
        ),
        nav_active=nav_active or _PAGE_PATHS[slug],
        **(extra or {}),
    )


def _not_found(request: Request) -> HTMLResponse:
    return _render(
        request,
        "404.html",
        status_code=404,
        path=request.url.path,
        description="That page does not exist.",
        noindex=True,
        nav_active=None,
    )


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def home(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    page = repo.get_published_page(db, "home")
    if page is None:
        return _not_found(request)
    return _render(
        request,
        "home.html",
        page=page,
        path="/",
        description=page.meta_description or seo.DEFAULT_DESCRIPTION,
        og_image=page.og_image_url,
        jsonld=seo.organization_jsonld(),
        jsonld_extra=seo.website_jsonld(),
        nav_active="/",
    )


@router.get("/features", response_class=HTMLResponse, include_in_schema=False)
def features(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _cms_page(request, db, "features", "features.html")


@router.get("/pricing", response_class=HTMLResponse, include_in_schema=False)
def pricing(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _cms_page(request, db, "pricing", "pricing.html")


@router.get("/about", response_class=HTMLResponse, include_in_schema=False)
def about(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _cms_page(request, db, "about", "about.html")


@router.get("/contact", response_class=HTMLResponse, include_in_schema=False)
def contact(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _contact_page(request, db)


def _contact_page(
    request: Request,
    db: Session,
    *,
    status_code: int = 200,
    form: dict[str, str] | None = None,
    error: str | None = None,
    sent: bool = False,
) -> HTMLResponse:
    page = repo.get_published_page(db, "contact")
    if page is None:
        return _not_found(request)
    return _render(
        request,
        "contact.html",
        page=page,
        path="/contact",
        description=page.meta_description or seo.DEFAULT_DESCRIPTION,
        og_image=page.og_image_url,
        jsonld=seo.breadcrumb_jsonld(
            [(branding_name(), "/"), (page.title, "/contact")]
        ),
        nav_active="/contact",
        form=form or {},
        error=error,
        sent=sent,
        status_code=status_code,
    )


MAX_NAME = 80
MAX_EMAIL = 254
MAX_SUBJECT = 120
MAX_MESSAGE = 4000


@router.post("/contact", response_class=HTMLResponse, include_in_schema=False)
def contact_submit(
    request: Request,
    db: Session = Depends(get_db),
    name: str = Form(""),
    email: str = Form(""),
    subject: str = Form(""),
    message: str = Form(""),
    website: str = Form(""),  # honeypot — humans never see this field
) -> HTMLResponse:
    """Store then email (D-061). Success re-renders the page, no redirect,
    so a refresh cannot silently resubmit."""
    form = {"name": name, "email": email, "subject": subject, "message": message}

    # Bots fill the hidden field. Pretend success: never tell them why.
    if website.strip():
        logger.info("contact_honeypot_tripped")
        return _contact_page(request, db, sent=True)

    problem = _contact_problem(name, email, message)
    if problem is not None:
        return _contact_page(
            request, db, status_code=400, form=form, error=problem
        )

    rate_limit(request, "contact", limit=5, window_seconds=3600)

    client_ip = request.client.host if request.client else ""
    row = ContactMessage(
        name=name.strip()[:MAX_NAME],
        email=email.strip()[:MAX_EMAIL],
        subject=subject.strip()[:MAX_SUBJECT],
        message=message.strip()[:MAX_MESSAGE],
        source_path=str(request.url.path),
        ip_hash=hashlib.sha256(client_ip.encode()).hexdigest()[:32]
        if client_ip
        else None,
    )
    db.add(row)
    db.commit()

    _notify_contact(db, row)
    return _contact_page(request, db, sent=True)


@router.get("/privacy", response_class=HTMLResponse, include_in_schema=False)
def privacy(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _cms_page(request, db, "privacy", "legal.html", nav_active="/privacy")


@router.get("/terms", response_class=HTMLResponse, include_in_schema=False)
def terms(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _cms_page(request, db, "terms", "legal.html", nav_active="/terms")


@router.get("/faq", response_class=HTMLResponse, include_in_schema=False)
def faq(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    return _cms_page(
        request,
        db,
        "faq",
        "faq.html",
        extra={"faq_items": faq_items(), "jsonld_extra": seo.faq_jsonld(faq_items())},
    )


@router.get("/blog", response_class=HTMLResponse, include_in_schema=False)
def blog_index(request: Request, db: Session = Depends(get_db)) -> HTMLResponse:
    posts = repo.list_published_posts(db)
    return _render(
        request,
        "blog_index.html",
        posts=posts,
        path="/blog",
        title="Blog",
        description=(
            "Maths practice tips, study routines and product updates from "
            f"the {branding_name()} team."
        ),
        jsonld=seo.breadcrumb_jsonld(
            [(branding_name(), "/"), ("Blog", "/blog")]
        ),
        nav_active="/blog",
    )


@router.get("/blog/{slug}", response_class=HTMLResponse, include_in_schema=False)
def blog_post(
    request: Request, slug: str, db: Session = Depends(get_db)
) -> HTMLResponse:
    post = repo.get_published_post(db, slug)
    if post is None:
        return _not_found(request)
    description = post.meta_description or post.excerpt or plain_text(post.body_md)
    return _render(
        request,
        "blog_post.html",
        post=post,
        path=f"/blog/{post.slug}",
        title=post.title,
        description=description,
        og_image=post.og_image_url,
        og_type="article",
        jsonld=seo.article_jsonld(
            title=post.title,
            slug=post.slug,
            description=description,
            published_at=post.published_at,
            updated_at=post.updated_at,
            image=post.og_image_url,
        ),
        nav_active="/blog",
    )


@router.get("/sitemap.xml", include_in_schema=False)
def sitemap(request: Request, db: Session = Depends(get_db)) -> Response:
    """Published pages + posts only; `lastmod` is the row's updated_at."""
    entries: list[tuple[str, object, str]] = []
    for slug, path, _ in SYSTEM_PAGES:
        page = repo.get_published_page(db, slug)
        if page is not None:
            entries.append((path, page.updated_at, "1.0"))
    entries.append(("/blog", None, "0.8"))
    for post in repo.list_published_posts(db):
        entries.append((f"/blog/{post.slug}", post.updated_at, "0.7"))

    xml = templates.get_template("sitemap.xml").render(
        {"request": request, "entries": entries, "absolute": seo.absolute}
    )
    return Response(content=xml, media_type="application/xml")





def _contact_problem(name: str, email: str, message: str) -> str | None:
    if not name.strip():
        return "Please tell us your name."
    if len(name.strip()) > MAX_NAME:
        return "That name is too long."
    clean_email = email.strip()
    if not clean_email or "@" not in clean_email or "." not in clean_email.split("@")[-1]:
        return "Please enter a valid email address."
    if len(clean_email) > MAX_EMAIL:
        return "That email address is too long."
    if len(message.strip()) < 10:
        return "Please write a little more so we can help."
    if len(message) > MAX_MESSAGE:
        return "That message is too long (4000 character limit)."
    return None


def _notify_contact(db: Session, row: ContactMessage) -> None:
    """Queue the team notification (D-063): the message is already stored,
    so an SMTP outage delays the email instead of losing the enquiry."""
    settings = get_settings()
    outbox.enqueue(
        db,
        to=settings.contact_inbox,
        subject=f"[Contact] {row.subject or 'New message'} — {row.name}",
        body=(
            f"From: {row.name} <{row.email}>\n"
            f"Subject: {row.subject or '(none)'}\n"
            f"Message id: {row.id}\n\n{row.message}\n"
        ),
        template_key="contact",
    )
    db.commit()


# Reserved prefixes: a 404 under these stays a JSON envelope (API clients and
# the admin shell expect JSON), everything else gets the site's HTML 404 page.
_JSON_PREFIXES = ("/api", "/admin", "/docs", "/redoc", "/openapi.json")
# Paths that look like asset requests should 404 plainly, not render a page.
_ASSET_SUFFIXES = (
    ".css", ".js", ".json", ".png", ".jpg", ".jpeg", ".svg", ".ico",
    ".woff", ".woff2", ".map", ".txt", ".xml",
)


def not_found_response(request: Request) -> Response:
    """HTML 404 for site paths, JSON envelope for API/admin paths."""
    path = request.url.path
    if path.startswith(_JSON_PREFIXES) or path.lower().endswith(_ASSET_SUFFIXES):
        return JSONResponse(
            status_code=404,
            content={"error": {"code": "not_found", "message": "Not Found"}},
        )
    return _not_found(request)


@router.get("/robots.txt", include_in_schema=False)
def robots() -> Response:
    body = "\n".join(
        [
            "User-agent: *",
            "Allow: /",
            "Disallow: /admin",
            "Disallow: /api",
            "Disallow: /docs",
            "Disallow: /redoc",
            "",
            f"Sitemap: {seo.absolute('/sitemap.xml')}",
            "",
        ]
    )
    return Response(content=body, media_type="text/plain")
