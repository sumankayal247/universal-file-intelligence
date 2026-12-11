import os
import signal
import sqlite3
import subprocess
import sys
import time

import pytest

from ufi.app import cli, scan_commands
from ufi.platform import get_paths


@pytest.fixture
def root(tmp_path):
    base = tmp_path / "root"
    (base / "sub").mkdir(parents=True)
    (base / "sub" / "file").write_text("x")
    return base


def configure(text):
    config_dir = get_paths().config_dir
    config_dir.mkdir(parents=True, exist_ok=True)
    (config_dir / "config.toml").write_text(text, encoding="utf-8")


def test_scan_and_list(root, capsys):
    assert cli.main(["scan", str(root)]) == 0
    out = capsys.readouterr().out
    assert "completed" in out and "1 files, 1 folders" in out and "+2 ~0 -0" in out
    assert cli.main(["scans"]) == 0
    assert str(os.path.realpath(root)) in capsys.readouterr().out


def test_settings_apply(root, capsys):
    configure('scan_exclude = ["sub"]\nscan_pause_ms = 1\n')
    assert cli.main(["scan", str(root)]) == 0
    assert "0 files, 1 folders" in capsys.readouterr().out


@pytest.mark.parametrize(
    "line, key",
    [
        ("scan_exclude = 'x'", "scan_exclude"),
        ("scan_exclude = [1]", "scan_exclude"),
        ("scan_exclude = ['']", "scan_exclude"),
        ("scan_pause_ms = -1", "scan_pause_ms"),
    ],
)
def test_bad_scan_settings(root, capsys, line, key):
    configure(line)
    assert cli.main(["scan", str(root)]) == 1
    assert key in capsys.readouterr().err


def test_ufi_does_not_index_itself(tmp_path, capsys):
    assert cli.main(["--check"]) == 0
    capsys.readouterr()
    base = get_paths().data_dir.parent.parent  # holds all of UFI's own folders
    assert cli.main(["scan", str(base)]) == 0
    from ufi.infrastructure.database import open_database

    db = open_database(get_paths().data_dir / "ufi.db")
    names = [bytes(row[0]) for row in db.execute("SELECT name FROM entries")]
    db.close()
    assert b"ufi.db" not in names and b"ufi.log" not in names


@pytest.mark.parametrize(
    "arguments, code",
    [
        (["scan"], "scan_root_invalid"),
        (["scan", "--resume", "7"], "scan_not_found"),
        (["scan", "--cancel", "7"], "scan_not_found"),
        (["scan", "here", "--resume", "7"], "scan_error"),
        (["scan", "--resume", "7", "--cross-mounts"], "scan_error"),
        (["scan", "/definitely/not/here"], "scan_root_invalid"),
    ],
)
def test_scan_errors(capsys, arguments, code):
    assert cli.main(arguments) == 1
    assert capsys.readouterr().err.startswith(f"error[{code}]:")


def test_scan_works_without_qt(root):
    code = (
        "import sys; from ufi.app import cli; status = cli.main(['scan', sys.argv[1]]);"
        "print([m for m in sys.modules if m.startswith('PySide6')]); sys.exit(status)"
    )
    result = subprocess.run(
        [sys.executable, "-c", code, str(root)], capture_output=True, text=True, timeout=60
    )
    assert result.returncode == 0 and result.stdout.strip().endswith("[]"), result.stderr


@pytest.mark.skipif(os.name != "posix", reason="POSIX signals")
@pytest.mark.parametrize("name", ["SIGINT", "SIGTERM"])
def test_interrupt_pauses_and_resumes(tmp_path, capsys, name):
    base = tmp_path / "many"
    for number in range(100):
        (base / str(number)).mkdir(parents=True)
    configure("scan_pause_ms = 50\n")
    log = get_paths().state_dir / "ufi.log"
    process = subprocess.Popen(
        [sys.executable, "-m", "ufi", "scan", str(base)], stderr=subprocess.PIPE, text=True
    )
    try:
        deadline = time.monotonic() + 30
        while not (log.exists() and "scan 1 started" in log.read_text()):
            assert process.poll() is None and time.monotonic() < deadline
            time.sleep(0.05)
        process.send_signal(getattr(signal, name))
        _, errors = process.communicate(timeout=20)
    finally:
        process.kill()
    assert process.returncode == 130 and "ufi scan --resume 1" in errors
    assert "Traceback" not in errors
    configure("")
    assert cli.main(["scan", "--resume", "1"]) == 0
    assert "100 folders" in capsys.readouterr().out


def test_database_trouble_is_one_clear_error(monkeypatch, capsys):
    def busy(*_):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(scan_commands, "run", busy)
    assert cli.main(["scans"]) == 1
    error = capsys.readouterr().err
    assert error.startswith("error[database_error]:") and "Traceback" not in error


@pytest.mark.skipif(
    os.name != "posix" or getattr(os, "geteuid", lambda: 1)() == 0,
    reason="needs a folder this user cannot read",
)
def test_unreadable_root_exits_1(root, capsys):
    root.chmod(0)
    try:
        assert cli.main(["scan", str(root)]) == 1
    finally:
        root.chmod(0o700)
    assert "failed" in capsys.readouterr().out
