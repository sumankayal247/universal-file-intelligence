import io
import json
from pathlib import Path

import pytest

from ufi import capabilities
from ufi.app import cli, services
from ufi.app.bootstrap import start
from ufi.app.config import load_config, save_preference
from ufi.domain.errors import AccessError, ConfigError, NotScannedError, UsageError
from ufi.interfaces import mcp
from ufi.platform import get_paths


@pytest.fixture
def context():
    home = Path.home()
    context = start(get_paths(home=home), home)
    yield context
    context.close()


@pytest.fixture
def folder(tmp_path, context):
    base = tmp_path / "a"
    base.mkdir()
    (base / "one.txt").write_text("hello")
    worker = services.scanner(context)
    worker.run(worker.start(base))
    return base


def talk(context, *messages):
    out = io.StringIO()
    source = io.StringIO("".join(
        (m if isinstance(m, str) else json.dumps({"jsonrpc": "2.0", **m})) + "\n" for m in messages
    ))  # fmt: skip
    assert mcp.serve(context, source, out) == 0
    return [json.loads(line) for line in out.getvalue().splitlines()]


def tool(context, name, **arguments):
    [reply] = talk(context, {"id": 1, "method": "tools/call",
                             "params": {"name": name, "arguments": arguments}})  # fmt: skip
    result = reply["result"]
    return result["isError"], result["content"][0]["text"]


def test_access_is_off_by_default(context, folder):
    [listed] = talk(context, {"id": 1, "method": "tools/list"})
    assert listed["result"]["tools"] == []
    failed, text = tool(context, "list_scanned_folders")
    assert failed and "access_denied" in text


def test_read_access_cannot_propose(context, folder):
    save_preference(context.paths.config_dir, "agent_access", "read")
    [listed] = talk(context, {"id": 1, "method": "tools/list"})
    names = {t["name"] for t in listed["result"]["tools"]}
    assert "search_files" in names and "propose_move_to_bin" not in names
    failed, text = tool(context, "propose_move_to_bin", paths=[str(folder / "one.txt")],
                        reason="x")  # fmt: skip
    assert failed and "access_denied" in text
    failed, text = tool(context, "search_files", query="one")
    assert not failed and "one.txt" in text


def test_a_proposal_moves_nothing(context, folder):
    save_preference(context.paths.config_dir, "agent_access", "propose")
    failed, text = tool(context, "propose_move_to_bin", paths=[str(folder / "one.txt")],
                        reason="old")  # fmt: skip
    assert not failed and json.loads(text)["change"]["status"] == "proposed"
    assert (folder / "one.txt").exists()
    assert not any("apply" in name for name in capabilities.CAPABILITIES)


def test_inspect_stays_inside_scanned_folders(context, folder, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("private")
    (folder / "way-out").symlink_to(secret)
    for path in (secret, folder / "way-out", folder / ".." / "secret.txt", "/etc/passwd"):
        with pytest.raises(NotScannedError):
            capabilities.call(context, "inspect_file", {"path": str(path)}, "read")


@pytest.mark.parametrize(
    "arguments",
    [{}, {"path": 3}, {"path": "/", "limit": 0}, {"path": "/", "limit": True}, {"nope": 1}],
)
def test_arguments_are_checked(context, arguments):
    with pytest.raises(UsageError):
        capabilities.call(context, "browse_folder", arguments, "read")
    with pytest.raises(AccessError):
        capabilities.call(context, "browse_folder", arguments, "off")


def test_protocol(context):
    replies = talk(
        context,
        {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"method": "notifications/initialized"},
        "not json",
        "[1]",
        {"id": 2, "method": "server/discover"},
        {"id": 3, "method": "ping"},
    )
    assert replies[0]["result"]["protocolVersion"] == "2025-06-18"
    assert [r.get("error", {}).get("code") for r in replies[1:]] == [-32700, -32600, -32601, None]


def test_saved_choices_do_not_rewrite_the_settings_file(context):
    path = context.paths.config_dir / "config.toml"
    path.write_text('# mine\ntheme = "light"\n')
    save_preference(context.paths.config_dir, "theme", "dark")
    assert load_config(path)[0].theme == "dark" and path.read_text().startswith("# mine")
    with pytest.raises(ConfigError):
        save_preference(context.paths.config_dir, "theme", "purple")
    (context.paths.config_dir / "preferences.json").write_text("{broken")
    config, warnings = load_config(path)
    assert config.theme == "light" and warnings


def test_call_command(context, folder, capsys):
    assert cli.main(["call"]) == 0
    assert "search_files" in capsys.readouterr().out
    assert cli.main(["call", "list_scanned_folders"]) == 0
    assert json.loads(capsys.readouterr().out)[0]["files"] == 1
    assert cli.main(["call", "search_files", "[]"]) == 1
