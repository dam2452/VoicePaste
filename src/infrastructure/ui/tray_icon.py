import threading
from typing import (
    Callable,
    Sequence,
)

from PIL import Image
import pystray

from src.infrastructure.ui import tray_icon_image

from src.application.services.model_manager import ManagedModel
from src.hotkeys import label


class TrayIcon:  # pylint: disable=too-many-instance-attributes,too-many-arguments,too-many-locals
    STATUSES = tray_icon_image.STATUSES

    def __init__(
        self,
        on_quit: Callable,
        on_toggle_recording: Callable = None,
        on_toggle_keep_model: Callable = None,
        get_model_status: Callable = None,
        on_transcribe_youtube: Callable = None,
        on_transcribe_file: Callable = None,
        on_transcribe_clipboard: Callable = None,
        on_concat_folder: Callable = None,
        on_set_gpu_profile: Callable = None,
        get_gpu_profile: Callable = None,
        whisper_models: Sequence = (),
        get_whisper_model: Callable = None,
        on_set_whisper_model: Callable = None,
        llm_models: Sequence = (),
        get_llm_model: Callable = None,
        on_set_llm_model: Callable = None,
        on_show_history: Callable = None,
        on_file_concatenator: Callable = None,
        on_tts: Callable = None,
        on_audio_file: Callable = None,
        on_summarize: Callable = None,
        on_open_app: Callable = None,
        models: Sequence[ManagedModel] = (),
        model_state: Callable[[str], str] = None,
        on_model_action: Callable[[str, str], None] = None,
        voices: Callable = None,
        get_voice: Callable = None,
        on_select_voice: Callable = None,
        speeds: Sequence[str] = (),
        get_speed: Callable[[], str] = None,
        on_set_speed: Callable[[str], None] = None,
        qualities: Sequence[str] = (),
        get_quality: Callable[[], str] = None,
        on_set_quality: Callable[[str], None] = None,
    ):
        self.on_quit = on_quit
        self.on_toggle_recording = on_toggle_recording
        self.__on_toggle_keep_model = on_toggle_keep_model
        self.get_model_status = get_model_status
        self.__on_transcribe_youtube = on_transcribe_youtube
        self.__on_transcribe_file = on_transcribe_file
        self.__on_transcribe_clipboard = on_transcribe_clipboard
        self.__on_concat_folder = on_concat_folder
        self.__on_set_gpu_profile = on_set_gpu_profile
        self.__get_gpu_profile = get_gpu_profile
        self.__whisper_models = list(whisper_models)
        self.__get_whisper_model = get_whisper_model
        self.__on_set_whisper_model = on_set_whisper_model
        self.__llm_models = list(llm_models)
        self.__get_llm_model = get_llm_model
        self.__on_set_llm_model = on_set_llm_model
        self.__on_show_history = on_show_history
        self.__on_file_concatenator = on_file_concatenator
        self.__on_tts = on_tts
        self.__on_audio_file = on_audio_file
        self.__on_summarize = on_summarize
        self.__on_open_app = on_open_app
        self.models = list(models)
        self.__model_state = model_state
        self.__on_model_action = on_model_action
        self.voices = voices
        self.__get_voice = get_voice
        self.__on_select_voice = on_select_voice
        self.__speeds = list(speeds)
        self.get_speed = get_speed
        self.on_set_speed = on_set_speed
        self.__qualities = list(qualities)
        self.get_quality = get_quality
        self.on_set_quality = on_set_quality
        self.icon = None
        self.status = "idle"
        self.__thread = None
        self.keep_model_enabled = False

    def create_icon_image(self, status: str = "idle") -> Image.Image:
        return tray_icon_image.create_icon_image(status)

    def start(self):
        self.icon = pystray.Icon(
            "AIToys",
            self.create_icon_image("idle"),
            "AIToys - Ready",
            menu=self._menu(),
        )
        self.__thread = threading.Thread(target=self.icon.run, daemon=True)
        self.__thread.start()

    def _menu(self):
        def item(text, action, hotkey=None, enabled=True):
            return pystray.MenuItem(
                f"{text} ({hotkey})" if hotkey else text, action, enabled=enabled,
            )

        def group(title, *items):
            return pystray.MenuItem(title, pystray.Menu(*items))

        return pystray.Menu(
            pystray.MenuItem("AIToys - open panel", self.__open_app_action, default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(self.__get_status_text, lambda: None, enabled=False),
            pystray.MenuItem(self.__get_model_location, lambda: None, enabled=False),
            pystray.Menu.SEPARATOR,
            item("Record voice", self.__toggle_recording_action, label("voice"), bool(self.on_toggle_recording)),
            group(
                "Transcribe",
                item(
                    "Link, article or files from clipboard", self.__transcribe_clipboard_action,
                    label("transcribe"), bool(self.__on_transcribe_clipboard),
                ),
                item("Video link...", self.__transcribe_youtube_action, enabled=bool(self.__on_transcribe_youtube)),
                item("Audio or video file...", self.__transcribe_file_action, enabled=bool(self.__on_transcribe_file)),
            ),
            group(
                "Text",
                item("Concatenate files from clipboard", self.__file_concatenator_action, label("concat"), bool(self.__on_file_concatenator)),
                item("Concatenate a folder...", self.__concat_folder_action, enabled=bool(self.__on_concat_folder)),
                item("Summarize clipboard", self.__summarize_action, label("summarize"), bool(self.__on_summarize)),
            ),
            group(
                "Speech",
                item("Read clipboard aloud", self.__tts_action, label("tts"), bool(self.__on_tts)),
                item("Clipboard as audio file", self.__audio_file_action, label("audio_file"), bool(self.__on_audio_file)),
                *([self.__voice_menu()] if self.voices else []),
                *([self.__speed_menu()] if self.__speeds else []),
                *([self.__quality_menu()] if self.__qualities else []),
            ),
            pystray.Menu.SEPARATOR,
            *([group("Models", *[self.__model_item(model) for model in self.models])] if self.models else []),
            item("History...", self.__show_history_action, enabled=bool(self.__on_show_history)),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem(
                "Keep Whisper in memory",
                self.__toggle_keep_model_action,
                checked=lambda _: self.keep_model_enabled,
                enabled=bool(self.__on_toggle_keep_model),
            ),
            pystray.MenuItem(
                "GPU profile",
                pystray.Menu(
                    pystray.MenuItem(
                        "Standard (12 GB VRAM, e.g. RTX 3060)",
                        lambda: self.__set_gpu_profile_action("standard"),
                        checked=lambda _: self.__is_gpu_profile("standard"),
                        radio=True,
                    ),
                    pystray.MenuItem(
                        "High-End (24 GB VRAM, e.g. RTX 3090)",
                        lambda: self.__set_gpu_profile_action("high_end"),
                        checked=lambda _: self.__is_gpu_profile("high_end"),
                        radio=True,
                    ),
                ),
                enabled=bool(self.__on_set_gpu_profile),
            ),
            *([
                self.__choice_menu("Whisper model", self.__whisper_models, self.__get_whisper_model, self.__on_set_whisper_model)
            ] if self.__whisper_models else []),
            *([
                self.__choice_menu("Prep LLM", self.__llm_models, self.__get_llm_model, self.__on_set_llm_model)
            ] if self.__llm_models else []),
            pystray.Menu.SEPARATOR,
            item("Exit", self.__quit_action),
        )

    def update_status(self, status: str):
        base = status.split(" ", 1)[0]
        known = base in self.STATUSES
        self.status = base if known else "idle"
        if self.icon:
            self.icon.icon = self.create_icon_image(self.status)
            self.icon.title = f"AIToys - {status.capitalize() if known else 'Ready'}"

    def __get_status_text(self, _=None):
        return f"Status: {self.icon.title.split(' - ')[-1]}" if self.icon else "Status: Ready"

    def __get_model_location(self, _=None):
        return f"Whisper: {self.get_model_status()}" if self.get_model_status else "Whisper: Unknown"

    def __model_item(self, model: ManagedModel) -> "pystray.MenuItem":
        def run(action: str):
            return lambda: self.__on_model_action(model.name, action)

        def enabled(action: str):
            return lambda _: getattr(model, action) is not None and not self.__model_state(model.name).endswith("...")

        return pystray.MenuItem(
            lambda _: f"{model.name}: {self.__model_state(model.name)}",
            pystray.Menu(
                pystray.MenuItem("Load", run("load"), enabled=enabled("load")),
                pystray.MenuItem("Unload", run("unload"), enabled=enabled("unload")),
            ),
        )

    def __voice_menu(self) -> "pystray.MenuItem":
        def pick(name):
            return lambda: (self.__on_select_voice(name), self.refresh_menu())

        names = ["Auto"] + self.voices()
        items = []
        for name in names:
            value = None if name == "Auto" else name
            items.append(pystray.MenuItem(
                name, pick(value), radio=True,
                checked=lambda _, v=value: (self.__get_voice() or None) == v,
            ))
        return pystray.MenuItem("Voice", pystray.Menu(*items))

    def __choice_menu(self, title: str, choices, getter, setter) -> "pystray.MenuItem":
        def pick(value):
            return lambda: (setter(value), self.refresh_menu())

        return pystray.MenuItem(
            title,
            pystray.Menu(*[
                pystray.MenuItem(
                    label, pick(value), radio=True, checked=lambda _, v=value: getter() == v,
                )
                for value, label in choices
            ]),
        )

    def __speed_menu(self) -> "pystray.MenuItem":
        def pick(value):
            return lambda: (self.on_set_speed(value), self.refresh_menu())

        return pystray.MenuItem(
            "Speech speed",
            pystray.Menu(*[
                pystray.MenuItem(
                    f"{value}x", pick(value), radio=True, checked=lambda _, v=value: self.get_speed() == v,
                )
                for value in self.__speeds
            ]),
        )

    def __quality_menu(self) -> "pystray.MenuItem":
        def pick(value):
            return lambda: (self.on_set_quality(value), self.refresh_menu())

        return pystray.MenuItem(
            "Speech quality",
            pystray.Menu(*[
                pystray.MenuItem(
                    value.capitalize(), pick(value), radio=True, checked=lambda _, v=value: self.get_quality() == v,
                )
                for value in self.__qualities
            ]),
        )

    def refresh_menu(self) -> None:
        if self.icon:
            self.icon.menu = self._menu()
            self.icon.update_menu()

    def __open_app_action(self, _=None):
        if self.__on_open_app:
            self.__on_open_app()

    def __toggle_recording_action(self, _=None):
        if self.on_toggle_recording:
            self.on_toggle_recording()

    def __toggle_keep_model_action(self, _=None):
        if self.__on_toggle_keep_model:
            self.keep_model_enabled = not self.keep_model_enabled
            self.__on_toggle_keep_model()
            if self.icon:
                self.icon.update_menu()

    def __transcribe_clipboard_action(self, _=None):
        if self.__on_transcribe_clipboard:
            self.__on_transcribe_clipboard()

    def __transcribe_youtube_action(self, _=None):
        if self.__on_transcribe_youtube:
            self.__on_transcribe_youtube()

    def __transcribe_file_action(self, _=None):
        if self.__on_transcribe_file:
            self.__on_transcribe_file()

    def __concat_folder_action(self, _=None):
        if self.__on_concat_folder:
            self.__on_concat_folder()

    def __file_concatenator_action(self, _=None):
        if self.__on_file_concatenator:
            self.__on_file_concatenator()

    def __tts_action(self, _=None):
        if self.__on_tts:
            self.__on_tts()

    def __audio_file_action(self, _=None):
        if self.__on_audio_file:
            self.__on_audio_file()

    def __summarize_action(self, _=None):
        if self.__on_summarize:
            self.__on_summarize()

    def __show_history_action(self, _=None):
        if self.__on_show_history:
            self.__on_show_history()

    def __set_gpu_profile_action(self, profile: str):
        if self.__on_set_gpu_profile:
            self.__on_set_gpu_profile(profile)
            if self.icon:
                self.icon.update_menu()

    def __is_gpu_profile(self, profile: str) -> bool:
        if self.__get_gpu_profile:
            return self.__get_gpu_profile() == profile
        return False

    def __quit_action(self, _=None):
        if self.icon:
            self.icon.stop()
        self.on_quit()

    def stop(self):
        if self.icon:
            self.icon.stop()
