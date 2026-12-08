"""Badge/achievement condition validation + evaluation (Phase 8).

condition JSONB shapes (D-032):
  {"type": "streak_days",        "value": 7}
  {"type": "xp_total",           "value": 100}
  {"type": "levels_completed",   "value": 3}
Unknown types are never awarded (evaluated as False).
"""

CONDITION_TYPES = ["streak_days", "xp_total", "levels_completed"]


def validate_condition(raw) -> tuple[dict | None, str | None]:
    """Return (condition_dict, None) when valid, else (None, error)."""
    if raw in (None, "", {}):
        return {}, None  # empty = never awarded (definition only)
    if isinstance(raw, str):
        import json

        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return None, "condition must be valid JSON"
    if not isinstance(raw, dict):
        return None, "condition must be a JSON object"
    if not raw:
        return {}, None  # empty object (e.g. parsed "{}") = definition only
    ctype = raw.get("type")
    if ctype not in CONDITION_TYPES:
        return None, f"condition.type must be one of {CONDITION_TYPES}"
    try:
        value = int(raw.get("value"))
    except (TypeError, ValueError):
        return None, "condition.value must be an integer"
    if value < 0:
        return None, "condition.value must be >= 0"
    return {"type": ctype, "value": value}, None


def evaluate_condition(
    condition: dict | None,
    *,
    streak_daily: int,
    xp_total: int,
    levels_completed: int,
) -> bool:
    if not condition or condition.get("type") not in CONDITION_TYPES:
        return False
    value = int(condition.get("value", 0))
    ctype = condition["type"]
    if ctype == "streak_days":
        return streak_daily >= value
    if ctype == "xp_total":
        return xp_total >= value
    if ctype == "levels_completed":
        return levels_completed >= value
    return False  # unknown type — never award
