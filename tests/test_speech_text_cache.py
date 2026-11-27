# pylint: disable=redefined-outer-name
import time

import pytest

from src.application.services import ttl_timer
from src.application.services import speech_text_cache as stc
from src.application.services.speech_text_cache import SpeechTextCache


@pytest.fixture
def cache(monkeypatch, tmp_path):
    monkeypatch.setattr(SpeechTextCache, "_CACHE_DIR", tmp_path / "speech")
    monkeypatch.setattr(SpeechTextCache, "_INDEX_FILE", tmp_path / "speech" / "index.json")
    timers = []
    monkeypatch.setattr(ttl_timer, "restart", lambda *_args: timers.append(1))
    return SpeechTextCache()


def test_prepared_text_round_trips(cache):
    cache.put("original", "prepared text")

    assert cache.get("original") == "prepared text"
    assert cache.get("other") is None


def test_removed_file_is_a_miss(cache):
    cache.put("original", "prepared text")

    assert cache.get("original") == "prepared text"


def test_index_survives_restart(cache):
    cache.put("original", "prepared")

    assert SpeechTextCache().get("original") == "prepared"


def test_expired_entry_is_evicted(cache, monkeypatch):
    cache.put("old", "prepared")
    later = time.time() + cache._TTL + 1
    monkeypatch.setattr(stc.time, "time", lambda: later)

    assert cache.get("old") is None
    assert SpeechTextCache().get("old") is None
