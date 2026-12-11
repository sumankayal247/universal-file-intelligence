"""One read-only MCP tool over STDIO. Usage: server.py --root DIR"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core"))

from mcp.server import MCPServer  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from ufiproto.scan import find_duplicates, safe_name, scan  # noqa: E402


def make_server(root: Path) -> MCPServer:
    root = Path(root).resolve()
    server = MCPServer("ufi-prototype")

    @server.tool()
    def find_duplicate_files(path: str) -> dict[str, list]:
        """List groups of identical files under path (read-only, inside the allowed root)."""
        target = Path(path).resolve()
        if not target.is_relative_to(root):
            raise ToolError(f"{safe_name(path)} is outside the allowed root")
        result = scan(target)
        groups = find_duplicates(result.files, result.errors)
        return {
            "groups": [[safe_name(p) for p in group] for group in groups],
            "errors": [[safe_name(p), why] for p, why in result.errors],
        }

    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    make_server(parser.parse_args().root).run("stdio")
