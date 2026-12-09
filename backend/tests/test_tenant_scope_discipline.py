"""A structural guard for the mistake that produced six findings (D-123).

D-114, D-115, D-116, D-120, D-121 and D-122 are the same defect six times: a
tenant filter applied to the obvious query and not to the one next to it. Two of
those (D-120, D-121) were *write* functions calling a *visibility* predicate —
`get_node(db, id, org)` — which reads like ownership and is not.

Fixing instances does not stop the seventh. This test stops it mechanically:
in a write function, a lookup of a content row must pass `writable_by=`, because
that is the predicate that means "may this tenant write it". `organization_id=`
is a read predicate and is rejected outright — not because it is always wrong,
but because passing it in a write path is precisely the error, and a reader who
is about to type it should be told so by a failing test rather than by an
incident.

The check is AST-based on purpose: no imports, no database, no fixtures. It
costs milliseconds and cannot be skipped for lack of a test database.
"""

import ast
import pathlib

import pytest

BACKEND = pathlib.Path(__file__).resolve().parents[1]
APP = BACKEND / "app"

# Functions that *decide by lookup* and whose answer changes what the caller is
# allowed to do, discovered from the source rather than listed here.
#
# D-128 is why this is discovered and not hardcoded. The first version of this
# guard knew exactly three names (`get_node`, `get_question`,
# `get_node_by_slug`) and therefore did not look at `get_level` at all -- which
# had the identical defect, in a module one directory away. A list of names is a
# list of the defects you have already found; the point of a guard is the one you
# have not.
#
# A "scoped lookup" is now: a function in a `repositories.py` whose signature
# accepts a tenant predicate. Any such function can be called either way, so any
# call from a write path is checked.
SCOPED_LOOKUP_DISCOVERY = "repositories.py"

# A function whose name says it writes. Matching on the verb is crude, and that
# is the point: a new `archive_node` / `merge_questions` will match too, and a
# crude guard that fires is worth more than a precise one that does not exist.
WRITE_PREFIXES = (
    "create_",
    "update_",
    "delete_",
    "set_",
    "duplicate_",
    "import_",
    "merge_",
    "archive_",
    "restore_",
    "publish_",
    "unpublish_",
    "move_",
    "reorder_",
)

# The predicate that means "may this tenant write this row".
WRITE_KEYWORD = "writable_by"


def _discover_scoped_lookups() -> set[str]:
    """Every repository function that takes a tenant predicate.

    Cheap (a few hundred files, parsed once per session) and, unlike a written
    list, it cannot go stale: adding `writable_by=` to a new repository function
    enrols it in the check automatically.
    """
    cache = globals().get("_SCOPED_CACHE")
    if cache is not None:
        return cache
    found: set[str] = set()
    for path in sorted(APP.rglob(SCOPED_LOOKUP_DISCOVERY)):
        tree = ast.parse(path.read_text(), filename=str(path))
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            names = {a.arg for a in fn.args.args} | {a.arg for a in fn.args.kwonlyargs}
            if names & {"organization_id", "writable_by"}:
                found.add(fn.name)
    globals()["_SCOPED_CACHE"] = found
    return found


def _scoped_lookup_calls_in(func: ast.FunctionDef | ast.AsyncFunctionDef):
    """Yield (function, call, helper, keyword names) for scoped lookups in [func].

    Split out from the file walker so the meta-test below can drive the *same*
    detector the real check uses. A meta-test with its own private copy of the
    logic proves nothing about the logic.
    """
    for call in ast.walk(func):
        if not isinstance(call, ast.Call):
            continue
        helper = getattr(call.func, "id", None) or getattr(call.func, "attr", None)
        if helper not in _discover_scoped_lookups():
            continue
        yield func, call, helper, {kw.arg for kw in call.keywords}


def _scoped_lookup_calls(path: pathlib.Path):
    """Yield the same, for the write functions in one file."""
    tree = ast.parse(path.read_text(), filename=str(path))
    for func in ast.walk(tree):
        if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not func.name.startswith(WRITE_PREFIXES):
            continue
        yield from _scoped_lookup_calls_in(func)


def _violations() -> list[str]:
    bad: list[str] = []
    for path in sorted(APP.rglob("*.py")):
        for func, call, helper, keywords in _scoped_lookup_calls(path):
            rel = path.relative_to(BACKEND)
            where = f"{rel}:{call.lineno} in {func.name}()"
            if WRITE_KEYWORD in keywords:
                continue
            if len(call.args) >= 3:
                # The tenant passed positionally. This is not a style nit: it is
                # exactly how D-120 was written --
                #   get_node(db, node_id, getattr(ctx, "organization_id", None))
                # -- and a keyword-only check would have called that file clean.
                bad.append(
                    f"{where}: {helper}(...) passes a tenant positionally. In a "
                    "write path that is the visibility predicate; it authorises "
                    f"editing platform content (D-120). Use {WRITE_KEYWORD}=."
                )
            elif "organization_id" in keywords:
                bad.append(
                    f"{where}: {helper}(..., organization_id=...). "
                    "That is the *read* predicate (platform-or-mine); in a write "
                    f"path it authorises editing platform content (D-120). Use "
                    f"{WRITE_KEYWORD}=."
                )
            else:
                bad.append(
                    f"{where}: {helper}(...) with no tenant predicate at all. "
                    "An unscoped lookup resolves to platform rows only, so the "
                    "write silently targets the wrong rows (D-121, D-122). Use "
                    f"{WRITE_KEYWORD}=."
                )
    return bad


def test_every_write_path_uses_the_ownership_predicate():
    problems = _violations()
    assert not problems, (
        "write paths must authorise by ownership, not by visibility:\n  " + "\n  ".join(problems)
    )


def test_the_guard_can_actually_fail():
    """A guard nobody has seen fail is a guard nobody knows works."""
    # The shape D-120 was actually written in: tenant passed positionally.
    source = """
def delete_thing(db, node_id, ctx):
    return get_node(db, node_id, getattr(ctx, "organization_id", None))
"""

    # And the shape a reviewer is more likely to write by mistake: by keyword.
    keyword_source = """
def delete_thing(db, node_id, ctx):
    return get_node(db, node_id, organization_id=getattr(ctx, "organization_id", None))
"""

    def _kwargs_of_first_call(src: str) -> set[str]:
        """Keywords of the first call to a discovered scoped lookup.

        Not "the first Call node": `getattr(ctx, "organization_id", None)` is
        also a Call and comes first in the walk, which is how this helper was
        wrong the first time it ran.
        """
        func = ast.parse(src).body[0]
        for call in ast.walk(func):
            if isinstance(call, ast.Call):
                helper = getattr(call.func, "id", None) or getattr(call.func, "attr", None)
                if helper in _discover_scoped_lookups():
                    return {kw.arg for kw in call.keywords}
        raise AssertionError("no scoped lookup found in the fixture source")

    bad = _kwargs_of_first_call(source)
    assert WRITE_KEYWORD not in bad  # positional tenant: no keywords at all

    kw = _kwargs_of_first_call(keyword_source)
    assert "organization_id" in kw and WRITE_KEYWORD not in kw

    # Both must be reported by the real detector, not just by the fixture
    # helper -- otherwise the guard's fixture and the guard can drift apart.
    for src in (source, keyword_source):
        tree = ast.parse(src)
        func = tree.body[0]
        found = list(_scoped_lookup_calls_in(func))
        assert found, "the detector found no scoped lookup in a call that has one"
        _, call, _, keywords = found[0]
        assert WRITE_KEYWORD not in keywords

    # And the same function written correctly is accepted.
    good = """
def delete_thing(db, node_id, ctx):
    return get_node(db, node_id, writable_by=getattr(ctx, "organization_id", None))
"""
    assert WRITE_KEYWORD in _kwargs_of_first_call(good)


@pytest.mark.parametrize(
    "name, should_match",
    [
        ("create_node", True),
        ("update_question", True),
        ("delete_node", True),
        ("import_questions", True),
        ("list_all_nodes", False),
        ("get_node", False),
        ("build_tree", False),
    ],
)
def test_the_verb_matching_is_what_it_says(name, should_match):
    """Pinned so the guard cannot silently stop matching writes."""
    assert name.startswith(WRITE_PREFIXES) is should_match


# ---------------------------------------------------------------------------
# D-132: the read side. A page that forgets the tenant silently shows the
# *platform* view — narrower, so it is not a leak, which is exactly why it went
# unnoticed for three modules: nothing failed, the school just could not see its
# own content. The write guard above cannot catch it, because these calls are not
# in write functions.
# ---------------------------------------------------------------------------

# Reads that answer "what is in my catalogue". Calling one with no tenant
# resolves to platform-only, which is the platform view by accident.
CATALOGUE_READS = {"list_all_nodes", "list_levels"}


def _unscoped_catalogue_reads_in(func):
    """The detector itself, split out so the meta-test drives the real logic."""
    if not isinstance(func, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return
    for call in ast.walk(func):
            if not isinstance(call, ast.Call):
                continue
            helper = getattr(call.func, "id", None) or getattr(call.func, "attr", None)
            if helper not in CATALOGUE_READS:
                continue
            keywords = {kw.arg for kw in call.keywords}
            if "organization_id" in keywords or len(call.args) >= 2:
                continue
            yield func, call, helper


def _unscoped_catalogue_reads(path: pathlib.Path):
    tree = ast.parse(path.read_text(), filename=str(path))
    for func in ast.walk(tree):
        yield from _unscoped_catalogue_reads_in(func)


def test_every_catalogue_page_passes_a_tenant():
    """A page must say whose catalogue it is showing, even when that is "platform".

    Both helpers have an `organization_id=None` default that means the platform
    view. Omitting the argument is therefore not neutral: it chooses platform.
    """
    problems = []
    for path in sorted(APP.rglob("*.py")):
        for func, call, helper in _unscoped_catalogue_reads(path):
            rel = path.relative_to(BACKEND)
            problems.append(
                f"{rel}:{call.lineno} in {func.name}(): {helper}(...) with no tenant. "
                "The default resolves to the platform view, so a tenant's own rows "
                "are hidden from it (D-132). Pass organization_id=."
            )
    assert not problems, "catalogue reads must name their tenant:\n  " + "\n  ".join(problems)


def test_the_catalogue_guard_can_actually_fail():
    """A guard nobody has seen fail is a guard nobody knows works."""
    bad = """
def levels_home(request, db):
    return repo.list_levels(db)
"""
    found = [
        (f.name, call.lineno, helper)
        for f, call, helper in _unscoped_catalogue_reads_in(ast.parse(bad).body[0])
    ]
    assert found == [("levels_home", 3, "list_levels")]

    good = """
def levels_home(request, db, org_id):
    return repo.list_levels(db, organization_id=org_id)
"""
    assert not list(_unscoped_catalogue_reads_in(ast.parse(good).body[0]))

    # The tenant passed positionally is equally correct here -- this is a read
    # predicate, so position 3 is the tenant, unlike the write guard where a
    # positional tenant is the D-120 bug.
    positional = """
def levels_home(request, db, org_id):
    return repo.list_levels(db, org_id)
"""
    assert not list(_unscoped_catalogue_reads_in(ast.parse(positional).body[0]))
