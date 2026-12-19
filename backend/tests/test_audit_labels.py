"""Audit actions render as plain text in the admin panel (D-173 follow-up).

`humanize_action` turns machine keys — dotted namespaces and snake_case —
into one readable phrase wherever the panel lists them (dashboard,
recent activity, the audit log and its filter). Pure function, no DB.
"""

from app.modules.audit.service import humanize_action


def test_humanize_action_operator_examples():
    # the exact keys the operator reported seeing raw
    assert humanize_action("branding_updated") == "Branding updated"
    assert humanize_action("content.question_published") == (
        "Content question published"
    )
    assert humanize_action("analytics.view") == "Analytics view"


def test_humanize_action_variants():
    assert humanize_action("gamification.badge_created") == (
        "Gamification badge created"
    )
    assert humanize_action("admin_ui_logout") == "Admin ui logout"
    assert humanize_action("auth.login_failed") == "Auth login failed"
    assert humanize_action("payment.completed") == "Payment completed"


def test_humanize_action_empty_is_placeholder():
    assert humanize_action("") == "—"
    assert humanize_action(None) == "—"
