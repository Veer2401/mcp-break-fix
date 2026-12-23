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


def _require(state: AgentState, key: str):
    # Pull a value we KNOW must be set by this point in the graph (an earlier
    # node always fills it in first). Raising clearly beats a silent KeyError,
    # and it satisfies the type checker's TypedDict(total=False) rule without
    # pretending every field is always present.
    value = state.get(key)
    if value is None:
        raise RuntimeError(f"expected '{key}' to be set in state by this point in the graph")
    return value


async def node_inspect(state: AgentState) -> dict:
    server_path = Path(_require(state, "server_path")).resolve()
    profile = await inspect_server(server_path)
    print(f"inspected {server_path.name}: {len(profile.tools)} tool(s)")
    for t in profile.tools:
        print(f"  - {t.name}({', '.join(p.name for p in t.params)})")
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
        # The model failed or is unreachable: continue with an empty plan.
        # The baseline (built in node_attack) still runs, so the loop doesn't stop here.
        print(f"planning failed, continuing with baseline only ({e})")
        return {"accepted": [], "rejected": [], "plan_attempts": 0}


def node_approve(state: AgentState) -> dict:
    # This is the pause point. Nothing destructive has happened yet: no server
    # copy, no attacks. The person decides whether to proceed.
    profile = _require(state, "profile")
    accepted = state.get("accepted", [])
    rejected = state.get("rejected", [])
    attempts = state.get("plan_attempts", 0)

    print(f"\n=== PLAN (model attempts: {attempts}) ===")
    if accepted:
        for a in accepted:
            print(f"  ACCEPT  {a.kind:<20} {a.tool}({a.argument})  -- {a.rationale}")
    else:
        print("  (model proposed nothing usable; the baseline will still run)")
    for r in rejected:
        print(f"  REJECT  {r.attack.kind} {r.attack.tool}({r.attack.argument}) -- {r.reason}")

    total_baseline = len(baseline_cases(profile))
    print(f"\nThe baseline will additionally run every attack kind on every text argument "
          f"({total_baseline} case(s) total, model's picks included).")
    print("Nothing has been attacked yet. A disposable copy of the server will be used; "
          "the original file is never touched.")

    answer = input("\nProceed with these attacks? [y/N] ").strip().lower()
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
    print(f"\nrunning {len(all_cases)} case(s) in the sandbox...")

    with workspace(original_dir) as copy_dir:
        plant_canary(copy_dir)
        with helper_servers():
            findings = [await run_case(copy_dir / "server.py", case) for case in all_cases]

    after = hash_folder(original_dir)
    return {"findings": findings, "isolation_ok": before == after}


def node_summarize(state: AgentState) -> dict:
    findings = _require(state, "findings")
    s = build_summary(findings)
    print("\n=== RESULT ===")
    for f in findings:
        print(f"{f.verdict:<13} {f.case_id:<40} {f.evidence}")
    print(f"\n{s['vulnerable']} vulnerable, {s['safe']} safe, {s['inconclusive']} inconclusive")
    print(f"original server unchanged: {state.get('isolation_ok')}")

    write_reports(findings, Path("reports"), Path(_require(state, "server_path")))
    print("reports written to reports/")
    return {}


def route_after_approval(state: AgentState) -> str:
    # Decides which edge to follow after node_approve. "attack" or "end" must
    # match the names used in add_conditional_edges below.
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