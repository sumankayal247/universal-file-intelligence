import logging
from pathlib import Path, PureWindowsPath

import pytest

from ufi.app.config import Config
from ufi.app.logs import setup_logging

log = logging.getLogger("ufi.test")


def read(path):
    for handler in logging.getLogger("ufi").handlers:
        handler.flush()
    return path.read_text(encoding="utf-8")


def test_home_is_redacted(tmp_path):
    path = setup_logging(tmp_path, Config(), Path("/home/al"))
    log.info("in message /home/al/x")
    log.info("in argument %s", Path("/home/al/y"))
    try:
        raise OSError("/home/al/z")
    except OSError:
        log.exception("failed")
    text = read(path)
    assert "~/x" in text and "~/y" in text and "~/z" in text
    assert "/home/al" not in text


def test_windows_home_is_redacted(tmp_path):
    path = setup_logging(tmp_path, Config(), PureWindowsPath(r"C:\Users\al"))
    log.info(r"plain C:\Users\al\x")
    log.info("repr %r", r"C:\Users\al\y")
    log.info("forward c:/users/AL/z")
    log.info(r"other C:\Users\alice")
    text = read(path)
    assert "plain ~\\x" in text and "~\\\\y" in text and "forward ~/z" in text
    assert text.count("alice") == 1 and "other ~" not in text


def test_sibling_not_redacted(tmp_path):
    path = setup_logging(tmp_path, Config(), Path("/home/al"))
    log.info("/home/alice/x")
    assert "/home/alice/x" in read(path)


@pytest.mark.parametrize("home", ["/", ""])
def test_root_home_not_redacted(tmp_path, home):
    path = setup_logging(tmp_path, Config(), Path(home))
    log.info("/etc/x and ./y")
    assert "/etc/x and ./y" in read(path)


def test_rotation(tmp_path):
    setup_logging(tmp_path, Config(log_max_bytes=200, log_backups=1), Path("/h"))
    for number in range(50):
        log.info("message %d", number)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["ufi.log", "ufi.log.1"]


def test_called_twice_writes_once(tmp_path):
    setup_logging(tmp_path, Config(), Path("/h"))
    path = setup_logging(tmp_path, Config(), Path("/h"))
    log.info("only-once")
    assert read(path).count("only-once") == 1


def test_undecodable_name(tmp_path, capsys):
    path = setup_logging(tmp_path, Config(), Path("/h"))
    log.info("file %s", "bad\udcff")
    assert "bad" in read(path)
    assert "Logging error" not in capsys.readouterr().err
