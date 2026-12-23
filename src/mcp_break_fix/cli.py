import argparse
import asyncio
import sys
from pathlib import Path

from mcp_break_fix.agents.apply import confirm_and_apply
from mcp_break_fix.agents.fix_report import _recommendation, write_fix_report
from mcp_break_fix.agents.fixer import FixError, propose_fix
from mcp_break_fix.agents.graph import build_graph
from mcp_break_fix.agents.llm import LLMError, OllamaLLM
from mcp_break_fix.agents.preflight import PreflightError, check_ollama, print_trust_warning
from mcp_break_fix.agents.profile import inspect_server
from mcp_break_fix.agents.select_finding import FindingSelectionError, load_findings, select_finding
from mcp_break_fix.agents.verifier import verify_fix

REPORTS_DIR = Path("reports")


async def _scan(server_path: Path) -> None:
    graph = build_graph()
    await graph.ainvoke({"server_path": str(server_path)})


async def _fix(server_path: Path, case_id: str | None) -> None:
    original_dir = server_path.parent
    profile = await inspect_server(server_path)

    report_path = REPORTS_DIR / "report.json"
    if not report_path.exists():
        print(f"No scan report found at {report_path}. Run a scan first:")
        print(f"  mcp-break-fix scan {server_path}")
        return

    findings = load_findings(report_path)
    try:
        finding = select_finding(findings, case_id)
    except FindingSelectionError as e:
        print(f"Cannot select a finding to fix: {e}")
        return

    print(f"fixing: {finding.case_id} -- {finding.evidence}\n")

    source = server_path.read_text()
    llm = OllamaLLM()
    try:
        fix_result = propose_fix(llm, finding, source)
    except (LLMError, FixError) as e:
        print(f"FAILED to produce a patch: {e}")
        return

    print(f"patch proposed: {fix_result.fix.explanation}\n")
    print("verifying in the sandbox...\n")

    result = await verify_fix(original_dir, profile, fix_result.fix, finding.case_id)
    write_fix_report(result, fix_result.fix, server_path, REPORTS_DIR)

    print(f"before: {result.before_verdict}  after: {result.after_verdict}  "
          f"fixed: {result.fixed}  behavior OK: {result.behavior_ok}")

    recommendation = _recommendation(result)
    confirm_and_apply(server_path, fix_result.fix, recommendation)


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="mcp-break-fix",
        description="Attacks an MCP server in a sandbox, proposes a fix, and re-verifies it.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan", help="Inspect and attack an MCP server.")
    scan_parser.add_argument("server", type=Path, help="Path to the server's .py file")

    fix_parser = subparsers.add_parser("fix", help="Propose and verify a fix from the last scan.")
    fix_parser.add_argument("server", type=Path, help="Path to the server's .py file")
    fix_parser.add_argument("--case-id", default=None,
                            help="Specific finding id to fix (default: first VULNERABLE one)")

    args = parser.parse_args()

    if not args.server.exists():
        print(f"No such file: {args.server}")
        sys.exit(1)

    try:
        check_ollama()
    except PreflightError as e:
        print(f"Setup problem:\n  {e}")
        sys.exit(1)

    print_trust_warning()

    if args.command == "scan":
        asyncio.run(_scan(args.server))
    elif args.command == "fix":
        asyncio.run(_fix(args.server, args.case_id))


if __name__ == "__main__":
    main()