import time
from types import SimpleNamespace

import pytest

import src.application.services.model_manager as mm
from src.application.services.model_manager import (
    ManagedModel,
    ModelManager,
)


class _Model:
    def __init__(self, fail=None):
        self.loaded = False
        self.calls = []
        self.fail = fail
        self.block = None

    def is_loaded(self):
        return self.loaded

    def load(self):
        self.calls.append("load")
        if self.block:
            self.block.wait(5)
        if self.fail:
            raise RuntimeError(self.fail)
        self.loaded = True

    def unload(self):
        self.calls.append("unload")
        if self.block:
            self.block.wait(5)
        self.loaded = False


def _wait_idle(manager, name):
    deadline = time.time() + 5
    while manager.state(name).endswith("...") and time.time() < deadline:
        time.sleep(0.01)


def test_state_without_custom_reporter():
    manager = ModelManager()
    model = _Model()
    manager.register(ManagedModel("a", model.is_loaded))

    assert manager.state("a") == "Not loaded"
    model.loaded = True
    assert manager.state("a") == "Loaded"


def test_custom_state_and_reporter_errors():
    manager = ModelManager()
    manager.register(
        ManagedModel("a", lambda: True, state=lambda: "VRAM (GPU)"),
        ManagedModel("b", lambda: False, state=_raise),
    )

    assert manager.state("a") == "VRAM (GPU)"
    assert manager.state("b") == "Error: boom"


def _raise():
    raise RuntimeError("boom")


def test_run_loads_and_unloads_in_background(monkeypatch):
    monkeypatch.setattr(mm.log, "model", lambda _msg: None)
    model = _Model()
    model.block = SimpleNamespace(wait=lambda _t: time.sleep(0.05))
    manager = ModelManager()
    manager.register(ManagedModel("a", model.is_loaded, model.load, model.unload))

    assert manager.run("a", "load") is True
    assert manager.state("a") == "Loading..."
    assert manager.run("a", "unload") is False
    _wait_idle(manager, "a")
    assert manager.state("a") == "Loaded"

    assert manager.run("a", "unload") is True
    assert manager.state("a") == "Unloading..."
    _wait_idle(manager, "a")
    assert manager.state("a") == "Not loaded"
    assert model.calls == ["load", "unload"]


def test_run_without_action_is_rejected():
    manager = ModelManager()
    manager.register(ManagedModel("a", lambda: False))

    assert manager.run("a", "load") is False
    assert manager.state("a") == "Not loaded"


def test_failure_is_logged_and_shown(monkeypatch):
    errors = []
    monkeypatch.setattr(mm.log, "error", errors.append)
    monkeypatch.setattr(mm.log, "model", lambda _msg: None)
    model = _Model(fail="out of memory")
    manager = ModelManager()
    manager.register(ManagedModel("a", model.is_loaded, model.load))

    assert manager.run("a", "load") is True
    _wait_idle(manager, "a")

    assert manager.state("a") == "Error: out of memory"
    assert errors == ["a: load failed: out of memory"]


def test_models_keep_registration_order():
    manager = ModelManager()
    manager.register(ManagedModel("b", lambda: False), ManagedModel("a", lambda: False))

    assert [m.name for m in manager.models()] == ["b", "a"]


def test_unknown_model_raises():
    with pytest.raises(KeyError):
        ModelManager().state("missing")


def test_unload_is_refused_while_the_app_is_busy(monkeypatch):
    shown = []
    monkeypatch.setattr(mm.log, "warn", shown.append)
    model = _Model()
    model.loaded = True
    manager = ModelManager(can_unload=lambda: False)
    manager.register(ManagedModel("a", model.is_loaded, model.load, model.unload))

    assert manager.run("a", "unload") is False
    assert not model.calls
    assert shown == ["a is in use - wait until the current operation finishes"]


def test_load_is_allowed_while_the_app_is_busy():
    model = _Model()
    manager = ModelManager(can_unload=lambda: False)
    manager.register(ManagedModel("a", model.is_loaded, model.load, model.unload))

    assert manager.run("a", "load") is True
    _wait_idle(manager, "a")
    assert model.loaded is True
