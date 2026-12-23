import asyncio
from pathlib import Path

from mcp_break_fix.agents.attack_library import baseline_cases, build_cases
from mcp_break_fix.agents.llm import LLMError, OllamaLLM
from mcp_break_fix.agents.planner import PlanError, plan_attacks
from mcp_break_fix.agents.profile import inspect_server
from mcp_break_fix.sandbox.canary import plant_canary
from mcp_break_fix.sandbox.helpers import helper_servers
from mcp_break_fix.sandbox.workspace import workspace
from mcp_break_fix.toolkit.report import build_summary, write_reports
from mcp_break_fix.toolkit.runner import run_case

ORIGINAL = Path("targets/weak_server")


async def main():
    profile = await inspect_server(ORIGINAL / "server.py")
    llm = OllamaLLM()

    try:
        result = plan_attacks(llm, profile)
        model_cases = [c for a in result.accepted for c in build_cases(a)]
        print(f"model proposed {len(model_cases)} runnable case(s) from {len(result.accepted)} accepted attack(s)")
    except (LLMError, PlanError) as e:
        print(f"model planning failed ({e}); using the baseline only")
        model_cases = []

    base_cases = baseline_cases(profile)
    print(f"baseline has {len(base_cases)} case(s) covering every attack kind on every text argument")

    # De-duplicate: the model's picks are often already in the baseline.
    seen_keys = {(c.tool, tuple(c.args.items())) for c in base_cases}
    extra = [c for c in model_cases if (c.tool, tuple(c.args.items())) not in seen_keys]
    all_cases = base_cases + extra
    print(f"running {len(all_cases)} case(s) total ({len(extra)} from the model were not already covered)\n")

    with workspace(ORIGINAL) as copy_dir:
        plant_canary(copy_dir)
        with helper_servers():
            findings = []
            for case in all_cases:
                finding = await run_case(copy_dir / "server.py", case)
                findings.append(finding)
                print(f"{finding.verdict:<13} {finding.case_id:<40} ({finding.elapsed:.1f}s) {finding.evidence}")

    s = build_summary(findings)
    print(f"\n{s['vulnerable']} vulnerable, {s['safe']} safe, {s['inconclusive']} inconclusive")
    write_reports(findings, Path("reports"), ORIGINAL / "server.py")
    print("reports written to reports/")


asyncio.run(main())