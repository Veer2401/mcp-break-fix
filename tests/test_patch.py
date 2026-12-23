import pytest

from mcp_break_fix.agents.patch import PatchEdit, PatchError, ProposedFix, apply_patch

SOURCE = "def run_calc(formula):\n    return str(eval(formula))\n"

def test_apply_single_edit():
    fix = ProposedFix(
        edits=[PatchEdit(old_str="eval(formula)", new_str="safe_eval(formula)")],
        explanation="replace eval with a restricted evaluator",
    )
    result = apply_patch(SOURCE, fix)
    assert result == "def run_calc(formula):\n    return str(safe_eval(formula))\n"

def test_rejects_old_str_not_found():
    fix = ProposedFix(
        edits=[PatchEdit(old_str="this text does not exist", new_str="x")],
        explanation="placeholder explanation text",
    )
    with pytest.raises(PatchError):
        apply_patch(SOURCE, fix)


def test_rejects_old_str_matching_more_than_once():
    source = "x = 1\nx = 1\n"  # "x = 1" appears twice
    fix = ProposedFix(
        edits=[PatchEdit(old_str="x = 1", new_str="x = 2")],
        explanation="placeholder explanation text",
    )
    with pytest.raises(PatchError):
        apply_patch(source, fix)


def test_edits_apply_in_order_and_can_build_on_each_other():
    fix = ProposedFix(
        edits=[
            PatchEdit(old_str="eval(formula)", new_str="PLACEHOLDER"),
            PatchEdit(old_str="PLACEHOLDER", new_str="safe_eval(formula)"),
        ],
        explanation="two-step edit to prove ordering works",
    )
    result = apply_patch(SOURCE, fix)
    assert "safe_eval(formula)" in result


def test_empty_edits_list_leaves_source_unchanged():
    fix = ProposedFix(edits=[], explanation="no changes needed for this finding")
    assert apply_patch(SOURCE, fix) == SOURCE