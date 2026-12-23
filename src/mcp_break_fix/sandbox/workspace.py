import hashlib
import shutil
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

# Use the current working directory (where the user runs the command from),
# never a path inside the installed package -- site-packages/ is often
# read-only, and even when writable, polluting it is bad practice.
WORKDIR_ROOT = Path(os.getcwd()) / ".workdir"

# Things we never copy or hash: Python caches and macOS clutter.
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".venv", ".DS_Store")


def create_workspace(source_dir: Path) -> Path:
    # Copy source_dir into a fresh folder under .workdir/ and return the copy's path.
    source_dir = Path(source_dir).resolve()
    if not source_dir.is_dir():
        raise ValueError(f"not a folder: {source_dir}")

    WORKDIR_ROOT.mkdir(exist_ok=True)
    # mkdtemp creates a new folder with a unique name like run-k3j2x9ab,
    # so two runs can never collide or reuse each other's leftovers.
    run_dir = Path(tempfile.mkdtemp(prefix="run-", dir=WORKDIR_ROOT))
    copy_dir = run_dir / source_dir.name
    shutil.copytree(source_dir, copy_dir, ignore=IGNORE)
    return copy_dir


def cleanup_workspace(copy_dir: Path) -> None:
    # Delete a copy made by create_workspace.
    run_dir = Path(copy_dir).resolve().parent

    # SAFETY CHECK: only ever delete a folder that sits directly inside .workdir/.
    # Without this, a bug in the path could delete a folder you care about.
    if run_dir.parent != WORKDIR_ROOT.resolve():
        raise ValueError(f"refusing to delete a folder outside .workdir: {run_dir}")

    shutil.rmtree(run_dir, ignore_errors=True)


def hash_folder(folder: Path) -> str:
    # Return one fingerprint for everything in a folder (names and contents).
    # If any file is added, removed, renamed or edited, the fingerprint changes.
    folder = Path(folder)
    digest = hashlib.sha256()
    for path in sorted(folder.rglob("*")):  # sorted, so the order is always the same
        if not path.is_file():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc" or path.name == ".DS_Store":
            continue
        digest.update(path.relative_to(folder).as_posix().encode())  # the file's name
        digest.update(path.read_bytes())                              # and its contents
    return digest.hexdigest()


@contextmanager
def workspace(source_dir: Path):
    # Use as:  with workspace(folder) as copy_dir: ...
    # The copy is created on entry and ALWAYS deleted on exit, even after an error.
    copy_dir = create_workspace(source_dir)
    try:
        yield copy_dir
    finally:
        cleanup_workspace(copy_dir)