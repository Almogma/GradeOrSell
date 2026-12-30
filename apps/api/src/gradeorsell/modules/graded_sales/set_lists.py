"""What a grading company has registered for a set, read once a month for all its cards.

One list answers at once which entry each printing is, and which printings nobody has sold.
Without it every card has to be searched on its own, by words that are easily misread.
"""

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from uuid import UUID

import structlog
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.modules.graded_sales import matching
from gradeorsell.modules.graded_sales.budget import Budget
from gradeorsell.modules.graded_sales.models import SetList
from gradeorsell.modules.graded_sales.source import KnownSet, Listed, SalesSource
from gradeorsell.modules.marketplaces.plausible import has_lost_most

log = structlog.get_logger("gradeorsell.graded_sales")

FRESH = timedelta(days=30)
MOST_PAGES = 20
"""The largest sets have about ten. A list without its end would miss cards."""


@dataclass(frozen=True)
class NamedSet:
    """A set in one language, as we call it."""

    language: str
    name: str
    game: str


@dataclass(frozen=True)
class OwnSet(NamedSet):
    """One of our catalog."""

    id: UUID


@dataclass(frozen=True)
class Found:
    key: str | None
    """None: the source has no set that is surely this one."""
    entries: tuple[Listed, ...] = ()


def read(source: SalesSource, budget: Budget, own: NamedSet) -> Found:
    budget.require(1 + MOST_PAGES, utcnow())
    budget.spend(utcnow())
    offered = source.sets(matching.short_set(own.name), own.game, own.language)
    named = [known for known in offered if matching.is_same_set(own.name, known.name)]
    if not named and own.language != "en":
        named = [known for known in offered if matching.has_code_of(own.name, known.key)]
    if len(named) != 1:
        return Found(None)
    return _all_entries(source, budget, named[0], own.language)


def read_known(source: SalesSource, budget: Budget, known: KnownSet, language: str) -> Found:
    """One whose key is known already."""
    budget.require(MOST_PAGES, utcnow())
    return _all_entries(source, budget, known, language)


def directory(source: SalesSource, budget: Budget, game: str, language: str) -> list[KnownSet]:
    """All sets that the source has of a game."""
    budget.require(MOST_PAGES, utcnow())
    found: list[KnownSet] = []
    for page in range(1, MOST_PAGES + 1):
        budget.spend(utcnow())
        more, has_next = source.all_sets(game, language, page)
        found += more
        if not has_next:
            break
    return found


def _all_entries(source: SalesSource, budget: Budget, known: KnownSet, language: str) -> Found:
    entries: list[Listed] = []
    for page in range(1, MOST_PAGES + 1):
        budget.spend(utcnow())
        more, has_next = source.set_page(known, language, page)
        entries += more
        if not has_next:
            return Found(known.key, tuple(entries))
    return Found(None)


def store(session: Session, provider: str, own: OwnSet, found: Found, now: datetime) -> None:
    """A list that lost most of its entries is not a better one. Then the one before stays."""
    before = session.get(SetList, (own.id, own.language), populate_existing=True)
    if (
        before
        and (before.provider, before.external_key) == (provider, found.key)
        and has_lost_most(len(before.entries), len(found.entries))
    ):
        log.warning("graded_set_list_shrank", card_set=str(own.id), entries=len(found.entries))
        before.read_at = now
        return
    values = {
        "provider": provider,
        "external_key": found.key,
        "entries": [asdict(entry) for entry in found.entries],
        "read_at": now,
    }
    session.execute(
        insert(SetList)
        .values(card_set_id=own.id, language=own.language, **values)
        .on_conflict_do_update(index_elements=["card_set_id", "language"], set_=values)
    )


def read_times(session: Session, provider: str) -> dict[tuple[UUID, str], datetime]:
    """When each list was read, also when nothing was found."""
    rows = session.execute(
        select(SetList.card_set_id, SetList.language, SetList.read_at).where(
            SetList.provider == provider
        )
    )
    return {(set_id, language): read_at for set_id, language, read_at in rows}


def of(session: Session, provider: str, own: OwnSet) -> SetList | None:
    """The list, when the source has one."""
    known = session.get(SetList, (own.id, own.language))
    return known if known and known.external_key and known.provider == provider else None


def entries_of(known: SetList) -> list[Listed]:
    return [Listed(**entry) for entry in known.entries]


def purge(session: Session) -> None:
    session.execute(delete(SetList))
