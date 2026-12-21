import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run_specific_behavior_tests(server_file: Path, test_file: Path | None) -> dict | None:
    # Returns None if no server-specific test file exists for this target
    # (e.g. legacy_api has none yet). Returns a result dict if it does.
    if test_file is None or not test_file.exists():
        return None

    env = {**os.environ, "TARGET_SERVER": str(server_file)}
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(test_file), "-q"],
        cwd=ROOT, env=env, capture_output=True, text=True,
    )
    lines = [line for line in result.stdout.strip().splitlines() if line.strip()]
    return {
        "passed": result.returncode == 0,
        "exit_code": result.returncode,
        "summary": lines[-1] if lines else "no output",
    }