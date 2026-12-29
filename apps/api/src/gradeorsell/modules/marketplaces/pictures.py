"""Product pictures at a source. The browser loads them from there, and we keep only the address.

The web application allows pictures from this place alone: see apps/web/src/proxy.ts.
"""

PLACE = "https://tcgplayer-cdn.tcgplayer.com/product/"
_SMALL, _LARGE = "_200w.jpg", "_in_1000x1000.jpg"


def picture_address(address: object) -> str:
    """What a source wrote, if it is a picture that browsers may load. Else nothing."""
    is_known = isinstance(address, str) and address.startswith(PLACE)
    return str(address) if is_known else ""


def larger(address: str) -> str:
    """The same picture for the page of one card. Unchanged where we know no larger one."""
    return address.removesuffix(_SMALL) + _LARGE if address.endswith(_SMALL) else address
