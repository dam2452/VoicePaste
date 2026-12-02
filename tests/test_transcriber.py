import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest

from src.core.dtos import AudioData
import src.infrastructure.ai.faster_whisper_transcriber as fw
from src.infrastructure.ai.faster_whisper_transcriber import FasterWhisperTranscriber


def _fake_model():
    model = MagicMock()
    model.transcribe.return_value = (
        iter([SimpleNamespace(text="Hello", avg_logprob=-0.1), SimpleNamespace(text="world", avg_logprob=-0.2)]),
        None,
    )
    return model


@pytest.fixture(autouse=True)
def _patched_whisper(monkeypatch):
    monkeypatch.setattr(fw, "WhisperModel", MagicMock(return_value=_fake_model()))


def _transcriber(**kwargs):
    return FasterWhisperTranscriber(**kwargs)


def test_transcriber_initialization():
    transcriber = _transcriber()

    assert transcriber.model_size == "turbo"
    assert transcriber.preferred_device == "cuda"
    assert transcriber.gpu_compute_type == "float16"
    assert transcriber.cpu_compute_type == "int8"
    assert transcriber.model is None
    assert transcriber.current_device is None
    assert transcriber.keep_model_loaded is False
    assert transcriber.move_to_ram_after_seconds == 3600
    assert transcriber.unload_after_seconds == 18000
    assert transcriber.is_preloading is False
    assert transcriber.preload_thread is None


@pytest.mark.parametrize(
    "initial, new",
    [("turbo", "large-v3"), ("large-v3", "turbo")],
)
def test_set_model_size_reloads_loaded_model(initial, new):
    transcriber = _transcriber(model_size=initial)
    transcriber.load_model()
    fw.WhisperModel.reset_mock()

    transcriber.set_model_size(new)

    assert transcriber.model_size == new
    assert fw.WhisperModel.call_args[0][0] == new

    transcriber.set_model_size(new)
    assert fw.WhisperModel.call_count == 1


def test_set_model_size_same_size_keeps_model():
    transcriber = _transcriber(model_size="large-v3")
    transcriber.load_model()
    fw.WhisperModel.reset_mock()

    transcriber.set_model_size("large-v3")

    assert fw.WhisperModel.call_count == 0
    assert transcriber.model is not None


def test_load_model():
    transcriber = _transcriber()
    transcriber.load_model()

    assert transcriber.model is not None
    assert transcriber.current_device == "cuda"
    assert fw.WhisperModel.call_args[1]["device"] == "cuda"
    assert fw.WhisperModel.call_args[1]["compute_type"] == "float16"
    assert transcriber.get_model_status() == "VRAM (GPU)"


def test_load_model_on_target_device():
    transcriber = _transcriber()
    transcriber.load_model(target_device="cpu")

    assert transcriber.current_device == "cpu"
    assert fw.WhisperModel.call_args[1]["compute_type"] == "int8"
    assert transcriber.get_model_status() == "RAM (CPU)"


def test_load_model_falls_back_to_cpu_when_cuda_fails():
    transcriber = _transcriber()
    fw.WhisperModel.side_effect = [RuntimeError("no cuda"), _fake_model()]

    transcriber.load_model()

    assert transcriber.current_device == "cpu"
    assert transcriber.preferred_device == "cpu"
    assert fw.WhisperModel.call_args_list[1][1]["device"] == "cpu"


def test_unload_model():
    transcriber = _transcriber()
    transcriber.load_model()
    transcriber.unload_model()

    assert transcriber.model is None
    assert transcriber.current_device is None


def test_shutdown_unloads_model():
    transcriber = _transcriber()
    transcriber.load_model()
    transcriber.shutdown()

    assert transcriber.model is None


def test_move_to_cpu():
    transcriber = _transcriber()
    transcriber.load_model()
    transcriber._move_to_cpu()

    assert transcriber.current_device == "cpu"
    assert transcriber.model is not None


def test_move_to_cpu_does_nothing_when_not_on_gpu():
    transcriber = _transcriber()
    transcriber.load_model(target_device="cpu")
    transcriber._move_to_cpu()

    assert fw.WhisperModel.call_count == 1


def test_move_to_gpu():
    transcriber = _transcriber()
    transcriber.load_model(target_device="cpu")
    transcriber._move_to_gpu()

    assert transcriber.current_device == "cuda"


def test_move_to_gpu_keeps_cpu_on_failure():
    transcriber = _transcriber()
    transcriber.load_model(target_device="cpu")
    fw.WhisperModel.side_effect = [RuntimeError("no cuda"), _fake_model()]

    transcriber._move_to_gpu()

    assert transcriber.current_device == "cpu"
    assert transcriber.model is not None


def test_schedule_memory_management_on_cpu():
    transcriber = _transcriber()
    transcriber.load_model(target_device="cpu")
    transcriber._schedule_memory_management()

    assert transcriber.ram_timer is None
    assert transcriber.disk_timer is not None
    transcriber.shutdown()
    assert transcriber.disk_timer is None


def test_auto_move_to_ram_schedules_unload():
    transcriber = _transcriber()
    transcriber.load_model()
    transcriber._auto_move_to_ram()

    assert transcriber.current_device == "cpu"
    assert transcriber.disk_timer is not None
    transcriber.shutdown()


def test_auto_unload():
    transcriber = _transcriber()
    transcriber._auto_unload()

    assert transcriber.model is None


def test_keep_model_loaded_prevents_unload():
    transcriber = _transcriber(keep_model_loaded=True)
    transcriber.load_model()
    transcriber._auto_unload()
    transcriber._auto_move_to_ram()

    assert transcriber.model is not None
    assert transcriber.current_device == "cuda"


def test_preload_for_recording_loads_model():
    transcriber = _transcriber()
    transcriber.preload_for_recording()
    transcriber.preload_thread.join(timeout=10)

    assert transcriber.model is not None
    assert transcriber.is_preloading is False


def test_preload_for_recording_when_already_preloading():
    transcriber = _transcriber()
    transcriber.is_preloading = True
    transcriber.preload_for_recording()

    assert transcriber.preload_thread is None
    assert fw.WhisperModel.call_count == 0


def test_preload_for_recording_when_on_cpu():
    transcriber = _transcriber()
    transcriber.load_model(target_device="cpu")
    transcriber.preload_for_recording()
    transcriber.preload_thread.join(timeout=10)

    assert transcriber.current_device == "cuda"


def test_transcribe_joins_segments():
    transcriber = _transcriber()
    audio = AudioData(data=np.zeros(1600, dtype=np.float32), sample_rate=16000, source_name="mic")

    text = transcriber.transcribe(audio, language="pl")

    assert text == "Hello world"
    kwargs = transcriber.model.transcribe.call_args[1]
    assert kwargs["language"] == "pl"
    assert kwargs["beam_size"] == 5
    assert kwargs["temperature"] == 0.0


def test_transcribe_without_segments_returns_empty_string():
    transcriber = _transcriber()
    transcriber.load_model()
    transcriber.model.transcribe.return_value = (iter([]), None)

    assert transcriber.transcribe(AudioData(data=np.zeros(1600, dtype=np.float32), sample_rate=16000, source_name="")) == ""


def test_transcribe_moves_model_to_gpu():
    transcriber = _transcriber()
    transcriber.load_model(target_device="cpu")

    transcriber.transcribe(AudioData(data=np.zeros(1600, dtype=np.float32), sample_rate=16000, source_name=""))

    assert transcriber.current_device == "cuda"


def test_shutdown_waits_for_preload_thread():
    transcriber = _transcriber()
    transcriber.is_preloading = True
    transcriber.preload_thread = threading.Timer(1.5, lambda: None)
    transcriber.preload_thread.daemon = True
    transcriber.preload_thread.start()

    transcriber.shutdown()

    assert transcriber.preload_thread.is_alive() is False
    assert transcriber.model is None
