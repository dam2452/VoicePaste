import json
import os
import time
from pathlib import Path
from typing import (
    Dict,
    List,
    NamedTuple,
    Optional,
)


class Voice(NamedTuple):
    name: str
    ref_text: str
    file: str
    created_at: float


class VoiceLibrary:
    def __init__(self, directory: Optional[str] = None) -> None:
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        self.__dir = Path(directory or Path(base) / "AIToys" / "voices")
        self.__dir.mkdir(parents=True, exist_ok=True)
        self.__index_file = self.__dir / "index.json"

    def list(self) -> List[Voice]:
        return sorted(self.__read().values(), key=lambda voice: voice.created_at)

    def names(self) -> List[str]:
        return [voice.name for voice in self.list()]

    def get(self, name: str) -> Optional[Voice]:
        return self.__read().get(name)

    def selected(self) -> Optional[str]:
        data = self.__read_meta()
        name = data.get("selected")
        return name if name and self.get(name) else None

    def select(self, name: Optional[str]) -> None:
        meta = self.__read_meta()
        meta["selected"] = name if name and self.get(name) else None
        self.__write_meta(meta)

    def add(self, name: str, ref_text: str, save_prompt) -> Voice:
        clean = self.__clean_name(name)
        if not clean:
            raise ValueError("Voice name cannot be empty")
        voices = self.__read()
        if clean.lower() in (name.lower() for name in voices):
            raise ValueError(f"Voice already exists: {clean}")
        file = f"{clean}.pt"
        save_prompt(str(self.__dir / file))
        voice = Voice(name=clean, ref_text=ref_text, file=file, created_at=time.time())
        voices[clean] = voice
        self.__write(voices)
        return voice

    def delete(self, name: str) -> None:
        voices = self.__read()
        voice = voices.pop(name, None)
        if voice is None:
            return
        self.__write(voices)
        Path(self.__dir, voice.file).unlink(missing_ok=True)
        if self.selected() == name:
            self.select(None)

    def path(self, voice: Voice) -> str:
        return str(self.__dir / voice.file)

    def __read(self) -> Dict[str, Voice]:
        voices = {}
        for name, item in self.__read_meta().get("voices", {}).items():
            file = self.__dir / f"{name}.pt"
            if file.is_file():
                voices[name] = Voice(
                    name=name, ref_text=item.get("ref_text", ""),
                    file=file.name, created_at=item.get("created_at", 0),
                )
        return voices

    def __read_meta(self) -> dict:
        try:
            with open(self.__index_file, encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, ValueError):
            return {}

    def __write(self, voices: Dict[str, Voice]) -> None:
        meta = self.__read_meta()
        meta["voices"] = {
            name: {"ref_text": voice.ref_text, "created_at": voice.created_at}
            for name, voice in voices.items()
        }
        self.__write_meta(meta)

    def __write_meta(self, meta: dict) -> None:
        with open(self.__index_file, "w", encoding="utf-8") as handle:
            json.dump(meta, handle, indent=2, ensure_ascii=False)

    __NAME_FORBIDDEN = '<>:"/\\|?*'

    @classmethod
    def __clean_name(cls, name: str) -> str:
        cleaned = "".join("_" if char in cls.__NAME_FORBIDDEN or ord(char) < 32 else char for char in name.strip())
        return cleaned[:60].strip()
