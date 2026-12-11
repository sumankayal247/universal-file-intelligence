import hashlib

import pytest

from datasets.generate import generate
from ufiproto.scan import find_duplicates, scan


def snapshot(root):
    return {
        str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*")
        if p.is_file()
    }


def test_repeatable(tmp_path):
    generate(tmp_path / "one", 200)
    generate(tmp_path / "two", 200)
    assert snapshot(tmp_path / "one") == snapshot(tmp_path / "two")


def test_count_and_duplicates(tmp_path):
    written = generate(tmp_path / "data", 1000)
    result = scan(tmp_path / "data")
    assert len(result.files) == 1000
    assert written == sum(f.size for f in result.files)
    assert len(find_duplicates(result.files, result.errors)) >= 50


def test_refuses_non_empty(tmp_path):
    (tmp_path / "keep").write_text("mine")
    with pytest.raises(FileExistsError):
        generate(tmp_path, 10)
    assert [p.name for p in tmp_path.iterdir()] == ["keep"]
