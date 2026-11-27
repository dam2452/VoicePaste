import subprocess
import sys
import tempfile
from pathlib import Path
from typing import (
    Dict,
    Tuple,
)

_NO_WINDOW = 0x08000000
_FORMATS: Dict[str, Tuple[str, ...]] = {
    "wav": (),
    "m4a": ("-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart"),
    "flac": ("-c:a", "flac"),
    "opus": ("-c:a", "libopus", "-b:a", "48k"),
    "mp3": ("-c:a", "libmp3lame", "-b:a", "64k"),
}


class AudioEncoder:
    def __init__(self, audio_format: str) -> None:
        name = audio_format.strip().lower().lstrip(".")
        if name not in _FORMATS:
            raise ValueError(f"Unknown audio format '{audio_format}'. Choose one of: {', '.join(_FORMATS)}")
        self.format = name
        self.extension = f".{name}"

    def encode(self, audio: bytes, extension: str) -> Tuple[bytes, str]:
        if self.format == "wav" or extension.lower() != ".wav":
            return audio, extension
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.wav"
            target = Path(folder) / f"output{self.extension}"
            source.write_bytes(audio)
            _run_ffmpeg(["-y", "-loglevel", "error", "-i", str(source), *_FORMATS[self.format], str(target)])
            return target.read_bytes(), self.extension


def _run_ffmpeg(arguments: list) -> None:
    options = {"creationflags": _NO_WINDOW} if sys.platform == "win32" else {}
    try:
        result = subprocess.run(
            ["ffmpeg", *arguments], capture_output=True, text=True, timeout=600, check=False, **options,
        )
    except FileNotFoundError as exc:
        raise RuntimeError("ffmpeg not found - install FFmpeg and make sure it is on PATH") from exc
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {(result.stderr or '').strip()[:200]}")
