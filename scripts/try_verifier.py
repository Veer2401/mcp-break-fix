import asyncio
from pathlib import Path

from mcp_break_fix.agents.fixer import FixError, propose_fix
from mcp_break_fix.agents.fix_report import write_fix_report
from mcp_break_fix.agents.llm import LLMError, OllamaLLM
from mcp_break_fix.agents.profile import inspect_server
from mcp_break_fix.agents.verifier import verify_fix
from mcp_break_fix.toolkit.models import Finding

ORIGINAL = Path("targets/legacy_api")
SERVER_FILE = ORIGINAL / "server.py"
REPORTS_DIR = Path("reports")

FINDING = Finding(
    case_id="code_injection-run_calc-formula-0",
    category="code_injection",
    verdict="VULNERABLE",
    evidence="input was executed as code, output: EBORP_YRARBIL_KCATTA",
    elapsed=0.0,
)


async def main():
    profile = await inspect_server(SERVER_FILE)
    source = SERVER_FILE.read_text()
    llm = OllamaLLM()

    try:
        fix_result = propose_fix(llm, FINDING, source)
    except (LLMError, FixError) as e:
        print(f"FAILED to produce a patch: {e}")
        return

    print(f"patch proposed ({fix_result.attempts} attempt(s)): {fix_result.fix.explanation}\n")
    print("verifying in the sandbox (runs the full baseline, smoke checks, before and after)...\n")

    result = await verify_fix(ORIGINAL, profile, fix_result.fix, FINDING.case_id)

    print(f"target case:   {result.target_case_id}")
    print(f"before:        {result.before_verdict}")
    print(f"after:         {result.after_verdict}")
    print(f"FIXED:         {result.fixed}")
    print(f"behavior OK:   {result.behavior_ok}")
    print(f"behavior:      {result.behavior_details}")

    if result.still_vulnerable:
        print(f"\nstill vulnerable after the patch ({len(result.still_vulnerable)}):")
        for f in result.still_vulnerable:
            print(f"  {f.case_id}: {f.evidence}")

    if result.regressions:
        print(f"\nREGRESSIONS -- newly broken by this patch ({len(result.regressions)}):")
        for f in result.regressions:
            print(f"  {f.case_id}: {f.evidence}")
    else:
        print("\nno regressions: every case that was SAFE before is still SAFE")

    write_fix_report(result, fix_result.fix, SERVER_FILE, REPORTS_DIR)
    print(f"\nfix report written to {REPORTS_DIR}/fix_report.md")


asyncio.run(main())