from collections.abc import Callable

from gradeorsell.core.config import RegistrationMode, Settings
from gradeorsell.modules.marketplaces.cardmarket import CardmarketProvider
from gradeorsell.modules.marketplaces.provider import Catalog, PriceProvider
from gradeorsell.modules.marketplaces.tcgcsv import TcgCsvProvider

PROVIDERS: dict[str, Callable[[], PriceProvider]] = {
    TcgCsvProvider.key: TcgCsvProvider,
    CardmarketProvider.key: CardmarketProvider,
}


def enabled_providers(settings: Settings) -> list[PriceProvider]:
    return [PROVIDERS[key]() for key in settings.enabled_price_providers]


def with_product_ids_of(catalog: Catalog) -> list[str]:
    """The sources that number their products as this catalog does."""
    return [key for key, create in PROVIDERS.items() if create().catalog == catalog]


def near_mint_source(settings: Settings) -> str | None:
    """The first that is on whose prices are for near mint copies. Its names tell versions apart."""
    return next((item.key for item in enabled_providers(settings) if item.is_near_mint), None)


def check_providers(settings: Settings) -> None:
    """Refuse to start with a source that does not exist or may not be used this way."""
    for key in settings.enabled_price_providers:
        if key not in PROVIDERS:
            raise RuntimeError(f"GOS_PRICE_PROVIDERS names an unknown source: {key}")
        is_public = settings.is_deployed and settings.registration_mode is RegistrationMode.open
        if is_public and not PROVIDERS[key]().rights.may_show_to_others:
            raise RuntimeError(f"{key} is for personal use only, but anyone can register here.")
