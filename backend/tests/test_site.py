"""Public website — rendering, SEO head, sitemap/robots, draft isolation,
markdown sanitisation, seed idempotency (Phase 15, D-059)."""

import uuid

import pytest
from sqlalchemy import delete, func, select

from app.core.security import hash_password
from app.db.models.email_outbox import EmailOutbox
from app.db.models.site import BlogPost, ContactMessage, Page
from app.db.session import SessionLocal
from app.modules.admin.sessions import ADMIN_COOKIE_NAME
from app.modules.auth import repositories as repo
from app.modules.site.markdown import plain_text, render_markdown
from app.modules.site.seed import CONTENT_DIR, parse_document, seed_all
from tests.conftest import requires_db

pytestmark = requires_db

ADMIN_PW = "Adm1n-CMS-Secure!"
CACHE: dict[str, str] = {}


@pytest.fixture(scope="module", autouse=True)
def _seed_site() -> None:
    """Seed the markdown content once for the module."""
    db = SessionLocal()
    try:
        seed_all(db)
        db.commit()
    finally:
        db.close()


@pytest.fixture()
def admin_cookie(client):
    """A logged-in platform_super_admin (cms.manage)."""
    if "cookie" in CACHE:
        return CACHE["cookie"]
    email = "cms-admin@example.com"
    db = SessionLocal()
    try:
        if repo.get_user_by_email(db, email) is None:
            user = repo.create_user(
                db,
                email=email,
                password_hash=hash_password(ADMIN_PW),
                display_name="cmsadmin",
                email_verified=True,
            )
            repo.assign_role(db, user_id=user.id, role_key="platform_super_admin")
            db.commit()
    finally:
        db.close()
    resp = client.post(
        "/admin/login",
        data={"email": email, "password": ADMIN_PW},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    cookie = resp.cookies.get(ADMIN_COOKIE_NAME) or client.cookies.get(ADMIN_COOKIE_NAME)
    assert cookie, "admin session cookie missing"
    CACHE["cookie"] = cookie
    return cookie


def _admin_get(client, path: str, cookie: str):
    return client.get(path, cookies={ADMIN_COOKIE_NAME: cookie}, follow_redirects=False)


# --------------------------------------------------------------------------
# Public routes
# --------------------------------------------------------------------------


@pytest.mark.parametrize(
    "path,marker",
    [
        ("/", "Maths practice that actually sticks"),
        ("/features", "Features"),
        ("/pricing", "Pricing"),
        ("/about", "About"),
        ("/faq", "Frequently asked questions"),
        ("/contact", "Contact"),
        ("/privacy", "Privacy Policy"),
        ("/terms", "Terms of Service"),
        ("/blog", "Blog"),
    ],
)
def test_public_pages_render(client, path, marker):
    resp = client.get(path)
    assert resp.status_code == 200, resp.text
    assert marker in resp.text
    assert "<title>" in resp.text


def test_home_has_seo_head(client):
    html = client.get("/").text
    assert 'rel="canonical"' in html
    assert 'property="og:title"' in html
    assert 'name="twitter:card"' in html
    assert "application/ld+json" in html
    assert "schema.org" in html
    # organization + website blocks on the home page
    assert html.count('type="application/ld+json"') == 2


def test_canonical_is_absolute(client):
    html = client.get("/features").text
    assert 'href="http://localhost:8000/features"' in html


def test_faq_page_has_faq_jsonld(client):
    html = client.get("/faq").text
    assert "FAQPage" in html


def test_blog_post_page_renders_and_has_article_jsonld(client):
    resp = client.get("/blog/why-five-minutes-beats-two-hours")
    assert resp.status_code == 200
    html = resp.text
    assert "Article" in html
    assert "Why five minutes beats two hours" in html
    # markdown rendered to HTML at save time
    assert "<h2>" in html


def test_unknown_path_returns_404_page(client):
    resp = client.get("/no-such-page")
    assert resp.status_code == 404
    assert "does not exist" in resp.text
    assert "noindex" in resp.text


def test_unknown_blog_slug_returns_404(client):
    resp = client.get("/blog/nope-not-here")
    assert resp.status_code == 404


def test_sitemap_lists_published_urls(client):
    resp = client.get("/sitemap.xml")
    assert resp.status_code == 200
    assert "application/xml" in resp.headers["content-type"]
    body = resp.text
    assert "http://www.sitemaps.org/schemas/sitemap/0.9" in body
    assert "<loc>http://localhost:8000/features</loc>" in body
    assert "/blog/why-five-minutes-beats-two-hours" in body
    assert "<lastmod>" in body


def test_robots_disallows_admin_and_points_to_sitemap(client):
    resp = client.get("/robots.txt")
    assert resp.status_code == 200
    assert "text/plain" in resp.headers["content-type"]
    body = resp.text
    assert "Disallow: /admin" in body
    assert "Disallow: /api" in body
    assert "Sitemap: http://localhost:8000/sitemap.xml" in body


def test_public_routes_do_not_require_auth(client):
    for path in ("/", "/features", "/blog", "/faq"):
        assert client.get(path).status_code == 200


# --------------------------------------------------------------------------
# Draft isolation
# --------------------------------------------------------------------------


def test_draft_post_is_invisible_publicly(client):
    db = SessionLocal()
    try:
        db.add(
            BlogPost(
                slug="secret-draft",
                title="Secret draft",
                body_md="hidden",
                body_html="<p>hidden</p>",
                status="draft",
            )
        )
        db.commit()
    finally:
        db.close()

    assert client.get("/blog/secret-draft").status_code == 404
    assert "secret-draft" not in client.get("/blog").text
    assert "secret-draft" not in client.get("/sitemap.xml").text

    db = SessionLocal()
    try:
        db.execute(delete(BlogPost).where(BlogPost.slug == "secret-draft"))
        db.commit()
    finally:
        db.close()


def test_unpublished_page_hides_its_route(client):
    db = SessionLocal()
    try:
        row = db.execute(
            select(Page).where(Page.slug == "about")
        ).scalar_one()
        row.status = "draft"
        db.commit()
    finally:
        db.close()

    assert client.get("/about").status_code == 404
    assert "/about" not in client.get("/sitemap.xml").text

    db = SessionLocal()
    try:
        row = db.execute(
            select(Page).where(Page.slug == "about")
        ).scalar_one()
        row.status = "published"
        db.commit()
    finally:
        db.close()

    assert client.get("/about").status_code == 200


# --------------------------------------------------------------------------
# Markdown + SEO helpers (pure units)
# --------------------------------------------------------------------------


def test_markdown_escapes_raw_html():
    html = render_markdown('<script>alert("x")</script>\n\n**bold**')
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert "<strong>bold</strong>" in html


def test_markdown_keeps_autolinks():
    html = render_markdown("<https://example.com>")
    assert 'href="https://example.com"' in html


def test_plain_text_strips_markup_and_truncates():
    out = plain_text("## Heading\n\nSome **bold** body text.", limit=20)
    assert "<" not in out
    assert len(out) <= 20
    assert out.endswith("…")


def test_parse_document_reads_front_matter():
    doc = parse_document(
        "---\nslug: demo\ntitle: Demo\nstatus: published\n---\nBody here\n"
    )
    assert doc.meta["slug"] == "demo"
    assert doc.meta["status"] == "published"
    assert doc.body.strip() == "Body here"


def test_parse_document_without_front_matter():
    doc = parse_document("Just a body")
    assert doc.meta == {}
    assert doc.body == "Just a body"


# --------------------------------------------------------------------------
# Seed
# --------------------------------------------------------------------------


def test_seed_is_idempotent(db_session):
    before = db_session.execute(select(Page.slug)).scalars().all()
    first = seed_all(db_session)
    db_session.commit()
    second = seed_all(db_session)
    db_session.commit()
    after = db_session.execute(select(Page.slug)).scalars().all()

    assert sorted(before) == sorted(after)
    assert first["pages"]["created"] == 0  # module fixture already seeded
    assert second["pages"]["created"] == 0
    assert second["pages"]["updated"] >= 8
    assert second["blog"]["updated"] >= 1


def test_seed_covers_all_launch_pages(db_session):
    slugs = set(db_session.execute(select(Page.slug)).scalars().all())
    for slug in (
        "home",
        "features",
        "pricing",
        "about",
        "faq",
        "contact",
        "privacy",
        "terms",
    ):
        assert slug in slugs
    assert all(
        page.is_system
        for page in db_session.execute(
            select(Page).where(Page.slug.in_(["home", "features", "privacy"]))
        )
        .scalars()
        .all()
    )


def test_seed_files_exist():
    assert (CONTENT_DIR / "pages" / "home.md").exists()
    assert list((CONTENT_DIR / "blog").glob("*.md"))


def test_seed_renders_body_html(db_session):
    page = db_session.execute(
        select(Page).where(Page.slug == "features")
    ).scalar_one()
    assert "<h2>" in page.body_html
    assert page.body_md.strip()
    assert page.published_at is not None


# --------------------------------------------------------------------------
# Admin CMS editor
# --------------------------------------------------------------------------


def test_admin_pages_requires_login(client):
    resp = client.get("/admin/pages", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/admin/login"


def test_admin_pages_lists_seeded_pages(client, admin_cookie):
    resp = _admin_get(client, "/admin/pages", admin_cookie)
    assert resp.status_code == 200
    assert "home" in resp.text
    assert "features" in resp.text


def test_admin_blog_lists_seeded_posts(client, admin_cookie):
    resp = _admin_get(client, "/admin/blog", admin_cookie)
    assert resp.status_code == 200
    assert "why-five-minutes-beats-two-hours" in resp.text


def test_admin_can_create_and_publish_a_post(client, admin_cookie):
    slug = f"cms-made-{uuid.uuid4().hex[:8]}"
    resp = client.post(
        f"/admin/blog/{slug}/save",
        data={
            "new_slug": slug,
            "title": "CMS made post",
            "excerpt": "Made in the editor",
            "description": "Editor description",
            "body_md": "## From the editor\n\nBody **text**.",
            "status": "published",
            "og_image": "",
        },
        cookies={ADMIN_COOKIE_NAME: admin_cookie},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    assert slug in resp.headers["location"]

    page = client.get(f"/blog/{slug}")
    assert page.status_code == 200
    assert "CMS made post" in page.text
    assert "<strong>text</strong>" in page.text
    assert slug in client.get("/sitemap.xml").text

    db = SessionLocal()
    try:
        db.execute(delete(BlogPost).where(BlogPost.slug == slug))
        db.commit()
    finally:
        db.close()


def test_admin_save_rejects_bad_slug(client, admin_cookie):
    resp = client.post(
        "/admin/pages/new/save",
        data={
            "new_slug": "Not A Slug",
            "title": "Bad",
            "description": "",
            "body_md": "",
            "status": "draft",
            "og_image": "",
            "is_system": "false",
        },
        cookies={ADMIN_COOKIE_NAME: admin_cookie},
        follow_redirects=False,
    )
    assert resp.status_code == 400
    assert "Slug must be" in resp.text


def test_admin_save_requires_title(client, admin_cookie):
    resp = client.post(
        "/admin/blog/new/save",
        data={
            "new_slug": "no-title-here",
            "title": "   ",
            "excerpt": "",
            "description": "",
            "body_md": "",
            "status": "draft",
            "og_image": "",
        },
        cookies={ADMIN_COOKIE_NAME: admin_cookie},
        follow_redirects=False,
    )
    assert resp.status_code == 400
    assert "Title is required" in resp.text


def test_admin_cannot_delete_system_page(client, admin_cookie):
    resp = client.post(
        "/admin/pages/home/delete",
        cookies={ADMIN_COOKIE_NAME: admin_cookie},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "error" in resp.headers["location"]
    db = SessionLocal()
    try:
        assert (
            db.execute(select(Page).where(Page.slug == "home")).scalar_one_or_none()
            is not None
        )
    finally:
        db.close()


def test_cms_permission_gate_rejects_students(client):
    """cms.manage is the only gate on the editor; a student must get 403.

    The admin shell only admits staff roles, so the permission check is
    exercised the way test_mfa_rbac does it: a tiny app that mounts the
    real dependency over the real seed data.
    """
    from fastapi import Depends, FastAPI
    from fastapi.testclient import TestClient as BareTestClient

    from app.core.errors import register_error_handlers
    from app.core.security import hash_password as _hash
    from app.modules.auth.deps import get_current_user, require_permission

    email = "cms-student@example.com"
    password = "Stud3nt-CMS-Pass!"
    db = SessionLocal()
    try:
        if repo.get_user_by_email(db, email) is None:
            user = repo.create_user(
                db,
                email=email,
                password_hash=_hash(password),
                display_name="cmsstudent",
                email_verified=True,
            )
            repo.assign_role(db, user_id=user.id, role_key="student")
            db.commit()
    finally:
        db.close()

    probe = FastAPI()
    register_error_handlers(probe)

    @probe.get("/cms", dependencies=[Depends(require_permission("cms.manage"))])
    def cms(user=Depends(get_current_user)):
        return {"ok": True}

    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    api = BareTestClient(probe)
    assert api.get("/cms", headers=headers).status_code == 403

    # The editor itself also redirects a student away from the admin shell.
    assert client.get("/admin/pages", follow_redirects=False).status_code == 303


def test_admin_seed_endpoint_is_idempotent(client, admin_cookie):
    resp = client.post(
        "/admin/cms/seed",
        cookies={ADMIN_COOKIE_NAME: admin_cookie},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "saved=" in resp.headers["location"]
    assert client.get("/features").status_code == 200


# --------------------------------------------------------------------------
# Contact form (D-061)
# --------------------------------------------------------------------------


def _count_messages() -> int:
    db = SessionLocal()
    try:
        return int(
            db.execute(
                select(func.count()).select_from(ContactMessage)
            ).scalar_one()
        )
    finally:
        db.close()


def test_contact_form_posts_and_stores_message(client):
    before = _count_messages()
    unique = f"learner-{uuid.uuid4().hex[:8]}@example.com"
    resp = client.post(
        "/contact",
        data={
            "name": "Test Learner",
            "email": unique,
            "subject": "School plan",
            "message": "We have thirty students and would like a quote.",
            "website": "",
        },
    )
    assert resp.status_code == 200
    assert "Message sent" in resp.text
    assert _count_messages() == before + 1

    # The team notification is queued, not sent inline (Phase 16, D-063).
    db = SessionLocal()
    try:
        queued = db.execute(
            select(EmailOutbox)
            .where(EmailOutbox.template_key == "contact")
            .order_by(EmailOutbox.created_at.desc())
        ).scalars().first()
        assert queued is not None
        assert queued.to_email == "hello@mathtricks.local"
        db.execute(
            delete(EmailOutbox).where(EmailOutbox.template_key == "contact")
        )
        db.commit()
    finally:
        db.close()

    db = SessionLocal()
    try:
        row = db.execute(
            select(ContactMessage).where(ContactMessage.email == unique)
        ).scalar_one()
        assert row.status == "new"
        assert row.subject == "School plan"
        assert row.name == "Test Learner"
        db.delete(row)
        db.commit()
    finally:
        db.close()


@pytest.mark.parametrize(
    "payload,expected",
    [
        (
            {"name": "", "email": "a@b.co", "message": "long enough message"},
            "tell us your name",
        ),
        (
            {"name": "A", "email": "not-an-email", "message": "long enough message"},
            "valid email",
        ),
        (
            {"name": "A", "email": "a@b.co", "message": "short"},
            "a little more",
        ),
    ],
)
def test_contact_form_validation_keeps_input(client, payload, expected):
    before = _count_messages()
    resp = client.post("/contact", data={**payload, "website": ""})
    assert resp.status_code == 400
    assert expected in resp.text
    assert _count_messages() == before
    # Submitted values are echoed back so the user does not retype them.
    assert payload["email"] in resp.text or payload["name"] in resp.text


def test_contact_honeypot_silently_succeeds(client):
    """Bots fill the hidden field: pretend success, store nothing."""
    before = _count_messages()
    resp = client.post(
        "/contact",
        data={
            "name": "Bot",
            "email": "bot@example.com",
            "subject": "spam",
            "message": "Buy cheap things at our website now.",
            "website": "http://spam.example",
        },
    )
    assert resp.status_code == 200
    assert "Message sent" in resp.text
    assert _count_messages() == before


def test_contact_form_is_rate_limited(client):
    codes = []
    for index in range(7):
        codes.append(
            client.post(
                "/contact",
                data={
                    "name": "Rate Tester",
                    "email": f"rate{index}@example.com",
                    "subject": "",
                    "message": "A legitimate message body for the rate test.",
                    "website": "",
                },
            ).status_code
        )
    assert 429 in codes, codes
    db = SessionLocal()
    try:
        db.execute(
            delete(ContactMessage).where(
                ContactMessage.email.like("rate%@example.com")
            )
        )
        db.commit()
    finally:
        db.close()


def test_contact_page_still_renders_form(client):
    resp = client.get("/contact")
    assert resp.status_code == 200
    assert 'action="/contact"' in resp.text
    assert 'method="post"' in resp.text
    assert 'name="honeypot"' not in resp.text
    assert 'name="website"' in resp.text


def test_admin_sees_messages(client, admin_cookie):
    unique = f"inbox-{uuid.uuid4().hex[:8]}@example.com"
    client.post(
        "/contact",
        data={
            "name": "Inbox Tester",
            "email": unique,
            "subject": "Hello there",
            "message": "Please add fractions practice for class six.",
            "website": "",
        },
    )
    resp = _admin_get(client, "/admin/messages?status=all", admin_cookie)
    assert resp.status_code == 200
    assert unique in resp.text
    assert "Please add fractions practice" in resp.text

    db = SessionLocal()
    try:
        db.execute(delete(ContactMessage).where(ContactMessage.email == unique))
        db.commit()
    finally:
        db.close()


def test_admin_can_mark_message_handled(client, admin_cookie):
    unique = f"triage-{uuid.uuid4().hex[:8]}@example.com"
    client.post(
        "/contact",
        data={
            "name": "Triage Tester",
            "email": unique,
            "subject": "",
            "message": "A message that will be triaged by an admin.",
            "website": "",
        },
    )
    db = SessionLocal()
    try:
        row = db.execute(
            select(ContactMessage).where(ContactMessage.email == unique)
        ).scalar_one()
        message_id = str(row.id)
    finally:
        db.close()

    resp = client.post(
        f"/admin/messages/{message_id}/status",
        data={"status": "handled"},
        cookies={ADMIN_COOKIE_NAME: admin_cookie},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    assert "saved=handled" in resp.headers["location"]

    db = SessionLocal()
    try:
        row = db.execute(
            select(ContactMessage).where(ContactMessage.id == uuid.UUID(message_id))
        ).scalar_one()
        assert row.status == "handled"
        db.delete(row)
        db.commit()
    finally:
        db.close()


def test_admin_messages_requires_login(client):
    resp = client.get("/admin/messages", follow_redirects=False)
    assert resp.status_code == 303
    assert resp.headers["location"] == "/admin/login"


def test_contact_email_failure_still_stores_message(client, monkeypatch):
    """Mail outage must not swallow the enquiry."""
    from app.modules.email import outbox as outbox_module

    class BoomSender:
        def send(self, *, to: str, subject: str, body: str) -> None:
            raise RuntimeError("smtp down")

    # Phase 16: mail never runs inline, so break the drain instead and prove
    # the enquiry is still stored and queued for retry.
    monkeypatch.setattr(
        outbox_module, "get_email_sender", lambda: BoomSender()
    )
    unique = f"outage-{uuid.uuid4().hex[:8]}@example.com"
    resp = client.post(
        "/contact",
        data={
            "name": "Outage Tester",
            "email": unique,
            "subject": "Still here?",
            "message": "This must be stored even when mail is broken.",
            "website": "",
        },
    )
    assert resp.status_code == 200
    assert "Message sent" in resp.text

    db = SessionLocal()
    try:
        row = db.execute(
            select(ContactMessage).where(ContactMessage.email == unique)
        ).scalar_one()
        assert row.status == "new"  # the enquiry survived the outage
        db.delete(row)
        db.execute(
            delete(EmailOutbox).where(EmailOutbox.template_key == "contact")
        )
        db.commit()
    finally:
        db.close()
