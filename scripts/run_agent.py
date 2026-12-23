import asyncio
import sys

from mcp_break_fix.agents.graph import build_graph

SERVER = sys.argv[1] if len(sys.argv) > 1 else "targets/weak_server/server.py"


async def main():
    graph = build_graph()
    await graph.ainvoke({"server_path": SERVER})


asyncio.run(main())