import httpx

from mcp_break_fix.agents.llm import DEFAULT_HOST, DEFAULT_MODEL


class PreflightError(Exception):
    pass


def check_ollama(host: str | None = None, model: str | None = None) -> None:
    # Raises a clear, actionable PreflightError if Ollama isn't reachable or
    # the requested model isn't pulled. Called once, before any real work
    # starts, so the first thing a new user sees on a broken setup is a
    # direct instruction, not a buried connection-error traceback.
    import os
    host = (host or os.environ.get("OLLAMA_HOST", DEFAULT_HOST)).rstrip("/")
    model = model or os.environ.get("OLLAMA_MODEL", DEFAULT_MODEL)

    try:
        response = httpx.get(f"{host}/api/tags", timeout=5.0)
    except httpx.ConnectError:
        raise PreflightError(
            "Can't reach Ollama.\n"
            "  -> Open the Ollama app, or run: ollama serve\n"
            f"  -> Expected it at {host}"
        )
    except httpx.TimeoutException:
        raise PreflightError(f"Ollama at {host} didn't respond in time. Is it still starting up?")

    if response.status_code != 200:
        raise PreflightError(f"Ollama at {host} returned HTTP {response.status_code}.")

    installed = {m["name"] for m in response.json().get("models", [])}
    # Ollama's /api/tags often reports names with a ":latest" suffix even
    # when the user pulled the bare name, so check both forms before
    # concluding the model truly isn't installed.
    if model not in installed and f"{model}:latest" not in installed:
        raise PreflightError(
            f"Model '{model}' isn't installed.\n"
            f"  -> Run: ollama pull {model}\n"
            f"  -> Installed models: {', '.join(sorted(installed)) or '(none)'}"
        )


TRUST_WARNING = (
    "\n"
    "⚠  mcp-break-fix EXECUTES the target server's code on this machine.\n"
    "   Only scan servers you wrote, or trust completely.\n"
    "   The sandbox prevents accidental changes to the original file -- it\n"
    "   is NOT a security boundary against genuinely hostile code.\n"
)


def print_trust_warning() -> None:
    print(TRUST_WARNING)