import threading

from pynput import keyboard
import pytest

from src.hotkeys import (
    bindings,
    label,
)
import src.infrastructure.ui.hotkey_manager as hm
from src.infrastructure.ui.hotkey_manager import HotkeyManager

READY = frozenset({'ctrl', 'cmd', 'alt'})


def _key(letter, char=None):
    return keyboard.KeyCode(vk=ord(letter.upper()), char=char)


class Harness:
    def __init__(self, monkeypatch, held=READY):
        self.modifiers = set(held)
        monkeypatch.setattr(hm, '_modifiers_down', lambda _held: frozenset(self.modifiers))
        self.manager = HotkeyManager()
        self.calls = []
        self.done = threading.Event()

    def record(self):
        self.calls.append(threading.current_thread().name)
        self.done.set()

    def fired(self):
        return self.done.wait(timeout=5)

    def not_fired(self):
        return not self.done.wait(timeout=0.5)


def test_binding_with_other_modifiers_uses_them(monkeypatch):
    h = Harness(monkeypatch, held=frozenset({'ctrl', 'cmd', 'shift'}))
    h.manager.bind('v', h.record, frozenset({'ctrl', 'cmd', 'shift'}))

    h.manager._on_press(_key('v'))

    assert h.fired()
    assert len(h.calls) == 1


def test_same_letter_under_two_modifier_sets(monkeypatch):
    h = Harness(monkeypatch, held=frozenset({'ctrl', 'cmd', 'shift'}))
    h.manager.bind('v', lambda: h.calls.append('alt'), READY)
    h.manager.bind('v', h.record, frozenset({'ctrl', 'cmd', 'shift'}))

    h.manager._on_press(_key('v'))

    assert h.fired()
    assert len(h.calls) == 1


def test_hotkey_settings(monkeypatch):
    monkeypatch.setenv("HOTKEY_PREFIX", "ctrl+win+shift+")
    monkeypatch.setenv("HOTKEY_VOICE", "Ctrl+Alt+9")
    monkeypatch.setenv("HOTKEY_TTS", "Alt+Shift+L")

    assert bindings("voice") == [(frozenset({'ctrl', 'alt'}), '9')]
    assert label("voice") == "Ctrl+Alt+9"
    assert bindings("transcribe") == [(frozenset({'ctrl', 'cmd', 'shift'}), 'f')]
    assert label("transcribe") == "Ctrl+Win+Shift+F"
    monkeypatch.setenv("HOTKEY_TRANSCRIBE", "Ctrl+Alt+T, Ctrl+Shift+G")
    assert bindings("transcribe") == [(frozenset({'ctrl', 'alt'}), 't'), (frozenset({'ctrl', 'shift'}), 'g')]
    assert label("transcribe") == "Ctrl+Alt+T / Ctrl+Shift+G"
    assert label("tts") == "Alt+Shift+L"


def test_invalid_hotkey_setting_names_the_variable(monkeypatch):
    monkeypatch.setenv("HOTKEY_SUMMARIZE", "Ctrl+Meta+S")

    with pytest.raises(ValueError, match="HOTKEY_SUMMARIZE"):
        bindings("summarize")


def test_combo_triggers_callback(monkeypatch):
    h = Harness(monkeypatch)
    h.manager.bind('v', h.record)

    h.manager._on_press(_key('v', char='\x16'))

    assert h.fired()
    assert len(h.calls) == 1


@pytest.mark.parametrize("char", ['v', 'V', '\x16', 'м', 'М', 'Z', None])
def test_binding_ignores_layout_dependent_char(monkeypatch, char):
    h = Harness(monkeypatch)
    h.manager.bind('v', h.record)

    h.manager._on_press(_key('v', char=char))

    assert h.fired()
    assert len(h.calls) == 1


def test_char_is_used_when_vk_is_missing(monkeypatch):
    h = Harness(monkeypatch)
    h.manager.bind('s', h.record)

    h.manager._on_press(keyboard.KeyCode(char='S'))

    assert h.fired()
    assert len(h.calls) == 1


def test_plain_letter_does_not_trigger(monkeypatch):
    h = Harness(monkeypatch, held=frozenset())
    h.manager.bind('v', h.record)

    h.manager._on_press(_key('v'))
    h.manager._on_release(_key('v'))

    assert h.not_fired()
    assert not h.calls


@pytest.mark.parametrize(
    "held",
    [
        frozenset({'ctrl'}),
        frozenset({'cmd'}),
        READY - {'alt'},
        READY | {'shift'},
        frozenset({'ctrl', 'cmd'}),
    ],
)
def test_other_modifiers_do_not_trigger(monkeypatch, held):
    h = Harness(monkeypatch, held=held)
    h.manager.bind('v', h.record)

    h.manager._on_press(_key('v'))

    assert h.not_fired()
    assert not h.calls


def test_unbound_letter_does_not_trigger(monkeypatch):
    h = Harness(monkeypatch)
    h.manager.bind('v', h.record)

    h.manager._on_press(_key('a'))

    assert h.not_fired()
    assert not h.calls


def test_autorepeat_triggers_once_per_press(monkeypatch):
    h = Harness(monkeypatch)
    h.manager.bind('v', h.record)

    h.manager._on_press(_key('v'))
    assert h.fired()
    h.done.clear()
    h.manager._on_press(_key('v'))
    h.manager._on_press(_key('v'))

    assert h.not_fired()
    assert len(h.calls) == 1

    h.manager._on_release(_key('v'))
    h.manager._on_press(_key('v'))
    assert h.fired()
    assert len(h.calls) == 2


def test_callback_runs_outside_caller_thread(monkeypatch):
    h = Harness(monkeypatch)
    h.manager.bind('v', h.record)

    h.manager._on_press(_key('v'))
    assert h.fired()

    assert h.calls != [threading.current_thread().name]


def test_release_without_press_does_not_crash():
    HotkeyManager()._on_release(_key('v'))


def test_tracked_modifiers():
    keys = {keyboard.Key.ctrl, keyboard.Key.cmd}
    assert hm._tracked_modifiers(keys) == {'ctrl', 'cmd'}
    assert hm._tracked_modifiers(keys | {keyboard.Key.shift_r}) == {'ctrl', 'cmd', 'shift'}
    assert hm._tracked_modifiers({keyboard.Key.shift, keyboard.Key.alt_gr}) == {'shift', 'alt'}
    assert hm._tracked_modifiers({keyboard.Key.caps_lock}) == frozenset()


@pytest.mark.parametrize(
    "action, expected",
    [
        ("voice", "Ctrl+Win+Alt+V"),
        ("transcribe", "Ctrl+Win+Alt+F"),
        ("concat", "Ctrl+Win+Alt+K"),
        ("tts", "Ctrl+Win+Alt+L"),
        ("audio_file", "Ctrl+Win+Alt+A"),
        ("summarize", "Ctrl+Win+Alt+S"),
    ],
)
def test_labels(action, expected):
    assert label(action) == expected


def test_start_wires_handlers_and_stop_stops_listener(monkeypatch):
    created = []
    pressed = []
    released = []

    class FakeListener:
        def __init__(self, on_press, on_release):
            self.on_press, self.on_release = on_press, on_release
            self.started = self.stopped = False
            created.append(self)

        def start(self):
            self.started = True

        def stop(self):
            self.stopped = True

    monkeypatch.setattr(hm.keyboard, 'Listener', FakeListener)
    manager = HotkeyManager()
    monkeypatch.setattr(manager, '_on_press', pressed.append)
    monkeypatch.setattr(manager, '_on_release', released.append)
    manager.stop()
    manager.start()

    listener = created[0]
    assert listener.started and not listener.stopped
    listener.on_press('a')
    listener.on_release('a')
    assert pressed == ['a']
    assert released == ['a']

    manager.stop()
    assert listener.stopped
