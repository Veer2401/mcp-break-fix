import asyncio
import sys
from pathlib import Path

from mcp_break_fix.agents.apply import confirm_and_apply
from mcp_break_fix.agents.fix_report import _recommendation, write_fix_report
from mcp_break_fix.agents.fixer import FixError, propose_fix
from mcp_break_fix.agents.llm import LLMError, OllamaLLM
from mcp_break_fix.agents.profile import inspect_server
from mcp_break_fix.agents.select_finding import FindingSelectionError, load_findings, select_finding
from mcp_break_fix.agents.verifier import verify_fix

REPORTS_DIR = Path("reports")

# Usage:
#   python -m scripts.try_apply path/to/server.py
#   python -m scripts.try_apply path/to/server.py --case-id some-specific-id
SERVER_FILE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("targets/legacy_api/server.py")
CASE_ID = None
if "--case-id" in sys.argv:
    CASE_ID = sys.argv[sys.argv.index("--case-id") + 1]


async def main():
    original_dir = SERVER_FILE.parent
    profile = await inspect_server(SERVER_FILE)

    report_path = REPORTS_DIR / "report.json"
    if not report_path.exists():
        print(f"No scan report found at {report_path}. Run a scan first:")
        print(f"  python -m scripts.run_agent {SERVER_FILE}")
        return

    findings = load_findings(report_path)
    try:
        finding = select_finding(findings, CASE_ID)
    except FindingSelectionError as e:
        print(f"Cannot select a finding to fix: {e}")
        return

    print(f"fixing: {finding.case_id} -- {finding.evidence}\n")

    source = SERVER_FILE.read_text()
    llm = OllamaLLM()
    try:
        fix_result = propose_fix(llm, finding, source)
    except (LLMError, FixError) as e:
        print(f"FAILED to produce a patch: {e}")
        return

    print(f"patch proposed: {fix_result.fix.explanation}\n")
    print("verifying in the sandbox...\n")

    result = await verify_fix(original_dir, profile, fix_result.fix, finding.case_id)
    write_fix_report(result, fix_result.fix, SERVER_FILE, REPORTS_DIR)

    print(f"before: {result.before_verdict}  after: {result.after_verdict}  "
          f"fixed: {result.fixed}  behavior OK: {result.behavior_ok}")

    recommendation = _recommendation(result)
    confirm_and_apply(SERVER_FILE, fix_result.fix, recommendation)


asyncio.run(main())