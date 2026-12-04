from __future__ import annotations

import threading
from typing import (
    Callable,
    NamedTuple,
    Optional,
    Sequence,
)

import customtkinter as ctk

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

ACCENT = "#89b4fa"
FG = "#cdd6f4"
DIM = "#6c7086"
BG = "#1e1e2e"
SURFACE = "#2a2a3d"
ERROR = "#f38ba8"
SUCCESS = "#a6e3a1"


class Page(NamedTuple):
    content: ctk.CTkFrame
    text: ctk.CTkFont
    label: ctk.CTkFont


def page(win: ctk.CTk, title: str, subtitle: str) -> Page:
    content = ctk.CTkFrame(win, fg_color=BG)
    content.pack(fill="both", expand=True, padx=24, pady=20)
    ctk.CTkLabel(content, text=title, font=ctk.CTkFont(size=20, weight="bold"), text_color=FG).pack(anchor="w")
    ctk.CTkLabel(
        content, text=subtitle, font=ctk.CTkFont(size=12), text_color=DIM, justify="left",
    ).pack(anchor="w", pady=(2, 14))
    return Page(content, ctk.CTkFont(size=13), ctk.CTkFont(size=12))


def section(content: ctk.CTkFrame, title: str) -> None:
    ctk.CTkLabel(
        content, text=title, font=ctk.CTkFont(size=20, weight="bold"), text_color=FG,
    ).pack(anchor="w", pady=(8, 10))


def card(content: ctk.CTkFrame) -> ctk.CTkFrame:
    row = ctk.CTkFrame(content, fg_color=SURFACE, corner_radius=10)
    row.pack(fill="x", pady=(0, 8))
    return row


def card_title(row: ctk.CTkFrame, title: str) -> None:
    ctk.CTkLabel(
        row, text=title, font=ctk.CTkFont(size=13, weight="bold"), text_color=FG, anchor="w",
    ).pack(side="left", padx=14, pady=16)


def dropdown(content: ctk.CTkFrame, title: str, values: Sequence[str], current: str,
              command: Callable[[str], None], font: ctk.CTkFont) -> ctk.CTkOptionMenu:
    row = card(content)
    card_title(row, title)
    menu = ctk.CTkOptionMenu(
        row, values=list(values), command=command, font=font, height=32, width=200,
        fg_color=BG, button_color=BG, button_hover_color="#3a3a5c", text_color=FG,
        dropdown_fg_color=SURFACE, dropdown_text_color=FG, dropdown_hover_color="#3a3a5c",
    )
    menu.set(current)
    menu.pack(side="right", padx=(12, 10), fill="x", expand=True)
    return menu


def button(parent: ctk.CTkFrame, text: str, command: Callable[[], None], font: ctk.CTkFont,
           width: int = 120, danger: bool = False) -> ctk.CTkButton:
    colors = (ERROR, "#5a3a3a") if danger else (FG, "#3a3a5c")
    return ctk.CTkButton(
        parent, text=text, command=command, width=width, height=32, font=font,
        fg_color=SURFACE, text_color=colors[0], hover_color=colors[1],
    )


def setup_window(
    win: ctk.CTk | ctk.CTkToplevel, title: str,
    width: int, height: int,
) -> None:
    win.title(title)
    win.geometry(f"{width}x{height}")
    win.resizable(False, False)
    try:
        win.iconbitmap("icon.ico")
    except Exception:  # pylint: disable=broad-exception-caught
        pass
    win.configure(fg_color=BG)
    win.update_idletasks()
    _place(win, width, height)


def _place(win: ctk.CTk | ctk.CTkToplevel, width: int, height: int) -> None:
    x = max((win.winfo_screenwidth() - width) // 2, 0)
    y = max((win.winfo_screenheight() - height) // 2, 0)
    win.geometry(f"{width}x{height}+{x}+{y}")


def fit_window(win: ctk.CTk, width: int) -> None:
    win.update_idletasks()
    _place(win, width, win.winfo_reqheight())


class SingleWindow:
    def __init__(self) -> None:
        self._window: Optional[ctk.CTk] = None
        self._is_open = False

    def show(self) -> None:
        if self._is_open:
            try:
                if self._window:
                    self._window.lift()
                    self._window.focus_force()
            except Exception:  # pylint: disable=broad-exception-caught
                self._is_open = False
            return
        threading.Thread(target=self._create_window, daemon=True).start()

    def _on_close(self) -> None:
        self._is_open = False
        if self._window:
            self._window.destroy()
        self._window = None

    def _create_window(self) -> None:
        raise NotImplementedError
