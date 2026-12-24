import os
import sys
from datetime import datetime
from pathlib import Path

import pytest

from ufi.app import cli, services
from ufi.app.bootstrap import start
from ufi.application.extraction import Extraction
from ufi.application.insights import insights
from ufi.application.search import Search, parse
from ufi.platform import get_paths

NOW = datetime(2026, 6, 1)
linux_only = pytest.mark.skipif(sys.platform != "linux", reason="Linux only for now")


def test_the_example_from_the_design():
    query = parse("Find videos larger than 500 MB modified before 2022 in Downloads", NOW)
    assert query.kind == "Video" and query.larger_than == 500_000_000
    assert query.before_ns == int(datetime(2022, 1, 1).timestamp()) * 10**9
    assert query.folder == "Downloads" and query.words == []
    assert "larger than 500 MB" in query.understood


@pytest.mark.parametrize(
    "text, expected",
    [
        ("big photos", {"kind": "Images", "larger_than": 100_000_000}),
        ("pdf files under 2mb", {"extension": ".pdf", "smaller_than": 2_000_000}),
        ("*.iso", {"extension": ".iso"}),
        ("photos in 2023", {"kind": "Images", "folder": None, "words": []}),
        ("duplicate music", {"duplicates": True, "kind": "Audio"}),
        ('"tax return"', {"words": ["tax return"]}),
        ("", {}),
    ],
)
def test_parsing(text, expected):
    query = parse(text, NOW)
    for key, value in expected.items():
        assert getattr(query, key) == value, key


@pytest.fixture
def context():
    home = Path.home()
    context = start(get_paths(home=home), home)
    yield context
    context.close()


@pytest.fixture
def folder(tmp_path, context):
    base = tmp_path / "s"
    (base / "Downloads").mkdir(parents=True)
    (base / "Downloads" / "Setup_1.0.deb").write_bytes(b"x" * 2000)
    (base / "Downloads" / "Holiday.MP4").write_bytes(b"x" * 9000)
    (base / "Downloads" / "empty.log").write_bytes(b"")
    (base / "notes.txt").write_text("The quarterly budget for the garden")
    (base / "100%_sure.txt").write_text("nothing")
    for name in ("Downloads/Setup_1.0.deb", "Downloads/Holiday.MP4"):
        os.utime(base / name, (10**9, 10**9))  # 2001
    worker = services.scanner(context)
    worker.run(worker.start(base))
    Extraction(context.db).run(base)
    return base


def names(context, text):
    return [hit.name for hit in Search(context.db).run(parse(text))]


@linux_only
def test_names_contents_and_filters(context, folder):
    assert names(context, "videos") == ["Holiday.MP4"]
    assert names(context, "holiday before 2010") == ["Holiday.MP4"]
    [hit] = Search(context.db).run(parse("budget"))
    assert hit.matched == "content" and "budget" in hit.snippet
    assert names(context, "quart") == ["notes.txt"]
    assert names(context, "in Downloads larger than 5 kb") == ["Holiday.MP4"]


def test_special_characters_are_just_text(context, folder):
    assert names(context, "100%_sure") == ["100%_sure.txt"]
    assert names(context, "%") == ["100%_sure.txt"]
    for hostile in ('" OR 1=1', "NEAR(a b)", "*", "'; DROP TABLE entries; --"):
        names(context, hostile)


def test_text_index_follows_changes(context, folder):
    (folder / "notes.txt").write_text("now about bicycles")
    worker = services.scanner(context)
    worker.run(worker.start(folder))
    Extraction(context.db).run(folder)
    assert names(context, "budget") == []
    assert names(context, "bicycles") == ["notes.txt"]


@linux_only
def test_insights(context, folder):
    found = {i.key: i for i in insights(context.db)}
    assert [f.name for f in found["installers"].files] == ["Setup_1.0.deb"]
    assert found["downloads"].count == 2
    assert [f.name for f in found["empty"].files] == ["empty.log"]
    assert "large" not in found
    assert all("safe to delete" not in i.reason.lower() for i in found.values())


@linux_only
def test_commands(context, folder, capsys):
    assert cli.main(["search", "videos"]) == 0
    assert "Holiday.MP4" in capsys.readouterr().out
    assert cli.main(["trash", str(folder / "notes.txt")]) == 0
    assert "nothing moved yet" in capsys.readouterr().out
    assert (folder / "notes.txt").exists()
    assert cli.main(["apply", "1"]) == 0 and not (folder / "notes.txt").exists()
    assert cli.main(["history"]) == 0
    assert "done" in capsys.readouterr().out
    assert cli.main(["undo", "1"]) == 0 and (folder / "notes.txt").exists()
