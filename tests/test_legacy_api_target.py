import asyncio
from pathlib import Path

from mcp_break_fix.agents.attack_library import baseline_cases
from mcp_break_fix.agents.profile import inspect_server
from mcp_break_fix.sandbox.canary import plant_canary
from mcp_break_fix.sandbox.workspace import workspace
from mcp_break_fix.toolkit.runner import run_case

LEGACY_API = Path(__file__).resolve().parent.parent / "targets" / "legacy_api"


def test_baseline_generalizes_to_a_server_with_different_tools_and_names():
    async def run():
        profile = await inspect_server(LEGACY_API / "server.py")
        with workspace(LEGACY_API) as copy_dir:
            plant_canary(copy_dir)
            cases = baseline_cases(profile)
            findings = [await run_case(copy_dir / "server.py", c) for c in cases]
        return {f.case_id: f.verdict for f in findings}

    verdicts = asyncio.run(run())

    # get_document(doc_id): same shape of bug as read_note, new names entirely.
    assert verdicts["path_traversal-get_document-doc_id-0"] == "VULNERABLE"
    assert verdicts["path_traversal-get_document-doc_id-1"] == "VULNERABLE"

    # run_calc(formula): real eval(), so the reversed-string probe proves it.
    assert verdicts["code_injection-run_calc-formula-0"] == "VULNERABLE"
    assert verdicts["resource_exhaustion-run_calc-formula-0"] == "VULNERABLE"

    # ping_host(address): rejects non-https and local addresses before ever
    # connecting, so both of these should come back SAFE, not just "skipped".
    assert verdicts["hang-ping_host-address-0"] == "SAFE"
    assert verdicts["local_access-ping_host-address-0"] == "SAFE"