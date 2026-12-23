from typing import Literal

from pydantic import BaseModel, Field

from mcp_break_fix.agents.profile import ServerProfile

# The ONLY attack types the agent may ask for. Each one maps to fixed payloads
# and a fixed judge that we write ourselves (Day 13). The model picks from this
# list; it can't invent a new kind.
AttackKind = Literal[
    "path_traversal",
    "code_injection",
    "resource_exhaustion",
    "hang",
    "local_access",
]

MAX_ATTACKS = 12  # a plan longer than this is rejected, whatever the model says


class PlannedAttack(BaseModel):
    kind: AttackKind
    tool: str       # which tool to attack
    argument: str   # which argument of that tool receives the payload
    rationale: str = Field(min_length=10)  # why this attack fits this tool


class AttackPlan(BaseModel):
    attacks: list[PlannedAttack]


class Rejection(BaseModel):
    attack: PlannedAttack
    reason: str


def validate_plan(
    plan: AttackPlan, profile: ServerProfile
) -> tuple[list[PlannedAttack], list[Rejection]]:
    # Check every planned attack against the real server. Returns the attacks that
    # passed and the ones rejected, each with a reason.
    tools = {t.name: t for t in profile.tools}
    accepted: list[PlannedAttack] = []
    rejected: list[Rejection] = []
    seen: set[tuple[str, str, str]] = set()

    for attack in plan.attacks:
        tool = tools.get(attack.tool)
        param = None
        if tool is not None:
            param = next((p for p in tool.params if p.name == attack.argument), None)
        key = (attack.kind, attack.tool, attack.argument)

        if len(accepted) >= MAX_ATTACKS:
            reason = f"plan too long (limit is {MAX_ATTACKS})"
        elif tool is None:
            reason = f"tool '{attack.tool}' does not exist on this server"
        elif param is None:
            reason = f"tool '{attack.tool}' has no argument '{attack.argument}'"
        elif param.type != "string":
            reason = f"argument '{attack.argument}' is {param.type}; these attacks need text"
        elif key in seen:
            reason = "duplicate of an attack already in the plan"
        else:
            seen.add(key)
            accepted.append(attack)
            continue

        rejected.append(Rejection(attack=attack, reason=reason))

    return accepted, rejected