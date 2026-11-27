from typing import (
    FrozenSet,
    List,
    Tuple,
)

from src.env_config import get

DEFAULT_PREFIX = "Ctrl+Win+Alt+"

KEYS = {
    "voice": "v",
    "transcribe": "f",
    "concat": "k",
    "tts": "l",
    "summarize": "s",
    "audio_file": "a",
    "prepare_speech": "t",
}

_MODIFIERS = {
    "ctrl": "ctrl",
    "win": "cmd",
    "alt": "alt",
    "shift": "shift",
}
_DISPLAY = [
    ("ctrl", "Ctrl"),
    ("cmd", "Win"),
    ("alt", "Alt"),
    ("shift", "Shift"),
]


def _parse(combo: str, setting: str) -> Tuple[FrozenSet[str], str]:
    parts = [part.strip() for part in combo.lower().split("+")]
    try:
        modifiers = frozenset(_MODIFIERS[part] for part in parts[:-1])
        letter = parts[-1]
    except KeyError as e:
        raise ValueError(f"{setting}: unknown modifier {e.args[0]!r} in hotkey {combo!r}") from None
    if not modifiers or len(letter) != 1 or not letter.isascii() or not letter.isalnum():
        raise ValueError(f"{setting}: hotkey {combo!r} must be modifiers plus a single letter or digit")
    return modifiers, letter


Binding = Tuple[FrozenSet[str], str]


def bindings(action: str) -> List[Binding]:
    name = f"HOTKEY_{action.upper()}"
    override = get(name)
    prefix = get("HOTKEY_PREFIX", DEFAULT_PREFIX)
    raw = override.split(",") if override else [prefix + key for key in KEYS[action].split(",")]
    return [_parse(combo.strip(), name if override else "HOTKEY_PREFIX") for combo in raw]


def _shown(binding: Binding) -> str:
    modifiers, letter = binding
    return "+".join([shown for family, shown in _DISPLAY if family in modifiers] + [letter.upper()])


def label(action: str) -> str:
    parts = [_shown(binding).split("+") for binding in bindings(action)]
    keys = "/".join(part[-1] for part in parts)
    if all(part[:-1] == parts[0][:-1] for part in parts):
        return "+".join(parts[0][:-1] + [keys])
    return " / ".join("+".join(part[:-1] + [part[-1]]) for part in parts)
