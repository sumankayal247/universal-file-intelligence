import asyncio
import json
import os

import pytest
from mcp import Client

from mcp_server.server import make_server


def run(root, action):
    async def go():
        async with Client(make_server(root)) as client:
            return await action(client)

    return asyncio.run(go())


def call(root, path):
    return run(root, lambda c: c.call_tool("find_duplicate_files", {"path": str(path)}))


@pytest.fixture
def root(tmp_path):
    folder = tmp_path / "root"
    folder.mkdir()
    (folder / "a").write_text("same")
    (folder / "b").write_text("same")
    return folder


def test_only_one_tool(root):
    tools = run(root, lambda c: c.list_tools())
    assert [t.name for t in tools.tools] == ["find_duplicate_files"]


def test_returns_duplicates(root):
    result = call(root, root)
    assert not result.is_error
    assert result.structured_content == {"groups": [[str(root / "a"), str(root / "b")]], "errors": []}


@pytest.mark.parametrize("bad", ["/etc", "{root}/..", "{root}/out"])
def test_refuses_outside_root(root, bad):
    (root / "out").symlink_to(root.parent)
    result = call(root, bad.format(root=root))
    assert result.is_error
    assert "outside" in result.content[0].text


def test_non_utf8_name(root):
    for name in (b"x\xff", b"y\xff"):
        with open(os.path.join(os.fsencode(root), name), "wb") as handle:
            handle.write(b"odd name")
    result = call(root, root)
    assert not result.is_error
    json.dumps(result.structured_content).encode("utf-8")
    assert any("\\xff" in p for group in result.structured_content["groups"] for p in group)
