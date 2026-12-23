import json
from pathlib import Path

import pytest

from mcp_break_fix.agents.select_finding import FindingSelectionError, load_findings, select_finding
from mcp_break_fix.toolkit.models import Finding

VULN_1 = Finding(case_id="a", category="path_traversal", verdict="VULNERABLE", evidence="x", elapsed=0.0)
VULN_2 = Finding(case_id="b", category="hang", verdict="VULNERABLE", evidence="y", elapsed=1.0)
SAFE_1 = Finding(case_id="c", category="code_injection", verdict="SAFE", evidence="z", elapsed=0.0)


def test_no_case_id_picks_first_vulnerable():
    finding = select_finding([SAFE_1, VULN_1, VULN_2], case_id=None)
    assert finding.case_id == "a"  # first VULNERABLE in list order, not list position overall


def test_no_case_id_raises_when_nothing_is_vulnerable():
    with pytest.raises(FindingSelectionError):
        select_finding([SAFE_1], case_id=None)


def test_specific_case_id_is_found():
    finding = select_finding([SAFE_1, VULN_1, VULN_2], case_id="b")
    assert finding is VULN_2


def test_unknown_case_id_raises():
    with pytest.raises(FindingSelectionError):
        select_finding([VULN_1], case_id="does-not-exist")


def test_case_id_pointing_at_a_safe_finding_raises():
    with pytest.raises(FindingSelectionError):
        select_finding([SAFE_1], case_id="c")


def test_load_findings_reads_the_report_json_shape(tmp_path: Path):
    report = {
        "server": "fake/server.py",
        "generated_at": "now",
        "summary": {"total": 1, "vulnerable": 1, "safe": 0, "inconclusive": 0},
        "findings": [
            {"case_id": "a", "category": "path_traversal", "verdict": "VULNERABLE",
             "evidence": "x", "elapsed": 0.0},
        ],
    }
    report_path = tmp_path / "report.json"
    report_path.write_text(json.dumps(report))

    findings = load_findings(report_path)
    assert len(findings) == 1
    assert findings[0].case_id == "a"