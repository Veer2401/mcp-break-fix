from dataclasses import dataclass
from pathlib import Path

from agents.attack_library import baseline_cases
from agents.patch import ProposedFix, apply_patch
from agents.profile import ServerProfile
from sandbox.canary import plant_canary
from sandbox.helpers import helper_servers
from sandbox.workspace import workspace
from toolkit.models import Finding
from toolkit.runner import run_case


@dataclass
class VerificationResult:
    target_case_id: str
    before_verdict: str
    after_verdict: str
    fixed: bool                     # did the ONE targeted case flip VULNERABLE -> SAFE
    before_findings: list[Finding]
    after_findings: list[Finding]
    regressions: list[Finding]       # SAFE before, VULNERABLE after -- the patch broke something
    still_vulnerable: list[Finding]  # VULNERABLE before AND after -- the patch didn't fully work


async def _run_full_baseline(
    original_dir: Path, profile: ServerProfile, patched_source: str | None
) -> list[Finding]:
    # One full, isolated sandbox run. patched_source=None tests the server
    # exactly as it is on disk (the BEFORE snapshot). Given a string, that
    # text replaces server.py inside the throwaway copy ONLY (the AFTER
    # snapshot) -- the real server.py is never touched either way.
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
) -> VerificationResult:
    source = (original_dir / "server.py").read_text()
    patched_source = apply_patch(source, fix)

    before = await _run_full_baseline(original_dir, profile, patched_source=None)
    after = await _run_full_baseline(original_dir, profile, patched_source=patched_source)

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
    )