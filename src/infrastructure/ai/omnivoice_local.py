import io
import os
import threading
from typing import (
    Callable,
    List,
    Optional,
)

import numpy as np
from scipy.io import wavfile

from src import log
from src.infrastructure.system.voice_library import VoiceLibrary

_SAMPLE_RATE = 24_000


class OmniVoiceLocalBackend:
    def __init__(
        self,
        model_id: str = "k2-fsa/OmniVoice",
        num_step: int = 32,
        speed: Optional[float] = None,
        unload_after_seconds: int = 1800,
        library: Optional[VoiceLibrary] = None,
        transcribe: Optional[Callable[[str], str]] = None,
    ) -> None:
        self.__model_id = model_id
        self._num_step = num_step
        self.__speed = speed
        self.__unload_after_seconds = unload_after_seconds
        self.__library = library or VoiceLibrary()
        self.__transcribe = transcribe
        self._model = None
        self.__lock = threading.Lock()
        self._unload_timer: Optional[threading.Timer] = None

    def generate_audio(self, text: str) -> bytes:
        audio = self.__generate(text)
        return self._to_wav(audio)

    def audio_format(self) -> str:
        return ".wav"

    def voices(self) -> List[str]:
        return self.__library.names()

    def selected_voice(self) -> Optional[str]:
        return self.__library.selected()

    def select_voice(self, name: Optional[str]) -> None:
        self.__library.select(name)
        log.model(f"TTS voice: [bold]{name or 'auto'}[/bold]")

    def set_speed(self, speed: Optional[float]) -> None:
        self.__speed = speed

    def set_num_step(self, num_step: int) -> None:
        self._num_step = num_step

    def cache_profile(self) -> str:
        return f"speed={self.__speed}|voice={self.__library.selected()}|steps={self._num_step}"

    def create_voice(self, name: str, audio_path: str, ref_text: str = "") -> str:
        with self.__lock:
            model = self._model
            self.__cancel_unload_timer()
        if model is None:
            model = self.__load()
        text = ref_text.strip() or self.__transcribe_reference(audio_path)
        prompt = model.create_voice_clone_prompt(audio_path, ref_text=text)
        voice = self.__library.add(name, prompt.ref_text, prompt.save)
        log.model(f"Voice saved: [bold]{voice.name}[/bold] ({len(prompt.ref_text)} chars ref text)")
        self.__schedule_unload()
        return voice.name

    def __transcribe_reference(self, audio_path: str) -> str:
        if self.__transcribe is None:
            return None
        text = self.__transcribe(self._reference_segment(audio_path)).strip()
        if not text:
            raise RuntimeError("Could not transcribe the sample - type the reference text yourself")
        return text

    @staticmethod
    def _reference_segment(audio_path: str) -> str:
        import tempfile  # pylint: disable=import-outside-toplevel

        from omnivoice.utils.audio import load_audio, trim_long_audio  # pylint: disable=import-outside-toplevel

        rate = _SAMPLE_RATE
        segment = trim_long_audio(load_audio(audio_path, rate), rate, trim_threshold=20.0)
        path = os.path.join(tempfile.gettempdir(), "aitoys_voice_reference.wav")
        wavfile.write(path, rate, (np.clip(segment[0], -1.0, 1.0) * 32767.0).astype(np.int16))
        return path

    def delete_voice(self, name: str) -> None:
        self.__library.delete(name)
        log.model(f"Voice deleted: {name}")

    def is_loaded(self) -> bool:
        with self.__lock:
            return self._model is not None

    def load(self) -> None:
        self.__load()
        self.__schedule_unload()

    def unload(self) -> None:
        with self.__lock:
            self.__cancel_unload_timer()
            if self._model is None:
                return
            log.model("Unloading OmniVoice from memory...")
            self._model = None
            self._free_vram()
            log.model("OmniVoice unloaded")

    def __generate(self, text: str) -> np.ndarray:
        with self.__lock:
            model = self._model
            self.__cancel_unload_timer()
            voice = self.__library.get(self.__library.selected() or "")
        if model is None:
            model = self.__load()
        prompt = self.__voice_prompt(voice) if voice is not None else None
        try:
            kwargs = {"text": text, "num_step": self._num_step}
            if self.__speed is not None:
                kwargs["speed"] = self.__speed
            if prompt is not None:
                kwargs["voice_clone_prompt"] = prompt
            audio = model.generate(**kwargs)[0]
        finally:
            self.__schedule_unload()
        return audio

    def __voice_prompt(self, voice):
        from omnivoice import VoiceClonePrompt  # pylint: disable=import-outside-toplevel

        return VoiceClonePrompt.load(self.__library.path(voice))

    def __load(self):
        with self.__lock:
            if self._model is not None:
                return self._model
            log.model(f"Loading [bold]{self.__model_id}[/bold] to VRAM...")
            try:
                torch, model = self._import_omnivoice()
                self._model = model.from_pretrained(self.__model_id, device_map="cuda:0", dtype=torch.float16)
            except ImportError as exc:
                raise RuntimeError(
                    "Local TTS requires the omnivoice package. Install it with: "
                    "pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu130 "
                    "then pip install -r requirements-tts.txt",
                ) from exc
            log.model("OmniVoice ready on [bold]CUDA[/bold]")
            return self._model

    @staticmethod
    def _import_omnivoice():
        from omnivoice import OmniVoice  # pylint: disable=import-outside-toplevel
        import torch  # pylint: disable=import-outside-toplevel

        return torch, OmniVoice

    def __schedule_unload(self) -> None:
        with self.__lock:
            self.__cancel_unload_timer()
            self._unload_timer = threading.Timer(self.__unload_after_seconds, self.unload)
            self._unload_timer.daemon = True
            self._unload_timer.start()

    def __cancel_unload_timer(self) -> None:
        if self._unload_timer is not None:
            self._unload_timer.cancel()
            self._unload_timer = None

    @staticmethod
    def _free_vram() -> None:
        try:
            import torch  # pylint: disable=import-outside-toplevel

            torch.cuda.empty_cache()
        except ImportError:
            pass

    @staticmethod
    def _to_wav(audio: np.ndarray) -> bytes:
        peak = float(np.max(np.abs(audio))) if audio.size else 0.0
        if peak > 1.0:
            audio = audio / peak
        wav = (np.clip(audio, -1.0, 1.0) * 32767.0).astype(np.int16)
        buf = io.BytesIO()
        wavfile.write(buf, _SAMPLE_RATE, wav)
        return buf.getvalue()
