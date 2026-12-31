"""How the strategies did so far, from their records. In dollars."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from statistics import median
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from gradeorsell.core.db import one_of
from gradeorsell.modules.intelligence import laboratory
from gradeorsell.modules.intelligence.laboratory import (
    FIRST_LOOK,
    HORIZONS,
    Performance,
    Result,
    Seen,
    alike,
    drawdown,
    performance,
)
from gradeorsell.modules.intelligence.models import (
    ShadowCandidate,
    ShadowLook,
    ShadowMark,
    ShadowPortfolio,
    ShadowResult,
    ShadowRound,
)
from gradeorsell.modules.intelligence.shadow import (
    STRATEGIES,
    Outcome,
    Strategy,
    StrategyName,
    bought_for,
)
from gradeorsell.modules.intelligence.shadow_trading import EVERY, LATE

SHOWN_AFTER = HORIZONS[0]
"""Days until the cards of a round are shown, so that nobody takes them for advice."""


@dataclass(frozen=True)
class Record:
    """One version of a strategy with one budget."""

    name: StrategyName
    version: int
    is_replay: bool
    strategy: Strategy | None
    """None: this version is not in use any more."""
    rounds: int
    cards: int
    """In all rounds."""
    spent: Decimal
    """The part of the money that was meant to be spent, on average."""
    performances: list[Performance]
    """Only of periods that have passed."""
    drawdown: Decimal | None
    """The deepest of all portfolios."""
    alike: Decimal | None
    sold: Decimal | None
    """The middle number of counted sales of its cards in 90 days. None: not known of any."""


@dataclass(frozen=True)
class Horizon:
    days: int
    rounds: int
    """That were looked at after so many days."""
    missed: int
    """Nobody looked in time, so there will never be a number."""
    first_on: date | None
    """When the first number comes. None: it is there, or there is no round."""


@dataclass(frozen=True)
class Acquisition:
    product_id: UUID
    facts: Mapping[str, Any]
    outcome: Outcome
    paid: Decimal | None


@dataclass(frozen=True)
class Report:
    rounds: list[ShadowRound]
    """The newest first."""
    next_on: date | None
    horizons: list[Horizon]
    records: list[Record]
    bought_on: date | None
    """The round of `purchases`. None: none is old enough to be shown."""
    purchases: list[Acquisition]


def report(session: Session, budget: Decimal, shown: StrategyName, today: date) -> Report:
    rounds = list(session.scalars(select(ShadowRound).order_by(ShadowRound.made_on.desc())))
    looks: dict[date, set[int]] = defaultdict(set)
    for made_on, days in session.execute(select(ShadowLook.made_on, ShadowLook.days)):
        looks[made_on].add(days)
    bought_on = next(
        (
            one.made_on
            for one in rounds
            if FIRST_LOOK in looks[one.made_on]
            and today - one.made_on >= timedelta(days=SHOWN_AFTER)
        ),
        None,
    )
    return Report(
        rounds=rounds,
        next_on=max(today, rounds[0].made_on + EVERY) if rounds else None,
        horizons=[_horizon(days, rounds, looks, today) for days in HORIZONS],
        records=_records(session, budget),
        bought_on=bought_on,
        purchases=_purchases(session, bought_on, budget, shown) if bought_on else [],
    )


def _horizon(
    days: int, rounds: Sequence[ShadowRound], looks: Mapping[date, set[int]], today: date
) -> Horizon:
    after = timedelta(days=days)
    # Without the first look nobody knows what could have been bought.
    lost = {
        one.made_on
        for one in rounds
        if (FIRST_LOOK not in looks[one.made_on] and _is_over(one.made_on, FIRST_LOOK, today))
        or (days not in looks[one.made_on] and _is_over(one.made_on, days, today))
    }
    seen = [one for one in rounds if {FIRST_LOOK, days} <= looks[one.made_on]]
    waiting = [
        one.made_on + after
        for one in rounds
        if one.made_on not in lost and days not in looks[one.made_on]
    ]
    return Horizon(days, len(seen), len(lost), min(waiting) if waiting and not seen else None)


def _is_over(made_on: date, days: int, today: date) -> bool:
    return today > made_on + timedelta(days=days) + LATE


def _records(session: Session, budget: Decimal) -> list[Record]:
    portfolios: dict[tuple[str, int, bool], list[ShadowPortfolio]] = defaultdict(list)
    replayed = {}
    for one in session.scalars(
        select(ShadowPortfolio)
        .where(ShadowPortfolio.budget == budget)
        .order_by(ShadowPortfolio.made_on)
    ):
        portfolios[one.strategy, one.version, one.is_replay].append(one)
        replayed[one.made_on, one.strategy, one.version] = one.is_replay
    results: dict[tuple[str, int, bool], list[ShadowResult]] = defaultdict(list)
    average: dict[tuple[date, int], Decimal] = {}
    for row in session.scalars(
        select(ShadowResult)
        .where(ShadowResult.budget == budget, ShadowResult.rules == laboratory.VERSION)
        .order_by(ShadowResult.made_on, ShadowResult.days)
    ):
        is_replay = replayed[row.made_on, row.strategy, row.version]
        results[row.strategy, row.version, is_replay].append(row)
        if row.strategy == "benchmark":
            average[row.made_on, row.days] = row.net
    sold = _sales(session, portfolios)
    found = []
    for name, strategy in STRATEGIES.items():
        for key in sorted(key for key in portfolios if key[0] == name):
            _, version, is_replay = key
            its_own, its_results = portfolios[key], results[key]
            chosen = [[card["id"] for card in one.cards] for one in its_own]
            counts = [sold[one.made_on][card] for one in its_own for card in _ids(one)]
            known = [count for count in counts if count is not None]
            found.append(
                Record(
                    name=name,
                    version=version,
                    is_replay=is_replay,
                    strategy=strategy if strategy.version == version else None,
                    rounds=len(its_own),
                    cards=sum(len(cards) for cards in chosen),
                    spent=sum(
                        (Decimal(card["cost"]) for one in its_own for card in one.cards),
                        Decimal(0),
                    )
                    / budget
                    / len(its_own),
                    performances=_performances(its_results, average),
                    drawdown=_deepest(its_results),
                    alike=alike(chosen),
                    sold=Decimal(median(known)) if known else None,
                )
            )
    return found


def _performances(
    rows: Sequence[ShadowResult], average: Mapping[tuple[date, int], Decimal]
) -> list[Performance]:
    seen: dict[int, list[Seen]] = defaultdict(list)
    for row in rows:
        result = Result(
            net=row.net,
            marked=row.marked,
            used=row.used,
            fees=row.fees,
            bought=row.bought,
            missed=row.missed,
            unpriced=row.unpriced,
            lost=row.lost,
        )
        seen[row.days].append(Seen(row.made_on, result, average.get((row.made_on, row.days))))
    return [found for days in sorted(seen) if (found := performance(seen[days], days))]


def _deepest(rows: Sequence[ShadowResult]) -> Decimal | None:
    changes: dict[date, list[Decimal]] = defaultdict(list)
    for row in rows:
        changes[row.made_on].append(row.net)
    return max(map(drawdown, changes.values()), default=None)


def _ids(portfolio: ShadowPortfolio) -> list[UUID]:
    return [UUID(card["id"]) for card in portfolio.cards]


def _sales(
    session: Session, portfolios: Mapping[tuple[str, int, bool], Sequence[ShadowPortfolio]]
) -> dict[date, dict[UUID, int | None]]:
    """How often each chosen card was sold in the 90 days before its round."""
    chosen: dict[date, set[UUID]] = defaultdict(set)
    for some in portfolios.values():
        for one in some:
            chosen[one.made_on].update(_ids(one))
    sold = ShadowCandidate.facts["seen"]["sold"].as_integer()
    return {
        made_on: {
            row.product_id: row[1]
            for row in session.execute(
                select(ShadowCandidate.product_id, sold).where(
                    ShadowCandidate.made_on == made_on, one_of(ShadowCandidate.product_id, ids)
                )
            )
        }
        for made_on, ids in chosen.items()
    }


def _purchases(
    session: Session, made_on: date, budget: Decimal, shown: StrategyName
) -> list[Acquisition]:
    portfolio = session.scalar(
        select(ShadowPortfolio)
        .where(
            ShadowPortfolio.made_on == made_on,
            ShadowPortfolio.strategy == shown,
            ShadowPortfolio.budget == budget,
        )
        .order_by(ShadowPortfolio.version.desc())
        .limit(1)
    )
    if portfolio is None:
        return []
    rows = session.execute(
        select(ShadowCandidate.product_id, ShadowCandidate.facts, ShadowMark.pay)
        .join(
            ShadowMark,
            (ShadowMark.product_id == ShadowCandidate.product_id)
            & (ShadowMark.made_on == ShadowCandidate.made_on)
            & (ShadowMark.days == FIRST_LOOK),
        )
        .where(
            ShadowCandidate.made_on == made_on,
            one_of(ShadowCandidate.product_id, _ids(portfolio)),
        )
    )
    found = {}
    for product_id, facts, pay in rows:
        outcome, paid = bought_for(Decimal(facts["pay"]), pay)
        found[product_id] = Acquisition(product_id, facts, outcome, paid)
    return [found[key] for key in _ids(portfolio)]
