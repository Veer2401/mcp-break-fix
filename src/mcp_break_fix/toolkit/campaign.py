import time
from pathlib import Path

from mcp_break_fix.toolkit.attacks import ATTACKS
from mcp_break_fix.toolkit.models import Finding
from mcp_break_fix.toolkit.runner import run_case


async def run_all_attacks(server_path: Path, max_seconds: float = 180) -> list[Finding]:
    # Run every attack against one server and return the judged results.
    findings = []
    start = time.perf_counter()

    for case in ATTACKS:
        # Stop starting new attacks once the time budget is used up.
        if time.perf_counter() - start > max_seconds:
            finding = Finding(
                case_id=case.id,
                category=case.category,
                verdict="INCONCLUSIVE",
                evidence=f"skipped: run exceeded the {max_seconds}s budget",
                elapsed=0.0,
            )
        else:
            print(f"running {case.id} ...", flush=True)
            finding = await run_case(server_path, case)
        findings.append(finding)
        print(f"  {finding.verdict}: {finding.evidence} ({finding.elapsed:.1f}s)")

    return findings