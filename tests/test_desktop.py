"""The window, driven without a screen."""

import os
import sys
import time
from pathlib import Path

import pytest

if sys.platform != "linux":
    pytest.skip("Linux only for now", allow_module_level=True)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)

from PySide6.QtCore import Qt  # noqa: E402

from ufi.app.bootstrap import start  # noqa: E402
from ufi.interfaces.desktop import create  # noqa: E402
from ufi.interfaces.desktop.dialogs import Sheet  # noqa: E402
from ufi.interfaces.desktop.widgets import squarify  # noqa: E402
from ufi.platform import get_paths  # noqa: E402


@pytest.fixture
def folder(tmp_path):
    base = tmp_path / "files"
    (base / "Downloads").mkdir(parents=True)
    (base / "Downloads" / "setup.deb").write_bytes(b"x" * 5000)
    (base / "Downloads" / "copy.deb").write_bytes(b"x" * 5000)
    (base / "note <b>bold.txt").write_text("remember the milk")
    old = 10**9
    os.utime(base / "Downloads" / "setup.deb", (old, old))
    return base


@pytest.fixture
def window():
    home = Path.home()
    context = start(get_paths(home=home), home)
    app, win = create(context)
    win.show()
    yield win
    win.close()
    context.close()


def settle(win):
    from PySide6.QtWidgets import QApplication

    deadline = time.monotonic() + 20
    quiet = 0
    while quiet < 5:
        QApplication.processEvents()
        time.sleep(0.01)
        quiet = 0 if win.tasks.busy else quiet + 1
        assert time.monotonic() < deadline, "the window stayed busy"


def sheet(win):
    settle(win)
    [found] = [s for s in win.findChildren(Sheet) if s.isVisible()]
    return found


def scan(win, folder):
    win.scan(folder)
    settle(win)
    assert win.root is not None


def test_every_screen_opens_empty_and_full(window, folder):
    settle(window)
    for key in window.pages:
        window.go(key)
        settle(window)
    scan(window, folder)
    for key in window.pages:
        window.go(key)
        settle(window)


def test_cancel_moves_nothing_then_move_and_undo(window, folder):
    scan(window, folder)
    target = folder / "Downloads" / "setup.deb"
    window.move_to_bin([target])
    sheet(window).no.click()
    settle(window)
    assert target.exists()

    window.move_to_bin([target])
    sheet(window).yes.click()
    settle(window)
    assert not target.exists()
    assert window.toaster.isVisible()
    window.toaster._act()  # Undo
    settle(window)
    assert target.exists()


def test_duplicates_always_keep_one(window, folder):
    scan(window, folder)
    window.go("duplicates")
    page = window.pages["duplicates"]
    page.search()
    settle(window)
    assert page.files.topLevelItemCount() == 1 and page.files.ticked() == []
    page.files.tick_all(True)
    page._bin()
    settle(window)
    assert not [s for s in window.findChildren(Sheet) if s.isVisible()]
    assert "at least one copy" in window.toaster._text.text()

    page._tick_extras()
    assert len(page.files.ticked()) == 1
    page._bin()
    sheet(window).yes.click()
    settle(window)
    left = list((folder / "Downloads").iterdir())
    assert [p.name for p in left] == ["setup.deb"], "the oldest copy is the one kept"
    assert page.files.topLevelItemCount() == 0


def test_search_and_names_are_not_read_as_markup(window, folder):
    scan(window, folder)
    window.go("search")
    page = window.pages["search"]
    page.box.setText("bold")
    page.search()
    settle(window)
    item = page.files.topLevelItem(0)
    assert "<b>bold" in item.text(0)


def test_organize_from_the_window(window, folder):
    scan(window, folder)
    window.go("organize")
    settle(window)
    page = window.pages["organize"]
    page._apply()
    sheet(window).yes.click()
    settle(window)
    assert (folder / "Downloads" / "Programs" / "setup.deb").exists()
    window.go("history")
    settle(window)


def test_an_assistant_request_waits_for_the_person(window, folder):
    scan(window, folder)
    from ufi.app import services

    services.actions(window.context).plan_trash(
        [folder / "Downloads" / "copy.deb"], "old", source="assistant"
    )
    window._count_proposals()
    settle(window)
    assert window.nav["history"].badge == 1
    assert (folder / "Downloads" / "copy.deb").exists()


def test_themes_and_saved_choices(window):
    for choice in ("light", "dark", "system"):
        window.set_theme(choice)
        assert window.context.config.theme == choice
    window.save("agent_access", "read")
    assert window.context.config.agent_access == "read"


def test_escape_means_no(window):
    answered = []
    box = window.ask("?", "?", [], "Yes", lambda: answered.append(True))
    from PySide6.QtTest import QTest

    QTest.keyClick(box, Qt.Key.Key_Escape)
    assert answered == [] and not box.isVisible()


def test_map_boxes_fill_the_space_in_proportion():
    from PySide6.QtCore import QRectF

    values = [6.0, 6, 4, 3, 2, 2, 1, 0]
    boxes = squarify(values, QRectF(0, 0, 600, 400))
    area = [b.width() * b.height() for b in boxes]
    assert sum(area) == pytest.approx(600 * 400)
    for value, got in zip(values, area, strict=True):
        assert got == pytest.approx(value / sum(values) * 600 * 400)
    assert squarify([], QRectF(0, 0, 10, 10)) == []


def test_ticking_look_alike_later_keeps_the_protection(window, folder):
    scan(window, folder)
    window.go("duplicates")
    page = window.pages["duplicates"]
    page.search()
    settle(window)
    page.pictures.setChecked(True)  # after the exact results are on screen
    page._tick_extras()
    page._bin()
    sheet(window).yes.click()
    settle(window)
    from ufi.app import services

    actions = services.actions(window.context)
    [item] = actions.items(actions.history()[0].id)
    assert item.keep is not None


def test_the_approval_list_shows_every_file(window):
    from PySide6.QtWidgets import QPlainTextEdit

    lines = [f"file {n}" for n in range(500)]
    box = window.ask("?", "?", lines, "Yes", lambda: None)
    assert box.findChild(QPlainTextEdit).toPlainText().splitlines() == lines
    box.cancel()


def test_the_window_opens_while_a_change_is_running(window):
    from ufi.app import services
    from ufi.platform.locks import file_lock

    locks = window.context.paths.data_dir / "locks"
    locks.mkdir(exist_ok=True)
    with file_lock(locks / "actions.lock"):
        services.actions(window.context).recover()
