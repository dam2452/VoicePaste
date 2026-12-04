from abc import (
    ABC,
    abstractmethod,
)
import asyncio
from fractions import Fraction
import io
from pathlib import Path
import tempfile
import threading
from typing import (
    Optional,
    Tuple,
)
import wave

import numpy as np
import requests
from requests.exceptions import ConnectionError as RequestsConnectionError
from scipy import signal
import sounddevice as sd

from src import log
from src.infrastructure.ai.gemini_client import generate as gemini_generate


class TTSBackend(ABC):
    @abstractmethod
    def generate_audio(self, text: str) -> bytes:
        pass

    @abstractmethod
    def audio_format(self) -> str:
        pass

    def cache_profile(self) -> str:
        return ""


class EdgeTTSBackend(TTSBackend):
    def __init__(self, voice: str = "en-US-AriaNeural"):
        self.__voice = voice

    def generate_audio(self, text: str) -> bytes:
        import edge_tts  # pylint: disable=import-outside-toplevel

        buf = io.BytesIO()

        async def _generate() -> None:
            communicate = edge_tts.Communicate(text, self.__voice)
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    buf.write(chunk["data"])

        asyncio.run(_generate())
        return buf.getvalue()

    def audio_format(self) -> str:
        return ".mp3"


class OpenAICompatibleBackend(TTSBackend):
    def __init__(self, api_url: str, api_key: str = "", model: str = "", voice: str = ""):
        self._api_url = api_url.rstrip("/")
        self.__api_key = api_key
        self._model = model
        self.__voice = voice

    def generate_audio(self, text: str) -> bytes:
        url = f"{self._api_url}/audio/speech"
        headers: dict = {"Content-Type": "application/json"}
        if self.__api_key:
            headers["Authorization"] = f"Bearer {self.__api_key}"

        payload = {"model": self._model, "voice": self.__voice, "input": text}
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=120)
        except RequestsConnectionError as exc:
            raise RuntimeError(
                f"Cannot connect to TTS server at {self._api_url}. "
                "Make sure the service is running.",
            ) from exc
        response.raise_for_status()
        return response.content

    def audio_format(self) -> str:
        return ".wav"


class OmniVoiceBackend(TTSBackend):
    def __init__(
        self,
        api_url: str = "http://localhost:5959",
        voice: str = "auto",
        num_step: int = 32,
        speed: Optional[float] = None,
    ):
        self._api_url = api_url.rstrip("/")
        self.__voice = voice
        self._num_step = num_step
        self.__speed = speed

    def set_speed(self, speed: Optional[float]) -> None:
        self.__speed = speed

    def set_num_step(self, num_step: int) -> None:
        self._num_step = num_step

    def cache_profile(self) -> str:
        return f"speed={self.__speed}|voice={self.__voice}|steps={self._num_step}"

    def generate_audio(self, text: str) -> bytes:
        if self.__voice and self.__voice != "auto":
            url = f"{self._api_url}/v1/tts/clone/{self.__voice}"
        else:
            url = f"{self._api_url}/v1/tts/auto"

        payload: dict = {"text": text, "num_step": self._num_step}
        if self.__speed is not None:
            payload["speed"] = self.__speed

        try:
            response = requests.post(url, json=payload, timeout=120)
        except RequestsConnectionError as exc:
            raise RuntimeError(
                f"Cannot connect to OmniVoice at {self._api_url}. "
                "Make sure OmniVoice is running.",
            ) from exc
        response.raise_for_status()
        return response.content

    def audio_format(self) -> str:
        return ".wav"


class GeminiTTSBackend(TTSBackend):
    __SAMPLE_RATE = 24000
    __SAMPLE_WIDTH = 2
    __CHANNELS = 1

    def __init__(
        self, api_key: str, voice: str = "Kore",
        model: str = "gemini-2.5-flash-preview-tts",
    ):
        self.__api_key = api_key
        self.__voice = voice
        self._model = model

    def generate_audio(self, text: str) -> bytes:
        from google.genai import types  # pylint: disable=import-outside-toplevel

        config = types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=self.__voice,
                    ),
                ),
            ),
        )
        response = gemini_generate(self.__api_key, self._model, text, config)
        pcm_data = response.candidates[0].content.parts[0].inline_data.data
        return self.__pcm_to_wav(pcm_data)

    def __pcm_to_wav(self, pcm: bytes) -> bytes:
        buf = io.BytesIO()
        wf = wave.open(buf, "wb")
        wf.setnchannels(self.__CHANNELS)
        wf.setsampwidth(self.__SAMPLE_WIDTH)
        wf.setframerate(self.__SAMPLE_RATE)
        wf.writeframes(pcm)
        wf.close()
        return buf.getvalue()

    def audio_format(self) -> str:
        return ".wav"


class TTSEngine:
    def __init__(self) -> None:
        self._backend: Optional[TTSBackend] = None
        self._is_speaking = False
        self.__stop_event = threading.Event()
        self.__playback_thread: Optional[threading.Thread] = None
        self.__lock = threading.Lock()
        self._stream = None
        self._device_id: Optional[int] = None

    def set_device(self, device_id: Optional[int]) -> None:
        self._device_id = device_id

    def set_backend(self, backend: TTSBackend) -> None:
        self._backend = backend

    @property
    def is_speaking(self) -> bool:
        return self._is_speaking

    def generate(self, text: str) -> Tuple[bytes, str]:
        if self._backend is None:
            raise RuntimeError("No TTS backend configured. Call set_backend() first.")
        return self._backend.generate_audio(text), self._backend.audio_format()

    def speak(self, text: str) -> None:
        with self.__lock:
            if self._is_speaking:
                return
            if self._backend is None:
                raise RuntimeError("No TTS backend configured. Call set_backend() first.")
            self._is_speaking = True

        self.__stop_event.clear()
        self.__playback_thread = threading.Thread(
            target=self.__speak_worker, args=(text,), daemon=True,
        )
        self.__playback_thread.start()
        self.__playback_thread.join()

    def play_file(self, path: str) -> None:
        with self.__lock:
            if self._is_speaking:
                return
            self._is_speaking = True

        self.__stop_event.clear()
        self.__playback_thread = threading.Thread(
            target=self.__play_file_worker, args=(path,), daemon=True,
        )
        self.__playback_thread.start()
        self.__playback_thread.join()

    def stop(self) -> None:
        if not self._is_speaking:
            return
        self.__stop_event.set()
        with self.__lock:
            self._is_speaking = False

    def shutdown(self) -> None:
        self.__stop_event.set()
        if self.__playback_thread and self.__playback_thread.is_alive():
            self.__playback_thread.join(timeout=3.0)
        self._close_stream()

    def __speak_worker(self, text: str) -> None:

        try:
            audio_bytes = self._backend.generate_audio(text)  # type: ignore[union-attr]
            ext = self._backend.audio_format()  # type: ignore[union-attr]

            if self.__stop_event.is_set():
                with self.__lock:
                    self._is_speaking = False
                return

            with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
                tmp.write(audio_bytes)
                tmp_path = tmp.name

            self.__play_file(tmp_path, delete_after=True)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            log.error(f"TTS error: {exc}")
            with self.__lock:
                self._is_speaking = False

    def __play_file_worker(self, path: str) -> None:
        try:
            self.__play_file(path, delete_after=False)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            log.error(f"TTS playback error: {exc}")
            with self.__lock:
                self._is_speaking = False

    def _close_stream(self) -> None:
        if self._stream:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:  # pylint: disable=broad-exception-caught
                pass
            self._stream = None

    def __play_file(self, path: str, delete_after: bool = False) -> None:
        try:
            self._stream_wav(path)
        finally:
            self._close_stream()
            with self.__lock:
                self._is_speaking = False
            if delete_after:
                try:
                    Path(path).unlink(missing_ok=True)
                except OSError:
                    pass

    def _stream_wav(self, path: str) -> None:
        with wave.open(path, "rb") as wf:
            width = wf.getsampwidth()
            channels = wf.getnchannels()
            dtype = {1: "int8", 2: "int16", 4: "int32"}.get(width, "int16")
            sample_type = np.dtype({1: "u1", 2: "i2", 4: "i4"}.get(width, "i2"))
            audio = np.frombuffer(wf.readframes(wf.getnframes()), dtype=sample_type).reshape(-1, channels)
            rate = wf.getframerate()
        target = self._playback_rate(rate, channels, dtype)
        if target != rate:
            audio = self._resample(audio, rate, target)
        frames_per_chunk = max(1, int(target * 0.1))
        self._stream = sd.RawOutputStream(samplerate=target, channels=channels, dtype=dtype, device=self._device_id)
        self._stream.start()
        for start in range(0, len(audio), frames_per_chunk):
            if self.__stop_event.is_set():
                break
            self._stream.write(audio[start:start + frames_per_chunk].tobytes())

    def _playback_rate(self, rate: int, channels: int, dtype: str) -> int:
        try:
            sd.check_output_settings(device=self._device_id, channels=channels, dtype=dtype, samplerate=rate)
            return rate
        except sd.PortAudioError:
            return int(sd.query_devices(self._device_id)["default_samplerate"])

    @staticmethod
    def _resample(audio: np.ndarray, rate: int, target: int) -> np.ndarray:
        ratio = Fraction(target, rate)
        scaled = signal.resample_poly(audio.astype(np.float64), ratio.numerator, ratio.denominator, axis=0)
        limits = np.iinfo(audio.dtype)
        return np.clip(np.rint(scaled), limits.min, limits.max).astype(audio.dtype)
