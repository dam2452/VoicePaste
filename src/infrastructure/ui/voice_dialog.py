import os
import tempfile
import threading
from pathlib import Path
from typing import (
    Callable,
    List,
    Optional,
)

from tkinter import (
    filedialog,
    messagebox,
)

import customtkinter as ctk

from src.infrastructure.ui.dialog_utils import (
    ACCENT,
    BG,
    DIM,
    ERROR,
    FG,
    SUCCESS,
    SURFACE,
    SingleWindow,
    button,
    card,
    page,
    setup_window,
)

_MAX_RECORD_SECONDS = 15
_MIN_RECORD_SECONDS = 2


class VoiceDialog(SingleWindow):
    def __init__(
        self,
        voices: Callable[[], List[str]],
        on_save: Callable[[str, str, str], str],
        on_saved: Callable[[str], None] = lambda _name: None,
    ) -> None:
        super().__init__()
        self.__voices = voices
        self.__on_save = on_save
        self.__on_saved = on_saved
        self.__recorded: Optional[str] = None
        self._stream = None
        self.__frames = []
        self.__timer = None
        self.__rate = 48000
        self.__record_btn = None
        self.__audio_status = None

    def _on_close(self) -> None:
        self.__stop_recording(save=False)
        super()._on_close()

    def _create_window(self) -> None:
        self._is_open = True
        win = ctk.CTk()
        self._window = win
        setup_window(win, "AIToys - Add Voice", 560, 470)
        win.protocol("WM_DELETE_WINDOW", self._on_close)

        content, text, label = page(
            win, "Add a voice",
            "Give a clear sample of one person speaking: 5 to 15 seconds.\n"
            "Leave the reference text empty to transcribe the sample automatically.",
        )

        ctk.CTkLabel(content, text="Name", font=label, text_color=DIM, anchor="w").pack(fill="x")
        name_entry = ctk.CTkEntry(
            content, fg_color=SURFACE, border_color=SURFACE, text_color=FG,
            placeholder_text="e.g. Lektor", font=text, height=36,
        )
        name_entry.pack(fill="x", pady=(2, 12))

        ctk.CTkLabel(content, text="Reference audio", font=label, text_color=DIM, anchor="w").pack(fill="x")
        audio_row = card(content)
        self.__audio_status = ctk.CTkLabel(audio_row, text="No audio chosen", font=label, text_color=DIM, anchor="w")
        self.__audio_status.pack(side="left", fill="x", expand=True, padx=14, pady=12)
        self.__record_btn = button(audio_row, "Record", self.__toggle_recording, text, width=96)
        self.__record_btn.pack(side="right", padx=(8, 0))
        button(audio_row, "Choose file...", self.__browse, text, width=116).pack(side="right")

        ctk.CTkLabel(
            content, text="Reference text (what is said in the sample)", font=label, text_color=DIM, anchor="w",
        ).pack(fill="x", pady=(10, 0))
        ref_entry = ctk.CTkEntry(
            content, fg_color=SURFACE, border_color=SURFACE, text_color=FG,
            placeholder_text="Optional", font=text, height=36,
        )
        ref_entry.pack(fill="x", pady=(2, 12))

        status = ctk.CTkLabel(content, text="", font=label, text_color=DIM, anchor="w")
        status.pack(fill="x", pady=(0, 8))

        def report(saved: Optional[str], error: Optional[str]) -> None:
            if error:
                status.configure(text=f"Error: {error[:160]}", text_color=ERROR)
                save_btn.configure(state="normal")
                return
            status.configure(text=f"Voice saved: {saved}", text_color=SUCCESS)
            self.__on_saved(saved)
            win.after(900, self._on_close)

        def save() -> None:
            name = name_entry.get().strip()
            if not name:
                status.configure(text="Give the voice a name.", text_color=ERROR)
            elif not self.__recorded:
                status.configure(text="Choose or record reference audio first.", text_color=ERROR)
            elif name.lower() in (voice.lower() for voice in self.__voices()):
                status.configure(text="A voice with this name already exists.", text_color=ERROR)
            else:
                status.configure(text="Saving - this takes a moment...", text_color=DIM)
                save_btn.configure(state="disabled")
                threading.Thread(
                    target=self.__save, args=(name, self.__recorded, ref_entry.get().strip(), report), daemon=True,
                ).start()

        btn_row = ctk.CTkFrame(content, fg_color=BG)
        btn_row.pack(fill="x")
        ctk.CTkButton(
            btn_row, text="Cancel", command=self._on_close, width=100, height=40,
            fg_color=SURFACE, text_color=FG, hover_color="#3a3a5c", font=text,
        ).pack(side="right")
        save_btn = ctk.CTkButton(
            btn_row, text="Save voice", command=save, width=130, height=40,
            fg_color=ACCENT, text_color=BG, hover_color="#a8c8ff", font=ctk.CTkFont(size=13, weight="bold"),
        )
        save_btn.pack(side="right", padx=(0, 8))

        win.bind("<Escape>", lambda _e: self._on_close())
        name_entry.focus()
        win.mainloop()

    def __save(self, name: str, audio: str, ref_text: str, report) -> None:
        try:
            saved = self.__on_save(name, audio, ref_text)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            self._window.after(0, lambda: report(None, str(exc)))
        else:
            self._window.after(0, lambda: report(saved, None))

    def __browse(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose reference audio", parent=self._window,
            filetypes=[("Audio", "*.wav *.mp3 *.flac *.ogg *.m4a *.opus"), ("All files", "*.*")],
        )
        if path:
            self.__set_audio(path)

    def __set_audio(self, path: str) -> None:
        self.__recorded = path
        self.__audio_status.configure(text=Path(path).name, text_color=FG)

    def __toggle_recording(self) -> None:
        if self._stream is not None:
            self.__stop_recording(save=True)
            return
        try:
            import sounddevice as sd  # pylint: disable=import-outside-toplevel

            device = self.__input_device()
            self.__rate = int(sd.query_devices(device)["default_samplerate"])
            self.__frames = []
            self._stream = sd.InputStream(
                samplerate=self.__rate, channels=1, dtype="int16", device=device, callback=self.__collect,
            )
            self._stream.start()
        except Exception as exc:  # pylint: disable=broad-exception-caught
            self._stream = None
            messagebox.showerror("AIToys", f"Could not start the microphone:\n{exc}", parent=self._window)
            return
        self.__record_btn.configure(text="Stop", fg_color=ERROR, text_color=BG, hover_color="#f5a3b5")
        self.__audio_status.configure(
            text=f"Recording - speak now (stops after {_MAX_RECORD_SECONDS} s)", text_color=ACCENT,
        )
        self.__timer = self._window.after(_MAX_RECORD_SECONDS * 1000, lambda: self.__stop_recording(save=True))

    def __collect(self, indata, _frames, _time_info, _status) -> None:
        self.__frames.append(indata.copy())

    def __stop_recording(self, save: bool) -> None:
        if self.__timer is not None and self._window is not None:
            self._window.after_cancel(self.__timer)
        self.__timer = None
        stream, self._stream = self._stream, None
        if stream is None:
            return
        stream.stop()
        stream.close()
        if not save:
            return
        self.__record_btn.configure(text="Record", fg_color=SURFACE, text_color=FG, hover_color="#3a3a5c")
        seconds = sum(len(frame) for frame in self.__frames) / self.__rate
        if seconds < _MIN_RECORD_SECONDS:
            self.__audio_status.configure(text="Recording too short - say a full sentence", text_color=ERROR)
            return
        import numpy as np  # pylint: disable=import-outside-toplevel
        from scipy.io import wavfile  # pylint: disable=import-outside-toplevel

        path = os.path.join(tempfile.gettempdir(), "aitoys_voice_sample.wav")
        wavfile.write(path, self.__rate, np.concatenate(self.__frames)[:, 0])
        self.__set_audio(path)

    @staticmethod
    def __input_device() -> Optional[int]:
        from src.infrastructure.system.audio_devices import AudioDeviceSettings  # pylint: disable=import-outside-toplevel

        return AudioDeviceSettings().index("input")


def open_voice_dialog(
    voices: Callable[[], List[str]],
    on_save: Callable[[str, str, str], str],
    on_saved: Callable[[str], None] = lambda _name: None,
) -> None:
    VoiceDialog(voices, on_save, on_saved).show()
