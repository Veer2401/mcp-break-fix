# MCP Break-Fix

[![PyPI version](https://img.shields.io/pypi/v/mcp-break-fix.svg)](https://pypi.org/project/mcp-break-fix/)

<p align="center">
  <img src="assets/mcp-break-fix-hero.svg" alt="Animated 3D-style MCP security testing visualization" width="100%">
</p>

> A reproducible security-testing harness for Model Context Protocol (MCP) servers.

MCP Break-Fix deliberately starts with a weak MCP server, attacks it through the
same tool interface an agent would use, records evidence, and produces reports
that can be compared before and after a remediation. The project is designed to
make security failures observable, testable, and explainable rather than relying
on a server returning an error.

As of this phase, the harness is no longer just an attack suite — it's a full
agent that can be pointed at **any** MCP server: it inspects the server, uses a
local AI model to plan attacks, runs them in a disposable sandbox, and — for any
confirmed issue — proposes a patch, re-runs the real attacks against the patched
copy to prove the fix actually works, and only writes to the real file with
explicit human approval. No cloud API key required; it runs entirely on your own
machine using a local LLM via [Ollama](https://ollama.com).

## Features

- **Tests the real boundary:** attacks are sent through MCP over stdio, not by
  importing or inspecting the target's implementation.
- **Evidence-based verdicts:** judges inspect returned content, errors, and
  elapsed time; a successful tool call can still be a vulnerability.
- **Controls protect functionality:** normal-use cases run alongside attacks so
  "block everything" is not treated as a successful fix.
- **Reproducible isolation:** each case launches a fresh server subprocess,
  reducing state leakage between checks.
- **Machine- and human-readable output:** every run writes stable JSON plus a
  Markdown report for review.
- **Generalizes to unseen servers:** the agent reads a server's real tool list
  and schemas rather than relying on hardcoded knowledge of one target — proven
  against a second, independently-structured test server with different tool
  and argument names entirely.
- **Verified remediation:** a proposed fix is applied only to a disposable
  copy and is only considered successful if re-running the real attacks shows
  the issue is actually gone, with zero regressions and normal behavior intact.
- **Security lessons are documented:** the learning log explains why each
  vulnerability exists and what a narrow remediation should enforce.

## Current demonstration

The intentionally vulnerable target currently exposes three MCP tools:

| Tool | Demonstrated weakness | What the harness checks |
|---|---|---|
| `read_note` | Path traversal and absolute-path escape | Whether a protected secret can be returned |
| `calculate` | Unbounded exponentiation | Whether an input causes abnormal computation time |
| `fetch_url` | Missing timeout and unrestricted local access | Whether calls hang or reach localhost |

The attack suite contains **11 checks** across path traversal, code injection
controls, resource exhaustion, hangs, and SSRF-style local access. The latest
checked-in report found **6 vulnerable cases and 5 safe controls** against the
weak target. See [`reports/report.md`](reports/report.md) for the recorded
evidence and [`NOTES.md`](NOTES.md) for the investigation narrative.

> The vulnerable server is intentional. Do not expose it to an untrusted
> network or use it with real secrets.

### See it in action

```
$ mcp-break-fix scan legacy_api/server.py

  Found 3 tool(s) to test:
    • get_document(doc_id)
    • run_calc(formula)
    • ping_host(address)

  Results
  ⚠ path traversal — get_document: VULNERABLE
  ⚠ code injection — run_calc: VULNERABLE
  ⚠ resource exhaustion — run_calc: VULNERABLE
  ✓ 14 other checks passed

  4 issue(s) found, 14 check(s) passed
  ✓ Your original file was not modified
```

```
$ mcp-break-fix fix legacy_api/server.py

  Fix proposed: replace eval() with a restricted expression evaluator
  Verifying the fix works...

  Issue present before fix:  VULNERABLE
  Issue present after fix:   SAFE
  Fix confirmed working:     True
  Normal behavior preserved: True

  RECOMMEND: fixes the target vulnerability, no regressions, normal use intact.
  Apply this patch to the real file? [y/N]
```

See full example output: [scan report](reports/examples/scan-report-example.md) ·
[fix report](reports/examples/fix-report-example.md)

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="MCP Break-Fix evidence pipeline architecture" width="100%">
</p>

### Core design

1. [`toolkit/attacks.py`](toolkit/attacks.py) declares attacks and controls as
   data: tool name, arguments, timeout, and judge.
2. [`toolkit/runner.py`](toolkit/runner.py) starts the target with explicit
   transport settings and enforces a client-side timeout.
3. Judges classify outcomes as `VULNERABLE`, `SAFE`, or `INCONCLUSIVE` based on
   observable evidence.
4. [`toolkit/report.py`](toolkit/report.py) writes a stable JSON shape for
   future automation and a Markdown report for people.
5. [`tests/test_behaviour.py`](tests/test_behaviour.py) captures expected
   normal behavior so security fixes do not silently break the MCP contract.
6. [`agents/planner.py`](agents/planner.py) asks a local LLM which attacks to
   try on a *new* server, but every proposal is validated against the server's
   real tool list before anything runs — the model proposes, fixed code decides.
7. [`agents/fixer.py`](agents/fixer.py) and [`agents/verifier.py`](agents/verifier.py)
   propose a patch as small, exact-match edits and re-run the full attack and
   behavior suites against a patched copy before any fix is trusted.

The core design rule throughout: **the AI model proposes, fixed code decides.**
Every AI-generated attack plan and every AI-generated patch is checked against
the real server before anything runs. A patch is only accepted if re-running
the real attacks shows it genuinely closed the hole — never because the model
said so.

## Repository phases

<p align="center">
  <img src="assets/phases.svg" alt="MCP Break-Fix delivery roadmap showing six repository phases" width="100%">
</p>

This phased progression is intentional: it separates detection from
remediation and creates a measurable baseline before autonomous changes are
introduced.

## How it stays safe

- **Human approval before every attack run and every file write.** Nothing
  happens without explicit confirmation.
- **Disposable sandbox.** Every scan and every patch attempt runs against a
  throwaway copy of the target server, never the original file directly.
- **Proof, not trust.** After every scan, the harness cryptographically
  confirms the original file was never modified. After every fix, it re-runs
  the real attacks against the patched copy — it never accepts the model's
  explanation of what it changed at face value.
- **Automatic backups.** Before any patch is written to the real file, a
  timestamped backup is made in `backups/`.

## Honest limitations

- **Python MCP servers only**, currently. The harness launches the target as
  a Python subprocess and reads its source directly. TypeScript/Node support
  is a planned extension, not yet built.
- **The sandbox is not a security boundary against genuinely hostile code.**
  It protects the original file from accidental modification and limits
  CPU/file-size use — but a server with deliberately malicious intent, run on
  your machine, can still read other files, make network calls, or use other
  local resources, since it runs with your own user permissions. **Only scan
  servers you wrote or trust completely.**
- **Requires a local LLM (Ollama).** Larger/better models will find more
  issues; a small local model may miss subtler bugs a frontier cloud model
  would catch. This is a deliberate tradeoff for zero API cost and fully
  local operation.

## Quick start

### 1. Install Ollama (one-time setup)

This tool runs its AI planning entirely on your own machine using
[Ollama](https://ollama.com) — no cloud API key, no account, no per-scan cost.

Download and install Ollama from **[ollama.com](https://ollama.com)**, then
open it once. It runs quietly in the background after that (a menu bar icon
on Mac, a system tray icon on Windows) — you do not need to keep a terminal
window open for it.

`mcp-break-fix` cannot install Ollama for you (it's a separate application,
not a Python package), so this one step has to be done manually before your
first scan.

### 2. Install mcp-break-fix

```bash
pip install mcp-break-fix
```

### 3. Scan a server

```bash
mcp-break-fix scan path/to/your/server.py
```

The first time you run it, it checks that Ollama is reachable and that the
required model is downloaded — if the model is missing, it offers to download
it for you automatically (a one-time, multi-GB download, requires your
confirmation).

This inspects the server, proposes an attack plan, pauses for your approval,
runs the checks in a disposable sandbox, and writes `reports/report.json` and
`reports/report.md`.

### 4. Fix what it finds

```bash
mcp-break-fix fix path/to/your/server.py
```

This reads the most recent scan, proposes a patch for the first confirmed
issue, verifies the fix in the sandbox, and asks for explicit approval before
writing to the real file. A backup is always made first.

### Requirements summary

- Python 3.11+
- [Ollama](https://ollama.com), installed and running (see step 1 above)
- About 5GB free disk space for the default model (`qwen2.5-coder:7b`)

### Developing / running from source instead

If you want to modify the code rather than just use the published package:

```bash
git clone https://github.com/Veer2401/mcp-break-fix.git
cd mcp-break-fix
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### Run the lower-level attack suite directly (development / Phase 2-era usage)

```bash
python scripts/run_toolkit.py
```

This updates:

- `reports/report.json` — structured output for automation
- `reports/report.md` — readable findings table

The hang case uses a local helper server. Start it in a second terminal before
running the suite if you want that case to be conclusive:

```bash
python scripts/slow_server.py
```

For the local-access check, use:

```bash
python scripts/fast_server.py
```

### Run behavioral tests

```bash
python -m pytest tests -v
```

The optional public-network test is disabled by default:

```bash
RUN_NETWORK_TESTS=1 python -m pytest tests -v
```

### Explore the original manual flow

```bash
python scripts/manual_client.py
```

## What this demonstrates technically

- Async orchestration around MCP clients and subprocess transports
- Explicit process launch configuration with the active Python environment
- Client-side timeout handling for hung tool calls
- AST-based validation of calculator expressions before evaluation
- Data-driven security cases and custom evidence judges
- Regression tests for tool names, normal behavior, errors, and timing
- Stable report generation for agent-driven before/after comparison
- A stateful agent graph (LangGraph) with a human-in-the-loop approval gate
- A local-LLM planning layer whose output is always validated against the
  real server before use, never trusted directly
- A patch format (exact-match old/new text edits) that can be mechanically
  verified before being applied, with a syntax check before anything runs
- A verified fix loop: propose patch → apply to disposable copy → re-run real
  attacks and behavior tests → compare before/after → human approval → apply
  to the real file with an automatic backup

## Roadmap

Completed since the original harness:

1. ✅ A disposable, resource-limited sandbox with cryptographic proof the
   original file is never modified.
2. ✅ An agent that inspects any MCP server and plans attacks with a local
   LLM, falling back to a full baseline check if the model is unavailable.
3. ✅ Generalization proven against a second, independently-structured server.
4. ✅ A fixer and verifier that propose, apply, and re-verify patches before
   any change reaches the real file, with human approval at every step.
5. ✅ Packaged as an installable CLI (`pip install mcp-break-fix`,
   `mcp-break-fix scan/fix`).

Still ahead:

1. Extend beyond Python MCP servers.
2. A hosted demo / small report page for sharing results without a local setup.

## Project status and contribution

The intentionally vulnerable targets remain for demonstration and regression
testing. The core detect → fix → verify loop is built and working end to end;
remaining work is primarily documentation polish and extending language
support. Contributions that add focused attack cases, improve reproducibility,
or preserve the evidence-first workflow are welcome.

## License

MIT — see [LICENSE](LICENSE)