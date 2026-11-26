import os
import tempfile
from pathlib import Path
from typing import (
    Callable,
    List,
    Optional,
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
    setup_window,
)


class VoiceDialog(SingleWindow):
    def __init__(
        self,
        voices: Callable[[], List[str]],
        on_save: Callable[[str, str, str], str],
    ) -> None:
        super().__init__()
        self._voices = voices
        self._on_save = on_save
        self._recorded: Optional[str] = None
        self._recorder = None

    def _create_window(self) -> None:  # pylint: disable=too-many-statements
        self._is_open = True
        win = ctk.CTk()
        self._window = win
        setup_window(win, "AIToys - Add Voice", 560, 480)
        win.protocol("WM_DELETE_WINDOW", self._on_close)

        content = ctk.CTkFrame(win, fg_color=BG)
        content.pack(fill="both", expand=True, padx=24, pady=20)

        text = ctk.CTkFont(size=13)
        label = ctk.CTkFont(size=12)
        ctk.CTkLabel(
            content, text="Add a voice", font=ctk.CTkFont(size=20, weight="bold"), text_color=FG,
        ).pack(anchor="w")
        ctk.CTkLabel(
            content,
            text="Pick a clear sample of the voice: 5-15 seconds of one person speaking. "
                 "The reference text is auto-transcribed from the recording.",
            font=label, text_color=DIM, justify="left",
        ).pack(anchor="w", pady=(2, 14))

        ctk.CTkLabel(content, text="Name", font=label, text_color=DIM, anchor="w").pack(fill="x")
        name_entry = ctk.CTkEntry(
            content, fg_color=SURFACE, border_color=SURFACE, text_color=FG,
            placeholder_text="e.g. Lektor", font=text, height=36,
        )
        name_entry.pack(fill="x", pady=(2, 12))

        ctk.CTkLabel(content, text="Reference audio", font=label, text_color=DIM, anchor="w").pack(fill="x")
        audio_row = ctk.CTkFrame(content, fg_color=BG)
        audio_row.pack(fill="x", pady=(2, 4))
        audio_status = ctk.CTkLabel(audio_row, text="No audio chosen", font=label, text_color=DIM, anchor="w")
        audio_status.pack(side="left", fill="x", expand=True)

        def set_audio(path: str) -> None:
            self._recorded = path
            audio_status.configure(text=Path(path).name, text_color=FG)

        def browse_audio() -> None:
            path = ctk.filedialog.askopenfilename(
                title="Choose reference audio",
                filetypes=[("Audio", "*.wav *.mp3 *.flac *.ogg *.m4a"), ("All files", "*.*")],
            )
            if path:
                set_audio(path)

        ctk.CTkButton(
            audio_row, text="Choose file...", command=browse_audio, width=110, height=32,
            fg_color=SURFACE, text_color=FG, hover_color="#3a3a5c", font=text,
        ).pack(side="left", padx=(0, 8))
        record_btn = ctk.CTkButton(
            audio_row, text="Record 8s", command=lambda: record(), width=100, height=32,
            fg_color=SURFACE, text_color=FG, hover_color="#3a3a5c", font=text,
        )
        record_btn.pack(side="left")

        def record() -> None:
            import numpy as np  # pylint: disable=import-outside-toplevel
            import sounddevice as sd  # pylint: disable=import-outside-toplevel
            from scipy.io import wavfile  # pylint: disable=import-outside-toplevel

            device = _output_device("input")
            rate = int(sd.query_devices(device)["default_samplerate"])
            frames = []
            stream = sd.InputStream(
                samplerate=rate, channels=1, dtype="int16", device=device,
                callback=lambda indata, _f, _t, _s: frames.append(indata.copy()),
            )
            stream.start()
            record_btn.configure(text="Recording...", state="disabled")
            audio_status.configure(text="Recording 8 seconds - speak now", text_color=ACCENT)

            def finish() -> None:
                stream.stop()
                stream.close()
                path = os.path.join(tempfile.gettempdir(), "aitoys_voice_ref.wav")
                wavfile.write(path, rate, np.concatenate(frames)[:, 0])
                record_btn.configure(text="Record 8s", state="normal")
                set_audio(path)

            win.after(8000, finish)

        ctk.CTkLabel(
            content, text="Reference text (optional - what is said in the sample)",
            font=label, text_color=DIM, anchor="w",
        ).pack(fill="x", pady=(10, 0))
        ref_entry = ctk.CTkEntry(
            content, fg_color=SURFACE, border_color=SURFACE, text_color=FG,
            placeholder_text="Leave empty to transcribe automatically", font=text, height=36,
        )
        ref_entry.pack(fill="x", pady=(2, 12))

        status = ctk.CTkLabel(content, text="", font=label, text_color=DIM, anchor="w")
        status.pack(fill="x", pady=(0, 8))

        def save() -> None:
            name = name_entry.get().strip()
            if not name:
                status.configure(text="Give the voice a name.", text_color=ERROR)
                return
            if not self._recorded:
                status.configure(text="Choose or record reference audio first.", text_color=ERROR)
                return
            if name in self._voices():
                status.configure(text="A voice with this name already exists.", text_color=ERROR)
                return
            status.configure(text="Saving - this takes a moment...", text_color=DIM)
            save_btn.configure(state="disabled")
            win.update()
            try:
                saved = self._on_save(name, self._recorded, ref_entry.get().strip())
                status.configure(text=f"Voice saved: {saved}", text_color=SUCCESS)
                win.after(900, self._on_close)
            except Exception as exc:  # pylint: disable=broad-exception-caught
                status.configure(text=f"Error: {str(exc)[:160]}", text_color=ERROR)
                save_btn.configure(state="normal")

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


def _output_device(kind: str) -> Optional[int]:
    from src.infrastructure.system.audio_devices import AudioDeviceSettings  # pylint: disable=import-outside-toplevel

    return AudioDeviceSettings().index(kind)


def open_voice_dialog(voices: Callable[[], List[str]], on_save: Callable[[str, str, str], str]) -> None:
    VoiceDialog(voices, on_save).show()
