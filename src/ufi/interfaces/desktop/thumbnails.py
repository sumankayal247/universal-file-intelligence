"""Small previews of pictures, decoded with the same limits as picture comparison.

Qt's own image readers are never given file contents (see docs/validation/06).
"""

from pathlib import Path

from ufi.infrastructure.hashing import images

SIDE = 64


def thumbnail(path: Path) -> tuple[bytes, int, int] | None:
    """(RGBA bytes, width, height), or None if it cannot be shown."""
    try:
        from PIL import Image, ImageOps

        with open(path, "rb") as handle, Image.open(handle, formats=images.FORMATS) as image:
            if image.width * image.height > images.MAX_OTHER_PIXELS:
                return None
            image.draft("RGB", (SIDE * 2, SIDE * 2))
            picture = ImageOps.exif_transpose(image).convert("RGBA")
            picture.thumbnail((SIDE, SIDE))
            return picture.tobytes(), picture.width, picture.height
    except Exception:  # decoders raise many kinds of error on bad files
        return None
