"""Write a repeatable test dataset. Usage: generate.py DEST COUNT"""
import random
import sys
from pathlib import Path

PER_FOLDER = 100
COPY_SHARE = 0.1


def generate(dest: Path, count: int, seed: int = 1) -> int:
    """Create count files under an empty dest and return the bytes written."""
    dest = Path(dest)
    if dest.exists() and any(dest.iterdir()):
        raise FileExistsError(f"{dest} is not empty")
    rng = random.Random(seed)
    originals: list[bytes] = []
    written = 0
    for index in range(count):
        folder = dest / f"d{index // PER_FOLDER:05d}"
        folder.mkdir(parents=True, exist_ok=True)
        if originals and rng.random() < COPY_SHARE:
            data = rng.choice(originals)
        else:
            data = rng.randbytes(rng.randint(100, 8000))
            if len(originals) < 1000:
                originals.append(data)
        (folder / f"f{index:07d}.bin").write_bytes(data)
        written += len(data)
    return written


if __name__ == "__main__":
    print(generate(Path(sys.argv[1]), int(sys.argv[2])))
