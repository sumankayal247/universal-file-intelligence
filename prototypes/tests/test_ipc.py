import json
import socket
import stat
import threading

import pytest

from ipc.server import serve


@pytest.fixture
def api(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "a").write_text("same")
    (root / "b").write_text("same")
    path = tmp_path / "api.sock"
    server = serve(path, root)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def ask(line: bytes):
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(5)
            client.connect(str(path))
            client.sendall(line + b"\n")
            return json.loads(client.makefile("rb").readline())

    ask.root, ask.path = root, path
    yield ask
    server.shutdown()
    server.server_close()


def test_round_trip(api):
    reply = api(b'{"op": "duplicates"}')
    assert reply["groups"] == [[str(api.root / "a"), str(api.root / "b")]]


def test_socket_is_private(api):
    assert stat.S_IMODE(api.path.stat().st_mode) == 0o600


@pytest.mark.parametrize("line", [b'{"op": "delete"}', b"not json", b"[1]", b"\xff"])
def test_bad_requests_get_errors(api, line):
    assert "error" in api(line)
    assert "groups" in api(b'{"op": "duplicates"}')


def test_oversized_line_rejected(api):
    assert api(b" " * 70000 + b'{"op": "duplicates"}') == {"error": "request too large"}


def test_idle_client_does_not_block_others(api):
    with socket.socket(socket.AF_UNIX) as idle:
        idle.connect(str(api.path))
        assert "groups" in api(b'{"op": "duplicates"}')
