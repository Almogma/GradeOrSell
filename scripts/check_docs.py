"""Checks the documents: every link between them leads somewhere, every decision is listed.

`--write` writes the list of decisions again. It needs nothing but Python 3.12.
"""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DECISIONS = ROOT / "docs" / "adr"
INDEX = DECISIONS / "README.md"
INTRODUCTION = """# Decisions

Why things are the way they are, one file for each decision that is costly to reverse. To add one,
take the next free number, keep to the parts of the newest file, and run
`python3 scripts/check_docs.py --write`, which writes this list. An old decision is not rewritten:
a new one says that it replaces it, and the old one links to the new.

| Number | Decision |
| --- | --- |
"""
CODE = re.compile(r"```.*?```|`[^`\n]*`", re.DOTALL)
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
LINK = re.compile(r"\]\(([^)\s]+)\)")
HEADING = re.compile(r"^#{1,6} +(.+?) *$", re.MULTILINE)
TITLE = re.compile(r"# (\d{4})[.:] (.+)")


def documents() -> list[Path]:
    listed = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*.md"],  # noqa: S607
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.splitlines()
    return [path for name in listed if (path := ROOT / name).exists()]


def anchors(path: Path) -> set[str]:
    """The addresses that GitHub gives the headings of a document."""
    text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.DOTALL)
    found: set[str] = set()
    for heading in HEADING.findall(text):
        plain = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading).lower()
        anchor = re.sub(r"[^\w\- ]", "", plain).replace(" ", "-")
        unique, count = anchor, 0
        while unique in found:
            count += 1
            unique = f"{anchor}-{count}"
        found.add(unique)
    return found


def broken_links(path: Path) -> list[str]:
    text = COMMENT.sub("", CODE.sub("", path.read_text(encoding="utf-8")))
    broken = []
    for link in LINK.findall(text):
        if re.match(r"[a-z]+:", link):
            continue
        name, _, anchor = link.partition("#")
        target = (path.parent / name).resolve() if name else path
        missing = not target.exists()
        if missing or (anchor and target.suffix == ".md" and anchor not in anchors(target)):
            broken.append(f"{path.relative_to(ROOT)}: {link} leads nowhere")
    return broken


def list_of_decisions() -> str:
    rows = []
    for path in sorted(DECISIONS.glob("[0-9]*.md")):
        title = TITLE.match(path.read_text(encoding="utf-8"))
        if title is None or title[1] != path.name[:4]:
            sys.exit(f"{path.name}: the first line has to be '# {path.name[:4]}: title'")
        rows.append(f"| [{title[1]}]({path.name}) | {title[2].strip()} |\n")
    return INTRODUCTION + "".join(rows)


def main() -> None:
    decisions = list_of_decisions()
    if "--write" in sys.argv:
        INDEX.write_text(decisions, encoding="utf-8")
    faults = [fault for path in documents() for fault in broken_links(path)]
    if not INDEX.exists() or INDEX.read_text(encoding="utf-8") != decisions:
        faults.append("docs/adr/README.md is not current: python3 scripts/check_docs.py --write")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    faults += [
        f"README.md does not list docs/{path.name}"
        for path in sorted((ROOT / "docs").glob("*.md"))
        if f"(docs/{path.name})" not in readme
    ]
    if faults:
        sys.exit("\n".join(faults))


if __name__ == "__main__":
    main()
