# pylint: disable=redefined-outer-name
import time

import pytest

from src.application.services import ttl_timer
from src.application.services import tts_audio_cache as tac
from src.application.services.tts_audio_cache import TTSAudioCache


@pytest.fixture
def cache(monkeypatch, tmp_path):
    monkeypatch.setattr(TTSAudioCache, "_CACHE_DIR", tmp_path / "audio")
    monkeypatch.setattr(TTSAudioCache, "_INDEX_FILE", tmp_path / "audio" / "index.json")
    timers = []
    monkeypatch.setattr(ttl_timer, "restart", lambda *_args: timers.append(1))
    return TTSAudioCache()


def test_cached_audio_is_found_whatever_its_file_type(cache):
    for text, extension in (("wav text", ".wav"), ("m4a text", ".m4a"), ("flac text", ".flac")):
        saved = cache.put(text, b"audio", extension)

        assert cache.get(text) == saved
        assert cache.get(text).read_bytes() == b"audio"


def test_unknown_and_removed_entries_are_misses(cache):
    assert cache.get("nothing") is None
    cache.put("gone", b"audio", ".m4a").unlink()

    assert cache.get("gone") is None


def test_index_survives_restart(cache):
    saved = cache.put("text", b"audio", ".opus")

    assert TTSAudioCache().get("text") == saved


def test_expired_entry_is_evicted(cache, monkeypatch):
    saved = cache.put("old", b"audio", ".mp3")
    later = time.time() + cache._TTL + 1
    monkeypatch.setattr(tac.time, "time", lambda: later)

    assert cache.get("old") is None
    assert not saved.exists()
    assert TTSAudioCache().get("old") is None
