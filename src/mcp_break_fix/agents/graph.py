from pathlib import Path

from langgraph.graph import END, StateGraph

from mcp_break_fix.agents.attack_library import baseline_cases, build_cases
from mcp_break_fix.agents.llm import LLMError, OllamaLLM
from mcp_break_fix.agents.planner import PlanError, plan_attacks
from mcp_break_fix.agents.profile import inspect_server
from mcp_break_fix.agents.state import AgentState
from mcp_break_fix.sandbox.canary import plant_canary
from mcp_break_fix.sandbox.helpers import helper_servers
from mcp_break_fix.sandbox.workspace import hash_folder, workspace
from mcp_break_fix.toolkit.report import build_summary, write_reports
from mcp_break_fix.toolkit.runner import run_case
from mcp_break_fix import ui


def _require(state: AgentState, key: str):
    value = state.get(key)
    if value is None:
        raise RuntimeError(f"expected '{key}' to be set in state by this point in the graph")
    return value


async def node_inspect(state: AgentState) -> dict:
    server_path = Path(_require(state, "server_path")).resolve()
    profile = await inspect_server(server_path)
    ui.banner(f"Scanning {server_path.name}")
    ui.info(f"Found {len(profile.tools)} tool(s) to test:")
    for t in profile.tools:
        ui.info(f"  • {t.name}({', '.join(p.name for p in t.params)})")
    return {"profile": profile}


async def node_plan(state: AgentState) -> dict:
    profile = _require(state, "profile")
    llm = OllamaLLM()
    try:
        result = plan_attacks(llm, profile)
        return {
            "accepted": result.accepted,
            "rejected": result.rejected,
            "plan_attempts": result.attempts,
        }
    except (LLMError, PlanError) as e:
        ui.warn(f"AI planning unavailable, using the full standard check list instead ({e})")
        return {"accepted": [], "rejected": [], "plan_attempts": 0}


def node_approve(state: AgentState) -> dict:
    profile = _require(state, "profile")
    accepted = state.get("accepted", [])
    rejected = state.get("rejected", [])

    ui.banner("Security Plan")
    if accepted:
        for a in accepted:
            ui.info(f"• {a.kind.replace('_', ' ').title()} — {a.tool}({a.argument})")
            ui.info(f"    reason: {a.rationale}")
    else:
        ui.info("No AI-suggested checks; the full standard check list will still run.")
    if rejected:
        ui.info(f"({len(rejected)} suggestion(s) skipped as not applicable)")

    total_baseline = len(baseline_cases(profile))
    ui.info(f"\nTotal checks to run: {total_baseline}")
    ui.info("Nothing has been tested yet. A disposable copy of your server is used;")
    ui.info("the original file is never touched.")

    answer = input("\nProceed with these checks? [y/N] ").strip().lower()
    return {"approved": answer == "y"}


async def node_attack(state: AgentState) -> dict:
    server_path = Path(_require(state, "server_path")).resolve()
    profile = _require(state, "profile")
    accepted = state.get("accepted", [])
    original_dir = server_path.parent
    before = hash_folder(original_dir)

    model_cases = [c for a in accepted for c in build_cases(a)]
    base_cases = baseline_cases(profile)
    seen = {(c.tool, tuple(c.args.items())) for c in base_cases}
    extra = [c for c in model_cases if (c.tool, tuple(c.args.items())) not in seen]
    all_cases = base_cases + extra

    ui.step(f"Running {len(all_cases)} security check(s)...")

    with workspace(original_dir) as copy_dir:
        plant_canary(copy_dir)
        with helper_servers():
            findings = [await run_case(copy_dir / "server.py", case) for case in all_cases]

    after = hash_folder(original_dir)
    return {"findings": findings, "isolation_ok": before == after}


def node_summarize(state: AgentState) -> dict:
    findings = _require(state, "findings")
    s = build_summary(findings)

    ui.banner("Results")
    for f in findings:
        mark = "⚠" if f.verdict == "VULNERABLE" else "✓" if f.verdict == "SAFE" else "?"
        label = f.case_id.replace("-", " ").replace("_", " ")
        ui.info(f"{mark} {label}: {f.verdict}")

    ui.info(f"\n{s['vulnerable']} issue(s) found, {s['safe']} check(s) passed, "
            f"{s['inconclusive']} inconclusive")
    if state.get("isolation_ok"):
        ui.success("Your original file was not modified")
    else:
        ui.error("The original file's integrity could not be confirmed")

    write_reports(findings, Path("reports"), Path(_require(state, "server_path")))
    ui.success("Full report saved to reports/report.md")
    return {}


def route_after_approval(state: AgentState) -> str:
    return "attack" if state.get("approved") else "end"


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("inspect", node_inspect)
    graph.add_node("plan", node_plan)
    graph.add_node("approve", node_approve)
    graph.add_node("attack", node_attack)
    graph.add_node("summarize", node_summarize)

    graph.set_entry_point("inspect")
    graph.add_edge("inspect", "plan")
    graph.add_edge("plan", "approve")
    graph.add_conditional_edges("approve", route_after_approval, {"attack": "attack", "end": END})
    graph.add_edge("attack", "summarize")
    graph.add_edge("summarize", END)

    return graph.compile()