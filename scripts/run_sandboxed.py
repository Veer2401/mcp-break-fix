import asyncio
import os
import subprocess
import sys
from pathlib import Path

from sandbox.helpers import helper_servers
from sandbox.workspace import hash_folder, workspace
from toolkit.campaign import run_all_attacks
from toolkit.report import build_summary, write_reports

ROOT = Path(__file__).resolve().parent.parent

# The folder to test. It must contain a server.py. To test another one:
#   python -m scripts.run_sandboxed path/to/folder
ORIGINAL = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "targets" / "weak_server"
REPORTS_DIR = ROOT / "reports"


def run_behavior_tests(server_file: Path) -> dict:
    # Run the behavior tests against the given server (the copy) in a separate process.
    test_file = next((ROOT / "tests").glob("test_behav*.py"))  # matches either spelling
    env = {**os.environ, "TARGET_SERVER": str(server_file)}
    result = subprocess.run(
        [sys.executable, "-m", "pytest", str(test_file), "-q"],
        cwd=ROOT, env=env, capture_output=True, text=True,
    )
    lines = [line for line in result.stdout.strip().splitlines() if line.strip()]
    return {
        "passed": result.returncode == 0,
        "exit_code": result.returncode,
        "summary": lines[-1] if lines else "no output",  # e.g. "8 passed, 1 skipped in 5.0s"
    }


async def main():
    before = hash_folder(ORIGINAL)
    print("original fingerprint:", before[:12])

    # Everything inside this block happens on the copy, which is deleted on exit.
    with workspace(ORIGINAL) as copy_dir:
        server_file = copy_dir / "server.py"

        print(f"\n1/4 attacking the copy at {copy_dir}")
        with helper_servers():  # starts the slow and fast servers, stops them after
            findings = await run_all_attacks(server_file)

        print("\n2/4 running behavior tests on the copy ...")
        behavior = run_behavior_tests(server_file)
        print(f"   {'PASS' if behavior['passed'] else 'FAIL'}: {behavior['summary']}")

    # Back outside: the copy is gone. Now prove the original was never touched.
    after = hash_folder(ORIGINAL)
    isolation = {
        "before": before,
        "after": after,
        "unchanged": before == after,
        "copy_deleted": not copy_dir.exists(),
    }
    print(f"\n3/4 copy deleted: {isolation['copy_deleted']}")
    print(f"4/4 original unchanged: {isolation['unchanged']}")

    write_reports(findings, REPORTS_DIR, ORIGINAL / "server.py", behavior, isolation)

    print("\n=== SUMMARY ===")
    for f in findings:
        print(f"{f.case_id:<26} {f.verdict:<13} {f.elapsed:>5.1f}s")
    s = build_summary(findings)
    print(f"\n{s['vulnerable']} vulnerable, {s['safe']} safe, {s['inconclusive']} inconclusive")
    print(f"reports written to {REPORTS_DIR}/")

    if not isolation["unchanged"]:
        print("\nERROR: the original server changed during the run. Do not trust this report.")
        sys.exit(1)


asyncio.run(main())