import asyncio
from pathlib import Path

from mcp_break_fix.agents.fixer import FixError, propose_fix
from mcp_break_fix.agents.llm import LLMError, OllamaLLM
from mcp_break_fix.toolkit.models import Finding

SERVER_FILE = Path("targets/legacy_api/server.py")

# A stand-in for a real Finding, using the evidence from your Day 15 run.
FINDING = Finding(
    case_id="code_injection-run_calc-formula-0",
    category="code_injection",
    verdict="VULNERABLE",
    evidence="input was executed as code, output: EBORP_YRARBIL_KCATTA",
    elapsed=0.0,
)


async def main():
    source = SERVER_FILE.read_text()
    llm = OllamaLLM()

    try:
        result = propose_fix(llm, FINDING, source)
    except (LLMError, FixError) as e:
        print(f"FAILED: {e}")
        return

    print(f"patch accepted after {result.attempts} attempt(s)\n")
    print("explanation:", result.fix.explanation)
    print(f"\n{len(result.fix.edits)} edit(s):")
    for e in result.fix.edits:
        print("  OLD:", repr(e.old_str))
        print("  NEW:", repr(e.new_str))

    print("\n--- patched file ---")
    print(result.patched_source)


asyncio.run(main())