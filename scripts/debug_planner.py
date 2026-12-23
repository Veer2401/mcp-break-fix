import asyncio
import json
import sys
from pathlib import Path

from mcp_break_fix.agents.llm import OllamaLLM
from mcp_break_fix.agents.planner import SYSTEM_PROMPT, build_user_prompt, make_plan_schema
from mcp_break_fix.agents.profile import inspect_server

SERVER = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("targets/weak_server/server.py")


async def main():
    profile = await inspect_server(SERVER)
    llm = OllamaLLM()
    print("model:", llm.model)

    print("\ntools the validator knows about:")
    for t in profile.tools:
        print("  ", t.name, [(p.name, p.type) for p in t.params])

    raw = llm.complete_json(
        SYSTEM_PROMPT, build_user_prompt(profile),
        "submit_plan", "Submit the plan.", make_plan_schema(profile),
    )
    print("\nraw model answer:")
    print(json.dumps(raw, indent=2))


asyncio.run(main())