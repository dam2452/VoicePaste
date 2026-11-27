import json

from src.infrastructure.system import app_settings


def test_value_survives_and_other_keys_stay(tmp_path, monkeypatch):
    path = tmp_path / "AIToys" / "settings.json"
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    assert app_settings.get("tts_speed") is None
    assert app_settings.get("tts_speed", 1.5) == 1.5
    app_settings.set_value("tts_speed", 1.2)
    app_settings.set_value("other", "x")

    assert app_settings.get("tts_speed") == 1.2
    assert app_settings.get("other") == "x"
    assert json.loads(path.read_text(encoding="utf-8")) == {"tts_speed": 1.2, "other": "x"}


def test_broken_file_reads_as_defaults_and_is_rewritten(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    path = tmp_path / "AIToys" / "settings.json"
    path.parent.mkdir()
    path.write_text("{not json", encoding="utf-8")

    assert app_settings.get("tts_speed") is None
    app_settings.set_value("tts_speed", 0.9)

    assert json.loads(path.read_text(encoding="utf-8")) == {"tts_speed": 0.9}
