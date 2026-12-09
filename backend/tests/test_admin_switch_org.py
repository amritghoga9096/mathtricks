"""Phase 23 (D-108): the tenant switcher — two defects, one page.

**Defect 1 (visible, wrong):** `/admin/` was gated on `get_admin_user` alone,
which validates the cookie but never sets `request.state.admin_user`. Every
other admin page reaches `require_admin_permission`, which does set it, and
`admin_scope` builds the switcher from it:

```python
user = getattr(request.state, "admin_user", None)
if user is None:
    return {"active_org": None, "org_options": []}
```

So on the one page everybody lands on, the switcher rendered nothing. A user in
two schools could not switch from the dashboard; they had to navigate somewhere
else first. `admin_scope` degrading quietly is correct for pages rendered
outside the gate — it is what makes the failure invisible that is the problem.

**Defect 2 (invisible, worse):** `/admin/switch-org` GET — the no-JS fallback —
had the same mistake at a different altitude. Its *only* dependency is
`get_admin_user`, and it read `request.state.admin_user.id` directly, so it
raised `AttributeError` and answered **500** to every request. Because nothing
links to it (`base.html`'s `<noscript>` shows a button, not a link — the select
is what submits), the route was dead code that could not work even if reached.

It is also the one admin page built by **string concatenation instead of Jinja**
and therefore the one page without autoescaping:

```python
f'<button>{o.name}</button>'
```

An organization name is admin-supplied text that reaches every other admin's
browser. Interpolated raw, it is stored XSS on a page inside the admin panel.
The other two interpolations (`org_id`, `next`) are equally unescaped — `next`
feeds a `value="..."` attribute, so a quote in it is an attribute break.

**Fixed:** dashboard gated on `require_admin_permission("users.view")` (held by
every non-student role per the 0002 seed, so it means "may land on the admin
home"); the fallback reads the dependency instead of the attribute; and all
three interpolations are entity-escaped.

**Not fixed, deliberately:** the fallback is still not linked from anywhere.
Wiring it into the `<noscript>` block is a UI decision (the select already
submits with JS on, and the button covers the JS-off case by posting the same
form), and inventing a navigation pattern here would be scope creep. What is
fixed is that it is no longer a 500 and no longer unescaped — if it is ever
linked, it is safe.
"""

from __future__ import annotations

import uuid

from app.core.security import hash_password
from app.db.models.organization import Organization
from app.db.session import SessionLocal
from app.modules.admin.deps import ORG_COOKIE_NAME
from app.modules.auth import repositories as auth_repo
from app.modules.orgs import service as org_service
from tests.conftest import requires_db

pytestmark = requires_db

PW = "Admin-Pass-1"
MARKUP = "<img src=x onerror=alert(1)>"


def _admin_in_two_orgs() -> tuple[str, uuid.UUID, uuid.UUID]:
    """An org_owner (holds users.view) who belongs to two organizations."""
    from tests.test_tenant_isolation import _make_org, _make_user

    first, second = _make_org(), _make_org()
    user_id, email = _make_user(member_of=first)

    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        user.password_hash = hash_password(PW)
        db.commit()
        for org in (first, second):
            org_service.add_member(
                db,
                org_id=org,
                user_id=user_id,
                role_key="org_owner",
                invited_by=None,
                status="active",
            )
        db.commit()
    finally:
        db.close()
    return email, first, second


def _login(client, email: str, org=None) -> None:
    resp = client.post(
        "/admin/login",
        data={"email": email, "password": PW},
        follow_redirects=False,
    )
    assert resp.status_code == 303, resp.text
    client.cookies.set(
        ORG_COOKIE_NAME, "platform" if org is None else str(org), path="/admin"
    )


def _rename(org, name: str) -> None:
    db = SessionLocal()
    try:
        row = db.query(Organization).filter(Organization.id == org).one()
        row.name = name
        db.commit()
    finally:
        db.close()


def test_the_dashboard_shows_the_tenant_switcher(client):
    """The reproduction: dashboard gated on get_admin_user => no switcher."""
    email, first, second = _admin_in_two_orgs()
    _login(client, email, first)

    resp = client.get("/admin/", follow_redirects=False)
    assert resp.status_code == 200
    assert 'id="org-switcher"' in resp.text, "tenant switcher missing from dashboard"
    # Both memberships must be offered, not just the active one.
    assert str(first) in resp.text
    assert str(second) in resp.text


def test_the_noscript_fallback_answers_instead_of_500(client):
    """It read request.state.admin_user, which this route never sets."""
    email, first, _ = _admin_in_two_orgs()
    _login(client, email, first)

    resp = client.get("/admin/switch-org", follow_redirects=False)
    assert resp.status_code == 200, resp.text
    # Only orgs the user belongs to are listed.
    assert str(first) in resp.text


def test_an_organization_name_is_escaped_in_the_fallback(client):
    """Stored XSS: the only admin page not rendered through Jinja."""
    email, first, _ = _admin_in_two_orgs()
    _rename(first, MARKUP)
    _login(client, email, first)

    resp = client.get("/admin/switch-org", follow_redirects=False)
    assert resp.status_code == 200
    assert MARKUP not in resp.text, "organization name rendered unescaped"
    assert "&lt;img" in resp.text


def test_the_next_parameter_cannot_break_out_of_the_attribute(client):
    """`next` lands in value="..." — a quote there is an attribute break."""
    email, first, _ = _admin_in_two_orgs()
    _login(client, email, first)

    payload = '/admin/"><script>alert(1)</script>'
    resp = client.get(
        "/admin/switch-org", params={"next": payload}, follow_redirects=False
    )
    assert resp.status_code == 200
    assert "<script>alert(1)</script>" not in resp.text


def test_the_visible_switcher_escapes_names_too(client):
    """The Jinja path should already be safe — pinned so it stays that way."""
    email, first, _ = _admin_in_two_orgs()
    _rename(first, MARKUP)
    _login(client, email, first)

    resp = client.get("/admin/", follow_redirects=False)
    assert resp.status_code == 200
    assert MARKUP not in resp.text
    assert "&lt;img" in resp.text


def test_a_user_in_no_org_still_reaches_the_dashboard(client):
    """The new gate must not lock platform staff out of their landing page."""
    from tests.test_tenant_isolation import _make_user

    user_id, email = _make_user(member_of=None)
    db = SessionLocal()
    try:
        user = auth_repo.get_user_by_id(db, user_id)
        user.password_hash = hash_password(PW)
        db.commit()
        auth_repo.assign_role(db, user_id=user_id, role_key="platform_admin")
        db.commit()
    finally:
        db.close()

    _login(client, email, None)
    resp = client.get("/admin/", follow_redirects=False)
    assert resp.status_code == 200


def test_switching_actually_changes_the_active_tenant(client):
    """End to end: the switcher's POST honours membership and nothing else."""
    email, first, second = _admin_in_two_orgs()
    _login(client, email, first)

    resp = client.post(
        "/admin/switch-org",
        data={"org_id": str(second), "next": "/admin/"},
        follow_redirects=False,
    )
    assert resp.status_code == 303
    # Read the Set-Cookie header, not the jar: `_login` deliberately pins a
    # cookie at path=/admin and this response sets another, so the jar holds
    # two entries named `admin_org` and `.get()` raises CookieConflict.
    assert f"{ORG_COOKIE_NAME}={second}" in resp.headers["set-cookie"]

    # A tenant the user is not in must not be accepted.
    resp = client.post(
        "/admin/switch-org",
        data={"org_id": str(uuid.uuid4()), "next": "/admin/"},
        follow_redirects=False,
    )
    assert f"{ORG_COOKIE_NAME}=platform" in resp.headers["set-cookie"]


def test_the_fallback_is_rendered_through_the_template_engine(client):
    """Structural pin for the D-108 follow-up.

    The XSS was fixed first by escaping three interpolations, which fixes that
    instance. Rendering the page through Jinja fixes the class — there is no
    longer a route in the admin panel that builds HTML by concatenation, so
    there is no longer one page where autoescaping does not apply.

    Asserted by *behaviour that only the template path produces*: the page now
    extends the shared admin layout, which means it has the nav and the
    switcher's styling rather than being a bare `<ul>`. A regression to
    hand-built HTML would drop these.
    """
    email, first, _ = _admin_in_two_orgs()
    _login(client, email, first)

    resp = client.get("/admin/switch-org", follow_redirects=False)
    assert resp.status_code == 200

    # From base.html via {% extends %} — impossible for a concatenated string
    # to produce by accident.
    assert "<!doctype html>" in resp.text
    assert "MathTricks" in resp.text
    assert "Admin SaaS" in resp.text
    # And the page still lists the platform option plus the real org.
    assert "Platform view" in resp.text
    assert str(first) in resp.text


def test_no_admin_module_builds_html_by_concatenation():
    """Grep-level guard, cheap enough to keep honest.

    If a future route starts assembling HTML with f-strings again it becomes the
    one page without autoescaping — exactly how D-108 happened. This does not
    prove the new page is safe; it proves nobody reintroduced the pattern that
    made escaping opt-in.
    """
    from pathlib import Path

    root = Path(__file__).resolve().parents[1] / "app" / "modules"
    offenders = []
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        # HTMLResponse(...) with an inline f-string/concatenated body.
        for marker in ('HTMLResponse(\n        f"', 'HTMLResponse(f"', 'HTMLResponse(f\''):
            if marker in text:
                offenders.append(f"{path.relative_to(root)}: {marker!r}")
    assert not offenders, f"hand-built HTML rendered directly: {offenders}"
