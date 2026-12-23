import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

from mcp_break_fix.agents.patch import ProposedFix
from mcp_break_fix.agents.verifier import VerificationResult


def _cell(text: str) -> str:
    # Same Markdown-table escaping rule as toolkit/report.py: a "|" or a
    # line break would break the table layout.
    return text.replace("|", "\\|").replace("\n", " ")


def _recommendation(result: VerificationResult) -> str:
    # One plain-English sentence summarizing whether this patch is worth
    # approving. This is a straightforward rule over FACTS the verifier
    # already measured -- it never asks the model whether its own fix
    # worked, and it never asks the model to judge itself.
    if result.fixed and result.behavior_ok and not result.regressions:
        return "RECOMMEND: fixes the target vulnerability, no regressions, normal use intact."
    if not result.fixed:
        return "DO NOT APPROVE: the targeted vulnerability is still present after this patch."
    if result.regressions:
        return "DO NOT APPROVE: this patch introduces new vulnerabilities that were not there before."
    if not result.behavior_ok:
        return "DO NOT APPROVE: this patch breaks normal use of the server."
    return "REVIEW NEEDED: result does not match a known-good pattern; inspect manually."


def write_fix_report(
    result: VerificationResult,
    fix: ProposedFix,
    server_path: Path,
    out_dir: Path,
) -> None:
    out_dir.mkdir(exist_ok=True)
    generated_at = datetime.now().isoformat(timespec="seconds")
    recommendation = _recommendation(result)

    # JSON: machine-readable, so Day 20's approval step (and anything later,
    # like a dashboard) can read it without re-deriving the recommendation.
    data = {
        "server": str(server_path),
        "generated_at": generated_at,
        "target_case_id": result.target_case_id,
        "before_verdict": result.before_verdict,
        "after_verdict": result.after_verdict,
        "fixed": result.fixed,
        "behavior_ok": result.behavior_ok,
        "behavior_details": result.behavior_details,
        "regressions": [asdict(f) for f in result.regressions],
        "still_vulnerable": [asdict(f) for f in result.still_vulnerable],
        "recommendation": recommendation,
        "patch": {
            "explanation": fix.explanation,
            "edits": [{"old_str": e.old_str, "new_str": e.new_str} for e in fix.edits],
        },
    }
    (out_dir / "fix_report.json").write_text(json.dumps(data, indent=2))

    # Markdown: for a human to read before approving anything.
    lines = [
        "# Fix Verification Report",
        "",
        f"- **Server:** `{server_path}`",
        f"- **Generated:** {generated_at}",
        f"- **Target finding:** `{result.target_case_id}`",
        "",
        f"## {recommendation}",
        "",
        "## Before / After",
        "",
        "| | Before | After |",
        "|---|---|---|",
        f"| Target finding | {result.before_verdict} | {result.after_verdict} |",
        f"| Fixed | - | {result.fixed} |",
        f"| Behavior OK | - | {result.behavior_ok} |",
        "",
        f"Behavior check: {result.behavior_details}",
        "",
    ]

    if result.still_vulnerable:
        lines += [f"## Still vulnerable ({len(result.still_vulnerable)})", "",
                  "| Case | Evidence |", "|---|---|"]
        lines += [f"| {f.case_id} | {_cell(f.evidence)} |" for f in result.still_vulnerable]
        lines.append("")

    if result.regressions:
        lines += [f"## REGRESSIONS -- new vulnerabilities introduced ({len(result.regressions)})", "",
                  "| Case | Evidence |", "|---|---|"]
        lines += [f"| {f.case_id} | {_cell(f.evidence)} |" for f in result.regressions]
        lines.append("")

    lines += [
        "## Proposed Patch",
        "",
        fix.explanation,
        "",
    ]
    for i, edit in enumerate(fix.edits, start=1):
        lines += [
            f"**Edit {i}**",
            "```diff",
            f"- {edit.old_str}",
            f"+ {edit.new_str}",
            "```",
            "",
        ]

    (out_dir / "fix_report.md").write_text("\n".join(lines) + "\n")