from pathlib import Path

from mcp_break_fix.agents.fix_report import _recommendation, write_fix_report
from mcp_break_fix.agents.patch import PatchEdit, ProposedFix
from mcp_break_fix.agents.verifier import VerificationResult
from mcp_break_fix.toolkit.models import Finding

GOOD_RESULT = VerificationResult(
    target_case_id="x", before_verdict="VULNERABLE", after_verdict="SAFE", fixed=True,
    before_findings=[], after_findings=[], regressions=[], still_vulnerable=[],
    behavior_ok=True, behavior_details="all good",
)

NOT_FIXED_RESULT = VerificationResult(
    target_case_id="x", before_verdict="VULNERABLE", after_verdict="VULNERABLE", fixed=False,
    before_findings=[], after_findings=[], regressions=[], still_vulnerable=[],
    behavior_ok=True, behavior_details="all good",
)

REGRESSION_FINDING = Finding(case_id="y", category="hang", verdict="VULNERABLE", evidence="new hang", elapsed=1.0)
REGRESSED_RESULT = VerificationResult(
    target_case_id="x", before_verdict="VULNERABLE", after_verdict="SAFE", fixed=True,
    before_findings=[], after_findings=[], regressions=[REGRESSION_FINDING], still_vulnerable=[],
    behavior_ok=True, behavior_details="all good",
)

BROKEN_BEHAVIOR_RESULT = VerificationResult(
    target_case_id="x", before_verdict="VULNERABLE", after_verdict="SAFE", fixed=True,
    before_findings=[], after_findings=[], regressions=[], still_vulnerable=[],
    behavior_ok=False, behavior_details="tool X stopped working",
)

FIX = ProposedFix(
    edits=[PatchEdit(old_str="eval(x)", new_str="safe_eval(x)")],
    explanation="replace eval with a safer evaluator",
)


def test_recommends_approval_only_when_everything_is_clean():
    assert "RECOMMEND" in _recommendation(GOOD_RESULT)


def test_recommends_against_when_not_fixed():
    assert "DO NOT APPROVE" in _recommendation(NOT_FIXED_RESULT)
    assert "still present" in _recommendation(NOT_FIXED_RESULT)


def test_recommends_against_when_regressions_exist():
    assert "DO NOT APPROVE" in _recommendation(REGRESSED_RESULT)
    assert "new vulnerabilities" in _recommendation(REGRESSED_RESULT)


def test_recommends_against_when_behavior_broken():
    assert "DO NOT APPROVE" in _recommendation(BROKEN_BEHAVIOR_RESULT)
    assert "breaks normal use" in _recommendation(BROKEN_BEHAVIOR_RESULT)


def test_writes_both_report_files(tmp_path: Path):
    write_fix_report(GOOD_RESULT, FIX, Path("fake/server.py"), tmp_path)
    assert (tmp_path / "fix_report.json").exists()
    assert (tmp_path / "fix_report.md").exists()
    md = (tmp_path / "fix_report.md").read_text()
    assert "RECOMMEND" in md
    assert "eval(x)" in md  # the diff shows the actual old/new text