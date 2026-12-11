"""Call the server over STDIO as an agent would. Usage: client_check.py DATASET"""
import asyncio
import sys
import time
from pathlib import Path

from mcp import Client, StdioServerParameters


async def main(dataset: str) -> None:
    server = StdioServerParameters(
        command=sys.executable,
        args=[str(Path(__file__).with_name("server.py")), "--root", dataset],
    )
    start = time.perf_counter()
    async with Client(server) as client:
        tools = await client.list_tools()
        connected = time.perf_counter()
        result = await client.call_tool("find_duplicate_files", {"path": dataset})
    print("tools:", [t.name for t in tools.tools])
    print("is_error:", result.is_error, "groups:", len(result.structured_content["groups"]))
    print(f"connect {connected - start:.2f}s, call {time.perf_counter() - connected:.2f}s")


asyncio.run(main(sys.argv[1]))
