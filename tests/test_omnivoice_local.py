import io
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock
import wave

import numpy as np
import pytest

from src.infrastructure.ai.omnivoice_local import OmniVoiceLocalBackend
from src.infrastructure.system.voice_library import VoiceLibrary

MODEL = MagicMock()
FREE_VRAM = MagicMock()


@pytest.fixture(autouse=True)
def _fake_omnivoice(monkeypatch):
    MODEL.reset_mock()
    MODEL.from_pretrained.return_value = MODEL
    MODEL.generate.return_value = [np.full(24_000, 0.25, dtype=np.float32)]
    FREE_VRAM.reset_mock()
    importer = MagicMock(return_value=(MagicMock(), MODEL))
    monkeypatch.setattr(OmniVoiceLocalBackend, "_import_omnivoice", staticmethod(importer))
    monkeypatch.setattr(OmniVoiceLocalBackend, "_free_vram", staticmethod(FREE_VRAM))


def _backend(**kwargs):
    return OmniVoiceLocalBackend(unload_after_seconds=3600, **kwargs)


def test_audio_format_is_wav():
    assert _backend().audio_format() == ".wav"


def test_generate_audio_writes_wav():
    wav = _backend().generate_audio("hello")

    with wave.open(io.BytesIO(wav)) as f:
        assert f.getframerate() == 24_000
        assert f.getnchannels() == 1
        assert f.getsampwidth() == 2
        assert f.getnframes() == 24_000


def test_generate_passes_num_step_and_speed(tmp_path):
    _backend(num_step=16, speed=1.2, library=VoiceLibrary(str(tmp_path / "v"))).generate_audio("hello")

    MODEL.generate.assert_called_once_with(text="hello", num_step=16, speed=1.2)


def test_speed_none_is_not_sent(tmp_path):
    _backend(num_step=16, library=VoiceLibrary(str(tmp_path / "v"))).generate_audio("hello")

    MODEL.generate.assert_called_once_with(text="hello", num_step=16)


def test_model_is_loaded_once_and_reused(monkeypatch):
    importer = MagicMock(return_value=(MagicMock(), MODEL))
    monkeypatch.setattr(OmniVoiceLocalBackend, "_import_omnivoice", staticmethod(importer))
    backend = _backend()
    backend.generate_audio("a")
    backend.generate_audio("b")

    assert importer.call_count == 1
    assert MODEL.generate.call_count == 2


def test_unload_drops_model_and_frees_vram():
    backend = _backend()
    backend.generate_audio("hello")

    backend.unload()

    assert backend._model is None
    FREE_VRAM.assert_called_once()


def test_unload_when_never_loaded_is_noop():
    _backend().unload()

    FREE_VRAM.assert_not_called()


def test_generate_after_unload_loads_again():
    backend = _backend()
    backend.generate_audio("a")
    backend.unload()
    backend.generate_audio("b")

    assert MODEL.generate.call_count == 2


def test_missing_package_raises_readable_error(monkeypatch):
    def raise_import_error():
        raise ImportError("No module named 'omnivoice'")

    monkeypatch.setattr(OmniVoiceLocalBackend, "_import_omnivoice", staticmethod(raise_import_error))

    with pytest.raises(RuntimeError, match="requirements-tts"):
        _backend().generate_audio("hello")


def test_to_wav_normalizes_only_out_of_range_audio():
    loud = np.array([2.0, -2.0], dtype=np.float32)
    quiet = np.array([0.5, -0.5], dtype=np.float32)

    loud_wav = OmniVoiceLocalBackend._to_wav(loud)
    quiet_wav = OmniVoiceLocalBackend._to_wav(quiet)

    loud_samples = np.frombuffer(loud_wav[44:], dtype=np.int16)
    quiet_samples = np.frombuffer(quiet_wav[44:], dtype=np.int16)
    assert loud_samples.max() <= 32767
    assert quiet_samples[0] == int(0.5 * 32767)


def test_load_puts_model_in_memory_and_schedules_unload():
    backend = OmniVoiceLocalBackend()

    assert backend.is_loaded() is False
    backend.load()

    assert backend.is_loaded() is True
    assert backend._unload_timer is not None
    backend.unload()
    assert backend.is_loaded() is False


def _prompt(text):
    return SimpleNamespace(ref_text=text, save=lambda path: Path(path).write_bytes(b"prompt"))


def test_create_voice_uses_the_typed_reference_text(tmp_path):
    MODEL.create_voice_clone_prompt.return_value = _prompt("typed text")
    backend = _backend(library=VoiceLibrary(str(tmp_path / "v")), transcribe=_fail)
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(OmniVoiceLocalBackend, "_reference_segment", staticmethod(_fail))
    try:
        assert backend.create_voice("Lektor", "sample.wav", "  typed text ") == "Lektor"
    finally:
        monkeypatch.undo()

    MODEL.create_voice_clone_prompt.assert_called_once_with("sample.wav", ref_text="typed text")
    assert backend.selected_voice() is None
    assert (tmp_path / "v" / "Lektor.pt").read_bytes() == b"prompt"


def test_create_voice_transcribes_the_reference_segment(tmp_path):
    MODEL.create_voice_clone_prompt.return_value = _prompt("heard text")
    seen = []

    def transcribe(path):
        seen.append(path)
        return "  heard text "

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(OmniVoiceLocalBackend, "_reference_segment", staticmethod(lambda path: f"{path}.trim.wav"))
    try:
        backend = _backend(library=VoiceLibrary(str(tmp_path / "v")), transcribe=transcribe)
        backend.create_voice("Lektor", "sample.wav")
    finally:
        monkeypatch.undo()

    assert seen == ["sample.wav.trim.wav"]
    MODEL.create_voice_clone_prompt.assert_called_once_with("sample.wav", ref_text="heard text")


def test_create_voice_without_usable_transcription_explains_what_to_do(tmp_path):
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(OmniVoiceLocalBackend, "_reference_segment", staticmethod(lambda path: path))
    try:
        backend = _backend(library=VoiceLibrary(str(tmp_path / "v")), transcribe=lambda _path: "   ")
        with pytest.raises(RuntimeError, match="type the reference text"):
            backend.create_voice("Lektor", "sample.wav")
    finally:
        monkeypatch.undo()

    MODEL.create_voice_clone_prompt.assert_not_called()


def test_generate_uses_the_selected_voice(tmp_path):
    library = VoiceLibrary(str(tmp_path / "v"))
    MODEL.create_voice_clone_prompt.return_value = _prompt("ref")
    backend = _backend(library=library)
    backend.create_voice("Lektor", "sample.wav", "ref")
    backend.select_voice("Lektor")
    loaded = SimpleNamespace(ref_text="ref")
    prompt_loader = MagicMock(return_value=loaded)
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setitem(sys.modules, "omnivoice", SimpleNamespace(VoiceClonePrompt=SimpleNamespace(load=prompt_loader)))
    try:
        backend.generate_audio("hello")
    finally:
        monkeypatch.undo()

    assert prompt_loader.call_args.args == (library.path(library.get("Lektor")),)
    MODEL.generate.assert_called_once_with(text="hello", num_step=32, voice_clone_prompt=loaded)


def test_delete_voice_removes_it_from_the_library(tmp_path):
    library = VoiceLibrary(str(tmp_path / "v"))
    MODEL.create_voice_clone_prompt.return_value = _prompt("ref")
    backend = _backend(library=library)
    backend.create_voice("Lektor", "sample.wav", "ref")

    backend.delete_voice("Lektor")

    assert backend.voices() == []


def _fail(*_args):
    raise AssertionError("should not be called")


def test_set_num_step_changes_generation_and_cache_profile(tmp_path):
    backend = _backend(num_step=32, library=VoiceLibrary(str(tmp_path / "v")))

    backend.set_num_step(64)

    backend.generate_audio("hello")
    MODEL.generate.assert_called_once_with(text="hello", num_step=64)
    assert "steps=64" in backend.cache_profile()
