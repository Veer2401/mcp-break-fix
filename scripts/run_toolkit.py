import asyncio
import sys
import time
from pathlib import Path

from mcp_break_fix.toolkit.attacks import ATTACKS
from mcp_break_fix.toolkit.models import Finding
from mcp_break_fix.toolkit.report import build_summary, write_reports
from mcp_break_fix.toolkit.runner import run_case

# By default this attacks the original server. To attack another one:
#   python -m scripts.run_toolkit path/to/server.py
SERVER = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("targets/weak_server/server.py")
REPORTS_DIR = Path("reports")
MAX_TOTAL_SECONDS = 180  # the whole run must finish within this budget


async def main():
    findings = []
    start = time.perf_counter()

    for case in ATTACKS:
        # Stop starting new attacks once the budget is used up.
        if time.perf_counter() - start > MAX_TOTAL_SECONDS:
            finding = Finding(
                case_id=case.id,
                category=case.category,
                verdict="INCONCLUSIVE",
                evidence=f"skipped: run exceeded the {MAX_TOTAL_SECONDS}s budget",
                elapsed=0.0,
            )
        else:
            print(f"running {case.id} ...", flush=True)
            finding = await run_case(SERVER, case)
        findings.append(finding)
        print(f"  {finding.verdict}: {finding.evidence} ({finding.elapsed:.1f}s)")

    print("\n=== SUMMARY ===")
    for f in findings:
        print(f"{f.case_id:<26} {f.verdict:<13} {f.elapsed:>5.1f}s")
    s = build_summary(findings)
    print(f"\n{s['vulnerable']} vulnerable, {s['safe']} safe, {s['inconclusive']} inconclusive")

    write_reports(findings, REPORTS_DIR, SERVER)
    print(f"reports written to {REPORTS_DIR}/")


asyncio.run(main())