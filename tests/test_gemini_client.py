import io
from types import SimpleNamespace
from unittest.mock import Mock
import wave

from google import genai
import pytest

from src.infrastructure.ai.gemini_client import generate
from src.infrastructure.ai.summarizer import GeminiSummarizerBackend
from src.infrastructure.ai.tts_engine import GeminiTTSBackend

PCM = b"\x00\x00" * 24
CALLS = []


@pytest.fixture(autouse=True)
def _fake_gemini(monkeypatch):
    CALLS.clear()
    response = Mock()
    response.text = "  summary  "
    response.candidates = [SimpleNamespace(content=SimpleNamespace(parts=[SimpleNamespace(inline_data=SimpleNamespace(data=PCM))]))]
    client = SimpleNamespace(
        models=SimpleNamespace(generate_content=lambda model, contents, config: (CALLS.append((model, contents, config)), response)[1]),
    )
    monkeypatch.setattr(genai, "Client", lambda api_key: client)


def test_generate_passes_arguments_to_client():
    config = object()

    generate("key", "model-x", "hello", config)

    assert CALLS == [("model-x", "hello", config)]


def test_summarizer_backend_returns_stripped_text():
    backend = GeminiSummarizerBackend(api_key="key", model="sum-model")

    assert backend.summarize("long text", "be brief") == "summary"
    assert CALLS[0][:2] == ("sum-model", "long text")
    assert CALLS[0][2].system_instruction == "be brief"


def test_tts_backend_wraps_pcm_in_wav():
    backend = GeminiTTSBackend(api_key="key", voice="Kore", model="tts-model")

    audio = backend.generate_audio("say it")

    assert CALLS[0][:2] == ("tts-model", "say it")
    with wave.open(io.BytesIO(audio)) as wav:
        assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth(), wav.getnframes()) == (24000, 1, 2, 24)
