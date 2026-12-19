"""Global branding — admin-editable name + logo (D-173).

The row lives in ``system_settings`` (key ``branding``); until an admin
saves one, every surface serves the launch default **RankAstra**.
"""

from pathlib import Path

import pytest
from sqlalchemy import delete

from app.core.security import hash_password
from app.db.models.admin import SystemSetting
from app.db.session import SessionLocal
from app.modules.admin.sessions import ADMIN_COOKIE_NAME
from app.modules.auth import repositories as repo
from app.modules.site.branding import clear_branding_cache
from app.modules.site.seed import seed_all
from tests.conftest import requires_db

pytestmark = requires_db

ADMIN_PW = "Adm1n-CMS-Secure!"
_CACHE: dict[str, str] = {}

_PNG = b"\x89PNG\r\n\x1a\n" + b"branding-test-payload"


def _reset_branding() -> None:
    """Drop any branding row + cache so each test sees the default."""
    db = SessionLocal()
    try:
        db.execute(delete(SystemSetting).where(SystemSetting.key == "branding"))
        db.commit()
    finally:
        db.close()
    clear_branding_cache()


@pytest.fixture(scope="module", autouse=True)
def _seed_site() -> None:
    db = SessionLocal()
    try:
        seed_all(db)
        db.commit()
    finally:
        db.close()


@pytest.fixture(autouse=True)
def _branding_isolation():
    _reset_branding()
    yield
    _reset_branding()


@pytest.fixture()
def admin_cookie(client):
    """A logged-in platform_super_admin (settings.manage)."""
    if "cookie" in _CACHE:
        return _CACHE["cookie"]
    email = "branding-admin@example.com"
    db = SessionLocal()
    try:
        if repo.get_user_by_email(db, email) is None:
            user = repo.create_user(
                db,
                email=email,
                password_hash=hash_password(ADMIN_PW),
                display_name="brandingadmin",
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
    cookie = resp.cookies.get(ADMIN_COOKIE_NAME) or client.cookies.get(
        ADMIN_COOKIE_NAME
    )
    assert cookie, "admin session cookie missing"
    _CACHE["cookie"] = cookie
    return cookie


def _public(client):
    resp = client.get("/api/v1/site/branding")
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_public_branding_defaults_to_rankastra(client):
    payload = _public(client)
    assert payload["name"] == "RankAstra"
    assert payload["logo_url"] is None


def test_admin_renames_brand_everywhere(client, admin_cookie):
    resp = client.post(
        "/admin/branding",
        data={"name": "Zenith Prep"},
        cookies={ADMIN_COOKIE_NAME: admin_cookie},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    assert "saved=branding" in resp.headers["location"]

    # public endpoint reflects immediately (cache cleared on write)
    assert _public(client)["name"] == "Zenith Prep"

    # site pages + admin settings pick it up through the Jinja globals
    home = client.get("/")
    assert home.status_code == 200
    assert "Zenith Prep" in home.text
    settings = client.get(
        "/admin/settings", cookies={ADMIN_COOKIE_NAME: admin_cookie}
    )
    assert settings.status_code == 200
    assert 'value="Zenith Prep"' in settings.text
    assert "Brand &amp; logo" in settings.text

    # the rename's audit row renders as readable text, not the raw key
    audit = client.get(
        "/admin/audit", cookies={ADMIN_COOKIE_NAME: admin_cookie}
    )
    assert audit.status_code == 200
    assert "Branding updated" in audit.text


def test_logo_upload_is_served_and_cleaned_up(client, admin_cookie):
    uploaded_path: Path | None = None
    try:
        resp = client.post(
            "/admin/branding",
            data={"name": "Logo Brand"},
            files={
                "logo": ("brand.png", _PNG, "image/png"),
            },
            cookies={ADMIN_COOKIE_NAME: admin_cookie},
            follow_redirects=False,
        )
        assert resp.status_code == 303, resp.text
        logo_url = _public(client)["logo_url"]
        assert logo_url and logo_url.startswith("/static/branding/")

        served = client.get(logo_url)
        assert served.status_code == 200
        assert served.content.startswith(b"\x89PNG")

        uploaded_path = (
            Path(__file__).resolve().parents[1]
            / "app"
            / "static"
            / "branding"
            / logo_url.rsplit("/", 1)[-1]
        )
        assert uploaded_path.is_file()
    finally:
        if uploaded_path is not None and uploaded_path.is_file():
            uploaded_path.unlink()


def test_bad_logo_extension_is_rejected(client, admin_cookie):
    resp = client.post(
        "/admin/branding",
        data={"name": "Should Not Save"},
        files={"logo": ("brand.gif", b"GIF89a" + b"x" * 16, "image/gif")},
        cookies={ADMIN_COOKIE_NAME: admin_cookie},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    assert "error=" in resp.headers["location"]
    payload = _public(client)
    assert payload["name"] == "RankAstra"
    assert payload["logo_url"] is None


def test_branding_write_requires_admin(client):
    resp = client.post(
        "/admin/branding",
        data={"name": "Sneaky"},
        follow_redirects=False,
    )
    assert resp.status_code in {302, 303, 401, 403}, resp.status_code
    assert _public(client)["name"] == "RankAstra"


def test_logo_rejects_oversized_file(client, admin_cookie):
    big = _PNG + b"\x00" * (2_000_001 - len(_PNG))
    resp = client.post(
        "/admin/branding",
        data={"name": "Big Logo"},
        files={"logo": ("brand.png", big, "image/png")},
        cookies={ADMIN_COOKIE_NAME: admin_cookie},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    assert "error=" in resp.headers["location"]
    assert _public(client)["logo_url"] is None
