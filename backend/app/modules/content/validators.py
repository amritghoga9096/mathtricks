"""Shared question validation — used by manual forms AND bulk import so both
paths enforce identical rules (single source of truth)."""

from dataclasses import dataclass, field

NODE_TYPES = ["category", "subcategory", "topic", "subtopic"]
NEXT_NODE_TYPE = {
    "category": "subcategory",
    "subcategory": "topic",
    "topic": "subtopic",
}
QUESTION_TYPES = ["mcq", "numeric", "true_false", "missing_number", "calc_challenge"]
DIFFICULTIES = ["beginner", "intermediate", "advanced", "expert"]
CHOICE_TYPES = {"mcq", "missing_number"}
NUMERIC_TYPES = {"numeric", "calc_challenge"}


@dataclass
class ValidationResult:
    answer: dict | None = None
    options: list[dict] | None = None
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def slugify(value: str) -> str:
    import re

    value = value.strip().lower()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")


def _parse_bool(raw: str) -> bool | None:
    normalized = raw.strip().lower()
    if normalized in ("true", "1", "yes", "t"):
        return True
    if normalized in ("false", "0", "no", "f"):
        return False
    return None


def validate_question(
    *,
    qtype: str,
    statement: str,
    answer_raw: str,
    options_raw: list[str] | None = None,
    tolerance_raw: str | None = None,
) -> ValidationResult:
    result = ValidationResult()
    if qtype not in QUESTION_TYPES:
        result.errors.append(f"unknown question type: {qtype!r}")
        return result
    if not statement or not statement.strip():
        result.errors.append("statement is required")

    if qtype in CHOICE_TYPES:
        opts = [o.strip() for o in (options_raw or []) if o and o.strip()]
        # de-duplicate while preserving order
        seen: set[str] = set()
        opts = [o for o in opts if not (o in seen or seen.add(o))]
        if len(opts) < 2:
            result.errors.append("at least 2 distinct options are required")
            return result
        keys = [chr(ord("A") + i) for i in range(len(opts))]
        answer = (answer_raw or "").strip()
        matched_key = None
        for key, text in zip(keys, opts):
            if answer.lower() == text.lower():
                matched_key = key
                break
        if matched_key is None and len(answer) == 1 and answer.upper() in keys:
            matched_key = answer.upper()
        if matched_key is None:
            result.errors.append(
                "answer must exactly match one of the options (or be its letter A/B/C…)"
            )
            return result
        result.options = [{"key": k, "text": t} for k, t in zip(keys, opts)]
        result.answer = {"option_keys": [matched_key]}
        return result

    if qtype in NUMERIC_TYPES:
        raw = (answer_raw or "").strip()
        try:
            value = float(raw)
        except ValueError:
            result.errors.append(f"answer must be a number, got {raw!r}")
            return result
        tolerance = 0.0
        if tolerance_raw and str(tolerance_raw).strip():
            try:
                tolerance = float(str(tolerance_raw).strip())
            except ValueError:
                result.errors.append("tolerance must be a number")
                return result
            if tolerance < 0:
                result.errors.append("tolerance must be >= 0")
                return result
        result.answer = {"value": value, "tolerance": tolerance}
        return result

    if qtype == "true_false":
        parsed = _parse_bool(answer_raw or "")
        if parsed is None:
            result.errors.append("answer must be true/false (or yes/no, 1/0)")
            return result
        result.answer = {"value": parsed}
        return result

    return result


def validate_import_row(row: dict, row_number: int) -> tuple[dict | None, list[str]]:
    """Validate one import row dict → (payload | None, errors with row prefix)."""
    errors: list[str] = []

    def err(msg: str) -> None:
        errors.append(f"row {row_number}: {msg}")

    node_path = (row.get("node_path") or "").strip()
    if not node_path:
        err("node_path is required")
    qtype = (row.get("type") or "").strip().lower()
    statement = (row.get("statement") or "").strip()
    answer_raw = row.get("answer") or ""
    options_raw = [o for o in (row.get("options") or "").split("|")] if row.get("options") else []
    tolerance_raw = row.get("tolerance") or ""

    image_url = (row.get("image_url") or "").strip() or None
    if image_url and not image_url.startswith(("http://", "https://")):
        err("image_url must start with http:// or https://")

    difficulty = (row.get("difficulty") or "").strip().lower() or None
    if difficulty and difficulty not in DIFFICULTIES:
        err(f"invalid difficulty {difficulty!r} (use one of {DIFFICULTIES})")

    time_limit = None
    raw_time = str(row.get("time_limit_seconds") or "").strip()
    if raw_time:
        try:
            time_limit = int(float(raw_time))
            if time_limit <= 0:
                raise ValueError
        except ValueError:
            err("time_limit_seconds must be a positive integer")

    marks = 1
    raw_marks = str(row.get("marks") or "").strip()
    if raw_marks:
        try:
            marks = int(float(raw_marks))
            if marks <= 0:
                raise ValueError
        except ValueError:
            err("marks must be a positive integer")

    validation = validate_question(
        qtype=qtype,
        statement=statement,
        answer_raw=answer_raw,
        options_raw=options_raw,
        tolerance_raw=tolerance_raw,
    )
    for e in validation.errors:
        err(e)

    if errors:
        return None, errors

    return {
        "node_path": node_path,
        "type": qtype,
        "statement": statement,
        "answer": validation.answer,
        "options": validation.options,
        "explanation": (row.get("explanation") or "").strip() or None,
        "hint": (row.get("hint") or "").strip() or None,
        "image_url": image_url,
        "difficulty": difficulty,
        "time_limit_seconds": time_limit,
        "marks": marks,
    }, []
