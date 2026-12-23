from pathlib import Path

import pytest

from mcp_break_fix.sandbox.workspace import cleanup_workspace, hash_folder, workspace

ORIGINAL = Path(__file__).resolve().parent.parent / "targets" / "weak_server"


def test_copy_matches_original_and_is_deleted():
    with workspace(ORIGINAL) as copy_dir:
        assert hash_folder(copy_dir) == hash_folder(ORIGINAL)
    assert not copy_dir.exists()


def test_copy_deleted_even_when_code_fails():
    # The "with" block must clean up even if the code inside raises an error.
    with pytest.raises(RuntimeError):
        with workspace(ORIGINAL) as copy_dir:
            raise RuntimeError("boom")
    assert not copy_dir.exists()


def test_cleanup_refuses_folders_outside_workdir(tmp_path):
    # tmp_path is a throwaway folder pytest makes for us, nowhere near .workdir.
    victim = tmp_path / "important"
    victim.mkdir()
    (victim / "file.txt").write_text("keep me")
    with pytest.raises(ValueError):
        cleanup_workspace(victim / "child")  # would delete `victim` if unchecked
    assert (victim / "file.txt").exists()