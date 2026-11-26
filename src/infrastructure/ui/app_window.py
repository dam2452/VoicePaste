from typing import (
    Callable,
    List,
    NamedTuple,
    Optional,
)

import customtkinter as ctk

from src.application.services.model_manager import ManagedModel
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

STATE_COLORS = {"loaded": SUCCESS, "busy": ACCENT, "error": ERROR, "off": ERROR, "": DIM}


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


class AppWindow(SingleWindow):
    def __init__(
        self,
        models: List[ManagedModel],
        state: Callable[[str], str],
        on_action: Callable[[str, str], None],
        selects: Callable[[], List[SelectRow]] = lambda: [],
        voices: Callable[[], List[str]] = lambda: [],
        get_voice: Callable[[], Optional[str]] = lambda: None,
        on_select_voice: Callable[[Optional[str]], None] = lambda _name: None,
        on_add_voice: Callable[[], None] = lambda: None,
        on_delete_voice: Callable[[str], None] = lambda _name: None,
    ):
        super().__init__()
        self._models = models
        self._state = state
        self._on_action = on_action
        self._selects = selects
        self._voices = voices
        self._get_voice = get_voice
        self._on_select_voice = on_select_voice
        self._on_add_voice = on_add_voice
        self._on_delete_voice = on_delete_voice

    def _create_window(self) -> None:  # pylint: disable=too-many-statements
        self._is_open = True
        selects = self._selects()
        win = ctk.CTk()
        self._window = win
        setup_window(win, "AIToys", 620, 200 + 66 * len(self._models) + 74 * len(selects))
        win.protocol("WM_DELETE_WINDOW", self._on_close)

        content = ctk.CTkFrame(win, fg_color=BG)
        content.pack(fill="both", expand=True, padx=24, pady=20)

        text = ctk.CTkFont(size=13)
        label = ctk.CTkFont(size=12)
        ctk.CTkLabel(
            content, text="Models", font=ctk.CTkFont(size=20, weight="bold"), text_color=FG,
        ).pack(anchor="w")
        ctk.CTkLabel(
            content, text="Load a model ahead of time or free GPU memory. Models also load on first use.",
            font=label, text_color=DIM,
        ).pack(anchor="w", pady=(2, 14))

        rows = []
        for model in self._models:
            row = ctk.CTkFrame(content, fg_color=SURFACE, corner_radius=10)
            row.pack(fill="x", pady=(0, 8))
            ctk.CTkLabel(
                row, text=model.name, font=ctk.CTkFont(size=13, weight="bold"), text_color=FG, anchor="w",
            ).pack(side="left", padx=14, pady=16)
            status = ctk.CTkLabel(row, text="", font=label, text_color=DIM, anchor="e")
            status.pack(side="left", fill="x", expand=True, padx=8)
            button = ctk.CTkButton(
                row, text="Load", width=96, height=32, font=text,
                command=lambda name=model.name: self._toggle(name),
            )
            button.pack(side="left", padx=(0, 10))
            rows.append((model, status, button))

        if selects:
            ctk.CTkLabel(
                content, text="Audio", font=ctk.CTkFont(size=20, weight="bold"), text_color=FG,
            ).pack(anchor="w", pady=(8, 10))
        for select in selects:
            row = ctk.CTkFrame(content, fg_color=SURFACE, corner_radius=10)
            row.pack(fill="x", pady=(0, 8))
            ctk.CTkLabel(
                row, text=select.label, font=ctk.CTkFont(size=13, weight="bold"), text_color=FG, anchor="w",
            ).pack(side="left", padx=14, pady=16)
            menu = ctk.CTkOptionMenu(
                row, values=select.values, command=select.on_change, font=label, height=32, width=200,
                fg_color=BG, button_color=BG, button_hover_color="#3a3a5c", text_color=FG,
                dropdown_fg_color=SURFACE, dropdown_text_color=FG, dropdown_hover_color="#3a3a5c",
            )
            menu.set(select.current)
            menu.pack(side="right", padx=(12, 10), fill="x", expand=True)

        if self._voices():
            ctk.CTkLabel(
                content, text="Voice", font=ctk.CTkFont(size=20, weight="bold"), text_color=FG,
            ).pack(anchor="w", pady=(8, 10))
            voice_row = ctk.CTkFrame(content, fg_color=SURFACE, corner_radius=10)
            voice_row.pack(fill="x", pady=(0, 8))
            ctk.CTkLabel(
                voice_row, text="Read aloud with", font=ctk.CTkFont(size=13, weight="bold"), text_color=FG, anchor="w",
            ).pack(side="left", padx=14, pady=16)
            names = ["Auto"] + self._voices()
            voice_menu = ctk.CTkOptionMenu(
                voice_row, values=names, command=self._on_select_voice, font=label, height=32, width=200,
                fg_color=BG, button_color=BG, button_hover_color="#3a3a5c", text_color=FG,
                dropdown_fg_color=SURFACE, dropdown_text_color=FG, dropdown_hover_color="#3a3a5c",
            )
            voice_menu.set(self._get_voice() or "Auto")
            voice_menu.pack(side="right", padx=(12, 10), fill="x", expand=True)
            buttons_row = ctk.CTkFrame(content, fg_color=BG)
            buttons_row.pack(fill="x", pady=(0, 8))
            ctk.CTkButton(
                buttons_row, text="Add voice...", command=self._on_add_voice, width=120, height=32,
                fg_color=SURFACE, text_color=FG, hover_color="#3a3a5c", font=text,
            ).pack(side="left")
            ctk.CTkButton(
                buttons_row, text="Delete selected", width=120, height=32,
                command=lambda: self._on_delete_voice(self._get_voice()),
                fg_color=SURFACE, text_color=ERROR, hover_color="#5a3a3a", font=text,
            ).pack(side="left", padx=(8, 0))

        ctk.CTkLabel(
            content, text="Loading and unloading can take a minute. Details are shown in the console.",
            font=label, text_color=DIM, anchor="w",
        ).pack(anchor="w", pady=(6, 0))

        def refresh() -> None:
            for model, status, button in rows:
                state = self._state(model.name)
                kind = state_kind(state)
                status.configure(text=state, text_color=STATE_COLORS[kind])
                loaded = kind == "loaded"
                blocked = kind == "busy" or getattr(model, "unload" if loaded else "load") is None
                button.configure(
                    text="Unload" if loaded else "Load",
                    state="disabled" if blocked else "normal",
                    fg_color="#45475a" if loaded else ACCENT,
                    text_color=FG if loaded else BG,
                    hover_color="#5a5a7a" if loaded else "#a8c8ff",
                )
            win.after(1000, refresh)

        win.bind("<Escape>", lambda _e: self._on_close())
        refresh()
        win.mainloop()

    def _toggle(self, name: str) -> None:
        action = "unload" if state_kind(self._state(name)) == "loaded" else "load"
        model = next(m for m in self._models if m.name == name)
        if getattr(model, action) is not None:
            self._on_action(name, action)
