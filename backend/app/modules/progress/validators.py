"""Progress engine validation — level config rules + server-side answer
checking. The client NEVER determines correctness; `check_answer` is the
single source of truth used by the attempt ingest path.
"""

UNLOCK_MODES = ["always", "prerequisites", "score"]
SESSION_MODES = ["level", "free"]  # sprint / daily_challenge arrive later


def _parse_bool(raw) -> bool | None:
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)) and raw in (0, 1):
        return bool(raw)
    if isinstance(raw, str):
        normalized = raw.strip().lower()
        if normalized in ("true", "1", "yes", "t"):
            return True
        if normalized in ("false", "0", "no", "f"):
            return False
    return None


def _as_float(raw) -> float | None:
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    if isinstance(raw, str):
        try:
            return float(raw.strip())
        except ValueError:
            return None
    if isinstance(raw, dict) and "value" in raw:
        return _as_float(raw.get("value"))
    return None


def _choice_key(given, options: list | None) -> str | None:
    """Normalize a given choice answer to its option key (A/B/C…)."""
    opts = [
        (o.get("key"), (o.get("text") or "").strip())
        for o in (options or [])
        if isinstance(o, dict)
    ]
    if not opts:
        return None
    if isinstance(given, dict):
        keys = given.get("option_keys")
        if isinstance(keys, list) and keys:
            given = keys[0]
        elif "key" in given:
            given = given.get("key")
        else:
            return None
    if isinstance(given, (int, float, bool)) or not isinstance(given, str):
        return None
    text = given.strip()
    valid_keys = {k for k, _ in opts if k}
    if len(text) == 1 and text.upper() in valid_keys:
        return text.upper()
    for key, option_text in opts:
        if option_text and text.lower() == option_text.lower():
            return key
    return None


def check_answer(
    *,
    qtype: str,
    answer_schema: dict,
    options: list | None,
    given,
) -> bool:
    """Return True when `given` matches the stored answer schema.

    answer_schema shapes (Phase 6 shared engine):
      choice types  -> {"option_keys": ["B"]}
      numeric/calc  -> {"value": 14.0, "tolerance": 0.5}
      true_false    -> {"value": true}
    """
    if not isinstance(answer_schema, dict):
        return False

    if qtype in ("mcq", "missing_number"):
        keys = answer_schema.get("option_keys") or []
        if not keys:
            return False
        given_key = _choice_key(given, options)
        return given_key is not None and given_key == keys[0]

    if qtype in ("numeric", "calc_challenge"):
        expected = _as_float(answer_schema.get("value"))
        if expected is None:
            return False
        tolerance = _as_float(answer_schema.get("tolerance")) or 0.0
        actual = _as_float(given)
        if actual is None:
            return False
        return abs(actual - expected) <= tolerance

    if qtype == "true_false":
        expected = _parse_bool(answer_schema.get("value"))
        if expected is None:
            return False
        return _parse_bool(given) == expected

    return False


def validate_level_config(
    *,
    name: str,
    question_count: int,
    min_accuracy_pct: int,
    min_passing_score: int,
    required_attempts: int,
    max_retries: int | None,
    unlock_rule: dict | None,
    availability: str,
) -> list[str]:
    errors: list[str] = []
    if not (name or "").strip():
        errors.append("name is required")
    if question_count < 1:
        errors.append("question_count must be >= 1")
    if not (0 <= min_accuracy_pct <= 100):
        errors.append("min_accuracy_pct must be between 0 and 100")
    if min_passing_score < 0:
        errors.append("min_passing_score must be >= 0")
    if required_attempts < 1:
        errors.append("required_attempts must be >= 1")
    if max_retries is not None and max_retries < 1:
        errors.append("max_retries must be >= 1 (or empty for unlimited)")
    if availability not in ("always", "scheduled"):
        errors.append("availability must be always or scheduled")

    rule = unlock_rule if isinstance(unlock_rule, dict) else {}
    mode = rule.get("mode")
    if mode in (None, "", "always"):
        pass  # no rule → always unlocked
    elif mode == "prerequisites":
        levels = rule.get("levels")
        if not isinstance(levels, list) or not levels:
            errors.append(
                "prerequisites mode needs a non-empty levels list"
            )
    elif mode == "score":
        if not rule.get("level_id"):
            errors.append("score mode needs level_id")
        try:
            if int(rule.get("min_score", -1)) < 0:
                raise ValueError
        except (TypeError, ValueError):
            errors.append("score mode needs min_score >= 0")
    else:
        errors.append(f"unknown unlock mode: {mode!r}")
    return errors
