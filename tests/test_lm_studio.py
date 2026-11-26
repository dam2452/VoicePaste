from types import SimpleNamespace

import pytest
import requests

import src.infrastructure.ai.lm_studio as ls
from src.infrastructure.ai.lm_studio import LmStudioClient

MODEL = "google/gemma-4-26b-a4b-qat"
LIST_URL = "http://localhost:1234/api/v0/models"


def _world(monkeypatch, running=True, loaded=True, cli="C:/lms.exe", exe="C:/LM Studio.exe", returncode=0, stderr=""):
    world = SimpleNamespace(running=running, loaded=loaded, gets=[], runs=[], spawns=[])

    def get(url, timeout):  # pylint: disable=unused-argument
        world.gets.append(url)
        if not world.running:
            raise requests.ConnectionError("refused")
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"data": [{"id": MODEL, "state": "loaded" if world.loaded else "not-loaded"}]},
        )

    ticks = iter(range(1 << 30))

    def run(command, **kwargs):
        world.runs.append((command, kwargs))
        return SimpleNamespace(returncode=returncode, stderr=stderr, stdout="")

    def popen(command, **kwargs):
        world.spawns.append((command, kwargs))

    monkeypatch.setattr(ls.requests, "get", get)
    monkeypatch.setattr(ls.subprocess, "run", run)
    monkeypatch.setattr(ls.subprocess, "Popen", popen)
    monkeypatch.setattr(ls.shutil, "which", lambda _name: cli)
    monkeypatch.setattr(ls.sys, "platform", "win32")
    monkeypatch.setattr(ls, "time", SimpleNamespace(sleep=lambda _s: None, time=lambda: next(ticks)))
    monkeypatch.setattr(ls, "_studio_exe", lambda: exe)
    return world


def _client():
    return LmStudioClient("http://localhost:1234/v1", MODEL)


def test_base_url_drops_v1_suffix():
    assert LmStudioClient("http://localhost:1234/v1/")._base == "http://localhost:1234"
    assert LmStudioClient("http://host:1234")._base == "http://host:1234"


def test_state_reports_model_and_server(monkeypatch):
    world = _world(monkeypatch, loaded=False)

    assert _client().state(MODEL) == "not loaded"
    assert _client().is_loaded(MODEL) is False
    assert _client().is_running() is True
    assert all(url == LIST_URL for url in world.gets)


def test_state_when_lm_studio_is_off(monkeypatch):
    _world(monkeypatch, running=False)

    assert _client().state(MODEL) == "LM Studio is not running"
    assert _client().is_running() is False


def test_load_uses_cli_with_confirmation(monkeypatch):
    world = _world(monkeypatch)
    _client().load(MODEL)

    assert [command for command, _kw in world.runs] == [["C:/lms.exe", "load", MODEL, "--yes"]]
    assert world.runs[0][1]["timeout"] == 900


def test_unload_uses_cli_without_prompts(monkeypatch):
    world = _world(monkeypatch)
    _client().unload(MODEL)

    assert [command for command, _kw in world.runs] == [["C:/lms.exe", "unload", MODEL]]


def test_cli_failure_is_reported(monkeypatch):
    _world(monkeypatch, returncode=1, stderr="model not found")

    with pytest.raises(RuntimeError, match="model not found"):
        _client().load(MODEL)


def test_ensure_ready_does_nothing_when_model_is_loaded(monkeypatch):
    world = _world(monkeypatch)

    assert _client().ensure_ready() is True
    assert world.runs == []


def test_ensure_ready_loads_model_when_server_is_up(monkeypatch):
    world = _world(monkeypatch, loaded=False)

    assert _client().ensure_ready() is True

    assert [command for command, _kw in world.runs] == [["C:/lms.exe", "load", MODEL, "--yes"]]


def test_ensure_ready_starts_server_then_loads(monkeypatch):
    world = _world(monkeypatch, running=False, loaded=False)

    def run(command, **kwargs):
        world.runs.append((command, kwargs))
        if command[1:] == ["server", "start"]:
            world.running = True
        return SimpleNamespace(returncode=0, stderr="", stdout="")

    monkeypatch.setattr(ls.subprocess, "run", run)

    assert _client().ensure_ready() is True

    assert [command for command, _kw in world.runs] == [
        ["C:/lms.exe", "server", "start"], ["C:/lms.exe", "load", MODEL, "--yes"],
    ]
    assert world.spawns == []


def test_server_start_falls_back_to_lm_studio_exe(monkeypatch):
    world = _world(monkeypatch, running=False)

    def run(command, **_kwargs):
        world.runs.append(command)
        raise ls.subprocess.TimeoutExpired(command, 120)

    def popen(command, **kwargs):
        world.spawns.append((command, kwargs))
        world.running = True

    monkeypatch.setattr(ls.subprocess, "run", run)
    monkeypatch.setattr(ls.subprocess, "Popen", popen)

    assert _client().start_server() is True

    assert world.runs == [["C:/lms.exe", "server", "start"]]
    assert world.spawns[0][0] == ["C:/LM Studio.exe"]


def test_no_lm_studio_at_all_is_reported(monkeypatch):
    _world(monkeypatch, running=False, cli=None, exe=None)

    assert _client().ensure_ready() is False
    with pytest.raises(RuntimeError, match="LM Studio did not start"):
        _client().load(MODEL)


def test_lms_is_found_in_user_folder_when_not_on_path(monkeypatch, tmp_path):
    _world(monkeypatch, cli=None)
    (tmp_path / ".lmstudio" / "bin").mkdir(parents=True)
    (tmp_path / ".lmstudio" / "bin" / "lms.exe").write_bytes(b"")
    monkeypatch.setattr(ls, "Path", SimpleNamespace(home=lambda: tmp_path))

    _client().unload(MODEL)

    assert ls._lms_path() == str(tmp_path / ".lmstudio" / "bin" / "lms.exe")
