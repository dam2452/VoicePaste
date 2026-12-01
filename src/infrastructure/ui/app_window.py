from typing import (
    Callable,
    List,
    NamedTuple,
    Optional,
)

from tkinter import messagebox

import customtkinter as ctk

from src.application.services.model_manager import ManagedModel
from src.infrastructure.ui.dialog_utils import (
    ACCENT,
    BG,
    DIM,
    ERROR,
    FG,
    SUCCESS,
    SingleWindow,
    button,
    card,
    card_title,
    dropdown,
    fit_window,
    page,
    section,
    setup_window,
)

STATE_COLORS = {"loaded": SUCCESS, "busy": ACCENT, "error": ERROR, "off": ERROR, "": DIM}
AUTO_VOICE = "Auto"


def state_kind(state: str) -> str:
    if state.endswith("..."):
        return "busy"
    if state.startswith("Error") or state.endswith("not running") or state.startswith("Not found"):
        return "off"
    if state == "Not loaded" or state.startswith("not loaded"):
        return ""
    return "loaded"


class SelectRow(NamedTuple):
    label: str
    values: List[str]
    current: str
    on_change: Callable[[str], None]


class VoiceControls(NamedTuple):
    names: Callable[[], List[str]]
    current: Callable[[], Optional[str]]
    select: Callable[[Optional[str]], None]
    add: Callable[[], None]
    delete: Callable[[str], None]


class AppWindow(SingleWindow):
    def __init__(
        self,
        models: List[ManagedModel],
        state: Callable[[str], str],
        on_action: Callable[[str, str], None],
        selects: Callable[[], List[SelectRow]] = lambda: [],
        voice: Optional[VoiceControls] = None,
    ):
        super().__init__()
        self._models = models
        self.__state = state
        self.__on_action = on_action
        self.__selects = selects
        self._voice = voice

    def _create_window(self) -> None:
        self._is_open = True
        selects = self.__selects()
        win = ctk.CTk()
        self._window = win
        setup_window(win, "AIToys", 620, 400)
        win.protocol("WM_DELETE_WINDOW", self._on_close)

        content, text, label = page(
            win, "Models", "Load a model ahead of time or free GPU memory. Models also load on first use.",
        )

        rows = []
        for model in self._models:
            row = card(content)
            card_title(row, model.name)
            status = ctk.CTkLabel(row, text="", font=label, text_color=DIM, anchor="e")
            status.pack(side="left", fill="x", expand=True, padx=8)
            widget = ctk.CTkButton(
                row, text="Load", width=96, height=32, font=text,
                command=lambda name=model.name: self.__toggle(name),
            )
            widget.pack(side="left", padx=(0, 10))
            rows.append((model, status, widget))

        if selects:
            section(content, "Audio")
        for select in selects:
            dropdown(content, select.label, select.values, select.current, select.on_change, label)

        voice_menu = None
        if self._voice:
            section(content, "Voice")
            voice_menu = dropdown(
                content, "Read aloud with", self.__voice_values(), AUTO_VOICE, self.__pick_voice, label,
            )
            buttons = ctk.CTkFrame(content, fg_color=BG)
            buttons.pack(fill="x", pady=(0, 8))
            button(buttons, "Add voice...", self._voice.add, text).pack(side="left")
            button(buttons, "Delete selected", self._delete_voice, text, danger=True).pack(side="left", padx=(8, 0))

        ctk.CTkLabel(
            content, text="Loading and unloading can take a minute. Details are shown in the console.",
            font=label, text_color=DIM, anchor="w",
        ).pack(anchor="w", pady=(6, 0))

        def refresh() -> None:
            for model, status, widget in rows:
                state = self.__state(model.name)
                kind = state_kind(state)
                status.configure(text=state, text_color=STATE_COLORS[state_kind(state)])
                loaded = kind == "loaded"
                blocked = kind == "busy" or getattr(model, "unload" if loaded else "load") is None
                widget.configure(
                    text="Unload" if loaded else "Load",
                    state="disabled" if blocked else "normal",
                    fg_color="#45475a" if loaded else ACCENT,
                    text_color=FG if loaded else BG,
                    hover_color="#5a5a7a" if loaded else "#a8c8ff",
                )
            if voice_menu is not None:
                voice_menu.configure(values=self.__voice_values())
                voice_menu.set(self._voice.current() or AUTO_VOICE)
            win.after(1000, refresh)

        fit_window(win, 620)
        win.bind("<Escape>", lambda _e: self._on_close())
        refresh()
        win.mainloop()

    def __voice_values(self) -> List[str]:
        return [AUTO_VOICE, *self._voice.names()]

    def __pick_voice(self, name: str) -> None:
        self._voice.select(None if name == AUTO_VOICE else name)

    def _delete_voice(self) -> None:
        name = self._voice.current()
        if name and messagebox.askyesno("AIToys", f'Delete the voice "{name}"?', parent=self._window):
            self._voice.delete(name)

    def __toggle(self, name: str) -> None:
        action = "unload" if state_kind(self.__state(name)) == "loaded" else "load"
        model = next(m for m in self._models if m.name == name)
        if getattr(model, action) is not None:
            self.__on_action(name, action)
