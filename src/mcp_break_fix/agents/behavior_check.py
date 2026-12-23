from pathlib import Path

from fastmcp import Client

from mcp_break_fix.agents.profile import ServerProfile, ToolInfo
from mcp_break_fix.toolkit.runner import make_transport


class BehaviorCheck:
    def __init__(self, passed: bool, tool_list_intact: bool, broken_tools: list[str], details: str):
        self.passed = passed
        self.tool_list_intact = tool_list_intact
        self.broken_tools = broken_tools  # tools where a working call before now fails after
        self.details = details


# Placeholder values per type, varied one parameter at a time. These are NOT
# guaranteed to be valid input for any given tool (e.g. "test" is not a real
# filename) -- that's fine, because we never judge success in isolation, only
# whether the SAME attempt's outcome changed between before and after.
_STRING_ATTEMPTS = ["test", "example", "1", "a"]
_OTHER_ATTEMPTS = {
    "integer": [1, 0, 2],
    "number": [1.0, 0.0],
    "boolean": [True, False],
}


def _smoke_attempts(param_type: str) -> list[object]:
    return _OTHER_ATTEMPTS.get(param_type, _STRING_ATTEMPTS)


def build_smoke_attempts(tool: ToolInfo) -> list[dict]:
    # One arg-dict per attempt: vary one required param at a time, holding
    # the rest at their first attempt value.
    required = [p for p in tool.params if p.required]
    if not required:
        return [{}]
    base = {p.name: _smoke_attempts(p.type)[0] for p in required}
    attempts = []
    for param in required:
        for value in _smoke_attempts(param.type):
            attempts.append({**base, param.name: value})
    return attempts


async def run_smoke_attempts(server_path: Path, profile: ServerProfile) -> dict[str, list[bool]]:
    # For each tool, the same list of attempts, recorded as True/False
    # (did THIS specific call succeed). Comparing two calls of this against
    # the same server before and after a patch is what catches real breakage.
    outcomes: dict[str, list[bool]] = {}
    for tool in profile.tools:
        results = []
        for args in build_smoke_attempts(tool):
            try:
                async with Client(make_transport(server_path)) as client:
                    await client.call_tool(tool.name, args)
                results.append(True)
            except Exception:
                results.append(False)
        outcomes[tool.name] = results
    return outcomes


async def check_tool_list(server_path: Path, profile: ServerProfile) -> bool:
    try:
        async with Client(make_transport(server_path)) as client:
            live_tools = await client.list_tools()
    except Exception:
        return False
    live_names = {t.name for t in live_tools}
    original_names = {t.name for t in profile.tools}
    return live_names == original_names


def compare_behavior(
    before_outcomes: dict[str, list[bool]],
    after_outcomes: dict[str, list[bool]],
    tool_list_ok: bool,
) -> BehaviorCheck:
    # A tool is only "broken" if some attempt that WORKED before now FAILS
    # after, at the same attempt index. An attempt that already failed
    # before (a placeholder that was never a real resource) failing again
    # is expected, not evidence the patch broke anything.
    broken_tools = []
    for name, before_results in before_outcomes.items():
        after_results = after_outcomes.get(name, [])
        if any(b and not a for b, a in zip(before_results, after_results)):
            broken_tools.append(name)

    passed = tool_list_ok and not broken_tools
    details = (
        f"tool list intact: {tool_list_ok}; "
        f"{len(broken_tools)} tool(s) regressed on a call that worked before the patch"
    )
    return BehaviorCheck(passed=passed, tool_list_intact=tool_list_ok,
                         broken_tools=broken_tools, details=details)