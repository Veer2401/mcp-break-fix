from pathlib import Path

from mcp_break_fix.agents.apply import ApplyError, apply_to_original, backup_original
from mcp_break_fix.agents.patch import PatchEdit, ProposedFix

SOURCE = "def run_calc(formula):\n    return str(eval(formula))\n"

GOOD_FIX = ProposedFix(
    edits=[PatchEdit(old_str="eval(formula)", new_str="safe_eval(formula)")],
    explanation="replace eval with a safer evaluator",
)

BAD_FIX = ProposedFix(
    edits=[PatchEdit(old_str="this text is not in the source", new_str="x")],
    explanation="an edit that cannot be applied",
)


def _make_server(tmp_path: Path) -> Path:
    server_path = tmp_path / "server.py"
    server_path.write_text(SOURCE)
    return server_path


def test_apply_writes_the_patched_source(tmp_path, monkeypatch):
    import mcp_break_fix.agents.apply as apply_module
    monkeypatch.setattr(apply_module, "BACKUPS_DIR", tmp_path / "backups")

    server_path = _make_server(tmp_path)
    apply_to_original(server_path, GOOD_FIX)

    assert "safe_eval(formula)" in server_path.read_text()


def test_apply_makes_a_backup_with_the_original_content(tmp_path, monkeypatch):
    import mcp_break_fix.agents.apply as apply_module
    monkeypatch.setattr(apply_module, "BACKUPS_DIR", tmp_path / "backups")

    server_path = _make_server(tmp_path)
    backup_path = apply_to_original(server_path, GOOD_FIX)

    assert backup_path.exists()
    assert backup_path.read_text() == SOURCE  # the ORIGINAL text, before patching


def test_apply_refuses_a_patch_that_no_longer_matches(tmp_path, monkeypatch):
    import mcp_break_fix.agents.apply as apply_module
    monkeypatch.setattr(apply_module, "BACKUPS_DIR", tmp_path / "backups")

    server_path = _make_server(tmp_path)
    original_text = server_path.read_text()

    try:
        apply_to_original(server_path, BAD_FIX)
        assert False, "expected ApplyError"
    except ApplyError:
        pass

    # The file must be untouched when the patch is rejected.
    assert server_path.read_text() == original_text


def test_backup_filename_includes_the_original_stem(tmp_path, monkeypatch):
    import mcp_break_fix.agents.apply as apply_module
    monkeypatch.setattr(apply_module, "BACKUPS_DIR", tmp_path / "backups")

    server_path = _make_server(tmp_path)
    backup_path = backup_original(server_path)

    assert backup_path.stem.startswith("server_")
    assert backup_path.suffix == ".py"