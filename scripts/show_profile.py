import asyncio
import sys
from pathlib import Path

from mcp_break_fix.agents.profile import inspect_server

SERVER = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("targets/weak_server/server.py")

profile = asyncio.run(inspect_server(SERVER))

for t in profile.tools:
    params = ", ".join(f"{p.name}: {p.type}" for p in t.params)
    print(f"{t.name}({params}) - {t.description}")

print(f"\nsource: {len(profile.source)} characters, truncated={profile.source_truncated}")