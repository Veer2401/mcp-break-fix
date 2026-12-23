import asyncio
import os

from mcp_break_fix.agents.graph import node_plan, route_after_approval
from mcp_break_fix.agents.profile import ParamInfo, ServerProfile, ToolInfo


def test_route_goes_to_attack_when_approved():
    assert route_after_approval({"approved": True}) == "attack"


def test_route_goes_to_end_when_not_approved():
    assert route_after_approval({"approved": False}) == "end"


def test_route_goes_to_end_when_approved_key_missing():
    # .get() returns None if the key was never set, which should also route to "end".
    assert route_after_approval({}) == "end"


def test_plan_node_falls_back_cleanly_when_llm_unreachable():
    profile = ServerProfile(
        server_file="fake/server.py",
        tools=[ToolInfo(name="read_note", description="",
                        params=[ParamInfo(name="filename", type="string", required=True)])],
        source="# fake",
        source_truncated=False,
    )
    # Point OllamaLLM at a port nothing is listening on, so it fails fast
    # instead of trying to reach the real Ollama server.
    os.environ["OLLAMA_HOST"] = "http://127.0.0.1:1"
    try:
        result = asyncio.run(node_plan({"profile": profile}))
    finally:
        del os.environ["OLLAMA_HOST"]

    assert result["accepted"] == []
    assert result["plan_attempts"] == 0