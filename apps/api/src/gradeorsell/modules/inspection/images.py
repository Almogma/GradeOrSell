"""Check an uploaded photo before anything is stored. No database, no storage."""

import warnings
from dataclasses import dataclass
from io import BytesIO

from PIL import Image

from gradeorsell.core.errors import AppError

MAX_BYTES = 8 * 1024 * 1024
MAX_PIXELS = 13_000_000
MIN_SIDE = 200


class UnusablePhotoError(AppError):
    status = 422
    code = "unusable_photo"
    message = "The file is not a JPEG photo within the size limits."


@dataclass(frozen=True)
class CleanPhoto:
    content: bytes
    width: int
    height: int


def clean_photo(content: bytes) -> CleanPhoto:
    """Decode fully, then write the picture alone.

    Phones store the place and time of a photo inside the file. Writing only the pixels
    drops that, and anything else that was hidden in it.
    """
    if len(content) > MAX_BYTES:
        raise UnusablePhotoError
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(content), formats=["JPEG"]) as image:
                width, height = image.size
                # Checked before decoding, so a tiny file cannot expand to fill the memory.
                if width * height > MAX_PIXELS or min(width, height) < MIN_SIDE:
                    raise UnusablePhotoError
                if image.mode != "RGB":
                    raise UnusablePhotoError
                image.load()
                clean = BytesIO()
                # "keep" reuses the photo's own compression, so detail is not lost again.
                image.save(clean, "JPEG", quality="keep", exif=b"", icc_profile=None, comment=b"")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombWarning) as error:
        raise UnusablePhotoError from error
    return CleanPhoto(clean.getvalue(), width, height)


def thumbnail(content: bytes, long_side: int = 480) -> bytes:
    """A small copy for lists. The original is several megabytes."""
    with Image.open(BytesIO(content), formats=["JPEG"]) as image:
        # Lets the decoder skip detail that the small copy cannot show.
        image.draft("RGB", (long_side, long_side))
        image.thumbnail((long_side, long_side))
        small = BytesIO()
        image.save(small, "JPEG", quality=80)
    return small.getvalue()
