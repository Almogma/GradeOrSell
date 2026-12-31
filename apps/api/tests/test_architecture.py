"""The rules of docs/ARCHITECTURE.md, checked in the code itself."""

import ast
import re
from collections.abc import Iterator
from functools import cache
from pathlib import Path

import pytest

import gradeorsell

ROOT = Path(gradeorsell.__file__).parent
MODULES = ROOT / "modules"
FILES = [path for path in sorted(MODULES.rglob("*.py")) if path.name != "__init__.py"]

RULES = [
    "buying/demand.py",
    "buying/facts.py",
    "buying/ready.py",
    "buying/rules.py",
    "buying/titles.py",
    "catalog/games.py",
    "catalog/identity.py",
    "catalog/naming.py",
    "daily_summary/rules.py",
    "graded_sales/matching.py",
    "graded_sales/source.py",
    "grading/economics.py",
    "grading/fees.py",
    "grading/scenario.py",
    "grading/worth.py",
    "importing/interpreting.py",
    "importing/planning.py",
    "importing/printings.py",
    "importing/reading.py",
    "importing/results_reading.py",
    "importing/sales_reading.py",
    "importing/updating.py",
    "integrations/rules.py",
    "intelligence/budget.py",
    "intelligence/characters.py",
    "intelligence/identity.py",
    "intelligence/gates.py",
    "intelligence/grading_range.py",
    "intelligence/heat.py",
    "intelligence/integrity.py",
    "intelligence/laboratory.py",
    "intelligence/markets.py",
    "intelligence/places.py",
    "intelligence/registry.py",
    "intelligence/shadow.py",
    "intelligence/signals.py",
    "intelligence/species.py",
    "intelligence/trading.py",
    "intelligence/undervalued.py",
    "intelligence/valuation.py",
    "intelligence/watching.py",
    "market_sales/checking.py",
    "market_sales/source.py",
    "marketplaces/plausible.py",
    "messaging/texts.py",
    "notifications/rules.py",
    "price_updates/rules.py",
    "pricing/analysis.py",
    "pricing/graded_values.py",
    "pricing/matching.py",
    "pricing/sale_values.py",
    "purchases/split.py",
    "recommendations/rules.py",
    "selling/listing.py",
    "selling/results.py",
    "selling/worth.py",
    "submissions/own_share.py",
    "submissions/returns.py",
]
"""Money, matching and wording. They take values and return values."""
OUTSIDE = (
    "boto3",
    "celery",
    "fastapi",
    "httpx",
    "redis",
    "sqlalchemy",
    "gradeorsell.core.clock",
    "gradeorsell.core.db",
)

WRITES_FOR_OTHERS = {
    # Thousands of rows at once, and the undo of that.
    "importing/service.py": {"OwnedCard", "CardAcquisition", "Collection"},
    "importing/sales_service.py": {"Sale"},
    # Deleting an account. The database removes the rest.
    "own_data/service.py": {"User", "Workspace"},
}


def name_of(path: Path) -> str:
    return path.relative_to(MODULES).as_posix()


@cache
def tree(path: Path) -> ast.Module:
    return ast.parse(path.read_text())


def imports(path: Path) -> Iterator[str]:
    for node in ast.walk(tree(path)):
        if isinstance(node, ast.Import):
            yield from (item.name for item in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield from (f"{node.module}.{item.name}" for item in node.names)


def is_from(imported: str, packages: tuple[str, ...]) -> bool:
    return any(imported == name or imported.startswith(f"{name}.") for name in packages)


@pytest.mark.parametrize("name", RULES)
def test_rules_reach_nothing_outside(name: str) -> None:
    """Directly or through what they import from this application."""
    seen: set[Path] = set()
    waiting = [MODULES / name]
    while waiting:
        path = waiting.pop()
        if path in seen:
            continue
        seen.add(path)
        for imported in imports(path):
            assert not is_from(imported, OUTSIDE), f"{path.relative_to(ROOT)} uses {imported}"
            if imported.startswith("gradeorsell."):
                module = ROOT.joinpath(*imported.split(".")[1:])
                waiting += [
                    found
                    for found in (module.with_suffix(".py"), module.parent.with_suffix(".py"))
                    if found.is_file()
                ]


def test_only_the_http_layer_knows_http() -> None:
    http = {
        name_of(path) for path in FILES for item in imports(path) if is_from(item, ("fastapi",))
    }
    assert {name for name in http if not name.endswith("api.py")} == set()


def test_the_http_layer_has_no_queries() -> None:
    allowed = {"sqlalchemy.orm.Session"}
    found = {
        (name_of(path), item)
        for path in FILES
        if path.name.endswith("api.py")
        for item in imports(path)
        if is_from(item, ("sqlalchemy",)) and item not in allowed
    }
    assert found == set()


def test_the_http_layer_asks_the_session_for_nothing() -> None:
    """It hands the session on. Asking needs no import, so the test above would not see it."""
    asking = {"add", "add_all", "delete", "execute", "get", "merge", "query", "scalar", "scalars"}
    found = {
        (name_of(path), ast.unparse(node.func))
        for path in FILES
        if path.name.endswith("api.py")
        for node in ast.walk(tree(path))
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in asking
        and (node.func.attr == "query" or ast.unparse(node.func.value) in ("db", "session"))
    }
    assert found == set()


def test_a_module_writes_its_own_tables_only() -> None:
    """Reading those of another module in a join is fine. Its rules guard what is written."""
    owner = {
        node.name: path.parent.name
        for path in FILES
        if path.name == "models.py"
        for node in tree(path).body
        if isinstance(node, ast.ClassDef)
    }
    found: dict[str, set[str]] = {}
    for path in FILES:
        module = path.relative_to(MODULES).parts[0]
        for node in ast.walk(tree(path)):
            if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Name):
                continue
            target = node.func.id
            if target in ("insert", "update", "delete") and node.args:
                target = getattr(node.args[0], "id", "")
            if owner.get(target, module) != module:
                found.setdefault(name_of(path), set()).add(target)
    assert found == WRITES_FOR_OTHERS


SETS_FOR_OTHERS = {
    # The doubt that the ranking finds, which every list of cards reads (ADR 0076).
    ("intelligence/ranking.py", "fault"),
    ("plans/service.py", "plan_id"),
}


def test_a_module_changes_no_row_of_another() -> None:
    """`product.amount = None` writes as well. Looked for in files that import the other's table.

    A column that the module has in a table of its own is not told apart.
    """
    columns = {
        f"gradeorsell.modules.{path.parent.name}.models.{node.name}": {
            part.target.id
            for part in node.body
            if isinstance(part, ast.AnnAssign) and isinstance(part.target, ast.Name)
        }
        for path in FILES
        if path.name == "models.py"
        for node in tree(path).body
        if isinstance(node, ast.ClassDef)
    }
    found = set()
    for path in FILES:
        own = f"gradeorsell.modules.{path.relative_to(MODULES).parts[0]}."
        mine = {name for name in columns if name.startswith(own)}
        foreign = {
            column for name in {*imports(path)} - mine for column in columns.get(name, ())
        } - {column for name in mine for column in columns[name]}
        for node in ast.walk(tree(path)):
            for target in changed_by(node):
                if isinstance(target, ast.Attribute) and target.attr in foreign:
                    found.add((name_of(path), target.attr))
    assert found == SETS_FOR_OTHERS


def changed_by(node: ast.AST) -> list[ast.expr]:
    if isinstance(node, ast.Assign | ast.Delete):
        return [
            part
            for target in node.targets
            for part in (target.elts if isinstance(target, ast.Tuple) else [target])
        ]
    return [node.target] if isinstance(node, ast.AugAssign | ast.AnnAssign) else []


def test_sql_as_text_writes_the_own_tables_only() -> None:
    owner = {
        node.value.value: path.parent.name
        for path in FILES
        if path.name == "models.py"
        for node in ast.walk(tree(path))
        if isinstance(node, ast.Assign)
        and ast.unparse(node.targets[0]) == "__tablename__"
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    }
    writing = re.compile(
        r"\b(?:insert\s+into|delete\s+from|update|truncate(?:\s+table)?)\s+(\w+)", re.IGNORECASE
    )
    found = {
        (name_of(path), table)
        for path in FILES
        for node in ast.walk(tree(path))
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        for table in writing.findall(node.value)
        if owner.get(table, path.parent.name) != path.parent.name
    }
    assert found == set()


def test_every_query_says_whether_sold_copies_count() -> None:
    """With `held_by` or `ever_held_by`. A plain comparison would count sold copies silently."""
    allowed = {
        "inventory/models.py",
        # Joins a price to a copy that the query already chose.
        "pricing/service.py",
    }
    found = {
        name_of(path)
        for path in FILES
        for node in ast.walk(tree(path))
        if isinstance(node, ast.Attribute)
        and node.attr == "workspace_id"
        and isinstance(node.value, ast.Name)
        and node.value.id == "OwnedCard"
    }
    assert found == allowed


SOURCES = {
    "marketplaces/registry.py": ("tcgcsv", "cardmarket"),
    "graded_sales/registry.py": ("assetra", "oneprice"),
    "market_sales/registry.py": ("pokeinvest",),
}
"""Where each source of prices is named, besides in a file of its own."""


@pytest.mark.parametrize("registry", SOURCES)
def test_a_source_is_named_in_one_place(registry: str) -> None:
    """So that replacing one is a new file and a line. See docs/SOURCES.md."""
    folder = registry.partition("/")[0]
    keys = SOURCES[registry]
    allowed = {registry, *(f"{folder}/{key}.py" for key in keys)}
    found = {
        (name_of(path), key)
        for path in FILES
        if name_of(path) not in allowed
        for key in keys
        if any(is_from(item, (f"gradeorsell.modules.{folder}.{key}",)) for item in imports(path))
        or any(
            isinstance(node, ast.Constant) and node.value == key for node in ast.walk(tree(path))
        )
    }
    assert found == set()
