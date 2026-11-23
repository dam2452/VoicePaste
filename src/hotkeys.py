PREFIX = "Ctrl+Win+"

KEYS = {
    "voice": "v",
    "youtube": "y",
    "file": "f",
    "concat": "k",
    "tts": "l",
    "tts_summarize": "r",
    "summarize": "s",
}


def label(action: str) -> str:
    return PREFIX + KEYS[action].upper()
