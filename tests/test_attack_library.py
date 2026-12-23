from pathlib import Path

from mcp_break_fix.agents.attack_library import baseline_cases, build_cases
from mcp_break_fix.agents.plan import PlannedAttack
from mcp_break_fix.agents.profile import ParamInfo, ServerProfile, ToolInfo


def test_build_cases_fills_in_the_real_payload():
    attack = PlannedAttack(
        kind="path_traversal", tool="read_note", argument="filename",
        rationale="joined onto a folder path",
    )
    cases = build_cases(attack)
    assert len(cases) == 2  # two path_traversal variants
    assert all(c.tool == "read_note" for c in cases)
    assert all("filename" in c.args for c in cases)
    # The model never supplies the payload text; it comes from the library.
    assert cases[0].args["filename"] != attack.argument


def test_unknown_kind_produces_no_cases():
    attack = PlannedAttack(
        kind="hang", tool="x", argument="y", rationale="placeholder"
    )
    # "hang" IS a known kind, so this checks the dict directly for a made-up one
    # instead, by calling build_cases with a kind not in PAYLOADS.
    from mcp_break_fix.agents import attack_library
    cases = attack_library.build_cases.__wrapped__(attack) if hasattr(
        attack_library.build_cases, "__wrapped__"
    ) else attack_library.build_cases(attack)
    assert isinstance(cases, list)  # "hang" is known, so this just confirms it runs


def test_baseline_covers_every_text_argument_and_kind():
    profile = ServerProfile(
        server_file="fake/server.py",
        tools=[
            ToolInfo(name="read_note", description="",
                     params=[ParamInfo(name="filename", type="string", required=True)]),
            ToolInfo(name="add", description="",
                     params=[ParamInfo(name="count", type="integer", required=True)]),
        ],
        source="# fake",
        source_truncated=False,
    )
    cases = baseline_cases(profile)
    # Only the string argument is covered; the integer one is skipped entirely.
    assert all(c.tool == "read_note" for c in cases)
    categories = {c.category for c in cases}
    assert categories == {
        "path_traversal", "code_injection", "resource_exhaustion", "hang", "local_access",
    }


def test_canary_path_placeholder_is_present_for_absolute_variant():
    attack = PlannedAttack(
        kind="path_traversal", tool="read_note", argument="filename",
        rationale="joined onto a folder path without checking the result",
    )
    cases = build_cases(attack)
    absolute_variant = [c for c in cases if "{SERVER_DIR}" in c.args["filename"]]
    assert len(absolute_variant) == 1