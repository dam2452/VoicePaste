import io
import threading
from typing import (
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
    ) -> None:
        self._model_id = model_id
        self._num_step = num_step
        self._speed = speed
        self._unload_after_seconds = unload_after_seconds
        self._library = library or VoiceLibrary()
        self._model = None
        self._lock = threading.Lock()
        self._unload_timer: Optional[threading.Timer] = None

    def generate_audio(self, text: str) -> bytes:
        audio = self._generate(text)
        return self._to_wav(audio)

    def audio_format(self) -> str:
        return ".wav"

    def voices(self) -> List[str]:
        return self._library.names()

    def selected_voice(self) -> Optional[str]:
        return self._library.selected()

    def select_voice(self, name: Optional[str]) -> None:
        self._library.select(name)
        log.model(f"TTS voice: [bold]{name or 'auto'}[/bold]")

    def create_voice(self, name: str, audio_path: str, ref_text: str = "") -> str:
        with self._lock:
            model = self._model
            self._cancel_unload_timer()
        if model is None:
            model = self._load()
        text = ref_text.strip() or None
        prompt = model.create_voice_clone_prompt(audio_path, ref_text=text)
        voice = self._library.add(name, prompt.ref_text, prompt.save)
        log.model(f"Voice saved: [bold]{voice.name}[/bold] ({len(prompt.ref_text)} chars ref text)")
        self._schedule_unload()
        return voice.name

    def delete_voice(self, name: str) -> None:
        self._library.delete(name)
        log.model(f"Voice deleted: {name}")

    def is_loaded(self) -> bool:
        with self._lock:
            return self._model is not None

    def load(self) -> None:
        self._load()
        self._schedule_unload()

    def unload(self) -> None:
        with self._lock:
            self._cancel_unload_timer()
            if self._model is None:
                return
            log.model("Unloading OmniVoice from memory...")
            self._model = None
            self._free_vram()
            log.model("OmniVoice unloaded")

    def _generate(self, text: str) -> np.ndarray:
        with self._lock:
            model = self._model
            self._cancel_unload_timer()
            voice = self._library.get(self._library.selected() or "")
        if model is None:
            model = self._load()
        prompt = self._voice_prompt(voice) if voice is not None else None
        try:
            kwargs = {"text": text, "num_step": self._num_step}
            if self._speed is not None:
                kwargs["speed"] = self._speed
            if prompt is not None:
                kwargs["voice_clone_prompt"] = prompt
            audio = model.generate(**kwargs)[0]
        finally:
            self._schedule_unload()
        return audio

    def _voice_prompt(self, voice):
        from omnivoice import VoiceClonePrompt  # pylint: disable=import-outside-toplevel

        return VoiceClonePrompt.load(self._library.path(voice))

    def _load(self):
        with self._lock:
            if self._model is not None:
                return self._model
            log.model(f"Loading [bold]{self._model_id}[/bold] to VRAM...")
            try:
                torch, model = self._import_omnivoice()
                self._model = model.from_pretrained(self._model_id, device_map="cuda:0", dtype=torch.float16)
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

    def _schedule_unload(self) -> None:
        with self._lock:
            self._cancel_unload_timer()
            self._unload_timer = threading.Timer(self._unload_after_seconds, self.unload)
            self._unload_timer.daemon = True
            self._unload_timer.start()

    def _cancel_unload_timer(self) -> None:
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
