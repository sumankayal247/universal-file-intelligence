import pytest

from ufi.app.config import Config, load_config
from ufi.domain.errors import ConfigError


def write(tmp_path, text):
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_missing_file_gives_defaults(tmp_path):
    path = tmp_path / "config.toml"
    assert load_config(path) == (Config(), [])
    assert not path.exists()


def test_values_are_read(tmp_path):
    path = write(
        tmp_path,
        'log_level = "DEBUG"\nlog_max_bytes = 10\nlog_backups = 0\ntheme = "dark"\n',
    )
    assert load_config(path) == (Config("DEBUG", 10, 0, "dark"), [])


def test_unknown_key_warns(tmp_path):
    config, warnings = load_config(write(tmp_path, "surprise = 1\n"))
    assert config == Config()
    assert len(warnings) == 1 and "surprise" in warnings[0]


def test_broken_toml(tmp_path):
    path = write(tmp_path, 'theme = "dark"\nlog_level = \n')
    before = path.read_bytes()
    with pytest.raises(ConfigError) as caught:
        load_config(path)
    assert "config.toml" in str(caught.value) and "line 2" in str(caught.value)
    assert path.read_bytes() == before


@pytest.mark.parametrize(
    "line, key",
    [
        ('log_level = "LOUD"', "log_level"),
        ("log_level = 1", "log_level"),
        ("log_max_bytes = 0", "log_max_bytes"),
        ("log_max_bytes = true", "log_max_bytes"),
        ("log_backups = -1", "log_backups"),
        ('theme = "pink"', "theme"),
        ("theme = []", "theme"),
    ],
)
def test_wrong_values(tmp_path, line, key):
    with pytest.raises(ConfigError, match=key):
        load_config(write(tmp_path, line))


def test_not_utf8(tmp_path):
    path = tmp_path / "config.toml"
    path.write_bytes(b'theme = "\xff"')
    with pytest.raises(ConfigError):
        load_config(path)


def test_path_is_a_directory(tmp_path):
    with pytest.raises(ConfigError):
        load_config(tmp_path)
