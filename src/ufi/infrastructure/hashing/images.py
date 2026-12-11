"""Perceptual hash of pictures (difference hash). Needs the optional Pillow."""

from typing import BinaryIO

ALGORITHM = "dhash-1"
MAX_PIXELS = 50_000_000
FORMATS = ("PNG", "JPEG", "GIF", "BMP", "WEBP", "TIFF")
EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff")


def available() -> bool:
    try:
        import PIL.Image  # noqa: F401
    except ImportError:
        return False
    return True


def _dhash(handle: BinaryIO) -> str:
    """64 bits: whether each pixel of a 9x8 thumbnail is darker than its neighbour."""
    from PIL import Image, ImageOps

    handle.seek(0)
    try:
        # Pictures are untrusted input: common formats only, and refuse huge ones early.
        with Image.open(handle, formats=FORMATS) as image:
            if image.width * image.height > MAX_PIXELS:
                raise OSError("picture is too large to compare")
            image.draft("L", (64, 64))
            small = ImageOps.exif_transpose(image).convert("L").resize((9, 8))
    except Exception as error:  # decoders raise many kinds of error on bad files
        raise OSError(f"not a readable picture: {error}") from None
    pixels = small.tobytes()
    bits = 0
    for row in range(8):
        for column in range(8):
            bits = bits << 1 | (pixels[row * 9 + column] < pixels[row * 9 + column + 1])
    return f"{bits:016x}"


def compute(handle: BinaryIO) -> str:
    return _dhash(handle)


class HashTree:
    """A BK-tree: finds hashes within a few differing bits without comparing every pair."""

    def __init__(self) -> None:
        self._root: tuple[int, list[int], dict] | None = None  # type: ignore[type-arg]

    def add(self, value: int, item: int) -> None:
        if self._root is None:
            self._root = (value, [item], {})
            return
        node = self._root
        while True:
            distance = (node[0] ^ value).bit_count()
            if distance == 0:
                node[1].append(item)
                return
            child = node[2].get(distance)
            if child is None:
                node[2][distance] = (value, [item], {})
                return
            node = child

    def within(self, value: int, limit: int) -> list[tuple[int, int]]:
        """(item, distance) for everything at most limit bits away."""
        found: list[tuple[int, int]] = []
        pending = [self._root] if self._root else []
        while pending:
            node = pending.pop()
            distance = (node[0] ^ value).bit_count()
            if distance <= limit:
                found.extend((item, distance) for item in node[1])
            pending.extend(
                child
                for step, child in node[2].items()
                if distance - limit <= step <= distance + limit
            )
        return found
