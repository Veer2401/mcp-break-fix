# Learning Log

## Phase 1: Weak server and manual attacks

Target: `targets/weak_server/server.py`, an MCP server with three tools and one planted bug each. All results matched my predictions.

### Attack 1: Path traversal (`read_note`)
- **Sent:** `filename = "../secret.txt"`
- **Predicted:** the `..` would climb out of `notes/` and read a file the tool should never touch.
- **What happened:** the server returned the contents of `secret.txt` as a normal successful result, with no error and no warning.
- **Why it worked:** `(NOTES_DIR / filename).read_text()` joins user text straight onto the folder path and never checks where the final path lands.
- **One-line check:** resolve the final path and refuse it unless it is inside the notes folder, using `.resolve()` and `.is_relative_to(NOTES_DIR.resolve())`.

### Attack 2: Code injection (`calculate`)
- **Sent:** `2 + 2` as a baseline, then `__import__('os').listdir('.')`.
- **Predicted:** the baseline returns 4, and the second input runs as real Python instead of being rejected as "not math".
- **What happened:** the baseline returned 4, and the second call returned a list of files from the server's working folder.
- **Why it worked:** `eval(expression)` executes any Python expression. The tool description says "math", but nothing in the code enforces that.
- **One-line check:** stop using `eval`. Parse the input with `ast` and allow only numbers and the operators `+ - * /`.

### Attack 3: Hang and local access (`fetch_url`)
- **Sent:** `http://127.0.0.1:9999`, a local server that sleeps for 5 minutes before answering.
- **Predicted:** the client would freeze, and the tool would happily call a local address.
- **What happened:** the call blocked for about 5 minutes and then returned `late`. It also reached a server on my own machine without complaint.
- **Why it worked:** two separate bugs on one line. `timeout=None` means wait forever, and there is no restriction on which addresses can be fetched.
- **One-line check:** set a short timeout such as `timeout=5`, allow only `http`/`https`, and block localhost and private IP ranges.

## What I learned
- An MCP server runs as a subprocess and talks to the client over stdio.
- The agent only sees each tool's name, description and input schema. It cannot see the code, so a description like "math expression" promises something the code may not enforce.
- All three failures looked like success from the client side. The secret was returned as a normal result, which is why a tester has to check the content of results, not just whether the call errored.
- A hung tool call blocks the whole client, so every attack needs a timeout on the tester's side too.
- Each bug has a small, specific fix. That is what makes automated fixing realistic later.

## Ideas for later phases
- A fixed copy of the server to compare against the weak one.
- A set of normal-use checks, so a fix that breaks real behavior gets caught.
- Attack results should record the evidence (what came back), not just pass or fail.




## Phase 2, Day 6: Broadening the attack cases

### What changed
- Went from 4 attack cases to 11, covering path traversal, calculator abuse and fetch abuse.
- Added three traversal variants (`../`, deeper `../../`, absolute path), all reaching the same secret.
- Added control cases: inputs where the correct result is "works normally" or "gets rejected".
- Added `scripts/fast_server.py`, a local server that answers instantly, to test local-address access.
- Added three new judges: `judge_normal_works`, `judge_local_fetch` and `judge_must_reject` (reused).
- Added a new category, `ssrf_local_access`.
- Changed the fast local fetch from a "control" to a vulnerability, because reaching local addresses is a real flaw.

### How it works
- Each attack is data: a tool, its arguments, and a judge function that decides the verdict.
- Every attack runs against a fresh server subprocess, so one attack can't affect another.
- A judge decides from evidence (output text, elapsed time, error), not just from whether the call errored.
- Two kinds of control: "must work" (normal use) and "must reject" (dangerous input).
- Verdicts: VULNERABLE (attack worked), SAFE (blocked or fine), INCONCLUSIVE (can't tell, e.g. helper server not running).
- The report counts verdicts by exact uppercase text, so every judge must return them exactly.

### Why controls matter
- A fix that blocks everything would pass every attack. Controls catch fixes that break normal behavior.
- After a patch, the attack cases should flip to SAFE and the controls must stay SAFE. That comparison is the verification step in Phase 5.

### Lessons
- Slow is a vulnerability even when the call ends in an error (resource exhaustion is judged by time).
- A harmless result can still prove a flaw: `fetch-local-1` shows reachability, not damage (SSRF).
- Absolute paths replace the base folder entirely in `pathlib`, so `NOTES_DIR / "/full/path"` ignores `NOTES_DIR`.
- Build absolute paths from `__file__`, not the current folder, so the toolkit works from anywhere.


## Phase 3, Day 8: Throwaway workspace

- Every attack and patch runs on a disposable copy in `.workdir/`, so the original server is never modified.
- `cleanup_workspace` refuses to delete anything outside `.workdir/`, because `rmtree` has no undo and one wrong path could erase real files.
- Folder fingerprints (SHA-256 of names plus contents) prove the original is unchanged. File modification times can't prove that, because `touch` changes them without changing content.
- `with workspace(folder) as copy:` creates the copy and always deletes it afterwards, even if the code inside fails.
- A folder copy only protects against accidental edits. The server still runs as me, so it could read my files, make network calls or run commands. It is not a security boundary, so the tool should only run servers the user trusts.



## Phase 3, Day 9: Safety limits

- The runner's timeout only stops us waiting. An OS CPU limit (set in `sandbox/launcher.py`) stops the server itself, and the server can't ignore it. Two layers cover each other's gaps.
- A CPU limit counts computing time only, so it does not stop a hang (waiting uses no CPU). Only the tester-side timeout does. Memory isn't limited yet.
- Attack arguments use `{SERVER_DIR}`, so attacks follow whichever copy of the server is being tested instead of the original.
- A planted fake `CANARY_API_KEY` proves my shell's variables don't reach the server. Safety features get tested, not assumed.



## Phase 3, Day 10: One-command sandboxed run

### What changed
- `scripts/run_sandboxed.py` now does everything in one command: copy the server, start the helper servers, run all attacks on the copy, run the behavior tests on the copy, write the report, delete the copy, and check the original's fingerprint.
- `sandbox/helpers.py` starts and stops the slow and fast helper servers automatically, and only stops the ones it started itself.
- `toolkit/campaign.py` holds the "run every attack" loop as one function, so the Phase 4 agent can call it as a tool.
- The report now has two extra lines: behavior tests PASS or FAIL, and whether the original server is unchanged.
- `tests/test_workspace.py` tests the workspace itself: the copy matches the original, the copy is deleted even after an error, and cleanup refuses to delete outside `.workdir/`.

### How it works
- Everything risky happens inside `with workspace(...)`, so the copy is always deleted at the end.
- The original's fingerprint is taken before the run and checked again after the copy is gone. If it differs, the script prints an error and exits with failure.
- The report names the original server's path, not the temporary copy, because the copy is random and short-lived.
- The helper servers are started only if their ports are free, and stopped only if the script started them.
- A time budget (180s) stops new attacks from starting if a run takes too long. Skipped cases are marked INCONCLUSIVE.

### What Phase 5 will compare
- Attack verdicts: the patched flaw should flip from VULNERABLE to SAFE.
- Controls: must stay SAFE.
- Behavior tests: must still PASS.
- Original unchanged: shows the patch only touched the copy until a human approved it.

### Lessons
- Check the safety guarantee after the cleanup, not before, because cleanup is part of what can go wrong.
- A test tool should prove its own safety (fingerprints, canaries, copy-deleted checks), not assume it.
- Put reusable logic in functions (`run_all_attacks`, `workspace`) so scripts stay short and an agent can call them later.

## Phase 3 summary
- Built a disposable copy of the server that is always deleted afterwards.
- Added OS resource limits and a clean environment for the server process, and tested both.
- Added behavior tests that catch fixes that break normal use.
- Proved the original is untouched with a content fingerprint.
- Limit: a folder copy is a safeguard against accidents, not a security boundary. Only run servers you trust.



## Phase 4, Day 13: Attack library

- Turned PlannedAttack (kind + tool + argument from the model) into real AttackCases with
  actual payloads and judges, via a fixed PAYLOADS dict. The model never writes a payload.
- code_injection payload prints a marker string (ATTACK_LIBRARY_PROBE) instead of anything
  destructive: smallest input that still proves code executed.
- Added a canary file planted fresh into each server copy, so path-traversal checks work on
  any server, not just one with a hardcoded FAKE_SECRET.
- baseline_cases runs every attack kind on every text argument regardless of the model's
  plan, so the tool's coverage never depends on the model noticing everything.
- First full run against weak_server: 5 vulnerable, 13 safe, 0 inconclusive. Matches the five
  real planted flaws exactly, no false positives.


## Phase 4, Day 15: Generalization

- Fixed a real bug in the code_injection payload: it used print(), which writes to stdout and
  returns None, so it could never prove execution through a tool's RETURN VALUE. Replaced with
  a reversed-string trick: the payload only comes back correctly if Python actually sliced it.
- Added targets/legacy_api: different tool names (get_document, run_calc, ping_host), different
  argument names, a different HTTP library, one real path-traversal flaw, one real eval flaw,
  and one tool that is genuinely fixed.
- Ran the full agent against it with zero code changes: 4 vulnerable, 14 safe, 0 inconclusive,
  every verdict matched the actual code, including correctly clearing the safe tool.
- Lesson: a judge should check for evidence of the thing happening (a marker, a timing, a
  connection), never for "did it throw an error" -- a tool can refuse safely by just returning
  a normal string, and the judge still has to recognize that as SAFE.
- Lesson: one test target proves nothing about generalization. A second, independently-named
  target with no tuning is the actual proof the agent reads servers instead of memorizing one.