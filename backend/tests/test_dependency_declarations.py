"""Every third-party import in the test suite must be a declared dependency.

**Why this exists (D-117).** `tests/test_deployment_posture.py` imports `yaml`.
`PyYAML` was in no requirements file. Locally it worked, because PyYAML happens
to be installed on the developer's machine for unrelated reasons. In CI it was
not, so the module failed at **import** time — which in pytest is a collection
error, not a test failure:

    collected 269 items / 6 errors
    ERROR backend/tests/test_deployment_posture.py
    E   ModuleNotFoundError: No module named 'yaml'
    !!! Interrupted: 6 errors during collection !!!

pytest exits **2** for that, and 2 is also what a broken workflow step exits
with, so the check read as "the tests are failing" for long enough that it got
inherited as a known-red job. Nobody had the actual line in front of them.

**The fix is not the pin, it is the check.** Adding `PyYAML` fixes today's
instance; this test fixes the class. It parses every module in `backend/tests/`
(and `backend/app/`), collects the top-level third-party imports, and asserts
each one is provided by a package declared in `requirements*.txt`.

Kept deliberately strict about *where* it looks: only static `import x` /
`from x import y` at any level, no dynamic imports. A test suite that imports
its dependencies dynamically is rare, and a false negative here is cheaper than
a false positive.
"""

from __future__ import annotations

import ast
import pathlib
import re

BACKEND = pathlib.Path(__file__).resolve().parent.parent
REQUIREMENTS = ["requirements.txt", "requirements-dev.txt"]

#: Distribution name -> the module name(s) it provides, where they differ.
#: Only entries that actually appear as imports in this codebase, plus the
#: awkward ones, so the mapping stays readable instead of being a second PyPI.
DISTRIBUTION_PROVIDES = {
    "argon2-cffi": {"argon2"},
    "pyjwt": {"jwt"},
    "pydantic-settings": {"pydantic_settings"},
    "email-validator": {"email_validator"},
    "python-multipart": {"multipart"},
    "psycopg": {"psycopg"},
    "pyyaml": {"yaml"},
    "pytest": {"pytest"},
    "pillow": {"PIL"},
}


def _declared_distributions() -> set[str]:
    names: set[str] = set()
    for filename in REQUIREMENTS:
        path = BACKEND / filename
        if not path.exists():
            continue
        for raw in path.read_text().splitlines():
            line = raw.split("#")[0].strip()
            if not line or line.startswith("-"):
                continue
            names.add(re.split(r"[=<>!\[;]", line)[0].strip().lower())
    return names


def _provided_modules() -> set[str]:
    provided: set[str] = set()
    for dist in _declared_distributions():
        provided |= DISTRIBUTION_PROVIDES.get(dist, {dist.replace("-", "_")})
    return provided


def _top_level_imports(path: pathlib.Path) -> set[str]:
    tree = ast.parse(path.read_text())
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                found.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                found.add(node.module.split(".")[0])
    return found


def test_every_third_party_import_is_a_declared_dependency():
    stdlib = set(__import__("sys").stdlib_module_names)
    local = {"app", "tests", "conftest"}
    provided = _provided_modules()

    undeclared: dict[str, set[str]] = {}
    for directory in ("tests", "app"):
        for path in sorted((BACKEND / directory).rglob("*.py")):
            for module in _top_level_imports(path):
                if module in stdlib or module in local or module in provided:
                    continue
                undeclared.setdefault(module, set()).add(
                    str(path.relative_to(BACKEND))
                )

    assert not undeclared, (
        "these modules are imported but no requirement provides them, which "
        "fails at import time in a clean environment (pytest then exits 2 as a "
        "collection error, not a test failure): "
        + "; ".join(
            f"{mod} (from {', '.join(sorted(files))})"
            for mod, files in sorted(undeclared.items())
        )
    )


def test_yaml_is_declared_because_a_test_parses_a_yaml_file():
    """The instance, pinned so the specific regression cannot come back."""
    assert "pyyaml" in _declared_distributions()
    assert "yaml" in _provided_modules()
