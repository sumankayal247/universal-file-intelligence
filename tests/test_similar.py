import os

import pytest

from ufi.application.duplicates import Duplicates
from ufi.application.scanner import Scanner
from ufi.infrastructure.database import open_database
from ufi.infrastructure.hashing import images

Image = pytest.importorskip("PIL.Image")


@pytest.fixture
def db(tmp_path):
    database = open_database(tmp_path / "ufi.db")
    yield database
    database.close()


def picture(seed):
    image = Image.new("L", (90, 80))
    image.putdata(
        [((x // 10 + 1) * (y // 10 + 3) * seed * 37) % 256 for y in range(80) for x in range(90)]
    )
    return image.convert("RGB")


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "pictures"
    base.mkdir()
    picture(1).save(base / "original.png")
    picture(1).resize((450, 400)).save(base / "bigger.jpg", quality=80)
    picture(5).save(base / "different.png")
    Image.new("RGB", (50, 50), "white").save(base / "blank.png")
    Image.new("RGB", (80, 80), "black").save(base / "blank2.png")
    (base / "broken.jpg").write_bytes(b"\xff\xd8 not really a picture")
    (base / "notes.txt").write_text("hello")
    for path in base.iterdir():
        os.utime(path, (1_600_000_000, 1_600_000_000))
    return base


def find(db, tmp_path, root):
    scanner = Scanner(db, tmp_path / "locks")
    scanner.run(scanner.start(root))
    return Duplicates(db).similar_images()


def test_resized_copies_are_grouped_with_confidence(db, tmp_path, root):
    report = find(db, tmp_path, root)
    assert [sorted(f.path.name for f in g.files) for g in report.groups] == [
        ["bigger.jpg", "original.png"]
    ]
    assert report.groups[0].confidence in ("very likely", "possibly")
    assert [p.name for p, _ in report.errors] == ["broken.jpg"]


def test_second_run_uses_saved_hashes(db, tmp_path, root, monkeypatch):
    first = find(db, tmp_path, root)
    real = images._dhash
    calls = []
    monkeypatch.setattr(images, "_dhash", lambda handle: calls.append(1) or real(handle))
    second = Duplicates(db).similar_images()
    assert len(second.groups) == len(first.groups) and len(calls) == 1  # only the broken one


def test_oversized_pictures_are_refused(db, tmp_path, root, monkeypatch):
    monkeypatch.setattr(images, "MAX_PIXELS", 100)
    monkeypatch.setattr(images, "MAX_OTHER_PIXELS", 100)
    report = find(db, tmp_path, root)
    assert report.groups == [] and len(report.errors) >= 5


def test_index_finds_every_close_hash():
    import random

    rng = random.Random(1)
    values = [rng.getrandbits(64) for _ in range(2000)]
    values += [values[0] ^ 0b111, values[1] ^ (1 << 63)]
    # Ten differing bits spread as evenly as possible over the whole hash.
    values.append(values[2] ^ sum(1 << bit for bit in (0, 6, 12, 18, 24, 30, 36, 42, 48, 54)))
    tree = images.HashIndex()
    for index, value in enumerate(values):
        tree.add(value, index)
    for probe in values[:20] + values[-3:]:
        expected = sorted(i for i, v in enumerate(values) if (v ^ probe).bit_count() <= 10)
        assert sorted(i for i, _ in tree.within(probe, 10)) == expected


def test_a_rotated_photo_with_exif_matches(db, tmp_path):
    base = tmp_path / "camera"
    base.mkdir()
    upright = picture(1).resize((120, 80))
    upright.save(base / "upright.jpg", quality=95)
    exif = Image.Exif()
    exif[0x0112] = 6  # "rotate a quarter turn to the right to view"
    upright.transpose(Image.Transpose.ROTATE_90).save(base / "turned.jpg", quality=95, exif=exif)
    report = find(db, tmp_path, base)
    assert len(report.groups) == 1 and report.groups[0].confidence == "very likely"


def test_comparing_can_be_stopped(db, tmp_path, root):
    find(db, tmp_path, root)
    calls = []
    report = Duplicates(db).similar_images(should_stop=lambda: calls.append(1) or True)
    assert not report.complete and report.groups == []
