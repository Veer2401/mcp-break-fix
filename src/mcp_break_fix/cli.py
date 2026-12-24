import argparse
import asyncio
import sys
from pathlib import Path

from mcp_break_fix.agents.apply import confirm_and_apply
from mcp_break_fix.agents.fix_report import _recommendation, write_fix_report
from mcp_break_fix.agents.fixer import FixError, propose_fix
from mcp_break_fix.agents.graph import build_graph
from mcp_break_fix.agents.llm import LLMError, OllamaLLM
from mcp_break_fix.agents.preflight import PreflightError, check_ollama
from mcp_break_fix.agents.profile import inspect_server
from mcp_break_fix.agents.select_finding import FindingSelectionError, load_findings, select_finding
from mcp_break_fix.agents.verifier import verify_fix
from mcp_break_fix import ui

REPORTS_DIR = Path("reports")

# ANSI escape codes for color. \033[38;2;R;G;B m sets 24-bit (true color)
# foreground text color; \033[0m resets back to normal terminal color.
# 255,140,0 is a standard "dark orange" RGB value.
_ORANGE = "\033[38;2;255;140;0m"
_RESET = "\033[0m"

BANNER = _ORANGE + r"""
 __  __ ____ ____     ____                  _        _____ _
|  \/  / ___|  _  \  | __ ) _ __ ___  __ _ | | __   |  ___(_)_  __
| |\/| | |   | |_) | |  _ \| '__/ _ \/ _` | |/ /____| |_  | \ \/ /
| |  | | |___|  __/  | |_) | | |  __/ (_| |   <_____|  _| | |>  <
|_|  |_|\____|_|     |____/|_|  \___|\__,_|_|\_\    |_|   |_/_/\_\
""" + _RESET

TRUST_WARNING = (
    "⚠  mcp-break-fix runs the target server's code on this machine.\n"
    "   Only scan servers you wrote, or trust completely."
)


async def _scan(server_path: Path) -> None:
    graph = build_graph()
    await graph.ainvoke({"server_path": str(server_path)})


async def _fix(server_path: Path, case_id: str | None) -> None:
    original_dir = server_path.parent
    profile = await inspect_server(server_path)

    report_path = REPORTS_DIR / "report.json"
    if not report_path.exists():
        ui.error("No scan found. Run a scan first:")
        ui.info(f"  mcp-break-fix scan {server_path}")
        return

    findings = load_findings(report_path)
    try:
        finding = select_finding(findings, case_id)
    except FindingSelectionError as e:
        ui.error(f"Cannot select an issue to fix: {e}")
        return

    ui.banner("Preparing a Fix")
    ui.info(f"Target issue: {finding.evidence}")

    source = server_path.read_text()
    llm = OllamaLLM()
    try:
        fix_result = propose_fix(llm, finding, source)
    except (LLMError, FixError) as e:
        ui.error(f"Could not generate a fix: {e}")
        return

    ui.step("Fix proposed:")
    ui.info(fix_result.fix.explanation)

    ui.step("Verifying the fix works...")
    result = await verify_fix(original_dir, profile, fix_result.fix, finding.case_id)
    write_fix_report(result, fix_result.fix, server_path, REPORTS_DIR)

    ui.banner("Fix Verification")
    ui.info(f"Issue present before fix:  {result.before_verdict}")
    ui.info(f"Issue present after fix:   {result.after_verdict}")
    ui.info(f"Fix confirmed working:     {result.fixed}")
    ui.info(f"Normal behavior preserved: {result.behavior_ok}")

    recommendation = _recommendation(result)
    confirm_and_apply(server_path, fix_result.fix, recommendation)


def main() -> None:
    print(BANNER)

    parser = argparse.ArgumentParser(
        prog="mcp-break-fix",
        description="Finds, fixes, and verifies security issues in MCP servers.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    scan_parser = subparsers.add_parser("scan", help="Check an MCP server for security issues.")
    scan_parser.add_argument("server", type=Path, help="Path to the server's .py file")

    fix_parser = subparsers.add_parser("fix", help="Propose and verify a fix from the last scan.")
    fix_parser.add_argument("server", type=Path, help="Path to the server's .py file")
    fix_parser.add_argument("--case-id", default=None,
                            help="Specific issue id to fix (default: the first one found)")

    args = parser.parse_args()

    if not args.server.exists():
        ui.error(f"No such file: {args.server}")
        sys.exit(1)

    try:
        check_ollama()
    except PreflightError as e:
        ui.error("Setup problem:")
        ui.info(str(e))
        sys.exit(1)

    print(f"\n{TRUST_WARNING}\n")

    if args.command == "scan":
        asyncio.run(_scan(args.server))
    elif args.command == "fix":
        asyncio.run(_fix(args.server, args.case_id))


if __name__ == "__main__":
    main()