# MCP Break-Fix — How It Works (Plain English)

## What is this project, in one sentence?

A tool that attacks an AI server to find security bugs, fixes them with AI,
and then attacks it again to prove the fix actually worked — all before
touching the real file.

## What is an MCP server, and why does this matter?

MCP (Model Context Protocol) is how AI agents connect to tools — reading
files, calling APIs, running calculations. A lot of these servers are
written quickly and have real bugs: letting you read files you shouldn't,
running code you send it, or freezing when given a bad input.

This project builds an AI agent whose whole job is to **find those bugs on
purpose**, try to **fix them**, and then **prove the fix worked** by
attacking it again — not just trusting that the AI's fix sounds right.

## The one rule behind everything

> **The AI model proposes. Fixed code decides.**

The AI is only ever allowed to suggest things — which attack to try, what
code to change. A separate, non-AI part of the program always checks:
is this suggestion even real? does it match the actual server? did it
actually work when I tried it again? The AI never gets to grade its own
homework.

---

## The whole flow, as a picture

PHASE 2-3: THE ATTACK ENGINE (no AI yet)
─────────────────────────────────────────
  11+ known attack types (path traversal, code injection, hangs, etc.)
         │
         ▼
  Run each attack → judge the result by EVIDENCE (not just "did it error")
         │
         ▼
  VULNERABLE / SAFE / INCONCLUSIVE → written to a report

PHASE 4: THE AGENT (AI added, safely)
─────────────────────────────────────────
  Point the agent at ANY MCP server
         │
         ▼
  Agent reads the server's real tools & inputs (inspect)
         │
         ▼
  Local AI model suggests which attacks to try (plan)
         │
         ▼
  Code double-checks the AI's suggestions are REAL
  (real tool names, real arguments — AI can't invent one)
         │
         ▼
  Show the plan to the HUMAN → wait for "yes" (approve)
         │
         ▼
  Run the attacks on a THROWAWAY COPY of the server (attack)
  (original file is never touched — proven with a fingerprint check)
         │
         ▼
  Print results + save report (summarize)

PHASE 5: THE FIX LOOP (the "prove it" part)
─────────────────────────────────────────
  Take ONE confirmed bug
         │
         ▼
  AI proposes a patch (small, exact text edit — not a full rewrite)
         │
         ▼
  Code checks: does the patch even apply? is it valid Python?
         │
         ▼
  Apply patch to a FRESH throwaway copy (never the real file yet)
         │
         ▼
  RE-RUN every attack + the "does normal use still work" tests
         │
         ▼
  Compare BEFORE vs AFTER:

Did the bug actually go away? (fixed)
Did anything that was safe break? (regression)
Does normal use still work? (behavior_ok)
│
▼
Write a recommendation: "RECOMMEND" or "DO NOT APPROVE"
│
▼
Show it to the HUMAN → wait for "yes"
│
▼
If yes: back up the real file, THEN apply the patch for real

PHASE 6: SHIPPING IT
─────────────────────────────────────────
  Package it as a real CLI tool (mcp-break-fix scan / fix)
         │
         ▼
  Publish to PyPI → anyone can run: pip install mcp-break-fix

---

## Every feature, explained simply

### 1. The attack library (Phase 2)
A list of known ways servers commonly break:
- **Path traversal** — tricking a "read this file" tool into reading a file
  it shouldn't (like `../../secret.txt`)
- **Code injection** — sending code instead of data, hoping the server
  actually runs it
- **Resource exhaustion** — sending something small that makes the server
  do a huge amount of work (like a giant math calculation)
- **Hang** — sending something that makes the server freeze forever
  because it has no timeout
- **SSRF / local access** — tricking a "fetch this web page" tool into
  reaching something on the server's own private network instead

Each attack has a **judge** — code that looks at what happened and decides
VULNERABLE, SAFE, or INCONCLUSIVE, based on real evidence (what came back,
how long it took), never just "did it crash."

### 2. Controls (also Phase 2)
Tests where the correct answer is "this should work normally" or "this
should be rejected." Without these, a fix that blocks EVERYTHING would look
like a perfect fix — controls catch that.

### 3. The sandbox (Phase 3)
Every test runs on a **disposable copy** of the server, never the real
file. After every run, a fingerprint check proves the real file was
untouched. The server process also has OS-level limits (CPU time, file
size) so a runaway attack can't actually hurt your machine.

### 4. The planner (Phase 4)
A local AI model (via Ollama — runs on your own computer, no cloud API key
needed) looks at a server's real tools and suggests which attacks to try.
But it can ONLY pick from real tool names and real argument names that
actually exist on that server — the format it must answer in makes it
physically impossible to invent a fake one.

### 5. The baseline (Phase 4)
Even if the AI's suggestions are bad or the AI is offline, the tool still
runs EVERY known attack type against EVERY text input on the server. The
AI's plan is a bonus on top, not something the tool depends on.

### 6. The agent loop / human approval (Phase 4)
Built with LangGraph — a simple five-step flow (inspect → plan → approve →
attack → report). The approval step is a hard stop: nothing gets attacked
until a human types "y".

### 7. The canary (Phase 4)
Instead of looking for one hardcoded secret, the tool PLANTS its own fake,
random secret into each server copy before testing. That way it works on
ANY server, not just the one it was built and tested on — proven by
running it against a second, totally different test server.

### 8. The fixer (Phase 5)
Given one confirmed bug, the AI proposes a patch as an exact "find this
text, replace with this text" edit — never a full file rewrite. This keeps
patches small and checkable.

### 9. The verifier (Phase 5)
This is the most important part. After a patch is proposed:
- It's applied to a brand new disposable copy
- EVERY attack is re-run against that copy
- The "normal use still works" tests are re-run too
- The result is compared to what it looked like BEFORE the patch

Three outcomes come out of this, not just one yes/no:
- **fixed** — did the one bug we were targeting actually go away?
- **regressions** — did the patch accidentally create a NEW problem?
- **behavior_ok** — does the server still work normally for real users?

### 10. The recommendation (Phase 5)
A simple rule-based function reads those three outcomes and decides
"RECOMMEND" or "DO NOT APPROVE" — never the AI grading itself.

### 11. The real-file approval gate (Phase 5)
Even with a "RECOMMEND," nothing is written to the real file without a
human typing yes. And a backup is ALWAYS made first, no matter what the
answer is.

### 12. The CLI (Phase 6)
Packaged so anyone can run:

pip install mcp-break-fix
mcp-break-fix scan your_server.py
mcp-break-fix fix your_server.py