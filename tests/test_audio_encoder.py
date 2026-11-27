import io
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.io import wavfile
from scipy.signal import correlate

import src.infrastructure.system.audio_encoder as ae
from src.infrastructure.system.audio_encoder import AudioEncoder

RATE = 24000


def _wav_bytes(samples):
    buffer = io.BytesIO()
    wavfile.write(buffer, RATE, (np.clip(samples, -1, 1) * 32767).astype(np.int16))
    return buffer.getvalue()


def _speech_like(seconds=3.0, seed=7):
    time = np.arange(int(RATE * seconds)) / RATE
    rng = np.random.default_rng(seed)
    signal = np.zeros_like(time)
    pitch = 110 + 8 * np.sin(2 * np.pi * 3 * time)
    phase = np.cumsum(2 * np.pi * pitch / RATE)
    for harmonic in range(1, 40):
        signal += np.sin(harmonic * phase) / harmonic ** 1.2 * (0.4 + 0.6 * rng.random())
    envelope = 0.5 + 0.5 * np.sin(2 * np.pi * 2.3 * time) ** 2
    return (signal * envelope * 0.3).astype(np.float32)


def _ffmpeg(arguments):
    return subprocess.run(["ffmpeg", *arguments], capture_output=True, check=False).stdout


def _decoded(data: bytes) -> np.ndarray:
    _rate, audio = wavfile.read(io.BytesIO(data))
    return audio.astype(np.float64) / 32768.0


def test_unknown_format_is_rejected():
    with pytest.raises(ValueError, match="Choose one of: wav, m4a"):
        AudioEncoder("ogg")


@pytest.mark.parametrize("name, expected", [("m4a", ".m4a"), (".M4A", ".m4a"), ("  flac ", ".flac")])
def test_format_name_is_normalised(name, expected):
    assert AudioEncoder(name).extension == expected


def test_wav_target_passes_through():
    assert AudioEncoder("wav").encode(b"RIFF-wav", ".wav") == (b"RIFF-wav", ".wav")


def test_audio_that_is_not_wav_is_not_touched():
    assert AudioEncoder("m4a").encode(b"mp3-bytes", ".MP3") == (b"mp3-bytes", ".MP3")


def _fake_ffmpeg(monkeypatch, result=b"encoded", returncode=0, stderr=""):
    runs = []

    def run(command, **_kwargs):
        source = Path(command[command.index("-i") + 1])
        runs.append((command, source.read_bytes(), source.parent))
        if returncode == 0:
            Path(command[-1]).write_bytes(result)
        return SimpleNamespace(returncode=returncode, stderr=stderr)

    monkeypatch.setattr(ae.subprocess, "run", run)
    return runs


def test_ffmpeg_is_called_with_the_source_in_a_temporary_folder(monkeypatch):
    runs = _fake_ffmpeg(monkeypatch)

    assert AudioEncoder("m4a").encode(b"wav-bytes", ".wav") == (b"encoded", ".m4a")

    command, source, folder = runs[0]
    assert command[0] == "ffmpeg" and command[1] == "-y"
    assert source == b"wav-bytes"
    assert command[-1] == str(folder / "output.m4a")
    assert not folder.exists()


def test_ffmpeg_failure_is_reported(monkeypatch):
    _fake_ffmpeg(monkeypatch, returncode=1, stderr="boom")

    with pytest.raises(RuntimeError, match="ffmpeg failed: boom"):
        AudioEncoder("flac").encode(b"wav-bytes", ".wav")


def test_missing_ffmpeg_is_explained(monkeypatch):
    def missing(*_args, **_kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(ae.subprocess, "run", missing)

    with pytest.raises(RuntimeError, match="ffmpeg not found"):
        AudioEncoder("opus").encode(b"wav-bytes", ".wav")


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="Requires ffmpeg")
@pytest.mark.parametrize("name, max_bytes, min_snr_db", [
    ("m4a", 30000, 20), ("flac", 150000, 60), ("opus", 27000, 15), ("mp3", 30000, 18),
])
def test_real_ffmpeg_round_trip(name, max_bytes, min_snr_db, tmp_path):
    original = _speech_like()
    source = tmp_path / "in.wav"
    source.write_bytes(_wav_bytes(original))
    encoded, extension = AudioEncoder(name).encode(source.read_bytes(), ".wav")
    media = tmp_path / f"out{extension}"
    media.write_bytes(encoded)
    _ffmpeg(["-y", "-i", str(media), "-ar", str(RATE), str(tmp_path / "back.wav")])
    decoded = _decoded((tmp_path / "back.wav").read_bytes())

    assert extension == f".{name}"
    assert len(encoded) < max_bytes
    lag = int(np.argmax(correlate(decoded, original[:RATE], mode="full"))) - (RATE - 1)
    start = max(lag, 0)
    size = min(len(decoded) - start, len(original))
    window, reference = decoded[start:start + size], original[:size]
    noise = np.sum((window - reference) ** 2)
    assert 10 * np.log10(np.sum(reference ** 2) / noise) > min_snr_db
