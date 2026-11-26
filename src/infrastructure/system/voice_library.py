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
        self._dir = Path(directory or Path(base) / "AIToys" / "voices")
        self._dir.mkdir(parents=True, exist_ok=True)
        self._index_file = self._dir / "index.json"

    def list(self) -> List[Voice]:
        return sorted(self._read().values(), key=lambda voice: voice.created_at)

    def names(self) -> List[str]:
        return [voice.name for voice in self.list()]

    def get(self, name: str) -> Optional[Voice]:
        return self._read().get(name)

    def selected(self) -> Optional[str]:
        data = self._read_meta()
        name = data.get("selected")
        return name if name and self.get(name) else None

    def select(self, name: Optional[str]) -> None:
        meta = self._read_meta()
        meta["selected"] = name if name and self.get(name) else None
        self._write_meta(meta)

    def add(self, name: str, ref_text: str, save_prompt) -> Voice:
        clean = self._clean_name(name)
        if not clean:
            raise ValueError("Voice name cannot be empty")
        voices = self._read()
        if clean.lower() in (name.lower() for name in voices):
            raise ValueError(f"Voice already exists: {clean}")
        file = f"{clean}.pt"
        save_prompt(str(self._dir / file))
        voice = Voice(name=clean, ref_text=ref_text, file=file, created_at=time.time())
        voices[clean] = voice
        self._write(voices)
        return voice

    def delete(self, name: str) -> None:
        voices = self._read()
        voice = voices.pop(name, None)
        if voice is None:
            return
        self._write(voices)
        Path(self._dir, voice.file).unlink(missing_ok=True)
        if self.selected() == name:
            self.select(None)

    def path(self, voice: Voice) -> str:
        return str(self._dir / voice.file)

    def _read(self) -> Dict[str, Voice]:
        voices = {}
        for name, item in self._read_meta().get("voices", {}).items():
            file = self._dir / f"{name}.pt"
            if file.is_file():
                voices[name] = Voice(
                    name=name, ref_text=item.get("ref_text", ""),
                    file=file.name, created_at=item.get("created_at", 0),
                )
        return voices

    def _read_meta(self) -> dict:
        try:
            with open(self._index_file, encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, ValueError):
            return {}

    def _write(self, voices: Dict[str, Voice]) -> None:
        meta = self._read_meta()
        meta["voices"] = {
            name: {"ref_text": voice.ref_text, "created_at": voice.created_at}
            for name, voice in voices.items()
        }
        self._write_meta(meta)

    def _write_meta(self, meta: dict) -> None:
        with open(self._index_file, "w", encoding="utf-8") as handle:
            json.dump(meta, handle, indent=2, ensure_ascii=False)

    _NAME_FORBIDDEN = '<>:"/\\|?*'

    @classmethod
    def _clean_name(cls, name: str) -> str:
        cleaned = "".join("_" if char in cls._NAME_FORBIDDEN or ord(char) < 32 else char for char in name.strip())
        return cleaned[:60].strip()
