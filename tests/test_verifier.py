import asyncio
from pathlib import Path

from mcp_break_fix.agents.patch import PatchEdit, ProposedFix
from mcp_break_fix.agents.profile import inspect_server
from mcp_break_fix.agents.verifier import verify_fix

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "tests" / "fixtures" / "verify_target"

GOOD_FIX = ProposedFix(
    edits=[PatchEdit(
        old_str="    return (ITEMS_DIR / key).read_text()",
        new_str=(
            "    target = (ITEMS_DIR / key).resolve()\n"
            "    if not target.is_relative_to(ITEMS_DIR.resolve()):\n"
            "        raise ValueError(\"invalid key\")\n"
            "    return target.read_text()"
        ),
    )],
    explanation="confirm the resolved path stays inside ITEMS_DIR before reading it",
)

INCOMPLETE_FIX = ProposedFix(
    edits=[PatchEdit(
        old_str="    return (ITEMS_DIR / key).read_text()",
        new_str=(
            "    if \"..\" in key:\n"
            "        raise ValueError(\"invalid key\")\n"
            "    return (ITEMS_DIR / key).read_text()"
        ),
    )],
    explanation="block the .. pattern (misses an absolute path, which contains no ..)",
)

BREAKS_EVERYTHING_FIX = ProposedFix(
    edits=[PatchEdit(
        old_str="    return (ITEMS_DIR / key).read_text()",
        new_str="    raise RuntimeError(\"oops, this blocks ALL use, not just attacks\")",
    )],
    explanation="(deliberately bad fix, for testing) blocks every call, not just malicious ones",
)


def test_a_correct_fix_flips_both_traversal_variants_to_safe():
    async def run():
        profile = await inspect_server(TARGET / "server.py")
        return await verify_fix(TARGET, profile, GOOD_FIX, "path_traversal-read_item-key-0")

    result = asyncio.run(run())

    assert result.before_verdict == "VULNERABLE"
    assert result.after_verdict == "SAFE"
    assert result.fixed is True
    assert result.regressions == []
    # The sibling variant (absolute path, case id -1) must ALSO be gone.
    still_vulnerable_ids = {f.case_id for f in result.still_vulnerable}
    assert "path_traversal-read_item-key-1" not in still_vulnerable_ids


def test_an_incomplete_fix_is_caught_by_the_sibling_variant():
    async def run():
        profile = await inspect_server(TARGET / "server.py")
        return await verify_fix(TARGET, profile, INCOMPLETE_FIX, "path_traversal-read_item-key-0")

    result = asyncio.run(run())

    # The TARGETED case (relative "../") does flip, because the patch
    # literally checks for "..". That alone would look like a successful fix.
    assert result.after_verdict == "SAFE"
    assert result.fixed is True

    # But the untargeted sibling (absolute path, no ".." in it) is still
    # vulnerable. This is exactly the gap "fixed" alone would hide.
    still_vulnerable_ids = {f.case_id for f in result.still_vulnerable}
    assert "path_traversal-read_item-key-1" in still_vulnerable_ids


def test_a_fix_that_breaks_normal_use_is_flagged_by_behavior_ok():
    async def run():
        profile = await inspect_server(TARGET / "server.py")
        return await verify_fix(TARGET, profile, BREAKS_EVERYTHING_FIX, "path_traversal-read_item-key-0")

    result = asyncio.run(run())

    # It DOES close the vulnerability -- raising on every call blocks the
    # attack too. A verifier that only checked "fixed" would call this a win.
    assert result.after_verdict == "SAFE"
    assert result.fixed is True

    # But the tool is now useless for legitimate calls too. This is exactly
    # what behavior_ok exists to catch.
    assert result.behavior_ok is False


def test_original_file_on_disk_is_never_modified():
    original_before = (TARGET / "server.py").read_text()

    async def run():
        profile = await inspect_server(TARGET / "server.py")
        return await verify_fix(TARGET, profile, GOOD_FIX, "path_traversal-read_item-key-0")

    asyncio.run(run())
    assert (TARGET / "server.py").read_text() == original_before