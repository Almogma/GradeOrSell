"""Compare what a file says with what is already in the collection. No database."""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal

from gradeorsell.modules.catalog.identity import same_name
from gradeorsell.modules.importing.interpreting import ImportPlan, Issue, Item, Reading, read_row

RowStatus = Literal["new", "partly_new", "present", "in_other_list", "watched", "problem"]


@dataclass(frozen=True)
class Existing:
    """A copy in the collection: what it is now, and what a file called it."""

    key: str
    import_key: str | None
    certification: tuple[str, str] | None


@dataclass
class PlannedRow:
    line: int
    reading: Reading
    add: int = 0
    present: int = 0
    in_other_list: int = 0
    issues: list[Issue] = field(default_factory=list)
    conflicting_name: str | None = None

    @property
    def status(self) -> RowStatus:
        if self.issues:
            return "problem"
        if self.reading.is_watched:
            return "watched"
        if self.add:
            return "partly_new" if self.present else "new"
        return "present" if self.present else "in_other_list"


def plan_rows(
    rows: Mapping[int, Sequence[str]],
    plan: ImportPlan,
    existing: Iterable[Existing],
    names: Mapping[tuple[str, str, str], str] | None = None,
) -> list[PlannedRow]:
    """Decide for every row how many copies to add. Nothing existing is ever changed.

    `names` are the catalog's names for cards. A row that gives another name to the same
    set and number is wrong or belongs elsewhere, so it is left for the user.
    """
    planned = [
        PlannedRow(line, reading, issues=list(reading.issues))
        for line, cells in rows.items()
        for reading in [read_row(cells, plan, line)]
    ]
    counted = [row for row in planned if row.reading.item and not row.reading.is_watched]
    _check_names(counted, names or {})
    counted = [row for row in counted if not row.issues]
    _count_once(counted, plan.overview)
    existing = list(existing)
    _subtract_existing(counted, existing)
    _check_certifications(counted, existing)
    return planned


def _item(row: PlannedRow) -> Item:
    assert row.reading.item is not None  # noqa: S101
    return row.reading.item


def _check_names(rows: Sequence[PlannedRow], names: Mapping[tuple[str, str, str], str]) -> None:
    # Where the catalog has no name yet, the one that most rows give is probably right.
    counts: dict[tuple[str, str, str], Counter[str]] = {}
    for row in rows:
        card = _item(row).card
        identity = (card.game, card.set_key, card.definition_key)
        counts.setdefault(identity, Counter())[card.name] += 1
    for row in rows:
        card = _item(row).card
        identity = (card.game, card.set_key, card.definition_key)
        name = names.get(identity) or counts[identity].most_common(1)[0][0]
        if not same_name(name, card.name):
            row.issues.append("name_conflict")
            row.conflicting_name = name


def _count_once(rows: Sequence[PlannedRow], overview: str | None) -> None:
    """Take the items of the other lists out of the overview list, which repeats them."""
    repeated: Counter[str] = Counter()
    fuller: dict[str, Item] = {}
    for row in rows:
        item = _item(row)
        row.add = item.quantity
        if overview is not None and item.collection != overview:
            repeated[item.key] += item.quantity
    if overview is None:
        return
    for row in rows:
        item = _item(row)
        if item.collection == overview and repeated[item.key]:
            row.in_other_list = min(row.add, repeated[item.key])
            row.add -= row.in_other_list
            repeated[item.key] -= row.in_other_list
            fuller.setdefault(item.key, item)
    for row in rows:
        item = _item(row)
        if item.collection != overview and item.key in fuller:
            row.reading.item = _fill_gaps(item, fuller[item.key])


def _fill_gaps(item: Item, other: Item) -> Item:
    """Keep what only the overview knew about the item, such as its cost."""
    if item.price is None and item.expenses is None:
        item = replace(item, price=other.price, expenses=other.expenses, currency=other.currency)
    return replace(
        item,
        acquired_on=item.acquired_on or other.acquired_on,
        source=item.source or other.source,
        notes=item.notes or other.notes,
        condition=item.condition or other.condition,
    )


def _subtract_existing(rows: Sequence[PlannedRow], existing: Iterable[Existing]) -> None:
    # A copy counts as what it is now, and else as what the last file called it. So a raw
    # card that was graded here matches both an old file and one that lists it as graded.
    unused = list(existing)
    for name in ("key", "import_key"):
        available = Counter(getattr(copy, name) for copy in unused)
        used: Counter[str] = Counter()
        for row in rows:
            key = _item(row).key
            take = min(row.add, available[key] - used[key])
            row.add -= take
            row.present += take
            used[key] += take
        remaining = []
        for copy in unused:
            if used[getattr(copy, name)] > 0:
                used[getattr(copy, name)] -= 1
            else:
                remaining.append(copy)
        unused = remaining


def _check_certifications(rows: Iterable[PlannedRow], existing: Iterable[Existing]) -> None:
    taken = {copy.certification for copy in existing if copy.certification}
    for row in rows:
        item = _item(row)
        if not (row.add and item.certification_number and item.grading_company):
            continue
        certification = (item.grading_company, item.certification_number)
        if certification in taken:
            row.issues.append("certification_taken")
            row.add = 0
        taken.add(certification)
