import shutil
from datetime import datetime
from pathlib import Path

from mcp_break_fix.agents.patch import PatchError, ProposedFix, apply_patch

BACKUPS_DIR = Path(__file__).resolve().parent.parent / "backups"


class ApplyError(Exception):
    pass


def backup_original(server_path: Path) -> Path:
    # Copies the REAL file to backups/ with a timestamp, before anything is
    # touched. This is not the sandbox (that's throwaway); this is a safety
    # net for the one write that actually matters.
    BACKUPS_DIR.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = BACKUPS_DIR / f"{server_path.stem}_{stamp}{server_path.suffix}"
    shutil.copy2(server_path, backup_path)
    return backup_path


def apply_to_original(server_path: Path, fix: ProposedFix) -> Path:
    # Backs up first, then overwrites the REAL file with the patched source.
    # Only ever called after explicit human approval (see confirm_and_apply).
    source = server_path.read_text()
    try:
        patched = apply_patch(source, fix)
    except PatchError as e:
        raise ApplyError(f"patch no longer applies cleanly: {e}")

    try:
        compile(patched, "<patched>", "exec")
    except SyntaxError as e:
        raise ApplyError(f"patched source is not valid Python: {e}")

    backup_path = backup_original(server_path)
    server_path.write_text(patched)
    return backup_path


def confirm_and_apply(server_path: Path, fix: ProposedFix, recommendation: str) -> bool:
    # The human gate. Returns True if the patch was applied, False otherwise.
    # Never applies anything without an explicit "y" -- and when the
    # recommendation says not to, requires typing the longer phrase below,
    # not just "y", so an accidental Enter-key-mash can't override a warning.
    is_recommended = recommendation.startswith("RECOMMEND")

    print(f"\n{recommendation}")
    print(f"\nThis will OVERWRITE the real file: {server_path}")
    print(f"A backup will be made in {BACKUPS_DIR}/ first, regardless of your answer below.")

    if is_recommended:
        answer = input("\nApply this patch to the real file? [y/N] ").strip().lower()
        proceed = answer == "y"
    else:
        print("\nThe recommendation is AGAINST applying this patch.")
        answer = input('Type "apply anyway" to override, or press Enter to cancel: ').strip().lower()
        proceed = answer == "apply anyway"

    if not proceed:
        print("Not applied. Nothing was changed.")
        return False

    try:
        backup_path = apply_to_original(server_path, fix)
    except ApplyError as e:
        print(f"FAILED to apply: {e}")
        return False

    print(f"\nApplied. Original backed up to: {backup_path}")
    return True