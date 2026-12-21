import asyncio
from pathlib import Path

from agents.patch import PatchEdit, ProposedFix
from agents.profile import inspect_server
from agents.verifier import verify_fix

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


def test_original_file_on_disk_is_never_modified():
    original_before = (TARGET / "server.py").read_text()

    async def run():
        profile = await inspect_server(TARGET / "server.py")
        return await verify_fix(TARGET, profile, GOOD_FIX, "path_traversal-read_item-key-0")

    asyncio.run(run())
    assert (TARGET / "server.py").read_text() == original_before