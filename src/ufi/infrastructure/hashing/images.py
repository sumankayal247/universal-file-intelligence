"""Perceptual hash of pictures (difference hash). Needs the optional Pillow."""

from typing import BinaryIO

ALGORITHM = "dhash-1"
MAX_PIXELS = 50_000_000  # JPEG
MAX_OTHER_PIXELS = 25_000_000
FORMATS = ("PNG", "JPEG", "GIF", "BMP", "WEBP", "TIFF")
EXTENSIONS = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff")


def available() -> bool:
    try:
        import PIL.Image  # noqa: F401
    except ImportError:
        return False
    return True


# How to turn a picture that its EXIF data says is stored rotated or mirrored.
_ORIENTATIONS = {
    2: "FLIP_LEFT_RIGHT",
    3: "ROTATE_180",
    4: "FLIP_TOP_BOTTOM",
    5: "TRANSPOSE",
    6: "ROTATE_270",
    7: "TRANSVERSE",
    8: "ROTATE_90",
}


def _dhash(handle: BinaryIO) -> str:
    """64 bits: whether each pixel of a 9x8 thumbnail is darker than its neighbour."""
    from PIL import Image

    handle.seek(0)
    try:
        # Pictures are untrusted input: common formats only, and refuse huge ones early.
        with Image.open(handle, formats=FORMATS) as image:
            # JPEG can be decoded at reduced size; the others need the whole picture in memory.
            limit = MAX_PIXELS if image.format == "JPEG" else MAX_OTHER_PIXELS
            if image.width * image.height > limit:
                raise OSError("picture is too large to compare")
            turn = _ORIENTATIONS.get(image.getexif().get(0x0112, 1))
            image.draft("L", (64, 64))
            # Shrink first, then turn: far less memory than turning the full picture.
            square = image.convert("L").resize((64, 64))
            if turn:
                square = square.transpose(getattr(Image.Transpose, turn))
            small = square.resize((9, 8))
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


# Every way of flipping at most two of 16 bits.
_NEAR = [0] + [1 << a for a in range(16)] + [1 << a | 1 << b for a in range(16) for b in range(a)]


class HashIndex:
    """Finds 64-bit hashes at most 10 bits apart without comparing every pair.

    Multi-index hashing: if two hashes differ in at most 10 bits, at least one of their
    four 16-bit quarters differs in at most 2.
    """

    def __init__(self) -> None:
        self._values: dict[int, int] = {}
        self._quarters: list[dict[int, list[int]]] = [{} for _ in range(4)]

    def add(self, value: int, item: int) -> None:
        self._values[item] = value
        for number, table in enumerate(self._quarters):
            table.setdefault(value >> 16 * number & 0xFFFF, []).append(item)

    def within(self, value: int, limit: int) -> list[tuple[int, int]]:
        """(item, distance) for everything at most limit (up to 10) bits away."""
        assert limit <= 10
        candidates: set[int] = set()
        for number, table in enumerate(self._quarters):
            quarter = value >> 16 * number & 0xFFFF
            for change in _NEAR:
                bucket = table.get(quarter ^ change)
                if bucket:
                    candidates.update(bucket)
        return [
            (item, distance)
            for item in candidates
            if (distance := (self._values[item] ^ value).bit_count()) <= limit
        ]
