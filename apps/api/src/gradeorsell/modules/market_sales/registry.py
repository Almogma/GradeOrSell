"""The sources of single sales on the open market. A new one gets a file of its own and a line here.

See docs/SOURCES.md. None is on by itself: each one needs the owner's yes.
"""

from gradeorsell.core.config import Settings
from gradeorsell.modules.market_sales.pokeinvest import PokeInvest
from gradeorsell.modules.market_sales.source import TransactionSource

TRANSACTIONS: dict[str, type[PokeInvest]] = {PokeInvest.key: PokeInvest}


def transaction_source(settings: Settings) -> TransactionSource | None:
    """None where anyone can register, because it does not allow passing its prices on."""
    kind = None if settings.is_for_strangers else TRANSACTIONS.get(settings.market_sales)
    return kind(settings.market_sales_key.get_secret_value()) if kind else None


def check_market_sales(settings: Settings) -> None:
    """Refuse to start with a source that does not exist."""
    if settings.market_sales and settings.market_sales not in TRANSACTIONS:
        raise RuntimeError(f"GOS_MARKET_SALES does not know {settings.market_sales}")
