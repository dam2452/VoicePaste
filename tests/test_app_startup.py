import pytest

import main
from src.application.services.cache_manager import TranscriptionCacheManager
from src.application.services.speech_text_cache import SpeechTextCache
from src.application.services.tts_audio_cache import TTSAudioCache
from src.infrastructure.system import app_settings
from src.infrastructure.system.local_file_processor import LocalFileProcessor
from src.infrastructure.system.yt_dlp_downloader import YtDlpDownloader
from src.infrastructure.ui.hotkey_manager import HotkeyManager
from src.infrastructure.ui.tray_icon import TrayIcon

BACKENDS = [("omnivoice_local", True), ("omnivoice", True), ("edge_tts", False)]


def _boot(monkeypatch, tmp_path, backend):
    for kind in (TTSAudioCache, SpeechTextCache):
        monkeypatch.setattr(kind, "_CACHE_DIR", tmp_path / kind.__name__)
        monkeypatch.setattr(kind, "_INDEX_FILE", tmp_path / kind.__name__ / "index.json")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    monkeypatch.setattr(main, "load_env", lambda: None)
    monkeypatch.setenv("TTS_BACKEND", backend)
    monkeypatch.setattr(HotkeyManager, "start", lambda self: None)
    trays = []
    monkeypatch.setattr(TrayIcon, "start", lambda self: (trays.append(self), self.on_quit()))
    monkeypatch.setattr(TranscriptionCacheManager, "shutdown", lambda self: None)
    monkeypatch.setattr(LocalFileProcessor, "cleanup", lambda self: None)
    monkeypatch.setattr(YtDlpDownloader, "cleanup", lambda self: None)
    monkeypatch.setattr("sys.argv", ["main.py"])

    with pytest.raises(SystemExit) as stop:
        main.main()

    assert stop.value.code == 0
    return trays[0]


@pytest.mark.parametrize("backend, speed_menu", BACKENDS)
def test_app_wires_every_action_and_shuts_down_cleanly(monkeypatch, tmp_path, backend, speed_menu):
    tray = _boot(monkeypatch, tmp_path, backend)

    speech = [str(item.text) for item in next(item for item in tray._menu() if str(item.text) == "Speech").submenu]
    assert all(not text.startswith("Prepare clipboard text for speech") for text in speech)
    assert any(text == "Speech speed" for text in speech) is speed_menu
    assert any(text == "Speech quality" for text in speech) is speed_menu
    assert (tray.on_set_speed is not None) is speed_menu
    assert (tray.on_set_quality is not None) is speed_menu
    assert tray.get_speed() == "1.0" if speed_menu else tray.get_speed is None
    assert tray.get_quality() == "high" if speed_menu else tray.get_quality is None


def test_speed_from_the_previous_run_is_applied_on_start(monkeypatch, tmp_path):
    applied = []
    monkeypatch.setattr(main.OmniVoiceLocalBackend, "set_speed", lambda self, value: applied.append(value))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))
    app_settings.set_value("tts_speed", 1.2)

    tray = _boot(monkeypatch, tmp_path, "omnivoice_local")

    assert applied == [1.2]
    assert tray.get_speed() == "1.2"


def test_quality_defaults_to_high_and_can_be_persisted(monkeypatch, tmp_path):
    applied = []
    monkeypatch.setattr(main.OmniVoiceLocalBackend, "set_speed", lambda self, value: None)
    monkeypatch.setattr(main.OmniVoiceLocalBackend, "set_num_step", lambda self, value: applied.append(value))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "appdata"))

    tray = _boot(monkeypatch, tmp_path, "omnivoice_local")

    assert applied == [64]
    assert tray.get_quality() == "high"

    tray.on_set_quality("low")

    assert applied == [64, 32]
    assert app_settings.get("tts_quality") == "low"
    monkeypatch.setenv("TTS_QUALITY", "low")
    assert main._num_step() == 32


def test_tts_preparation_can_be_disabled_from_env(monkeypatch, tmp_path):
    received = []
    real_cls = main.ProcessTTSUseCase

    class Spy(real_cls):
        def __init__(self, *args, **kwargs):
            received.append(kwargs)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(main, "ProcessTTSUseCase", Spy)
    monkeypatch.setenv("TTS_PREPARE", "false")
    _boot(monkeypatch, tmp_path, "omnivoice_local")

    assert received[0]["preparer"]._normalizer is None

    monkeypatch.setenv("TTS_PREPARE", "true")
    _boot(monkeypatch, tmp_path, "omnivoice_local")

    assert isinstance(received[1]["preparer"]._normalizer, main.SpeechNormalizer)


def test_quality_and_explicit_num_step_read_from_env(monkeypatch):
    monkeypatch.delenv("TTS_NUM_STEP", raising=False)
    monkeypatch.setenv("TTS_QUALITY", "low")
    assert main._num_step() == 32

    monkeypatch.delenv("TTS_QUALITY", raising=False)
    assert main._num_step() == 64

    monkeypatch.setenv("TTS_NUM_STEP", "48")
    assert main._num_step() == 48
