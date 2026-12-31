"""Would the signals have helped? Buys what they say on past days, and sells it later.

    cd apps/api
    uv run --with pandas,pyarrow python ../../scripts/research/backtest.py <directory>

The directory is the one of download.py. What the results mean is in
docs/research/BACKTESTING_RESULTS.md. The table that it prints last goes into
modules/intelligence/outlook.py.
"""

import sys
import warnings
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd
from panel import MARKETS, Panel, at, signals

from gradeorsell.modules.buying.rules import Terms
from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.intelligence.appraisal import appraise
from gradeorsell.modules.intelligence.basket import PROFILES, Candidate, choose
from gradeorsell.modules.intelligence.outlook import DEAREST, HORIZONS
from gradeorsell.modules.intelligence.signals import PARTS

warnings.simplefilter("ignore", RuntimeWarning)
HALVES = pd.Timestamp("2025-07-01")
FEE, FIXED, SHIPPING = 0.1325, 0.40, 5.0
TAX, TAX_FROM = 0.18, 75.0
BANDS = [0, 50, 80, 90, 100]
RANDOM = np.random.default_rng(7)


def landed(price: pd.Series, *, tax: bool) -> pd.Series:
    order = price + SHIPPING
    return order.where(~(tax & (order > TAX_FROM)), order * (1 + TAX))


def left(price: pd.Series) -> pd.Series:
    return price * (1 - FEE) - FIXED


def with_outcomes(panel: Panel, rows: pd.DataFrame) -> pd.DataFrame:
    """Bought a week after the signal, for the market price or the cheapest offer above it."""
    now, week = at(panel, panel.market, rows, 0), at(panel, panel.market, rows, 1)
    offer = at(panel, panel.low, rows, 1)
    rows = rows.assign(now=now, paid=np.fmax(week, offer), typical=at(panel, panel.mid, rows, 1))
    rows["paid_late"] = at(panel, panel.market, rows, 5)
    rows["typical"] = np.fmax(rows.paid, rows.typical)
    for weeks in HORIZONS:
        rows[f"sold{weeks}"] = at(panel, panel.market, rows, 1 + weeks)
        rows[f"sold_late{weeks}"] = at(panel, panel.market, rows, 5 + weeks)
        lowest = at(panel, panel.low, rows, 1 + weeks)
        rows[f"sold_low{weeks}"] = np.fmin(rows[f"sold{weeks}"], lowest)
        rows[f"gain{weeks}"] = rows[f"sold{weeks}"] / rows.paid - 1
    rows["is_offered"] = offer <= 1.1 * np.fmin(week, 1.1 * now)
    return rows


def with_others(panel: Panel, rows: pd.DataFrame) -> pd.DataFrame:
    """The strategies to compare with, among them the formula that was asked for."""
    changes = {n: np.log(rows.now / at(panel, panel.market, rows, -n)) for n in (1, 4, 13, 26)}
    logs = np.log(panel.market)
    steps = logs.diff()
    still = (steps.abs() < 1e-6).where(steps.notna()).rolling(13, min_periods=10).mean()
    fall = logs - logs.rolling(52, min_periods=20).max()
    unrest = steps.rolling(13, min_periods=10).std()
    rows = rows.assign(
        momentum_4=changes[4],
        momentum_13=changes[13],
        still=at(panel, still, rows, 0),
        fall=at(panel, fall, rows, 0),
        unrest=at(panel, unrest, rows, 0),
        random=RANDOM.random(len(rows)),
    )
    groups = [rows.day, rows.market]

    def place(values: pd.Series) -> pd.Series:
        return values.groupby(groups).rank(pct=True).fillna(0.5) * 100

    m = {n: place(change) for n, change in changes.items()}
    momentum = 0.35 * m[1] + 0.30 * m[4] + 0.20 * m[13] + 0.15 * m[26]
    # Demand growth and grading potential have no past data. Their 30% goes to the others.
    base = (
        0.20 * momentum
        + 0.15 * rows.comparables
        + 0.10 * (100 - place(rows.still))
        + 0.10 * rows.offers
        + 0.10 * rows.character
        + 0.05 * place(rows.fall)
    ) / 0.70
    penalty = (place(rows.unrest) - 80).clip(0, 20) * 0.75
    rows["asked_for"] = (50 + (1 - rows.still.fillna(1)) * (base - 50) - penalty).clip(0, 100)
    return rows


PICKS = "random", "momentum_4", "momentum_13", "breadth", "comparables", "asked_for", "score"


def ten_of(cards: pd.DataFrame, by: str) -> pd.DataFrame:
    cards = cards.sort_values(by, ascending=False, kind="stable")
    cards = cards[~cards.duplicated("whom")]
    return cards[cards.groupby("set").cumcount() < 3].head(10)


def interval(values: np.ndarray, block: int) -> str:
    """90%, from blocks of neighbouring days, because these share most of their weeks."""
    count = len(values)
    if count < 3 * block:
        return "too few"
    starts = RANDOM.integers(0, count, (2000, -(-count // block)))
    index = (starts[..., None] + np.arange(block)).reshape(2000, -1)[:, :count] % count
    low, high = np.percentile(values[index].mean(axis=1), [5, 95])
    return f"{low:+.2f} to {high:+.2f}"


def top_ten(rows: pd.DataFrame, net: pd.Series, picks: tuple[str, ...], weeks: int) -> pd.DataFrame:
    """Against cards of the same day, market and fifth of prices."""
    rows = rows.assign(net=net.clip(-1, 3))
    rows = rows[rows.net.notna() & rows.is_offered]
    found = []
    for (day, market), cards in rows.groupby(["day", "market"]):
        if len(cards) < 100:
            continue
        cards = cards.assign(fifth=pd.qcut(cards.now.rank(method="first"), 5, labels=False))
        usual = cards.groupby("fifth").net.mean()
        able = cards[~cards.jumped]
        for pick in picks:
            ten = ten_of(able if pick == "score" else cards, pick)
            found.append(
                {
                    "market": MARKETS[market],
                    "half": 1 if day < HALVES else 2,
                    "pick": pick,
                    "net": ten.net.mean(),
                    "more": ten.net.mean() - ten.fifth.map(usual).mean(),
                    "winners": (ten.net > 0).mean(),
                    "all": cards.net.mean(),
                }
            )
    table = pd.DataFrame(found).groupby(["market", "half", "pick"], sort=False)
    means = table[["net", "more", "winners", "all"]].mean().round(2)
    means["more, 90%"] = table.more.apply(lambda v: interval(v.to_numpy(), max(2, weeks // 2)))
    means["days"] = table.size()
    return means


def correlations(rows: pd.DataFrame) -> pd.DataFrame:
    """Of the place of each card by a signal with its place by what it brought."""
    rows, found = rows[rows.is_offered], []
    names = [*PARTS, "momentum_4", "momentum_13", "asked_for", "score"]
    for weeks in HORIZONS:
        for (day, market), cards in rows[rows[f"gain{weeks}"].notna()].groupby(["day", "market"]):
            if len(cards) >= 100:
                line = cards[names].rank().corrwith(cards[f"gain{weeks}"].rank())
                found.append(
                    {**line, "weeks": weeks, "market": market, "half": 1 + (day >= HALVES)}
                )
    return pd.DataFrame(found).groupby(["weeks", "market", "half"]).mean().T.round(2)


def baskets(rows: pd.DataFrame, *, tax: bool) -> pd.DataFrame:
    """The same money for one card or for several, from cards with a score of 80 and more."""
    rows = rows[(rows.score >= 80) & ~rows.jumped & rows.is_offered]
    rows = rows.assign(cost=landed(rows.paid, tax=tax))
    found = []
    for weeks in (26, 52):
        known = rows[rows[f"sold{weeks}"].notna()]
        for budget in (100, 500, 2500):
            for count in (1, 2, 5, 10):
                each = budget / count
                near = known[known.cost.between(0.6 * each, each)]
                results = []
                for _, cards in near.groupby("day"):
                    cards = cards[~cards.duplicated("whom")]
                    if len(cards) < max(count, 5):
                        continue
                    for _ in range(30):
                        some = cards.sample(count, random_state=RANDOM)
                        back = left(some[f"sold{weeks}"]).clip(0, 4 * some.cost).sum()
                        results.append(back / some.cost.sum() - 1)
                if results:
                    low, middle, high = np.percentile(results, [10, 50, 90]).round(2)
                    loss = round(float(np.mean(np.array(results) < 0)), 2)
                    found.append((weeks, budget, count, low, middle, high, loss))
    columns = ["weeks", "budget", "cards", "worst tenth", "middle", "best tenth", "chance of loss"]
    return pd.DataFrame(found, columns=columns).set_index(["weeks", "budget", "cards"])


MARKET_KEYS = {3: ("pokemon", "en"), 68: ("one-piece", "en"), 85: ("pokemon", "ja")}


def chosen_baskets(rows: pd.DataFrame) -> pd.DataFrame:
    """What the application would have bought, against others that cost about the same.

    Its table of past results comes from these weeks too, so this shows that the parts work together
    and is no proof. With import tax.
    """
    costs = Costs(Decimal(0), Decimal(str(FEE)), Decimal(str(FIXED)))
    terms = Terms(
        shipping=Decimal(str(SHIPPING)),
        tax_rate=Decimal(str(TAX)),
        tax_from=Decimal(str(TAX_FROM)),
    )
    found = []
    for weeks in (26, 52):
        known = rows[rows.is_offered & rows[f"sold{weeks}"].notna()]
        known = known.assign(cost=landed(known.paid, tax=True))
        known["net"] = left(known[f"sold{weeks}"]).clip(0, 4 * known.cost) / known.cost - 1
        for day, cards in list(known.groupby("day"))[::4]:
            good = cards[(cards.score >= 80) & ~cards.jumped & (cards.now <= float(DEAREST))]
            able = []
            for card in good.itertuples():
                price, market = Decimal(str(round(card.now, 2))), MARKET_KEYS[card.market]
                seen = appraise(price, card.score, market, weeks, costs, terms)
                able.append(
                    Candidate(
                        card.Index,
                        card.score,
                        seen.cost,
                        seen.net,
                        (card.whom,),
                        card.set,
                        market,
                        len(PARTS) - card.unknown,
                    )
                )
            for budget in (100, 500, 2500):
                for risk, profile in PROFILES.items():
                    basket = choose(able, Decimal(budget), profile)
                    line = {"weeks": weeks, "budget": budget, "risk": risk, "day": day}
                    if not basket.cards:
                        found.append(line | {"cards": 0})
                        continue
                    bought = cards.loc[[card.key for card in basket.cards]]
                    others = [
                        cards[cards.cost.between(cost * 0.8, cost * 1.25)].net.mean()
                        for cost in bought.cost
                    ]
                    paid = bought.cost.to_numpy()
                    found.append(
                        line
                        | {
                            "cards": len(bought),
                            "spent": paid.sum() / budget,
                            "net": np.average(bought.net, weights=paid),
                            "others": np.average(others, weights=paid),
                        }
                    )
    table = pd.DataFrame(found)
    table["lost"] = (table.net < 0).where(table.net.notna())
    table["bought"] = table.cards > 0
    groups = table.groupby(["weeks", "budget", "risk"], sort=False)
    means = groups[["bought", "cards", "spent", "net", "others", "lost"]].mean()
    return means.assign(worst=groups.net.min(), days=groups.size()).round(2)


def outlook(rows: pd.DataFrame) -> None:
    """Changes of price by market, horizon and band of the score, and whether they held later."""
    rows = rows[rows.is_offered & ~rows.jumped & (rows.now <= float(DEAREST))]
    rows = rows.assign(band=pd.cut(rows.score, BANDS, labels=BANDS[:-1], include_lowest=True))
    rows["half"] = 1 + (rows.day >= HALVES)
    for market, name in MARKETS.items():
        for weeks in HORIZONS:
            known = rows[(rows.market == market) & rows[f"gain{weeks}"].notna()]
            groups = known.groupby(["half", "band"], observed=True)[f"gain{weeks}"]
            table = groups.quantile([0.1, 0.5, 0.9]).unstack().round(2)
            first, second = table.loc[1], known[known.half == 2]
            inside = second.join(first, on="band")
            held = inside[f"gain{weeks}"].between(inside[0.1], inside[0.9]).mean()
            print(
                f"{name}, {weeks} weeks; the first half's 80% range held {held:.0%} of the second"
            )
            print(table.unstack("half").to_string(), "\n")


def main(directory: Path) -> None:
    pd.set_option("display.width", 220)
    panel = Panel(directory)
    print(
        f"{len(panel.days)} weeks, {len(panel.cards)} printings, "
        f"{panel.unlisted:.2%} of the price lines have no card in today's lists"
    )
    rows = with_others(panel, with_outcomes(panel, signals(panel)))
    print(f"{len(rows)} signals of {rows.key.nunique()} printings")
    print(f"offered near the market price a week later: {rows.is_offered.mean():.0%}")
    print("\nRank correlation with the change of price\n", correlations(rows).to_string())
    for weeks in HORIZONS:
        net = left(rows[f"sold{weeks}"]) / landed(rows.paid, tax=False) - 1
        print(f"\nTen cards, held {weeks} weeks, after all costs")
        print(top_ten(rows, net, PICKS, weeks).to_string())
    print("\nThe score under other assumptions, 26 weeks")
    for name, net in {
        "bought four weeks later": left(rows.sold_late26) / landed(rows.paid_late, tax=False) - 1,
        "bought at the median offer": left(rows.sold26) / landed(rows.typical, tax=False) - 1,
        "sold at the lowest offer": left(rows.sold_low26) / landed(rows.paid, tax=False) - 1,
        "with import tax": left(rows.sold26) / landed(rows.paid, tax=True) - 1,
    }.items():
        print(name, "\n", top_ten(rows, net, ("score",), 26).to_string())
    for tax in (False, True):
        print(f"\nOne card or several, {'with' if tax else 'without'} import tax")
        print(baskets(rows, tax=tax).to_string())
    print("\nWhat the application would have chosen\n", chosen_baskets(rows).to_string(), "\n")
    outlook(rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
