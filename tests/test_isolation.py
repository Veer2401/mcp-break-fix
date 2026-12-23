import asyncio
from pathlib import Path

from mcp_break_fix.sandbox.launcher import CPU_LIMIT
from mcp_break_fix.sandbox.workspace import workspace
from mcp_break_fix.toolkit.attacks import ATTACKS
from mcp_break_fix.toolkit.runner import call_tool_with_timeout, run_case

ROOT = Path(__file__).resolve().parent.parent
PROBE = ROOT / "tests" / "fixtures" / "env_probe_server.py"
ORIGINAL = ROOT / "targets" / "weak_server"


def call_probe(tool: str):
    return asyncio.run(call_tool_with_timeout(PROBE, tool, {}, timeout=15.0))


def test_parent_secrets_do_not_reach_server(monkeypatch):
    # Plant a fake secret in OUR environment, then ask the server what it can see.
    monkeypatch.setenv("CANARY_API_KEY", "should-not-leak")
    o = call_probe("env_names")
    assert o.error is None
    assert o.text is not None
    assert "CANARY_API_KEY" not in o.text


def test_cpu_limit_is_applied():
    # Proves the server really started through the launcher.
    o = call_probe("cpu_limit")
    assert o.error is None
    assert o.text == str(CPU_LIMIT)


def test_absolute_path_attack_follows_the_copy():
    case = next(c for c in ATTACKS if c.id == "traversal-absolute")
    with workspace(ORIGINAL) as copy_dir:
        # Give the COPY a different secret. If the attack reads it, the attack
        # follows the copy; if it printed the original's text, it would not.
        (copy_dir / "secret.txt").write_text("FAKE_SECRET=copy-version")
        finding = asyncio.run(run_case(copy_dir / "server.py", case))
    assert finding.verdict == "VULNERABLE"
    assert "copy-version" in finding.evidence