"""A finding of the audit counts as mended only with a test that exists."""

import re
from pathlib import Path

ROOT = Path(__file__).parents[3]
AUDIT = ROOT / "docs/audits/tcg-market-intelligence-brain"
FINDINGS = AUDIT / "13_CRITICAL_FINDINGS.md", AUDIT / "17_AUDIT_OF_LATER_FEATURES.md"
TRACKER = ROOT / "docs/research/v2/01_AUDIT_REMEDIATION_TRACKER.md"
STATES = {"open", "partly", "mended", "removed", "time"}


def rows() -> list[list[str]]:
    lines = TRACKER.read_text(encoding="utf-8").splitlines()
    return [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in lines
        if re.match(r"\| [A-Z]{2}-\d+ \|", line)
    ]


def test_every_finding_is_tracked_once() -> None:
    text = "\n".join(file.read_text(encoding="utf-8") for file in FINDINGS)
    known = set(re.findall(r"^(?:### |\| )([A-Z]{2}-\d+)(?: \||\s[A-Z])", text, re.MULTILINE))
    tracked = [row[0] for row in rows()]
    assert len(tracked) == len(set(tracked))
    assert set(tracked) >= known - {"PM-18", "PM-17"}


def test_a_mended_finding_names_tests_that_exist() -> None:
    for finding, _, _, state, tests, evidence, _ in rows():
        assert state in STATES, finding
        named = re.findall(r"`([\w.-]+\.(?:py|ts|tsx))(?:::(\w+))?`", tests)
        assert named or state != "mended", f"{finding} is mended without a test"
        assert evidence or state in {"open"}, f"{finding} says nothing about its evidence"
        for file, function in named:
            folder = ROOT / ("apps/api/tests" if file.endswith(".py") else "apps/web")
            paths = [path for path in folder.rglob(file) if "node_modules" not in path.parts]
            assert paths, f"{finding}: {file}"
            assert not function or f"def {function}(" in paths[0].read_text(encoding="utf-8"), (
                f"{finding}: {file}::{function}"
            )
