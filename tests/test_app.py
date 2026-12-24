import os
import signal
import subprocess
import sys
import time

import pytest

from ufi import __version__
from ufi.app import cli
from ufi.platform import get_paths

offscreen = {"QT_QPA_PLATFORM": "offscreen"}
posix_only = pytest.mark.skipif(os.name != "posix", reason="POSIX signals and file modes")


def run(*args, env=offscreen):
    return subprocess.run(
        [sys.executable, "-m", "ufi", *args],
        env={**os.environ, **env},
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_check_creates_everything_and_returns_0(capsys):
    assert cli.main(["--check"]) == 0
    paths = get_paths()
    assert (paths.data_dir / "ufi.db").is_file()
    assert (paths.state_dir / "ufi.log").is_file()
    assert "ok" in capsys.readouterr().out


@posix_only
def test_folders_are_private():
    cli.main(["--check"])
    paths = get_paths()
    for folder in (paths.config_dir, paths.data_dir, paths.state_dir):
        assert folder.stat().st_mode & 0o777 == 0o700


def test_version(capsys):
    with pytest.raises(SystemExit) as caught:
        cli.main(["--version"])
    assert caught.value.code == 0
    assert __version__ in capsys.readouterr().out


def one_line_error(capsys, code):
    assert cli.main(["--check"]) == 1
    error = capsys.readouterr().err
    assert error.startswith(f"error[{code}]:") and "Traceback" not in error


def test_broken_settings(capsys):
    config_dir = get_paths().config_dir
    config_dir.mkdir(parents=True)
    (config_dir / "config.toml").write_text("theme = ")
    one_line_error(capsys, "config_invalid")


def test_startup_error_is_one_line():
    config_dir = get_paths().config_dir
    config_dir.mkdir(parents=True)
    (config_dir / "config.toml").write_text("theme = ")
    result = run("--check")
    assert result.returncode == 1
    lines = result.stderr.strip().splitlines()
    assert len(lines) == 1 and lines[0].startswith("error[config_invalid]:")


@posix_only
@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() == 0, reason="root can write anything")
def test_read_only_data_folder(capsys):
    assert cli.main(["--check"]) == 0
    capsys.readouterr()
    data_dir = get_paths().data_dir
    data_dir.chmod(0o500)
    try:
        one_line_error(capsys, "folder_unavailable")
    finally:
        data_dir.chmod(0o700)


def test_no_home_folder(monkeypatch, capsys):
    def fail():
        raise RuntimeError("Could not determine home directory.")

    monkeypatch.setattr(cli.Path, "home", fail)
    one_line_error(capsys, "folder_unavailable")


def test_ctrl_c_is_quiet(monkeypatch, capsys):
    def interrupt(*_, **__):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "start", interrupt)
    assert cli.main(["--check"]) == 130
    assert "Traceback" not in capsys.readouterr().err


def test_unwritable_data_folder(capsys):
    data_dir = get_paths().data_dir
    data_dir.parent.mkdir(parents=True, exist_ok=True)
    data_dir.write_text("a file where the folder should be")
    one_line_error(capsys, "folder_unavailable")


@posix_only
@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() == 0, reason="root can write anything")
def test_read_only_log_folder(capsys):
    state_dir = get_paths().state_dir
    state_dir.mkdir(parents=True)
    (state_dir / "ufi.log").touch(mode=0o400)
    one_line_error(capsys, "folder_unavailable")


@pytest.mark.skipif(sys.platform != "linux", reason="Linux display variables")
def test_no_display(monkeypatch, capsys):
    for name in ("DISPLAY", "WAYLAND_DISPLAY", "QT_QPA_PLATFORM"):
        monkeypatch.delenv(name, raising=False)
    assert cli.main([]) == 1
    assert capsys.readouterr().err.startswith("error[no_display]:")


def test_window_smoke():
    result = run("--smoke-window")
    assert result.returncode == 0, result.stderr


@posix_only
def test_sigterm_closes_cleanly():
    log = get_paths().state_dir / "ufi.log"
    process = subprocess.Popen([sys.executable, "-m", "ufi"], env={**os.environ, **offscreen})
    try:
        deadline = time.monotonic() + 30
        while not (log.exists() and "window shown" in log.read_text()):
            assert process.poll() is None and time.monotonic() < deadline
            time.sleep(0.05)
        process.send_signal(signal.SIGTERM)
        assert process.wait(timeout=10) == 0
    finally:
        process.kill()
    assert log.read_text().rstrip().endswith("stopped")


def test_core_imports_no_gui():
    code = (
        "import sys, ufi.app.cli, ufi.app.bootstrap, ufi.domain.models,"
        " ufi.infrastructure.database, ufi.platform;"
        "print([m for m in sys.modules if m.startswith('PySide6')])"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
