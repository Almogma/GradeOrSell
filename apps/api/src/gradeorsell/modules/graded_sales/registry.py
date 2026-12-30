"""The sources of what graded cards sold for. A new one gets a file of its own and a line here.

See docs/SOURCES.md.
"""

from gradeorsell.core.config import Settings
from gradeorsell.modules.graded_sales.assetra import Assetra
from gradeorsell.modules.graded_sales.oneprice import OnePrice
from gradeorsell.modules.graded_sales.source import MedianSource, SalesSource

SALES: dict[str, type[SalesSource]] = {Assetra.key: Assetra}
"""Completed sales, one by one."""
MEDIANS: dict[str, type[MedianSource]] = {OnePrice.key: OnePrice}
"""Medians that somebody else took, by product."""


def sales_source(settings: Settings) -> type[SalesSource] | None:
    """The first one that is turned on. Two would report the same sales twice."""
    return next((SALES[key] for key in settings.enabled_graded_sources if key in SALES), None)


def median_source(settings: Settings) -> type[MedianSource] | None:
    """The first one that is turned on."""
    return next((MEDIANS[key] for key in settings.enabled_graded_sources if key in MEDIANS), None)


def name_of(key: str) -> str:
    """Also of one whose code is gone while its sales are still here."""
    known = SALES.get(key) or MEDIANS.get(key)
    return known.name if known else key


def check_graded_sources(settings: Settings) -> None:
    """Refuse to start with a source that does not exist."""
    if unknown := set(settings.enabled_graded_sources) - SALES.keys() - MEDIANS.keys():
        raise RuntimeError(f"GOS_GRADED_SALES does not know {', '.join(sorted(unknown))}")
