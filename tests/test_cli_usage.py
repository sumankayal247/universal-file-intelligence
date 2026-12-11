import os
import subprocess
import sys

import pytest

from ufi.app import cli
from ufi.app.usage_commands import human


@pytest.mark.parametrize(
    "size, text",
    [(0, "0 B"), (999, "999 B"), (1000, "1.0 kB"), (1_500_000, "1.5 MB"), (2 * 10**12, "2.0 TB")],
)
def test_human_sizes(size, text):
    assert human(size) == text


@pytest.fixture
def root(tmp_path, capsys):
    base = tmp_path / "root"
    (base / "Videos").mkdir(parents=True)
    (base / "Videos" / "film.mp4").write_bytes(b"x" * 3000)
    (base / "note.txt").write_bytes(b"x" * 1000)
    assert cli.main(["scan", str(base)]) == 0
    capsys.readouterr()
    return base


def output(capsys, *arguments):
    assert cli.main(["usage", *map(str, arguments)]) == 0
    return capsys.readouterr().out


def test_roots(root, capsys):
    out = output(capsys)
    assert os.path.realpath(root) in out and "4.0 kB" in out and "free" in out


def test_drill_down(root, capsys):
    out = output(capsys, root)
    assert out.index("Videos") < out.index("note.txt")
    assert "75%" in out and "3.0 kB" in out and "scanned" in out and "incomplete" not in out
    assert "film.mp4" in output(capsys, root / "Videos")


def test_smaller_items(root, capsys):
    assert "1 smaller item" in output(capsys, root, "--limit", "1")
    assert "1 more item" in output(capsys, root, "--limit", "1", "--sort", "name")


def test_largest_types_old_and_growth(root, capsys):
    assert output(capsys, root, "--largest").index("film.mp4") > 0
    assert "note.txt" not in output(capsys, root, "--largest", "--category", "Video")
    types = output(capsys, root, "--types")
    assert "by file extension" in types and "Video" in types and ".txt" in types
    old = output(capsys, root, "--old", "30")
    assert "0 files" in old and "safe to delete" not in old.lower()
    (root / "more.mp4").write_bytes(b"x" * 500)
    assert cli.main(["scan", str(root)]) == 0
    capsys.readouterr()
    growth = output(capsys, root / "Videos", "--growth")
    assert f"for {os.path.realpath(root)}" in growth
    assert "4.5 kB" in growth and "Video +500 B" in growth


@pytest.mark.parametrize(
    "arguments, code",
    [
        (["usage", "/definitely/not/scanned"], "not_scanned"),
        (["usage", "--largest"], "usage_error"),
        (["usage", ".", "--old", "-1"], "usage_error"),
        (["usage", ".", "--limit", "0"], "usage_error"),
        (["usage", ".", "--category", "Nonsense"], "usage_error"),
        (["usage", ".", "--old", "99999999"], "usage_error"),
        (["usage", ".", "--limit", str(2**70)], "usage_error"),
    ],
)
def test_errors(capsys, arguments, code):
    assert cli.main(arguments) == 1
    assert capsys.readouterr().err.startswith(f"error[{code}]:")


def test_empty(capsys):
    assert "nothing scanned yet" in output(capsys)


@pytest.mark.skipif(os.name != "posix", reason="POSIX names")
def test_undecodable_names_print(tmp_path):
    base = tmp_path / "odd"
    base.mkdir()
    with open(os.path.join(os.fsencode(base), b"bad\xff"), "wb") as handle:
        handle.write(b"x")
    for arguments in (["scan", str(base)], ["usage", str(base)], ["usage", str(base), "--largest"]):
        result = subprocess.run(
            [sys.executable, "-m", "ufi", *arguments], capture_output=True, timeout=60
        )
        assert result.returncode == 0, result.stderr
