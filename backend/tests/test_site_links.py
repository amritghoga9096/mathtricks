"""Every link in every template must resolve (D-151/D-152).

Two defects this pins, both found by sweeping rather than by reading:

- D-151: the nav's `Sign in` / `Get started` pointed at `/login` and
  `/register`, routes that did not exist — a 404 behind the most clicked
  links on the site.
- D-152: the whole public site (`/`, `/features`, `/pricing`, …) 404'd on
  a fresh deploy: the markdown seed (D-057) ran only from an admin UI
  button, and `test_site.py` hid the gap by seeding in a fixture.

The route enumeration deserves its own note. `app.routes` in this FastAPI
version holds `_IncludedRouter` placeholders — the first version of the
D-140 sweep saw 4 paths out of 39 and read exactly like a clean bill of
health. The walker below recurses through `include_context`, and the
minimums make the same failure loud: a walker that finds too few routes
fails instead of passing vacuously.
"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db.models.site import BlogPost, Page
from app.db.session import SessionLocal
from tests.conftest import requires_db

pytestmark = requires_db

TEMPLATES = Path(__file__).resolve().parents[1] / "app" / "templates"
_STATIC_ROOT = Path(__file__).resolve().parents[1] / "app"

_HREF = re.compile(r'(?:href|action|src)\s*=\s*"([^"]+)"')
_PLACEHOLDER = re.compile(r"\{\{.*?\}\}|\{%.*?%\}")

# The detector must be able to see before its empty result means anything.
MIN_ROUTES = 140
MIN_TARGETS = 60
MIN_LIVE_GETS = 30


def _iter_routes(routes, prefix: str = "") -> list[tuple[str, set[str]]]:
    """Every (path, methods) pair, through this FastAPI's nested includes."""
    out: list[tuple[str, set[str]]] = []
    for r in routes:
        if type(r).__name__ == "_IncludedRouter":
            ctx = r.include_context
            out += _iter_routes(
                ctx.included_router.routes, prefix + ctx.prefix
            )
        elif getattr(r, "path", None) and getattr(r, "methods", None):
            out.append((prefix + r.path, set(r.methods)))
    return out


def _all_routes() -> list[tuple[str, set[str]]]:
    from app.main import create_app

    pairs = _iter_routes(create_app().router.routes)
    assert len(pairs) >= MIN_ROUTES, (
        f"route enumeration found only {len(pairs)} routes — the walker is "
        "looking at the wrong object again, not at a clean app"
    )
    return pairs


def _matches(target: str, pattern: str) -> bool:
    if "{" not in pattern:
        return target == pattern
    return (
        re.match(re.sub(r"\{[^}]+\}", "[^/]+", pattern) + "$", target)
        is not None
    )


def _targets() -> list[tuple[str, str]]:
    """(template name, local path) for every local link/action/src."""
    out: list[tuple[str, str]] = []
    for tpl in sorted(TEMPLATES.rglob("*.html")):
        for url in _HREF.findall(tpl.read_text()):
            cleaned = _PLACEHOLDER.sub("X", url)
            if cleaned.startswith(
                ("http://", "https://", "//", "mailto:", "#", "javascript:")
            ):
                continue
            path = cleaned.split("?")[0].split("#")[0]
            if path.startswith("/"):
                out.append((tpl.name, path))
    assert len({p for _, p in out}) >= MIN_TARGETS, (
        f"only {len({p for _, p in out})} link targets found — the extractor "
        "is blind, so an empty issue list would prove nothing"
    )
    return out


def test_every_template_link_resolves_to_a_route_or_file() -> None:
    """No href/action/src may point at nothing.

    Pattern-matches cover templated links (`/admin/users/{{ id }}`); static
    files are checked on disk. This is the test that would have caught
    D-151 the day the nav was written.
    """
    routes = _all_routes()
    misses: list[str] = []
    for tpl_name, path in _targets():
        if any(_matches(path, pattern) for pattern, _ in routes):
            continue
        if path.startswith("/static/") and (
            _STATIC_ROOT / path.lstrip("/")
        ).exists():
            continue
        misses.append(f"{path} (from {tpl_name})")
    assert not misses, (
        "template links with no route and no file:\n  " + "\n  ".join(misses)
    )


def test_concrete_links_do_not_404(client) -> None:
    """Live check for links without placeholders: 404/500 is a defect.

    Redirects and 400s are fine (login hops, token-less reset forms); what
    must never appear is the site's own "does not exist" page.
    """
    routes = _all_routes()
    checked = 0
    broken: list[str] = []
    seen: set[str] = set()
    for tpl_name, path in _targets():
        if "X" in path or path in seen:
            continue
        seen.add(path)
        hits = [m for pattern, m in routes if _matches(path, pattern)]
        if not hits or not any("GET" in m for m in hits):
            continue
        checked += 1
        status = client.get(path, follow_redirects=False).status_code
        if status in (404, 500):
            broken.append(f"GET {path} -> {status} (from {tpl_name})")
    assert checked >= MIN_LIVE_GETS, (
        f"only {checked} live checks ran — the detector is blind"
    )
    assert not broken, "links dead at runtime:\n  " + "\n  ".join(broken)


def test_a_fresh_database_gets_the_public_site_on_first_boot() -> None:
    """D-152: the lifespan seed, proven on an actually-empty database.

    Deletes every CMS row (the state a fresh deploy boots into), starts a
    *new* app so its lifespan runs, and requires the site back. The test
    leaves the database seeded — the lifespan it just exercised does the
    restoring — so the rest of the suite sees the same world it did.
    """
    db = SessionLocal()
    try:
        db.execute(delete(Page))
        db.execute(delete(BlogPost))
        db.commit()
        assert db.query(Page).count() == 0
    finally:
        db.close()

    with TestClient(create_app_fresh()):
        pass  # lifespan runs on enter

    db = SessionLocal()
    try:
        pages = db.query(Page).count()
        posts = db.query(BlogPost).count()
    finally:
        db.close()
    assert pages > 0, "first boot did not seed the public pages"
    assert posts > 0, "first boot did not seed the blog posts"


def create_app_fresh():
    from app.main import create_app

    return create_app()
