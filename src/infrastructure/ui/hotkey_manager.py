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

CTRL = 'ctrl'
CMD = 'cmd'
ALT = 'alt'
SHIFT = 'shift'

REQUIRED: FrozenSet[str] = frozenset({CTRL, CMD, ALT})
_VK = {
    CTRL: (0x11,),
    CMD: (0x5B, 0x5C),
    ALT: (0x12,),
    SHIFT: (0x10,),
}
_TRACKED = {
    CTRL: frozenset({keyboard.Key.ctrl, keyboard.Key.ctrl_r}),
    CMD: frozenset({keyboard.Key.cmd, keyboard.Key.cmd_l, keyboard.Key.cmd_r}),
    ALT: frozenset({keyboard.Key.alt, keyboard.Key.alt_r, keyboard.Key.alt_gr}),
    SHIFT: frozenset({keyboard.Key.shift, keyboard.Key.shift_r}),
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
        self._bindings: Dict[Tuple[FrozenSet[str], str], Callable[[], None]] = {}
        self._pressed: Set[Hashable] = set()
        self._held: Set = set()
        self.__listener: Optional[keyboard.Listener] = None

    def bind(self, key_char: str, callback: Callable[[], None], modifiers: FrozenSet[str] = REQUIRED) -> None:
        self._bindings[(frozenset(modifiers), key_char.lower())] = callback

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
            self._held.add(key)
            held = _modifiers_down(self._held)
            if not any(held == modifiers for modifiers, _ in self._bindings):
                self._pressed.clear()
                return
            callback = self.__callback_for(key, held)
            if callback is not None:
                self._pressed.add(self.__key_id(key))
                threading.Thread(target=callback, daemon=True).start()
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Hotkey press handler error: {e}")

    def _on_release(self, key) -> None:
        try:
            self._held.discard(key)
            self._pressed.discard(self.__key_id(key))
            if not any(_modifiers_down(self._held) == modifiers for modifiers, _ in self._bindings):
                self._pressed.clear()
        except Exception as e:  # pylint: disable=broad-exception-caught
            log.error(f"Hotkey release handler error: {e}")

    def __callback_for(self, key, modifiers: FrozenSet[str]) -> Optional[Callable[[], None]]:
        key_id = self.__key_id(key)
        if key_id in self._pressed:
            return None
        for (bound_modifiers, letter), callback in self._bindings.items():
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
