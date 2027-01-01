"""Fetch one day a week of TCGCSV's archive for the backtest. Slowly: one person runs that site.

    cd apps/api
    uv run --with pyarrow python ../../scripts/research/download.py <directory> <last day>

The files stay on this computer. They must not be committed or passed on. Running it again goes on
where it stopped.

TCGCSV took the archive down on 2026-12-31, so this fetches nothing until it returns.
"""

import json
import re
import sys
import time
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import httpx2 as httpx
import pandas as pd
from py7zr import SevenZipFile
from py7zr.io import BytesIOFactory

FIRST = date(2024, 2, 8)
CATEGORIES = 68, 3, 85
PAUSE = 8
"""Seconds between two days. With several downloads at once the site answered 429."""


def main(directory: Path, last: date) -> None:
    days, lists = directory / "days", directory / "lists"
    days.mkdir(parents=True, exist_ok=True)
    lists.mkdir(exist_ok=True)
    with httpx.Client(timeout=120, headers={"User-Agent": "gradeorsell-research/1.0"}) as client:
        for category in CATEGORIES:
            if not (file := lists / f"{category}.json").exists():
                file.write_text(json.dumps(products_of(client, category)))
        day = last
        while day >= FIRST:
            if not (file := days / f"{day}.parquet").exists():
                prices_of(client, day).to_parquet(file)
                print(day, flush=True)
                time.sleep(PAUSE)
            day -= timedelta(weeks=1)


def products_of(client: httpx.Client, category: int) -> dict[str, list[dict[str, object]]]:
    def results(path: str) -> list[dict[str, object]]:
        time.sleep(0.25)
        answer = client.get(f"https://tcgcsv.com/tcgplayer/{category}/{path}")
        return answer.raise_for_status().json()["results"]

    groups = results("groups")
    products = [item for group in groups for item in results(f"{group['groupId']}/products")]
    return {"groups": groups, "products": products}


def prices_of(client: httpx.Client, day: date) -> pd.DataFrame:
    answer = client.get(f"https://tcgcsv.com/archive/tcgplayer/prices-{day}.ppmd.7z")
    wanted = re.compile(rf"[\d-]+/(?:{'|'.join(map(str, CATEGORIES))})/\d+/prices")
    files, rows = BytesIOFactory(20_000_000), []
    with SevenZipFile(BytesIO(answer.raise_for_status().content)) as archive:
        names = [name for name in archive.getnames() if wanted.fullmatch(name)]
        archive.extract(targets=names, factory=files)
    for name in names:
        category, group = map(int, name.split("/")[1:3])
        file = files.get(name)
        file.seek(0)
        for item in json.loads(file.read())["results"]:
            prices = item["lowPrice"], item["midPrice"], item["marketPrice"]
            rows.append((category, group, item["productId"], item["subTypeName"], *prices))
    return pd.DataFrame(rows, columns=["cat", "grp", "pid", "fin", "low", "mid", "mkt"])


if __name__ == "__main__":
    main(Path(sys.argv[1]), date.fromisoformat(sys.argv[2]))
