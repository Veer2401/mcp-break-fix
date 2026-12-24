import os
import subprocess
import httpx

from mcp_break_fix.agents.llm import DEFAULT_HOST, DEFAULT_MODEL


class PreflightError(Exception):
    pass


def _get_installed_models(host: str) -> set[str]:
    response = httpx.get(f"{host}/api/tags", timeout=5.0)
    if response.status_code != 200:
        raise PreflightError(f"Ollama at {host} returned HTTP {response.status_code}.")
    return {m["name"] for m in response.json().get("models", [])}


def _model_is_installed(model: str, installed: set[str]) -> bool:
    # Ollama's /api/tags often reports names with a ":latest" suffix even
    # when the user pulled the bare name, so check both forms.
    return model in installed or f"{model}:latest" in installed


def _offer_to_pull(model: str) -> None:
    # First-run experience: instead of just telling the user to go run a
    # command themselves, offer to do it for them, with explicit consent
    # since this is a multi-GB download.
    print(f"\nThis is your first time running mcp-break-fix. It needs the model '{model}'.")
    answer = input("Download it now (several GB, one-time)? [y/N] ").strip().lower()
    if answer != "y":
        raise PreflightError(f"Model '{model}' isn't installed. Run: ollama pull {model}")

    print(f"Downloading {model}... (this can take a few minutes)")
    try:
        result = subprocess.run(["ollama", "pull", model])
    except FileNotFoundError:
        raise PreflightError(
            "The 'ollama' command isn't on your PATH, so it can't be pulled automatically.\n"
            f"  -> Run manually: ollama pull {model}"
        )
    if result.returncode != 0:
        raise PreflightError(f"Failed to pull '{model}'. Try running: ollama pull {model}")
    print("Model ready.\n")


def check_ollama(host: str | None = None, model: str | None = None) -> None:
    # Raises a clear, actionable PreflightError if Ollama isn't reachable.
    # If Ollama IS reachable but the model isn't pulled yet, offers to pull
    # it automatically rather than just erroring out.
    host = (host or os.environ.get("OLLAMA_HOST", DEFAULT_HOST)).rstrip("/")
    model = model or os.environ.get("OLLAMA_MODEL", DEFAULT_MODEL)

    try:
        installed = _get_installed_models(host)
    except httpx.ConnectError:
        raise PreflightError(
            "Can't reach Ollama.\n"
            "  -> Open the Ollama app, or run: ollama serve\n"
            f"  -> Expected it at {host}"
        )
    except httpx.TimeoutException:
        raise PreflightError(f"Ollama at {host} didn't respond in time. Is it still starting up?")

    if not _model_is_installed(model, installed):
        _offer_to_pull(model)
        # Re-check after pulling, in case something went wrong silently.
        installed = _get_installed_models(host)
        if not _model_is_installed(model, installed):
            raise PreflightError(f"'{model}' still isn't showing as installed after pulling it.")


TRUST_WARNING = (
    "\n"
    "⚠  mcp-break-fix EXECUTES the target server's code on this machine.\n"
    "   Only scan servers you wrote, or trust completely.\n"
    "   The sandbox prevents accidental changes to the original file -- it\n"
    "   is NOT a security boundary against genuinely hostile code.\n"
)


def print_trust_warning() -> None:
    print(TRUST_WARNING)