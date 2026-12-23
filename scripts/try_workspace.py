import os
import subprocess
import sys
from pathlib import Path

from mcp_break_fix.sandbox.workspace import hash_folder, workspace

ORIGINAL = Path("targets/weak_server")

before = hash_folder(ORIGINAL)
print("original fingerprint:", before[:12])

with workspace(ORIGINAL) as copy_dir:
    print("copy created at:", copy_dir)
    print("copy matches original:", hash_folder(copy_dir) == before)

    # Run the behavior tests against the COPY. TARGET_SERVER is the variable
    # tests/test_behaviour.py reads to decide which server to test.
    env = {**os.environ, "TARGET_SERVER": str(copy_dir / "server.py")}
    result = subprocess.run([sys.executable, "-m", "pytest", "tests", "-q"], env=env)
    print("tests exit code (0 = all passed):", result.returncode)

    # Damage the copy on purpose, to prove edits stay inside the copy.
    with open(copy_dir / "server.py", "a") as f:
        f.write("\n# damaged on purpose\n")
    print("copy changed after edit:", hash_folder(copy_dir) != before)

print("copy folder deleted:", not copy_dir.exists())
print("original unchanged:", hash_folder(ORIGINAL) == before)