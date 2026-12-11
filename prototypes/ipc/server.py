"""Local API prototype: one JSON line in, one JSON line out, over a Unix socket."""
import json
import os
import socket
import socketserver
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))

from ufiproto.scan import find_duplicates, safe_name, scan  # noqa: E402

LIMIT = 64 * 1024


def serve(sock_path: Path, root: Path) -> socketserver.UnixStreamServer:
    """Return a bound server, readable and writable by this user only."""

    class Handler(socketserver.StreamRequestHandler):
        timeout = 5  # seconds a client may stay silent

        def handle(self):
            try:
                line = self.rfile.readline(LIMIT + 1)
                self.wfile.write(json.dumps(answer(line)).encode() + b"\n")
            except (TimeoutError, ConnectionError):
                pass

    def answer(line: bytes) -> dict:
        if len(line) > LIMIT:
            return {"error": "request too large"}
        try:
            request = json.loads(line)
        except ValueError:
            return {"error": "not JSON"}
        if not isinstance(request, dict) or request.get("op") != "duplicates":
            return {"error": "unknown operation"}
        result = scan(root)
        groups = find_duplicates(result.files, result.errors)
        return {
            "groups": [[safe_name(p) for p in group] for group in groups],
            "errors": [[safe_name(p), why] for p, why in result.errors],
        }

    class Server(socketserver.ThreadingUnixStreamServer):
        daemon_threads = True

        def server_bind(self):
            super().server_bind()
            os.chmod(self.server_address, 0o600)

        def verify_request(self, request, client_address):
            creds = request.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, struct.calcsize("3i"))
            return struct.unpack("3i", creds)[1] == os.getuid()

    return Server(str(sock_path), Handler)
