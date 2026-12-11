import os

import pytest

from ufi.app import cli
from ufi.infrastructure.hashing import images


@pytest.fixture
def root(tmp_path, capsys):
    base = tmp_path / "root"
    base.mkdir()
    for name in ("one", "two"):
        (base / name).write_bytes(b"x" * 2000)
    (base / "three").write_bytes(b"y" * 10)
    (base / "four").write_bytes(b"y" * 10)
    for path in base.iterdir():
        os.utime(path, (1_600_000_000, 1_600_000_000))
    assert cli.main(["scan", str(base)]) == 0
    capsys.readouterr()
    return base


def output(capsys, *arguments):
    assert cli.main(["duplicates", *map(str, arguments)]) == 0
    return capsys.readouterr().out


def test_groups(root, capsys):
    out = output(capsys)
    assert "2 groups" in out and "2.0 kB" in out
    assert out.index(os.sep + "one") < out.index(os.sep + "three")
    assert "oldest" in out and "check before removing" in out.lower()
    assert "safe to delete" not in out.lower()


def test_scope_limit_and_minimum(root, capsys):
    assert "1 more group" in output(capsys, root, "--limit", "1")
    assert "1 groups" not in output(capsys, "--min-size", "100")
    assert "1 group," in output(capsys, "--min-size", "100")


def test_nothing_scanned_below(tmp_path, capsys):
    assert cli.main(["duplicates", str(tmp_path / "elsewhere")]) == 1
    assert capsys.readouterr().err.startswith("error[not_scanned]:")


def test_bad_values(capsys):
    for arguments in (["--limit", "0"], ["--min-size", "-1"]):
        assert cli.main(["duplicates", *arguments]) == 1
        assert capsys.readouterr().err.startswith("error[usage_error]:")


def test_similar_images_without_pillow(root, capsys, monkeypatch):
    monkeypatch.setattr(images, "available", lambda: False)
    assert cli.main(["duplicates", "--similar-images"]) == 1
    assert capsys.readouterr().err.startswith("error[images_missing]:")


def test_similar_images(tmp_path, capsys):
    image = pytest.importorskip("PIL.Image")
    base = tmp_path / "pics"
    base.mkdir()
    gradient = image.new("L", (64, 64))
    gradient.putdata([(x * y) % 256 for y in range(64) for x in range(64)])
    gradient.save(base / "a.png")
    gradient.resize((200, 200)).save(base / "b.png")
    assert cli.main(["scan", str(base)]) == 0
    capsys.readouterr()
    out = output(capsys, "--similar-images")
    assert "look alike" in out and "not identical" in out
