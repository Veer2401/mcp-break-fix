import asyncio
import sys
from pathlib import Path

from mcp_break_fix.agents.llm import LLMError, OllamaLLM
from mcp_break_fix.agents.planner import PlanError, plan_attacks
from mcp_break_fix.agents.profile import inspect_server

SERVER = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("targets/weak_server/server.py")


async def main():
    profile = await inspect_server(SERVER)
    llm = OllamaLLM()
    print(f"model: {llm.model}")
    print(f"sending {len(profile.tools)} tools and {len(profile.source)} characters of source")
    print("(the first call can take a minute while the model loads)\n")

    try:
        result = plan_attacks(llm, profile)
    except (LLMError, PlanError) as e:
        print(f"FAILED: {e}")
        return
    print(f"plan received after {result.attempts} attempt(s)\n")

    print(f"ACCEPTED ({len(result.accepted)}):")
    for a in result.accepted:
        print(f"  {a.kind:<20} {a.tool}({a.argument})")
        print(f"      why: {a.rationale}")

    print(f"\nREJECTED ({len(result.rejected)}):")
    for r in result.rejected:
        print(f"  {r.attack.kind} {r.attack.tool}({r.attack.argument}) -> {r.reason}")


asyncio.run(main())