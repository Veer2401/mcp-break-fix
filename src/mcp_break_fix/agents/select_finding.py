import json
from pathlib import Path

from mcp_break_fix.toolkit.models import Finding


class FindingSelectionError(Exception):
    pass


def load_findings(report_path: Path) -> list[Finding]:
    # Reads the JSON report written by toolkit/report.py (Phase 2) -- the
    # same file run_agent's node_summarize already writes after a scan.
    data = json.loads(report_path.read_text())
    return [Finding(**f) for f in data["findings"]]


def select_finding(findings: list[Finding], case_id: str | None) -> Finding:
    # case_id=None means "pick the first VULNERABLE one" -- the common case
    # for a CLI user who just ran a scan and wants to fix whatever it found,
    # without needing to know or type a specific case id.
    vulnerable = [f for f in findings if f.verdict == "VULNERABLE"]

    if case_id is None:
        if not vulnerable:
            raise FindingSelectionError("no VULNERABLE findings in this report; nothing to fix")
        return vulnerable[0]

    matches = [f for f in findings if f.case_id == case_id]
    if not matches:
        raise FindingSelectionError(f"no finding with case_id '{case_id}' in this report")
    finding = matches[0]
    if finding.verdict != "VULNERABLE":
        raise FindingSelectionError(
            f"finding '{case_id}' has verdict {finding.verdict}, not VULNERABLE -- nothing to fix"
        )
    return finding