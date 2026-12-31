"""The three markets that are looked at, each on its own."""

type Market = tuple[str, str]
"""The game and the language."""

MARKETS: tuple[Market, ...] = (("pokemon", "en"), ("one-piece", "en"), ("pokemon", "ja"))
