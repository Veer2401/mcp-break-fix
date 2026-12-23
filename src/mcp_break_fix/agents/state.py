from typing import TypedDict

from mcp_break_fix.agents.plan import PlannedAttack, Rejection
from mcp_break_fix.agents.profile import ServerProfile
from mcp_break_fix.toolkit.models import Finding


class AgentState(TypedDict, total=False):
    # Carried through the whole graph. total=False means a field can be
    # missing until the node that fills it in has run.
    server_path: str
    profile: ServerProfile
    accepted: list[PlannedAttack]
    rejected: list[Rejection]
    plan_attempts: int
    approved: bool
    findings: list[Finding]
    isolation_ok: bool