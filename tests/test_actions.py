"""Moving files must never lose one."""

import os
import shutil
import sys
import time
from pathlib import Path

import pytest

from ufi.app import services
from ufi.app.bootstrap import start
from ufi.application import organize
from ufi.domain.errors import ActionError
from ufi.platform import get_paths

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux only for now")


@pytest.fixture
def context():
    home = Path.home()
    context = start(get_paths(home=home), home)
    yield context
    context.close()


@pytest.fixture
def folder(tmp_path, context):
    base = tmp_path / "files"
    (base / "sub").mkdir(parents=True)
    (base / "a.txt").write_text("same content")
    (base / "sub" / "b.txt").write_text("same content")
    (base / "photo.jpg").write_bytes(b"\xff\xd8 picture")
    scan(context, base)
    return base


def scan(context, base):
    worker = services.scanner(context)
    worker.run(worker.start(base))


def apply(actions, plan):
    assert plan.action is not None
    return actions.apply(plan.action.id)


def test_to_the_bin_and_back(context, folder):
    actions = services.actions(context)
    plan = actions.plan_trash([folder / "a.txt"], "tidy")
    assert (folder / "a.txt").exists(), "a plan moves nothing"
    done = apply(actions, plan)
    assert done.status == "done" and not (folder / "a.txt").exists()
    [item] = actions.items(done.id)
    assert item.target.read_text() == "same content"
    record = item.target.parent.parent / "info" / (item.target.name + ".trashinfo")
    assert f"Path={folder}/a.txt" in record.read_text()

    assert actions.undo(done.id).status == "undone"
    assert (folder / "a.txt").read_text() == "same content"
    assert not record.exists()


def test_two_files_with_one_name_both_survive_in_the_bin(context, folder):
    (folder / "sub" / "a.txt").write_text("another")
    scan(context, folder)
    actions = services.actions(context)
    done = apply(actions, actions.plan_trash([folder / "a.txt", folder / "sub" / "a.txt"], "t"))
    targets = [item.target for item in actions.items(done.id)]
    assert len(set(targets)) == 2
    assert sorted(t.read_text() for t in targets) == ["another", "same content"]
    assert actions.undo(done.id).status == "undone"


def test_undo_never_overwrites(context, folder):
    actions = services.actions(context)
    done = apply(actions, actions.plan_trash([folder / "a.txt"], "t"))
    (folder / "a.txt").write_text("new work")
    assert actions.undo(done.id).status == "partial"
    assert (folder / "a.txt").read_text() == "new work"
    assert "already there" in actions.items(done.id)[0].error


def test_a_file_changed_after_review_stays(context, folder):
    actions = services.actions(context)
    plan = actions.plan_trash([folder / "a.txt"], "t")
    (folder / "a.txt").write_text("edited since the preview")
    assert apply(actions, plan).status == "failed"
    assert (folder / "a.txt").read_text() == "edited since the preview"


def test_the_last_identical_copy_is_protected(context, folder):
    a, b = folder / "a.txt", folder / "sub" / "b.txt"
    actions = services.actions(context)
    both = actions.plan_trash([a, b], "t", keep={a: b, b: a})
    assert both.action is None and len(both.refused) == 2

    plan = actions.plan_trash([a], "t", keep={a: b})
    b.write_text("SAME CONTENT")  # no longer identical
    assert apply(actions, plan).status == "failed" and a.exists()


def test_a_kept_copy_that_vanished_stops_the_move(context, folder):
    a, b = folder / "a.txt", folder / "sub" / "b.txt"
    actions = services.actions(context)
    plan = actions.plan_trash([a], "t", keep={a: b})
    b.unlink()
    assert apply(actions, plan).status == "failed" and a.exists()


def test_links_hidden_folders_and_strangers_are_refused(context, folder, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_text("not scanned")
    (folder / "link.txt").symlink_to(outside)
    (folder / ".config").mkdir()
    (folder / ".config" / "app.ini").write_text("x")
    os.link(folder / "photo.jpg", folder / "second-name.jpg")
    scan(context, folder)
    actions = services.actions(context)
    plan = actions.plan_trash(
        [outside, folder / "link.txt", folder / ".config" / "app.ini", folder / "photo.jpg",
         folder / "sub"],
        "t",
    )  # fmt: skip
    assert plan.action is None and len(plan.refused) == 5 and outside.exists()


def test_a_parent_swapped_for_a_link_is_not_followed(context, folder, tmp_path):
    actions = services.actions(context)
    plan = actions.plan_trash([folder / "sub" / "b.txt"], "t")
    elsewhere = tmp_path / "elsewhere"
    shutil.move(folder / "sub", elsewhere)
    (folder / "sub").symlink_to(elsewhere)
    assert apply(actions, plan).status == "failed"
    assert (elsewhere / "b.txt").exists()


def test_a_change_runs_once_and_can_be_rejected(context, folder):
    actions = services.actions(context)
    plan = actions.plan_trash([folder / "a.txt"], "t", source="assistant")
    actions.reject(plan.action.id)
    with pytest.raises(ActionError):
        actions.apply(plan.action.id)
    with pytest.raises(ActionError):
        actions.undo(plan.action.id)
    assert (folder / "a.txt").exists()


def test_recovery_after_a_crash_mid_move(context, folder):
    actions = services.actions(context)
    done = apply(actions, actions.plan_trash([folder / "a.txt"], "t"))
    context.db.execute("UPDATE actions SET status = 'applying'")
    context.db.execute("UPDATE action_items SET status = 'moving'")
    actions.recover()
    assert actions.get(done.id).status == "done"
    assert actions.undo(done.id).status == "undone" and (folder / "a.txt").exists()


def test_organize_by_kind_and_undo(context, folder):
    (folder / "Images").mkdir()
    (folder / "Images" / "photo.jpg").write_text("older one")
    scan(context, folder)
    moves = organize.suggest(context.db, folder, "type")
    assert (folder / "photo.jpg", folder / "Images" / "photo (2).jpg") in moves
    actions = services.actions(context)
    done = apply(actions, actions.plan_move(moves, "Organize"))
    assert done.status == "done"
    assert (folder / "Documents" / "a.txt").exists()
    assert (folder / "Images" / "photo.jpg").read_text() == "older one"
    assert actions.undo(done.id).status == "undone"
    assert (folder / "a.txt").exists() and (folder / "photo.jpg").exists()


def test_organize_by_month(context, folder):
    stamp = time.mktime((2024, 3, 5, 12, 0, 0, 0, 0, -1))
    os.utime(folder / "a.txt", (stamp, stamp))
    scan(context, folder)
    moves = dict(organize.suggest(context.db, folder, "month"))
    assert moves[folder / "a.txt"] == folder / "2024" / "2024-03" / "a.txt"


def test_a_move_outside_the_scanned_folder_is_refused(context, folder, tmp_path):
    plan = services.actions(context).plan_move([(folder / "a.txt", tmp_path / "a.txt")], "Move")
    assert plan.action is None


def test_the_bin_is_not_scanned_again(context, tmp_path):
    base = Path.home() / "stuff"
    base.mkdir()
    (base / "x.bin").write_bytes(b"1234")
    scan(context, Path.home())
    actions = services.actions(context)
    apply(actions, actions.plan_trash([base / "x.bin"], "t"))
    scan(context, Path.home())
    found = context.db.execute("SELECT path FROM entries WHERE kind = 'file'").fetchall()
    assert not any(b"Trash" in bytes(row[0]) for row in found)
