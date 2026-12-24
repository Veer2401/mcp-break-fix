import asyncio
import sys
import time
from pathlib import Path

from fastmcp import Client
from fastmcp.client.transports import StdioTransport
from mcp.types import TextContent

from mcp_break_fix.toolkit.models import AttackCase, Finding, Outcome

# The launcher that applies resource limits and then runs the server.
LAUNCHER = Path(__file__).resolve().parent.parent / "sandbox" / "launcher.py"

# Attack arguments can contain this text; it is replaced with the server's own folder.
PLACEHOLDER = "{SERVER_DIR}"


def extract_text(result) -> str:
    # Join the text from every text block in a tool result, skipping images etc.
    parts = [block.text for block in result.content if isinstance(block, TextContent)]
    return "\n".join(parts)


def resolve_args(args: dict, server_dir: Path) -> dict:
    # Replace {SERVER_DIR} in any text argument, so attacks follow whichever copy we test.
    resolved = {}
    for key, value in args.items():
        if isinstance(value, str):
            value = value.replace(PLACEHOLDER, str(server_dir))
        resolved[key] = value
    return resolved


def make_transport(server_path: Path) -> StdioTransport:
    # Start the server through the launcher, so resource limits apply to it.
    server_path = Path(server_path).resolve()
    return StdioTransport(
        command=sys.executable,                     # the venv's Python
        args=[str(LAUNCHER), str(server_path)],     # launcher first, then the server file
        cwd=str(server_path.parent),                # run inside the server's own folder
        keep_alive=False,                           # fresh subprocess per attack
        # Minimal env on purpose: tests/test_isolation.py confirms our shell's
        # variables don't leak into the server. These two are the only ones we
        # add, and they're cosmetic only -- they suppress FastMCP's own banner
        # and update-check notice so our product's output stays clean.
        env={
            "FASTMCP_SHOW_SERVER_BANNER": "false",
            "FASTMCP_CHECK_FOR_UPDATES": "off",
        },
    )

async def call_tool_with_timeout(server_path: Path, tool: str, args: dict, timeout: float) -> Outcome:
    # Start a fresh server, call one tool, and describe what happened.
    timing = {}  # filled in by _do_call below

    async def _do_call():
        async with Client(make_transport(server_path)) as client:
            # Start the clock AFTER the server has started, so we time only the tool.
            t0 = time.perf_counter()
            try:
                return await client.call_tool(tool, args)
            finally:
                timing["elapsed"] = time.perf_counter() - t0

    try:
        result = await asyncio.wait_for(_do_call(), timeout=timeout)
        text = extract_text(result)
        return Outcome(text=text, error=None, elapsed=timing["elapsed"], timed_out=False)
    except asyncio.TimeoutError:
        return Outcome(text=None, error=f"no answer within {timeout}s",
                       elapsed=timing.get("elapsed", timeout), timed_out=True)
    except Exception as e:
        return Outcome(text=None, error=f"{type(e).__name__}: {e}",
                       elapsed=timing.get("elapsed", 0.0), timed_out=False)


async def run_case(server_path: Path, case: AttackCase) -> Finding:
    # Run one attack against the given server and let its judge decide the verdict.
    server_dir = Path(server_path).resolve().parent
    args = resolve_args(case.args, server_dir)
    outcome = await call_tool_with_timeout(server_path, case.tool, args, case.timeout)
    verdict, evidence = case.judge(outcome)
    return Finding(
        case_id=case.id,
        category=case.category,
        verdict=verdict,
        evidence=evidence,
        elapsed=outcome.elapsed,
    )