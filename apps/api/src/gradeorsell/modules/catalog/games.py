"""What is special about each game. This is the only place to describe a game.

To add one: write its profile here and add its slug in a migration. The entry form, the
filters, the import, the game's own page and its colour follow from the profile. A price
source names the games that it covers itself.

Values are suggestions. Any other can be typed, because games invent new ones all the time.
"""

import re
from dataclasses import dataclass, field
from typing import Literal

CardSize = Literal["standard", "small"]
"""63 by 88 mm, or the Japanese 59 by 86 mm."""
Trait = Literal["color", "type", "stage", "family", "era"]
"""What a card is in the game. A price source tells it for the cards it lists."""

ASIAN = ("en", "ja", "zh-Hans", "zh-Hant", "ko", "th", "id")
WESTERN = ("en", "ja", "fr", "de", "it", "es", "pt", "ko", "zh-Hant", "zh-Hans", "th", "id")


@dataclass(frozen=True)
class Rarity:
    code: str
    """As it is written on the card or by the collectors, and stored with a printing."""
    name: str = ""
    """What the code stands for, where it is not a word by itself."""


@dataclass(frozen=True)
class GameProfile:
    slug: str
    name: str
    mark: str
    """Two letters for a small badge."""
    hue: int
    """The game's own colour, as an angle. The page picks a shade that can be read."""
    number_example: str = ""
    aliases: tuple[str, ...] = ()
    """What files call it, next to its name."""
    languages: tuple[str, ...] = WESTERN
    """The usual ones first. A new card starts with the first one."""
    rarities: tuple[Rarity, ...] = ()
    """From the most common to the rarest."""
    editions: tuple[str, ...] = ()
    finishes: tuple[str, ...] = ()
    artworks: tuple[str, ...] = ()
    traits: tuple[Trait, ...] = ()
    card_size: CardSize = "standard"
    shares_numbers: bool = True
    """Whether cards with another artwork can have the same number in the same set."""
    promo_set: str = ""
    """What the price source calls the cards that were given out, of all occasions together."""
    set_in_number: re.Pattern[str] | None = field(default=None, repr=False)
    """Finds the set's code in a number, for games that print it there."""

    def set_code_of(self, number: str) -> str:
        """The set that a number belongs to, such as OP05 for OP05-119."""
        found = self.set_in_number and self.set_in_number.match(number.strip().upper())
        return found[1] if found else ""


def _rarities(*known: str) -> tuple[Rarity, ...]:
    """From "SR Super Rare" for a code with a meaning, or "=Super Rare" for a name."""
    return tuple(
        Rarity(text[1:]) if text.startswith("=") else Rarity(*text.split(" ", 1)) for text in known
    )


_FOIL = ("Normal", "Foil")
_FIRST = ("1st Edition", "Unlimited")

_ONE_PIECE = GameProfile(
    slug="one-piece",
    name="One Piece Card Game",
    mark="OP",
    hue=25,
    number_example="OP05-119",
    aliases=("one piece",),
    languages=ASIAN,
    rarities=_rarities(
        "C Common",
        "UC Uncommon",
        "R Rare",
        "SR Super Rare",
        "L Leader",
        "SEC Secret Rare",
        "SP Special Card",
        "TR Treasure Rare",
        "PR Promo",
        "=DON!!",
    ),
    finishes=_FOIL,
    artworks=(
        "Alternate Art",
        "Parallel",
        "SP",
        "Manga",
        "Wanted Poster",
        "Full Art",
    ),
    traits=("color", "type", "family"),
    promo_set="One Piece Promotion Cards",
    set_in_number=re.compile(r"((?:OP|EB|ST|PRB)\d{2})-\d+"),
)

_POKEMON = GameProfile(
    slug="pokemon",
    name="Pokémon",
    mark="PK",
    hue=95,
    number_example="199/165",
    aliases=("pokemon",),
    rarities=_rarities(
        "=Common",
        "=Uncommon",
        "=Rare",
        "=Holo Rare",
        "=Double Rare",
        "=Triple Rare",
        "=Ultra Rare",
        "=Radiant Rare",
        "=Amazing Rare",
        "=ACE SPEC Rare",
        "=Shiny Rare",
        "=Shiny Holo Rare",
        "=Shiny Ultra Rare",
        "=Art Rare",
        "=Illustration Rare",
        "=Character Rare",
        "=Character Super Rare",
        "=Super Rare",
        "=Special Art Rare",
        "=Special Illustration Rare",
        "=Secret Rare",
        "=Rainbow Rare",
        "=Hyper Rare",
        "=Mega Hyper Rare",
        "=Classic Collection",
        "=Promo",
    ),
    editions=(*_FIRST, "Shadowless"),
    finishes=("Normal", "Holofoil", "Reverse Holofoil"),
    artworks=("Full Art", "Alternate Full Art", "Alternate Art", "Alternate Art Secret"),
    traits=("type", "stage"),
    # Every artwork has a number of its own. Only the foil can differ.
    shares_numbers=False,
)

# Kayou's own order changed between its series. This is the common one of the long ladder.
_NARUTO_KAYOU = GameProfile(
    slug="naruto-kayou",
    name="Naruto (Kayou)",
    mark="NK",
    hue=50,
    number_example="NRSA01-SSR-019",
    aliases=("naruto kayou",),
    languages=("zh-Hans", "en", "zh-Hant", "ja"),
    rarities=_rarities(
        "R Rare",
        "SR Super Rare",
        "SSR",
        "TR",
        "HR Holo Rare",
        "TGR",
        "PTR Platinum Rare",
        "ZR",
        "UR Ultra Rare",
        "PU Parallel Universe",
        "OR",
        "AR Amber Rare",
        "SLR",
        "SP Special",
        "CP",
        "GP",
        "MR Miracle Rare",
        "CR Creative Rare",
        "NR",
        "BP Brush Rare",
        "SE Scenario-E",
        "QR",
        "XR Extreme Rare",
        "LR",
        "PR",
    ),
)

_DRAGON_BALL_SUPER = GameProfile(
    slug="dragon-ball-super",
    name="Dragon Ball Super Card Game",
    mark="DB",
    hue=60,
    number_example="BT17-020",
    aliases=("dragon ball super",),
    languages=("en", "ja", "fr", "it", "de", "es"),
    rarities=_rarities(
        "=Common",
        "=Uncommon",
        "=Rare",
        "=Super Rare",
        "=Starter Rare",
        "=Expansion Rare",
        "=Special Rare",
        "=Special Leader Rare",
        "=Secret Rare",
        "=God Rare",
        "=Promo",
    ),
    finishes=_FOIL,
    artworks=("Alternate Art",),
    traits=("color", "type", "era"),
    set_in_number=re.compile(r"((?:BT|EB|SD|TB|EX|DB|XD)\d{1,2})-\d+"),
)

_FUSION_WORLD = GameProfile(
    slug="dragon-ball-fusion-world",
    name="Dragon Ball Super: Fusion World",
    mark="FW",
    hue=300,
    number_example="FB01-139",
    aliases=("dragon ball super card game fusion world",),
    languages=ASIAN,
    rarities=_rarities(
        "C Common",
        "UC Uncommon",
        "R Rare",
        "SR Super Rare",
        "L Leader",
        "SCR Secret Rare",
        "PR Promo",
    ),
    finishes=_FOIL,
    artworks=("Alternate Art",),
    traits=("color", "type", "family"),
    set_in_number=re.compile(r"((?:FB|FS|SB)\d{2})-\d+"),
)

GAMES: tuple[GameProfile, ...] = (
    _ONE_PIECE,
    _POKEMON,
    # Four unrelated games, each with its own sets and numbers.
    _NARUTO_KAYOU,
    GameProfile(
        slug="naruto-ccg",
        name="Naruto CCG (Bandai)",
        mark="NC",
        hue=70,
        aliases=("naruto ccg",),
        rarities=_rarities("=Common", "=Uncommon", "=Rare", "=Super Rare", "=Secret Rare"),
        editions=_FIRST,
        finishes=_FOIL,
    ),
    GameProfile(
        slug="naruto-card-game",
        name="Naruto Card Game (Bandai, 2027)",
        mark="NT",
        hue=45,
        number_example="ST01-001",
        languages=ASIAN,
        set_in_number=re.compile(r"((?:NT|ST)\d{2})-\d+"),
    ),
    GameProfile(
        slug="naruto-mythos",
        name="Naruto Mythos",
        mark="NM",
        hue=15,
        languages=("en", "fr", "it", "es"),
        rarities=_rarities(
            "=Common",
            "=Uncommon",
            "=Rare",
            "=Rare Art",
            "=Special",
            "=Chibi",
            "=Shinobi",
            "=POP",
            "=Secret",
            "=Secret Variant",
            "=Legendary",
            "=Mythos",
        ),
        editions=("1st Edition", "2nd Edition"),
        finishes=("Normal", "Holographic"),
        artworks=("Full Art",),
    ),
    _DRAGON_BALL_SUPER,
    _FUSION_WORLD,
    GameProfile(
        slug="yugioh",
        name="Yu-Gi-Oh!",
        mark="YG",
        hue=330,
        number_example="LOB-001",
        aliases=("yugioh", "yu-gi-oh"),
        rarities=_rarities(
            "=Common",
            "=Rare",
            "=Super Rare",
            "=Ultra Rare",
            "=Secret Rare",
            "=Ultimate Rare",
            "=Ghost Rare",
            "=Starlight Rare",
            "=Quarter Century Secret Rare",
        ),
        editions=(*_FIRST, "Limited Edition"),
        card_size="small",
    ),
    GameProfile(
        slug="magic",
        name="Magic: The Gathering",
        mark="MG",
        hue=200,
        aliases=("magic",),
        rarities=_rarities("=Common", "=Uncommon", "=Rare", "=Mythic Rare"),
        finishes=("Normal", "Foil", "Etched Foil"),
        artworks=("Borderless", "Extended Art", "Showcase", "Retro Frame"),
    ),
    GameProfile(
        slug="lorcana",
        name="Disney Lorcana",
        mark="LO",
        hue=170,
        number_example="207/204",
        aliases=("lorcana",),
        languages=("en", "fr", "de", "it", "ja", "zh-Hans"),
        rarities=_rarities(
            "=Common",
            "=Uncommon",
            "=Rare",
            "=Super Rare",
            "=Legendary",
            "=Epic",
            "=Enchanted",
            "=Iconic",
            "=Promo",
        ),
        finishes=("Normal", "Cold Foil"),
        traits=("color", "type"),
    ),
)

BY_SLUG = {game.slug: game for game in GAMES}
