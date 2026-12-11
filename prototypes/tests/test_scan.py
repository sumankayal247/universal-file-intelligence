import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from ufiproto.scan import find_duplicates, safe_name, scan


def names(result):
    return sorted(os.path.basename(f.path) for f in result.files)


def test_duplicates_grouped(tmp_path):
    for name, text in [("a", "same"), ("b", "same"), ("c", "diff")]:
        (tmp_path / name).write_text(text)
    result = scan(tmp_path)
    groups = find_duplicates(result.files, result.errors)
    assert [[os.path.basename(p) for p in g] for g in groups] == [["a", "b"]]


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read anything")
def test_unreadable_dir_is_reported(tmp_path):
    (tmp_path / "ok").write_text("x")
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0)
    try:
        result = scan(tmp_path)
    finally:
        locked.chmod(0o700)
    assert names(result) == ["ok"]
    assert [p for p, _ in result.errors] == [str(locked)]


def test_links_and_pipes_ignored(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (tmp_path / "outside").write_text("secret")
    (root / "real").write_text("x")
    (root / "loop").symlink_to(root)
    (root / "out").symlink_to(tmp_path / "outside")
    os.mkfifo(root / "pipe")
    assert names(scan(root)) == ["real"]


def test_non_utf8_name(tmp_path):
    with open(os.path.join(os.fsencode(tmp_path), b"bad\xff"), "wb") as f:
        f.write(b"x")
    shown = safe_name(scan(tmp_path).files[0].path)
    json.dumps(shown).encode("utf-8")
    assert "\\xff" in shown


def test_core_imports_no_gui():
    code = "import sys, ufiproto.scan; print([m for m in sys.modules if m.startswith('PySide6')])"
    core = Path(__file__).parents[1] / "core"
    out = subprocess.run([sys.executable, "-c", code], cwd=core, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read anything")
def test_unreadable_file_is_reported_once(tmp_path):
    (tmp_path / "locked").write_text("same")
    (tmp_path / "twin").write_text("same")
    (tmp_path / "alone").write_text("a longer, unique size")
    for name in ("locked", "alone"):
        (tmp_path / name).chmod(0)
    result = scan(tmp_path)
    assert names(result) == ["alone", "locked", "twin"]
    assert find_duplicates(result.files, result.errors) == []
    assert sorted(os.path.basename(p) for p, _ in result.errors) == ["alone", "locked"]


def test_display_names_stay_distinct(tmp_path):
    raw = os.fsdecode(b"x\xff")
    typed = "x\\xff"
    assert safe_name(raw) != safe_name(typed)
