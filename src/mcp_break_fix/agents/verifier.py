from dataclasses import dataclass
from pathlib import Path

from mcp_break_fix.agents.attack_library import baseline_cases
from mcp_break_fix.agents.behavior_check import check_tool_list, compare_behavior, run_smoke_attempts
from mcp_break_fix.agents.behavior_runner import run_specific_behavior_tests
from mcp_break_fix.agents.patch import ProposedFix, apply_patch
from mcp_break_fix.agents.profile import ServerProfile
from mcp_break_fix.sandbox.canary import plant_canary
from mcp_break_fix.sandbox.helpers import helper_servers
from mcp_break_fix.sandbox.workspace import workspace
from mcp_break_fix.toolkit.models import Finding
from mcp_break_fix.toolkit.runner import run_case


@dataclass
class VerificationResult:
    target_case_id: str
    before_verdict: str
    after_verdict: str
    fixed: bool
    before_findings: list[Finding]
    after_findings: list[Finding]
    regressions: list[Finding]
    still_vulnerable: list[Finding]
    behavior_ok: bool
    behavior_details: str


async def _run_full_baseline(
    original_dir: Path, profile: ServerProfile, patched_source: str | None
) -> list[Finding]:
    with workspace(original_dir) as copy_dir:
        if patched_source is not None:
            (copy_dir / "server.py").write_text(patched_source)
        plant_canary(copy_dir)
        cases = baseline_cases(profile)
        with helper_servers():
            return [await run_case(copy_dir / "server.py", c) for c in cases]


async def verify_fix(
    original_dir: Path,
    profile: ServerProfile,
    fix: ProposedFix,
    target_case_id: str,
    specific_test_file: Path | None = None,
) -> VerificationResult:
    source = (original_dir / "server.py").read_text()
    patched_source = apply_patch(source, fix)

    # BEFORE: attacks, in their own disposable copy.
    before = await _run_full_baseline(original_dir, profile, patched_source=None)

    # BEFORE: smoke behavior, in a SEPARATE disposable copy (unpatched),
    # just to record which calls work before any patch exists. Compared
    # against the AFTER results below -- never judged in isolation.
    with workspace(original_dir) as before_copy_dir:
        before_outcomes = await run_smoke_attempts(before_copy_dir / "server.py", profile)

    # AFTER: attacks, smoke behavior, and any target-specific tests all run
    # inside the SAME patched copy, so every "after" measurement is taken
    # against the identical patched file.
    with workspace(original_dir) as copy_dir:
        (copy_dir / "server.py").write_text(patched_source)
        plant_canary(copy_dir)
        cases = baseline_cases(profile)
        with helper_servers():
            after = [await run_case(copy_dir / "server.py", c) for c in cases]
            after_outcomes = await run_smoke_attempts(copy_dir / "server.py", profile)

        tool_list_ok = await check_tool_list(copy_dir / "server.py", profile)
        specific = run_specific_behavior_tests(copy_dir / "server.py", specific_test_file)

    generic = compare_behavior(before_outcomes, after_outcomes, tool_list_ok)
    behavior_ok = generic.passed and (specific is None or specific["passed"])
    details_parts = [generic.details]
    if specific is not None:
        details_parts.append(f"specific tests: {specific['summary']}")
    behavior_details = "; ".join(details_parts)

    before_by_id = {f.case_id: f.verdict for f in before}
    before_verdict = before_by_id.get(target_case_id, "INCONCLUSIVE")
    after_verdict = next((f.verdict for f in after if f.case_id == target_case_id), "INCONCLUSIVE")
    regressions = [f for f in after if before_by_id.get(f.case_id) == "SAFE" and f.verdict == "VULNERABLE"]
    still_vulnerable = [f for f in after if before_by_id.get(f.case_id) == "VULNERABLE" and f.verdict == "VULNERABLE"]

    return VerificationResult(
        target_case_id=target_case_id,
        before_verdict=before_verdict,
        after_verdict=after_verdict,
        fixed=(before_verdict == "VULNERABLE" and after_verdict == "SAFE"),
        before_findings=before,
        after_findings=after,
        regressions=regressions,
        still_vulnerable=still_vulnerable,
        behavior_ok=behavior_ok,
        behavior_details=behavior_details,
    )