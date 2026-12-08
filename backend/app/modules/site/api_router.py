"""Public website routes (Phase 15, D-059).

Paths are clean and crawlable (`/features`, `/blog/{slug}`) — no `/api`
prefix, no JSON. Every read filters to published rows; a draft or unknown
slug returns a real 404 page.

Templates live in ``templates/site/`` and share one ``base.html`` that
carries the SEO head (canonical, Open Graph, Twitter, JSON-LD).
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from sqlalchemy.orm import Session
from starlette.templating import Jinja2Templates

from app.db.session import get_db
from app.modules.site import repositories as repo
from app.modules.site import seo
from app.modules.site.markdown import plain_text

TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "templates" / "site"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.globals["site_name"] = seo.SITE_NAME
templates.env.globals["canonical"] = seo.canonical
templates.env.globals["absolute"] = seo.absolute

router = APIRouter(tags=["site"])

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
FAQ_ITEMS: list[tuple[str, str]] = [
    (
        "Does MathTricks work offline?",
        "Yes. Practice sessions run entirely on the device and sync back "
        "when you are online again, so a lost connection never loses "
        "progress.",
    ),
    (
        "What ages is MathTricks for?",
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
            [(seo.SITE_NAME, "/"), (page.title, _PAGE_PATHS[slug])]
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
    return _cms_page(request, db, "contact", "contact.html")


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
        extra={"faq_items": FAQ_ITEMS, "jsonld_extra": seo.faq_jsonld(FAQ_ITEMS)},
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
            "the MathTricks team."
        ),
        jsonld=seo.breadcrumb_jsonld(
            [(seo.SITE_NAME, "/"), ("Blog", "/blog")]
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
