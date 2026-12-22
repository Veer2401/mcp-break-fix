import asyncio
from pathlib import Path

from agents.apply import confirm_and_apply
from agents.fix_report import _recommendation, write_fix_report
from agents.fixer import FixError, propose_fix
from agents.llm import LLMError, OllamaLLM
from agents.profile import inspect_server
from agents.verifier import verify_fix
from toolkit.models import Finding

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

    print(f"patch proposed: {fix_result.fix.explanation}\n")
    print("verifying in the sandbox...\n")

    result = await verify_fix(ORIGINAL, profile, fix_result.fix, FINDING.case_id)
    write_fix_report(result, fix_result.fix, SERVER_FILE, REPORTS_DIR)

    print(f"before: {result.before_verdict}  after: {result.after_verdict}  "
          f"fixed: {result.fixed}  behavior OK: {result.behavior_ok}")

    recommendation = _recommendation(result)
    confirm_and_apply(SERVER_FILE, fix_result.fix, recommendation)


asyncio.run(main())