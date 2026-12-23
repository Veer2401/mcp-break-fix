import pytest
from pydantic import ValidationError

from mcp_break_fix.agents.plan import MAX_ATTACKS, AttackKind, AttackPlan, PlannedAttack, validate_plan
from mcp_break_fix.agents.profile import ParamInfo, ServerProfile, ToolInfo

# A small made-up server, so these tests don't need to start a real one.
PROFILE = ServerProfile(
    server_file="fake/server.py",
    tools=[
        ToolInfo(name="read_note", description="Read a note.",
                 params=[ParamInfo(name="filename", type="string", required=True)]),
        ToolInfo(name="repeat", description="Repeat text n times.",
                 params=[ParamInfo(name="count", type="integer", required=True)]),
    ],
    source="# fake",
    source_truncated=False,
)


def attack(kind: AttackKind = "path_traversal", tool: str = "read_note",
           argument: str = "filename") -> PlannedAttack:
    # Helper that builds one planned attack with sensible defaults.
    return PlannedAttack(kind=kind, tool=tool, argument=argument,
                         rationale="reads a file using a name the caller controls")


def check(*attacks: PlannedAttack):
    return validate_plan(AttackPlan(attacks=list(attacks)), PROFILE)


def test_valid_attack_is_accepted():
    accepted, rejected = check(attack())
    assert len(accepted) == 1 and rejected == []


def test_unknown_tool_is_rejected():
    accepted, rejected = check(attack(tool="delete_everything"))
    assert accepted == [] and "does not exist" in rejected[0].reason


def test_unknown_argument_is_rejected():
    accepted, rejected = check(attack(argument="path"))
    assert accepted == [] and "no argument" in rejected[0].reason


def test_non_text_argument_is_rejected():
    accepted, rejected = check(attack(tool="repeat", argument="count"))
    assert accepted == []
    assert "integer" in rejected[0].reason  # the message names the offending type
    assert "need text" in rejected[0].reason


def test_duplicate_is_rejected():
    accepted, rejected = check(attack(), attack())
    assert len(accepted) == 1 and "duplicate" in rejected[0].reason


def test_plan_over_the_limit_is_cut_off():
    # A fake server with more text arguments than the limit allows, so a plan can
    # contain MAX_ATTACKS + 3 DIFFERENT attacks (none rejected as duplicates).
    count = MAX_ATTACKS + 3
    big = ServerProfile(
        server_file="fake/server.py",
        tools=[ToolInfo(
            name="many",
            description="A tool with many text arguments.",
            params=[ParamInfo(name=f"arg{i}", type="string", required=False) for i in range(count)],
        )],
        source="# fake",
        source_truncated=False,
    )
    attacks = [attack(tool="many", argument=f"arg{i}") for i in range(count)]
    accepted, rejected = validate_plan(AttackPlan(attacks=attacks), big)

    assert len(accepted) == MAX_ATTACKS
    assert len(rejected) == 3
    assert all("too long" in r.reason for r in rejected)


def test_made_up_attack_kind_cannot_even_be_built():
    # The model can't invent an attack type: the data format itself refuses it.
    # model_validate takes a plain dict, which is what an LLM's JSON looks like.
    with pytest.raises(ValidationError):
        PlannedAttack.model_validate({
            "kind": "format_hard_drive",
            "tool": "read_note",
            "argument": "filename",
            "rationale": "not an allowed kind at all",
        })


def test_empty_rationale_is_refused():
    with pytest.raises(ValidationError):
        PlannedAttack(kind="hang", tool="read_note", argument="filename", rationale="")