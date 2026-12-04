import ctypes
import sys
import threading
from typing import (
    Callable,
    Dict,
    FrozenSet,
    Hashable,
    Optional,
    Set,
    Tuple,
)

from pynput import keyboard

from src import log

_CTRL = 'ctrl'
_CMD = 'cmd'
_ALT = 'alt'
_SHIFT = 'shift'

_REQUIRED: FrozenSet[str] = frozenset({_CTRL, _CMD, _ALT})
_VK = {
    _CTRL: (0x11,),
    _CMD: (0x5B, 0x5C),
    _ALT: (0x12,),
    _SHIFT: (0x10,),
}
_TRACKED = {
    _CTRL: frozenset({keyboard.Key.ctrl, keyboard.Key.ctrl_r}),
    _CMD: frozenset({keyboard.Key.cmd, keyboard.Key.cmd_l, keyboard.Key.cmd_r}),
    _ALT: frozenset({keyboard.Key.alt, keyboard.Key.alt_r, keyboard.Key.alt_gr}),
    _SHIFT: frozenset({keyboard.Key.shift, keyboard.Key.shift_r}),
}


def _async_modifiers() -> Set[str]:
    user32 = ctypes.windll.user32
    return {family for family, vks in _VK.items() if any(user32.GetAsyncKeyState(vk) & 0x8000 for vk in vks)}


def _tracked_modifiers(held: Set) -> FrozenSet[str]:
    return frozenset(family for family, keys in _TRACKED.items() if held & keys)


def _modifiers_down(held: Set) -> FrozenSet[str]:
    if sys.platform == 'win32':
        return frozenset(_async_modifiers())
    return _tracked_modifiers(held)


class HotkeyManager:
    def __init__(self) -> None:
        self.__bindings: Dict[Tuple[FrozenSet[str], str], Callable[[], None]] = {}
        self.__pressed: Set[Hashable] = set()
        self.__held: Set = set()
        self.__listener: Optional[keyboard.Listener] = None

    def bind(self, key_char: str, callback: Callable[[], None], modifiers: FrozenSet[str] = _REQUIRED) -> None:
        self.__bindings[(frozenset(modifiers), key_char.lower())] = callback

    def start(self) -> None:
        self.__listener = keyboard.Listener(
            on_press=self._on_press,
            on_release=self._on_release,
        )
        self.__listener.start()

    def stop(self) -> None:
        if self.__listener:
            self.__listener.stop()

    def _on_press(self, key) -> None:
        try:
            self.__held.add(key)
            held = _modifiers_down(self.__held)
            if not any(held == modifiers for modifiers, _ in self.__bindings):
                self.__pressed.clear()
                return
            callback = self.__callback_for(key, held)
            if callback is not None:
                self.__pressed.add(self.__key_id(key))
                threading.Thread(target=callback, daemon=True).start()
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Hotkey press handler error: {e}")

    def _on_release(self, key) -> None:
        try:
            self.__held.discard(key)
            self.__pressed.discard(self.__key_id(key))
            if not any(_modifiers_down(self.__held) == modifiers for modifiers, _ in self.__bindings):
                self.__pressed.clear()
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Hotkey release handler error: {e}")

    def __callback_for(self, key, modifiers: FrozenSet[str]) -> Optional[Callable[[], None]]:
        key_id = self.__key_id(key)
        if key_id in self.__pressed:
            return None
        for (bound_modifiers, letter), callback in self.__bindings.items():
            if bound_modifiers == modifiers and key_id in (ord(letter.upper()), letter):
                return callback
        return None

    @staticmethod
    def __key_id(key) -> Hashable:
        vk = getattr(key, 'vk', None)
        if vk is not None:
            return vk
        char = getattr(key, 'char', None)
        return char.lower() if isinstance(char, str) and char else key
