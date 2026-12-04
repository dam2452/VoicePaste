import json
import os
import tempfile
from typing import (
    List,
    Optional,
    Tuple,
)

import sounddevice as sd

_CHANNELS = {"input": "max_input_channels", "output": "max_output_channels"}
_PREFERRED = "NVIDIA Broadcast"
_NATURAL_API = "Windows WASAPI"


def _settings_file() -> str:
    base = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    return os.path.join(base, "AIToys", "audio_devices.json")


class AudioDeviceSettings:
    def __init__(self, file: Optional[str] = None) -> None:
        self._file = file or _settings_file()

    @staticmethod
    def __devices(kind: str) -> List[Tuple[int, dict]]:
        key = _CHANNELS[kind]
        found = [(i, info) for i, info in enumerate(sd.query_devices()) if info[key] > 0]
        natural = [item for item in found if sd.query_hostapis(item[1]["hostapi"])["name"] == _NATURAL_API]
        return natural or found

    def names(self, kind: str) -> List[str]:
        return [info["name"] for _index, info in self.__devices(kind)]

    def __preferred(self, kind: str) -> Optional[str]:
        names = self.names(kind)
        return next((name for name in names if _PREFERRED.lower() in name.lower()), names[0] if names else None)

    def auto_label(self, kind: str) -> str:
        name = self.__preferred(kind)
        return f"Auto ({name})" if name else "Not available"

    def saved(self, kind: str) -> Optional[str]:
        try:
            with open(self._file, encoding="utf-8") as handle:
                name = json.load(handle).get(kind)
        except (OSError, ValueError):
            return None
        return name if name in self.names(kind) else None

    def label(self, kind: str) -> str:
        return self.saved(kind) or self.auto_label(kind)

    def set(self, kind: str, name: str) -> None:
        saved = None if name == self.auto_label(kind) or name not in self.names(kind) else name
        try:
            with open(self._file, encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            data = {}
        data[kind] = saved
        os.makedirs(os.path.dirname(self._file), exist_ok=True)
        with open(self._file, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)

    def index(self, kind: str) -> Optional[int]:
        key = _CHANNELS[kind]
        name = self.saved(kind)
        if name is None:
            if kind == "output" and not self.__has_preferred(kind):
                return None
            name = self.__preferred(kind)
        if name is None:
            return None
        return next((i for i, info in self.__devices(kind) if info["name"] == name and info[key] > 0), None)

    def __has_preferred(self, kind: str) -> bool:
        preferred = self.__preferred(kind)
        return preferred is not None and _PREFERRED.lower() in preferred.lower()
