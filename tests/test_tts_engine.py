import threading
from types import SimpleNamespace
from unittest.mock import (
    MagicMock,
    patch,
)

import numpy as np
import pytest
from requests.exceptions import ConnectionError as RequestsConnectionError
from scipy.io import wavfile

import src.infrastructure.ai.tts_engine as te
from src.infrastructure.ai.tts_engine import (
    OmniVoiceBackend,
    OpenAICompatibleBackend,
    TTSBackend,
    TTSEngine,
)


class FakeBackend(TTSBackend):
    def __init__(self, error=None):
        self.error = error
        self.calls = 0
        self.started = threading.Event()
        self.release = threading.Event()

    def generate_audio(self, text: str) -> bytes:
        self.calls += 1
        self.started.set()
        self.release.wait(timeout=5)
        if self.error:
            raise self.error
        return b"audio"

    def audio_format(self) -> str:
        return ".wav"


def test_engine_defaults():
    e = TTSEngine()

    assert e._backend is None
    assert e.is_speaking is False


def test_generate_without_backend_raises():
    with pytest.raises(RuntimeError):
        TTSEngine().generate("text")


def test_generate_returns_audio_and_format():
    e = TTSEngine()
    e.set_backend(FakeBackend())

    assert e.generate("text") == (b"audio", ".wav")


def test_speak_when_already_speaking_does_nothing():
    backend = FakeBackend()
    e = TTSEngine()
    e.set_backend(backend)
    e._is_speaking = True

    e.speak("text")

    assert backend.calls == 0
    assert e.is_speaking is True


def test_speak_writes_temp_audio_and_deletes_it():
    backend = FakeBackend()
    backend.release.set()
    e = TTSEngine()
    e.set_backend(backend)
    played = []
    wav = b"RIFFxxxxWAVE"

    with patch.object(te.TTSEngine, "_stream_wav", side_effect=played.append), \
         patch.object(te.TTSEngine, "generate", return_value=(wav, ".wav")):
        e.speak("test text")

    assert e.is_speaking is False
    assert len(played) == 1
    assert played[0].endswith(".wav")
    assert te.Path(played[0]).exists() is False


def test_speak_without_backend_raises():
    with pytest.raises(RuntimeError):
        TTSEngine().speak("text")


def test_stop_when_idle():
    e = TTSEngine()
    e.stop()

    assert e.is_speaking is False


def test_stop_interrupts_speaking():
    backend = FakeBackend()
    e = TTSEngine()
    e.set_backend(backend)
    thread = threading.Thread(target=e.speak, args=("text",))
    thread.start()
    assert backend.started.wait(timeout=5)
    assert e.is_speaking is True

    e.stop()

    assert e.is_speaking is False
    backend.release.set()
    thread.join(timeout=5)
    assert thread.is_alive() is False
    assert backend.calls == 1


def test_backend_error_is_logged_not_raised():
    backend = FakeBackend(error=RuntimeError("service down"))
    backend.release.set()
    e = TTSEngine()
    e.set_backend(backend)

    e.speak("text")

    assert e.is_speaking is False


def test_shutdown():
    e = TTSEngine()

    e.shutdown()

    assert e._stream is None


def test_close_stream_stops_and_closes():
    stream = SimpleNamespace(stop=MagicMock(), close=MagicMock())
    e = TTSEngine()
    e._stream = stream

    e._close_stream()

    assert stream.stop.call_count == 1
    assert stream.close.call_count == 1
    assert e._stream is None


def test_openai_backend_request():
    with patch.object(te.requests, "post") as post:
        post.return_value.content = b"wav"
        backend = OpenAICompatibleBackend("http://localhost:5959/v1/", "k", "omnivoice", "auto")

        assert backend.generate_audio("hello") == b"wav"
        assert backend.audio_format() == ".wav"

    assert post.call_args[0][0] == "http://localhost:5959/v1/audio/speech"
    assert post.call_args[1]["json"] == {"model": "omnivoice", "voice": "auto", "input": "hello"}
    assert post.call_args[1]["headers"]["Authorization"] == "Bearer k"


def test_openai_backend_without_key_sends_no_auth_header():
    with patch.object(te.requests, "post") as post:
        OpenAICompatibleBackend("http://api", "", "m", "v").generate_audio("hello")

    assert "Authorization" not in post.call_args[1]["headers"]


@pytest.mark.parametrize("backend_class", [OpenAICompatibleBackend, OmniVoiceBackend])
def test_backend_connection_error_becomes_runtime_error(backend_class):
    with patch.object(te.requests, "post", side_effect=RequestsConnectionError), \
         pytest.raises(RuntimeError, match="running"):
        backend_class("http://localhost:9").generate_audio("hello")


@pytest.mark.parametrize(
    "voice, url",
    [
        ("a969b458", "http://localhost:5959/v1/tts/clone/a969b458"),
        ("auto", "http://localhost:5959/v1/tts/auto"),
        ("", "http://localhost:5959/v1/tts/auto"),
    ],
)
def test_omnivoice_backend_url(voice, url):
    with patch.object(te.requests, "post") as post:
        OmniVoiceBackend(voice=voice).generate_audio("hello")

    assert post.call_args[0][0] == url
    assert post.call_args[1]["json"] == {"text": "hello", "num_step": 32}


def test_omnivoice_backend_speed_and_steps():
    with patch.object(te.requests, "post") as post:
        OmniVoiceBackend(num_step=16, speed=1.2).generate_audio("hello")

    assert post.call_args[1]["json"] == {"text": "hello", "num_step": 16, "speed": 1.2}


def test_resample_changes_length_and_keeps_sample_type():
    audio = np.array([[0], [1000], [-1000], [2000]], dtype=np.int16)

    out = te.TTSEngine._resample(audio, 24000, 48000)

    assert out.dtype == np.int16
    assert out.shape == (8, 1)
    assert 0 < abs(int(out[1, 0])) < 1500


def test_playback_rate_follows_the_device(monkeypatch):
    def refuse(**_settings):
        raise te.sd.PortAudioError("Invalid sample rate")

    monkeypatch.setattr(te.sd, "check_output_settings", refuse)
    monkeypatch.setattr(te.sd, "query_devices", lambda _device: {"default_samplerate": 48000.0})

    assert te.TTSEngine()._playback_rate(24000, 1, "int16") == 48000


def test_playback_rate_keeps_file_rate_when_supported(monkeypatch):
    monkeypatch.setattr(te.sd, "check_output_settings", lambda **_settings: None)

    assert te.TTSEngine()._playback_rate(24000, 1, "int16") == 24000


def test_stream_wav_adapts_to_device_sample_rate(monkeypatch, tmp_path):
    stream = SimpleNamespace(start=MagicMock(), write=MagicMock(), stop=MagicMock(), close=MagicMock())
    opened = {}

    def open_stream(**kwargs):
        opened.update(kwargs)
        return stream

    monkeypatch.setattr(te.sd, "RawOutputStream", open_stream)
    monkeypatch.setattr(te.sd, "check_output_settings", _refuse)
    monkeypatch.setattr(te.sd, "query_devices", lambda _device: {"default_samplerate": 48000.0})
    path = tmp_path / "a.wav"
    wavfile.write(str(path), 24000, np.full(2400, 500, dtype=np.int16))
    engine = te.TTSEngine()
    engine.set_device(30)

    engine._stream_wav(str(path))

    assert opened["samplerate"] == 48000
    assert opened["device"] == 30
    assert sum(len(call.args[0]) for call in stream.write.call_args_list) == 4800 * 2


def _refuse(**_settings):
    raise te.sd.PortAudioError("Invalid sample rate")


def test_num_step_can_be_changed_and_separates_the_cache():
    backend = OmniVoiceBackend(num_step=32)

    backend.set_num_step(64)

    assert "steps=64" in backend.cache_profile()
    with patch.object(te.requests, "post", return_value=MagicMock(status_code=200, content=b"wav")) as post:
        backend.generate_audio("hello")

    assert post.call_args[1]["json"]["num_step"] == 64
