import json

import pytest

import src.infrastructure.system.audio_devices as ad
from src.infrastructure.system.audio_devices import AudioDeviceSettings

APIS = [{"name": "MME"}, {"name": "Windows WASAPI"}, {"name": "Windows WDM-KS"}]
DEVICES = [
    {"name": "Mic (MME)", "max_input_channels": 2, "max_output_channels": 0, "hostapi": 0},
    {"name": "Speakers (NVIDIA Broadcast)", "max_input_channels": 0, "max_output_channels": 2, "hostapi": 1},
    {"name": "Headset", "max_input_channels": 2, "max_output_channels": 0, "hostapi": 1},
    {"name": "Microphone (NVIDIA Broadcast)", "max_input_channels": 2, "max_output_channels": 0, "hostapi": 1},
    {"name": "HDMI", "max_input_channels": 0, "max_output_channels": 2, "hostapi": 2},
]


@pytest.fixture
def _devices(monkeypatch, tmp_path):
    monkeypatch.setattr(ad.sd, "query_devices", lambda: DEVICES)
    monkeypatch.setattr(ad.sd, "query_hostapis", lambda index: APIS[index])
    return AudioDeviceSettings(str(tmp_path / "audio.json"))


def test_only_the_natural_api_is_listed(_devices):
    assert _devices.names("input") == ["Headset", "Microphone (NVIDIA Broadcast)"]
    assert _devices.names("output") == ["Speakers (NVIDIA Broadcast)"]


def test_broadcast_is_the_automatic_choice(_devices):
    assert _devices.auto_label("input") == "Auto (Microphone (NVIDIA Broadcast))"
    assert _devices.auto_label("output") == "Auto (Speakers (NVIDIA Broadcast))"
    assert _devices.index("input") == 3
    assert _devices.index("output") == 1


def test_chosen_devices_are_remembered_by_name(_devices):
    _devices.set("input", "Headset")
    _devices.set("output", _devices.auto_label("output"))

    again = AudioDeviceSettings(_devices._file)

    assert again.label("input") == "Headset"
    assert again.index("input") == 2
    with open(again._file, encoding="utf-8") as handle:
        assert json.load(handle) == {"input": "Headset", "output": None}


def test_missing_file_means_automatic(_devices):
    assert _devices.label("input") == _devices.auto_label("input")
    assert _devices.label("output") == _devices.auto_label("output")


def test_device_that_disappeared_falls_back_to_automatic(_devices, monkeypatch):
    _devices.set("input", "Headset")
    monkeypatch.setattr(ad.sd, "query_devices", lambda: [d for d in DEVICES if d["name"] != "Headset"])

    assert AudioDeviceSettings(_devices._file).index("input") == 2


def test_output_without_broadcast_uses_the_system_default(monkeypatch, tmp_path):
    monkeypatch.setattr(ad.sd, "query_devices", lambda: [DEVICES[0], DEVICES[4]])
    monkeypatch.setattr(ad.sd, "query_hostapis", lambda index: APIS[index])
    settings = AudioDeviceSettings(str(tmp_path / "a.json"))

    assert settings.index("input") == 0
    assert settings.index("output") is None
    assert settings.auto_label("output") == "Auto (HDMI)"


def test_no_devices_at_all(monkeypatch, tmp_path):
    monkeypatch.setattr(ad.sd, "query_devices", lambda: [])
    settings = AudioDeviceSettings(str(tmp_path / "a.json"))

    assert settings.names("input") == []
    assert settings.index("input") is None
    assert settings.auto_label("output") == "Not available"


def test_unknown_name_is_treated_as_automatic(_devices):
    _devices.set("input", "Unplugged headset")

    assert _devices.index("input") == 3
    assert _devices.label("input") == _devices.auto_label("input")
