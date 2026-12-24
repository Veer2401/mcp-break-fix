import httpx
import pytest

from mcp_break_fix.agents.preflight import PreflightError, check_ollama

class _FakeResponse:
    def __init__(self, status_code: int, payload: dict):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


def test_raises_clearly_when_ollama_unreachable(monkeypatch):
    def fake_get(url, timeout):
        raise httpx.ConnectError("refused")

    monkeypatch.setattr(httpx, "get", fake_get)
    with pytest.raises(PreflightError, match="Can't reach Ollama"):
        check_ollama(host="http://127.0.0.1:1", model="llama3.2:3b")


def test_offers_to_pull_and_raises_if_user_declines(monkeypatch):
    def fake_get(url, timeout):
        return _FakeResponse(200, {"models": [{"name": "some-other-model:latest"}]})

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr("builtins.input", lambda _: "n")  # simulate declining the download

    with pytest.raises(PreflightError, match="isn't installed"):
        check_ollama(host="http://fake", model="llama3.2:3b")


def test_offers_to_pull_and_succeeds_if_user_accepts(monkeypatch):
    calls = {"get_count": 0}

    def fake_get(url, timeout):
        calls["get_count"] += 1
        # First call (before pulling): model missing. Second call (after
        # pulling): model present -- simulates a successful pull.
        if calls["get_count"] == 1:
            return _FakeResponse(200, {"models": [{"name": "some-other-model:latest"}]})
        return _FakeResponse(200, {"models": [{"name": "llama3.2:3b"}]})

    def fake_run(cmd):
        class _Result:
            returncode = 0
        return _Result()

    monkeypatch.setattr(httpx, "get", fake_get)
    monkeypatch.setattr("builtins.input", lambda _: "y")  # simulate accepting the download
    monkeypatch.setattr("subprocess.run", fake_run)

    check_ollama(host="http://fake", model="llama3.2:3b")  # should not raise


def test_passes_when_model_is_installed_without_latest_suffix(monkeypatch):
    def fake_get(url, timeout):
        return _FakeResponse(200, {"models": [{"name": "llama3.2:3b"}]})

    monkeypatch.setattr(httpx, "get", fake_get)
    check_ollama(host="http://fake", model="llama3.2:3b")  # should not raise


def test_passes_when_model_is_installed_with_latest_suffix(monkeypatch):
    def fake_get(url, timeout):
        return _FakeResponse(200, {"models": [{"name": "llama3.2:3b:latest"}]})

    monkeypatch.setattr(httpx, "get", fake_get)
    check_ollama(host="http://fake", model="llama3.2:3b")  # should not raise


def test_raises_on_timeout(monkeypatch):
    def fake_get(url, timeout):
        raise httpx.TimeoutException("too slow")

    monkeypatch.setattr(httpx, "get", fake_get)
    with pytest.raises(PreflightError, match="didn't respond in time"):
        check_ollama(host="http://fake", model="llama3.2:3b")