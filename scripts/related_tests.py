"""Names the API tests that belong to what changed since `main`, so that not all have to run.

    cd apps/api && uv run pytest $(python3 ../../scripts/related_tests.py)

It looks at the names of the tests, at what they import and at the addresses they request. That is a
good guess and not a proof: a change can break a test that is not named here. All tests run when the
owner asks for them, see docs/WORKFLOW.md. It needs nothing but Python 3.12.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "apps/api/"
SOURCE = API + "src/gradeorsell/"
ALWAYS = {"test_architecture"}
"""Takes a second, and guards the borders between the modules."""
PRIVACY = {"test_other_peoples_ids", "test_tenant_isolation"}
"""Who may see what. For every change of an address, a table or a migration."""
FOUNDATION = {"test_platform", "test_identity", "test_cards"}
"""For what everything rests on, such as the libraries: a sample, not all tests."""
OTHER_NAMES = {"inventory": "cards", "importing": "imports"}
"""Modules whose own tests are called something else."""
COMMON = 0.25
"""An address that more than this part of the tests request says nothing about what they test."""
ROUTER = re.compile(r'^(\w+) = APIRouter\((?:prefix="([^"]*)")?', re.MULTILINE)
ROUTE = re.compile(r'^@(\w+)\.(?:get|post|put|patch|delete)\(\s*"([^"]*)"', re.MULTILINE)


def changed_files(base: str) -> list[str]:
    """What this branch changed, with what is not committed yet."""

    def git(*arguments: str) -> str:
        return subprocess.run(
            ["git", *arguments], cwd=ROOT, check=True, capture_output=True, text=True
        ).stdout

    start = git("merge-base", base, "HEAD").strip()
    names = git("diff", "--name-only", "--no-renames", start)
    names += git("ls-files", "--others", "--exclude-standard")
    return names.splitlines()


def addresses(code: str) -> list[re.Pattern[str]]:
    """The addresses that a file of the API answers, as a test writes them."""
    prefixes = {name: prefix or "" for name, prefix in ROUTER.findall(code)}
    found = []
    for router, path in ROUTE.findall(code):
        parts = re.split(r"\{\w+\}", prefixes.get(router, "") + path)
        found.append(re.compile(r"[^/\"?]+".join(map(re.escape, parts)) + r"[\"?]"))
    return found


def requesting(files: list[Path], tests: dict[str, str]) -> set[str]:
    found: set[str] = set()
    for file in files:
        for address in addresses(file.read_text(encoding="utf-8")):
            names = {name for name, code in tests.items() if address.search(code)}
            if len(names) <= COMMON * len(tests):
                found |= names
    return found


def importing(module: str, tests: dict[str, str]) -> set[str]:
    """`from package.module import x`, `import package.module` or `from package import module`."""
    package, _, name = module.rpartition(".")
    direct = re.compile(rf"^\s*(?:from|import) {re.escape(module)}\b", re.MULTILINE)
    within = re.compile(
        rf"^\s*from {re.escape(package)} import (?:\([^)]*|[^\n(]*)\b{name}\b", re.MULTILINE
    )
    return {test for test, code in tests.items() if direct.search(code) or within.search(code)}


def for_source(name: str, tests: dict[str, str]) -> set[str]:
    path = Path(name.removeprefix(SOURCE))
    module = ".".join(("gradeorsell", *path.with_suffix("").parts)).removesuffix(".__init__")
    found = importing(module, tests)
    words = {path.stem}
    if path.parts[0] == "modules" and len(path.parts) > 2:
        package = path.parts[1]
        words |= {package, OTHER_NAMES.get(package, package)}
        folder = ROOT / SOURCE / "modules" / package
        file = ROOT / name
        if file.exists() and "APIRouter" in file.read_text(encoding="utf-8"):
            found |= requesting([file], tests) | PRIVACY
        if path.stem == "models":
            found |= PRIVACY
        if not found - PRIVACY:
            found |= requesting(sorted(folder.glob("*.py")), tests)
    found |= {test for test in tests if test.removeprefix("test_") in words}
    return found if found - PRIVACY else found | FOUNDATION


def related(changed: list[str], tests: dict[str, str]) -> list[str]:
    found: set[str] = set()
    for name in changed:
        if not name.startswith(API) or name.endswith(".md"):
            continue
        path = Path(name)
        if name.startswith(API + "tests/"):
            # A file that tests share is tried by the tests that import it.
            found |= {path.stem} if path.stem in tests else importing(path.stem, tests)
            if path.stem == "conftest":
                found |= FOUNDATION
        elif name.startswith(API + "migrations/"):
            found |= {"test_platform"} | PRIVACY
        elif name.startswith(SOURCE) and path.suffix == ".py":
            found |= for_source(name, tests)
        else:
            found |= FOUNDATION
    if found:
        found |= ALWAYS
    return sorted(found & tests.keys())


def main() -> None:
    base = sys.argv[1] if len(sys.argv) > 1 else "origin/main"
    folder = ROOT / API / "tests"
    tests = {file.stem: file.read_text(encoding="utf-8") for file in folder.glob("test_*.py")}
    names = related(changed_files(base), tests)
    # Without a name pytest would run everything.
    print(" ".join(f"tests/{name}.py" for name in names or sorted(ALWAYS)))


if __name__ == "__main__":
    main()
