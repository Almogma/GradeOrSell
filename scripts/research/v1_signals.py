"""What version 1 of the application would have said on every past week, for backtest.py.

Version 1 is the audited commit 8dd7d15. It has a copy of its own, and the file goes there first:

    git worktree add --detach ../v1 8dd7d15
    cp scripts/research/v1_signals.py ../v1/scripts/research/
    cd ../v1/apps/api
    uv run --with pandas,pyarrow python ../../scripts/research/v1_signals.py <directory> <file>
"""

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd
from panel import MONTH, QUARTER, Panel, _ranked


def main(directory: Path, to: Path) -> None:
    panel, tasks = Panel(directory), []
    for index in range(QUARTER, len(panel.days)):
        frame = panel.cards.assign(
            price=panel.market.iloc[index],
            low=panel.low.iloc[index],
            month=panel.market.iloc[index - MONTH],
            quarter=panel.market.iloc[index - QUARTER],
        )
        frame = frame[frame.price >= 5]
        tasks += [(panel.days[index], cat, part) for cat, part in frame.groupby("cat")]
    with ProcessPoolExecutor() as pool:
        found = pd.concat(pool.map(_ranked, tasks), ignore_index=True)
    found = found.merge(panel.cards[["set"]], left_on="key", right_index=True)
    found.to_parquet(to)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
