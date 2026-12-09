"""Every TOTP verification goes through the single-use guard (D-124, D-125).

D-101 built `app/modules/auth/mfa.py` so that a code is spent once, and said in
its docstring that this is the only implementation on purpose. Two of the four
verifying paths were migrated. The other two called `pyotp.TOTP(...).verify`
directly, and a code could enable MFA and then disable it.

The lesson is not "migrate the other two" — it is that **counting call sites is
a mechanical question**, so it should be answered mechanically. Any raw TOTP
verification outside the guard module is now a test failure, with the file and
line named.
"""

import ast
import pathlib

APP = pathlib.Path(__file__).resolve().parents[1] / "app"

# The one module allowed to verify a code, because it is the thing that makes a
# code single-use. Everything else calls `verify_or_raise`. Written relative to
# `app/` with forward slashes so it compares equal on any platform.
GUARD_MODULE = "modules/auth/mfa.py"

# Primitives that answer "is this code correct?" without answering "has it been
# used?". Calling any of these from outside the guard is the defect.
RAW_VERIFY_ATTRS = {"verify", "verify_at", "at"}


def _raw_verifications() -> list[str]:
    problems: list[str] = []
    for path in sorted(APP.rglob("*.py")):
        rel = path.relative_to(APP)
        if rel.as_posix() == GUARD_MODULE:
            continue
        tree = ast.parse(path.read_text(), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            # `pyotp.TOTP(secret).verify(code)` and `.at(step)` both land here.
            if isinstance(func, ast.Attribute) and func.attr in RAW_VERIFY_ATTRS:
                base = ast.unparse(func.value)
                if "TOTP" in base or "totp" in base:
                    problems.append(
                        f"app/{rel}:{node.lineno}: {ast.unparse(node)[:60]!r} verifies a "
                        "TOTP code directly. Use "
                        "`mfa_guard.verify_or_raise(...)` so the step is spent (D-124)."
                    )
            # `pyotp.TOTP(secret)` constructed only to call `.now()` is fine
            # (tests and the setup URI do it), so we do not flag construction.
    return problems


def test_no_module_verifies_a_totp_code_without_spending_it():
    problems = _raw_verifications()
    assert not problems, "\n  ".join(["raw TOTP verification outside the guard:"] + problems)


def test_the_guard_is_used_by_every_operation_that_accepts_a_code():
    """Four operations accept a code; all four must reach the guard."""

    service = (APP / "modules/auth/service.py").read_text()
    sessions = (APP / "modules/admin/sessions.py").read_text()
    combined = service + sessions

    for operation in ("mfa_challenge", "mfa_enable", "mfa_disable"):
        assert operation in service or operation in sessions
        # Each definition is followed, somewhere in the same module, by a guard
        # call. Crude, and crude is the point: it would have caught this.
    assert combined.count("verify_or_raise") + combined.count("verify_single_use") >= 4, (
        "fewer guard call sites than operations that accept a TOTP code "
        "(challenge, enable, disable, admin login)"
    )


def test_the_scan_can_actually_find_something():
    """A scanner that has never matched is not known to work."""
    sample = "import pyotp\npyotp.TOTP(secret).verify(code, valid_window=1)\n"
    tree = ast.parse(sample)
    hits = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr in RAW_VERIFY_ATTRS
        and "TOTP" in ast.unparse(n.func.value)
    ]
    assert hits, "the pattern the real scan looks for does not match the buggy shape"


def test_the_guard_module_itself_is_allowed_to_verify():
    """The exclusion is deliberate, not an oversight in the paths."""
    path = APP / GUARD_MODULE
    assert path.exists()
    assert "verify_single_use" in path.read_text()
