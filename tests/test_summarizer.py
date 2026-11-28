from unittest.mock import (
    MagicMock,
    patch,
)

import pytest
import requests

import src.infrastructure.ai.summarizer as sm
from src.infrastructure.ai.summarizer import (
    OpenAICompatibleSummarizerBackend,
    Summarizer,
)


def _ok_response(content="ok"):
    response = MagicMock()
    response.json.return_value = {"choices": [{"message": {"content": content}}]}
    return response


def _summarizer(api_key="", model="m"):
    summarizer = Summarizer()
    summarizer.set_backend(OpenAICompatibleSummarizerBackend("http://localhost:11434/v1", api_key, model))
    return summarizer


def test_summarizer_defaults():
    s = Summarizer()

    assert "Summarize" in s._system_prompt
    assert s._backend is None


def test_summarize_without_backend_raises():
    with pytest.raises(RuntimeError):
        Summarizer().summarize("text")


def test_backend_strips_trailing_slash():
    assert OpenAICompatibleSummarizerBackend("http://localhost:11434/v1/")._api_url == "http://localhost:11434/v1"


def test_summarize_success():
    with patch.object(sm.requests, "post", return_value=_ok_response("Short summary.")) as post:
        result = _summarizer(model="llama3").summarize("Long text to summarize")

    assert result == "Short summary."
    url = post.call_args[0][0]
    payload = post.call_args[1]["json"]
    assert url == "http://localhost:11434/v1/chat/completions"
    assert payload["model"] == "llama3"
    assert payload["messages"][0]["role"] == "system"
    assert payload["messages"][1]["content"] == "Long text to summarize"


def test_thinking_models_are_asked_not_to_think():
    with patch.object(sm.requests, "post", return_value=_ok_response()) as post:
        _summarizer().summarize("text")

    assert post.call_args[1]["json"]["reasoning_effort"] == "none"


def test_extra_payload_can_override_the_reasoning_setting():
    backend = OpenAICompatibleSummarizerBackend("http://localhost:11434/v1", extra_payload={"reasoning_effort": "low"})

    with patch.object(sm.requests, "post", return_value=_ok_response()) as post:
        backend.summarize("text", "prompt")

    assert post.call_args[1]["json"]["reasoning_effort"] == "low"


def test_explicit_prompt_overrides_default():
    with patch.object(sm.requests, "post", return_value=_ok_response()) as post:
        _summarizer().summarize("text", system_prompt="Custom prompt")

    assert post.call_args[1]["json"]["messages"][0]["content"] == "Custom prompt"


def test_summarizer_sends_api_key():
    with patch.object(sm.requests, "post", return_value=_ok_response()) as post:
        _summarizer(api_key="my-key").summarize("text")

    assert post.call_args[1]["headers"]["Authorization"] == "Bearer my-key"


def test_summarizer_no_api_key_no_auth_header():
    with patch.object(sm.requests, "post", return_value=_ok_response()) as post:
        _summarizer(api_key="").summarize("text")

    assert "Authorization" not in post.call_args[1]["headers"]


class _Backend:
    def __init__(self, result="summary", error=None):
        self.result = result
        self.error = error
        self.calls = []

    def summarize(self, text, _system_prompt):
        self.calls.append(text)
        if self.error:
            raise self.error
        return self.result


def _fallback(primary, fallback):
    built = []
    backend = sm.FallbackSummarizerBackend(primary, lambda: built.append(fallback) or fallback)
    return backend, built


def test_fallback_is_not_used_when_api_works():
    primary, local = _Backend(), _Backend("local summary")
    backend, built = _fallback(primary, local)

    assert backend.summarize("text", "prompt") == "summary"
    assert not built


@pytest.mark.parametrize(
    "error", [
        requests.ConnectionError("connection refused"),
        requests.Timeout("read timed out"),
        requests.HTTPError("400 Client Error: Bad Request"),
        RuntimeError("empty answer"),
    ],
)
def test_api_failure_uses_local_model_and_shows_one_message(error):
    primary, local = _Backend(error=error), _Backend("local summary")
    backend, _built = _fallback(primary, local)

    assert backend.summarize("text", "prompt") == "local summary"
    assert local.calls == ["text"]


def test_fallback_is_built_once_and_reused(monkeypatch):
    shown = []
    monkeypatch.setattr(sm.log, "warn", shown.append)
    primary, local = _Backend(error=requests.ConnectionError("down")), _Backend("local summary")
    backend, built = _fallback(primary, local)

    backend.summarize("a", "prompt")
    backend.summarize("b", "prompt")

    assert len(built) == 1
    assert local.calls == ["a", "b"]
    assert len(shown) == 1
    assert "no connection" in shown[0] and "local model" in shown[0]


def test_failing_api_is_not_retried_for_every_part_of_a_long_text():
    primary, local = _Backend(error=requests.Timeout("read timed out")), _Backend("local summary")
    backend, _built = _fallback(primary, local)

    assert [backend.summarize(part, "prompt") for part in "abcd"] == ["local summary"] * 4
    assert primary.calls == ["a"]


def test_api_is_tried_again_after_the_cooldown(monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(sm.time, "time", lambda: clock[0])
    primary, local = _Backend(error=requests.ConnectionError("down")), _Backend("local summary")
    backend, _built = _fallback(primary, local)

    backend.summarize("a", "prompt")
    clock[0] += 299
    backend.summarize("b", "prompt")
    primary.error = None
    clock[0] += 2
    assert backend.summarize("c", "prompt") == "summary"

    assert primary.calls == ["a", "c"]
    assert local.calls == ["a", "b"]


def test_local_model_failure_is_reported():
    primary = _Backend(error=requests.ConnectionError("down"))
    local = _Backend(error=RuntimeError("Could not start the local LLM"))
    backend, _built = _fallback(primary, local)

    with pytest.raises(RuntimeError, match="Could not start the local LLM"):
        backend.summarize("text", "prompt")


def test_primary_connects_quickly_but_allows_long_answers(monkeypatch):
    posted = {}
    monkeypatch.setattr(sm.requests, "post", lambda *a, **k: posted.update(k) or _ok_response())
    OpenAICompatibleSummarizerBackend("http://localhost:1234/v1", timeout=120).summarize("t", "p")

    assert posted["timeout"] == (5, 120)


def test_fallback_recovers_api_with_prepare_step(monkeypatch):
    shown = []
    monkeypatch.setattr(sm.log, "warn", shown.append)
    calls = []

    def flaky(text, _prompt):
        calls.append(text)
        if len(calls) == 1:
            raise requests.ConnectionError("down")
        return "api summary"

    primary, local = _Backend(), _Backend("local summary")
    primary.summarize = flaky
    backend, built = _fallback(primary, local)
    backend._prepare = lambda: True

    assert backend.summarize("text", "prompt") == "api summary"
    assert not built
    assert not shown


def test_prepare_step_failure_still_uses_local_model(monkeypatch):
    shown = []
    monkeypatch.setattr(sm.log, "warn", shown.append)
    primary, local = _Backend(error=requests.HTTPError("400 Client Error: Bad Request")), _Backend("local summary")
    backend, _built = _fallback(primary, local)
    backend._prepare = lambda: False

    assert backend.summarize("text", "prompt") == "local summary"
    assert "Bad Request" in shown[0]


def test_prepare_step_that_raises_uses_local_model(monkeypatch):
    shown = []
    monkeypatch.setattr(sm.log, "warn", shown.append)
    primary, local = _Backend(error=requests.ConnectionError("down")), _Backend("local summary")
    backend, _built = _fallback(primary, local)
    backend._prepare = _raising(RuntimeError("model not found"))

    assert backend.summarize("text", "prompt") == "local summary"
    assert "Could not prepare the summarization API (model not found)" in shown
    assert "using the local model" in shown[-1]


def _raising(error):
    def raise_error():
        raise error

    return raise_error


def test_prepare_step_that_fails_again_uses_local_model(monkeypatch):
    shown = []
    monkeypatch.setattr(sm.log, "warn", shown.append)
    primary, local = _Backend(error=requests.ConnectionError("down")), _Backend("local summary")
    backend, _built = _fallback(primary, local)
    backend._prepare = lambda: True

    assert backend.summarize("text", "prompt") == "local summary"
    assert "no connection" in shown[0]
