import json
import os
from typing import Protocol

import httpx

DEFAULT_MODEL = "qwen2.5-coder:7b"
DEFAULT_HOST = "http://127.0.0.1:11434"


class LLMError(Exception):
    pass


class LLM(Protocol):
    # The only thing the rest of the project knows about a model: give it a prompt
    # and a JSON schema, get back a dict that follows the schema. Any backend that
    # can do that can be plugged in later (another provider, or your own server).
    def complete_json(
        self, system: str, user: str, tool_name: str, tool_description: str, schema: dict
    ) -> dict: ...


class OllamaLLM:
    # Talks to a model running on your own machine through Ollama. No key needed.
    def __init__(self, model: str | None = None, host: str | None = None, timeout: float = 300.0):
        self.model = model or os.environ.get("OLLAMA_MODEL", DEFAULT_MODEL)
        self.host = (host or os.environ.get("OLLAMA_HOST", DEFAULT_HOST)).rstrip("/")
        self.timeout = timeout  # local models can be slow, especially on the first call

    def complete_json(
        self, system: str, user: str, tool_name: str, tool_description: str, schema: dict
    ) -> dict:
        # tool_name and tool_description aren't used by this backend. They stay in the
        # signature so every backend looks the same to the planner.

        # Small models follow the format better when the schema is also in the prompt.
        grounded_system = (
            system + "\n\nReply with JSON only, matching this JSON schema:\n" + json.dumps(schema)
        )
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": grounded_system},
                {"role": "user", "content": user},
            ],
            "stream": False,                 # one complete answer, not a stream
            "format": schema,                # Ollama forces the answer to fit this schema
            "options": {"temperature": 0},   # as repeatable as possible
        }

        try:
            response = httpx.post(f"{self.host}/api/chat", json=body, timeout=self.timeout)
        except httpx.ConnectError:
            raise LLMError("Can't reach Ollama. Open the Ollama app, or run `ollama serve`.")
        except httpx.TimeoutException:
            raise LLMError(f"The model took longer than {self.timeout:.0f}s. Try a smaller model.")

        if response.status_code == 404:
            raise LLMError(f"Model '{self.model}' isn't installed. Run: ollama pull {self.model}")
        if response.status_code != 200:
            raise LLMError(f"Ollama returned HTTP {response.status_code}: {response.text[:200]}")

        content = response.json().get("message", {}).get("content", "")
        try:
            data = json.loads(content)
        except json.JSONDecodeError:
            data = None
        if not isinstance(data, dict):
            # Return something that fails the plan check, so the planner's retry
            # logic handles it (and tells the model what went wrong).
            return {"invalid_json": content[:200]}
        return data


def make_llm() -> LLM:
    # One place to choose the backend. Swapping it later means changing this line.
    return OllamaLLM()