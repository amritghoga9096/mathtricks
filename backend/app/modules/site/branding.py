"""Global brand identity — name + logo (D-173).

Stored in ``system_settings`` under the ``branding`` key as
``{"name": str, "logo_url": str | None}`` so the operator can rebrand
from the admin panel (Settings → Brand & logo) with no deploy: the
serving side (site pages, admin panel, emails, the Flutter app's public
endpoint) reads through :func:`get_branding`, which caches for a few
seconds and is cleared by every admin write.

The launch name is **RankAstra** — checked free on npm, PyPI and the
open web before adoption; until an admin saves a row, every surface
falls back to it.
"""

from __future__ import annotations

import time
from typing import Any

from sqlalchemy import select
from starlette.templating import Jinja2Templates

from app.db.models.admin import SystemSetting
from app.db.session import SessionLocal

DEFAULT_NAME = "RankAstra"
DEFAULT_BRANDING: dict[str, Any] = {"name": DEFAULT_NAME, "logo_url": None}

_TTL_SECONDS = 10.0
_CACHE: dict[str, Any] | None = None
_CACHE_AT = 0.0


def clear_branding_cache() -> None:
    """Drop the read cache — call after every write."""
    global _CACHE, _CACHE_AT
    _CACHE = None
    _CACHE_AT = 0.0


def get_branding() -> dict[str, Any]:
    """Return ``{"name", "logo_url"}`` (defaults when never configured)."""
    global _CACHE, _CACHE_AT
    now = time.monotonic()
    if _CACHE is not None and now - _CACHE_AT < _TTL_SECONDS:
        return dict(_CACHE)

    db = SessionLocal()
    try:
        row = db.execute(
            select(SystemSetting).where(SystemSetting.key == "branding")
        ).scalar_one_or_none()
    finally:
        db.close()

    value = dict(DEFAULT_BRANDING)
    if row is not None and isinstance(row.value, dict):
        name = row.value.get("name")
        if isinstance(name, str) and name.strip():
            value["name"] = name.strip()[:60]
        logo = row.value.get("logo_url")
        if isinstance(logo, str) and logo.startswith("/static/"):
            value["logo_url"] = logo
    _CACHE = value
    _CACHE_AT = now
    return dict(value)


def branding_name() -> str:
    """Current brand name — cheap (cached), safe to call per request."""
    return str(get_branding()["name"])


class _SiteNameProxy:
    """A ``{{ site_name }}`` global that resolves at *render* time.

    Jinja stringifies output through ``str()``, so templates written
    against the old constant keep working while the value follows the
    admin panel live.
    """

    __slots__ = ()

    def __str__(self) -> str:  # pragma: no cover - exercised via templates
        return branding_name()

    def __repr__(self) -> str:
        return branding_name()


def install_branding(templates: Jinja2Templates) -> None:
    """Expose ``branding()`` and a live ``site_name`` on a Jinja env."""
    templates.env.globals["branding"] = get_branding
    templates.env.globals["site_name"] = _SiteNameProxy()
