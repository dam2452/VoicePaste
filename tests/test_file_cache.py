# pylint: disable=redefined-outer-name
import time

import pytest

from src.application.services import file_cache
from src.infrastructure.system import ttl_timer
from src.application.services.speech_text_cache import SpeechTextCache
from src.application.services.tts_audio_cache import TTSAudioCache

CACHES = [TTSAudioCache, SpeechTextCache]


def _isolated(monkeypatch, tmp_path, kind):
    monkeypatch.setattr(kind, "_CACHE_DIR", tmp_path / kind.__name__)
    monkeypatch.setattr(kind, "_INDEX_FILE", tmp_path / kind.__name__ / "index.json")
    monkeypatch.setattr(ttl_timer, "restart", lambda *_args: None)
    return tmp_path / kind.__name__


def _folder(cache):
    return type(cache)._CACHE_DIR


@pytest.fixture(params=CACHES, ids=["audio", "text"])
def cache(request, monkeypatch, tmp_path):
    _isolated(monkeypatch, tmp_path, request.param)
    return request.param()


def _put(cache, text, extension=None):
    return cache.put(text, b"audio" if isinstance(cache, TTSAudioCache) else "prepared", extension)


def test_entry_round_trips_and_survives_restart(cache):
    saved = _put(cache, "original")

    assert cache.get("original") == saved
    assert cache.get("other") is None
    assert type(cache)().get("original") == saved


def test_removed_file_is_a_miss(cache):
    folder = _folder(cache)
    _put(cache, "original")
    for path in folder.iterdir():
        path.unlink()

    assert cache.get("original") is None
    assert type(cache)().get("original") is None


def test_expired_entry_is_evicted(cache, monkeypatch):
    _put(cache, "old")
    later = time.time() + cache._TTL + 1
    monkeypatch.setattr(file_cache.time, "time", lambda: later)

    assert cache.get("old") is None
    assert [path.name for path in _folder(cache).iterdir()] == ["index.json"]
    assert type(cache)().get("old") is None


def test_files_of_every_type_without_an_index_entry_are_removed_at_start(cache, tmp_path):
    _put(cache, "gone", ".wav")
    _put(cache, "expired", ".m4a")
    folder = tmp_path / type(cache).__name__
    (folder / "unknown.mp3").write_bytes(b"")
    cache._index = {}
    cache._save_index()

    type(cache)()

    assert [path.name for path in folder.iterdir()] == ["index.json"]


def test_audio_keeps_its_file_type(monkeypatch, tmp_path):
    _isolated(monkeypatch, tmp_path, TTSAudioCache)
    cache = TTSAudioCache()
    for extension in (".wav", ".m4a", ".flac"):
        saved = cache.put(extension, b"audio", extension)

        assert saved.suffix == extension
        assert cache.get(extension).read_bytes() == b"audio"


def test_profile_separates_entries(monkeypatch, tmp_path):
    folder = _isolated(monkeypatch, tmp_path, SpeechTextCache)
    state = ["speed=1.0"]
    cache = SpeechTextCache(profile=lambda: state[0])
    cache.put("text", "normal")

    assert cache.get("text") == "normal"
    state[0] = "speed=1.5"
    assert cache.get("text") is None
    cache.put("text", "faster")
    state[0] = "speed=1.0"

    assert cache.get("text") == "normal"
    assert len(list(folder.glob("*.txt"))) == 2
