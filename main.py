import argparse
import os
from pathlib import Path
import sys
import threading
from typing import (
    Dict,
    List,
    NamedTuple,
    Optional,
)

import sounddevice as sd

sys.path.insert(0, str(Path(__file__).parent.resolve()))


def _setup_cuda_dlls() -> None:
    """ctranslate2 (faster-whisper) potrzebuje cuBLAS/cuDNN 12 DLL.

    Pakiety nvidia-cublas-cu12 / nvidia-cudnn-cu12 (pip) instalują je w
    site-packages/nvidia/<pakiet>/bin — ten katalog musi być widoczny dla
    loadera Windows, zanim ctranslate2 załaduje biblioteki.
    """
    try:
        import nvidia  # noqa: F401  pylint: disable=import-outside-toplevel
    except ImportError:
        return
    paths = list(getattr(nvidia, '__path__', []) or [])
    if not paths:
        return
    base = Path(paths[0])
    for pkg in base.iterdir():
        bin_dir = pkg / 'bin'
        if bin_dir.is_dir():
            os.environ['PATH'] = str(bin_dir) + os.pathsep + os.environ.get('PATH', '')
            os.add_dll_directory(str(bin_dir))


_setup_cuda_dlls()

# pylint: disable=wrong-import-position
from src import log
from src.application.services.cache_manager import TranscriptionCacheManager
from src.application.services.model_manager import ModelManager
from src.application.services.tts_audio_cache import TTSAudioCache
from src.application.services.speech_normalizer import SpeechNormalizer
from src.application.services.speech_preparer import SpeechPreparer
from src.application.services.speech_text_cache import SpeechTextCache
from src.application.use_cases.concatenate_files import ConcatenateFilesUseCase
from src.application.use_cases.generate_audio_file import GenerateAudioFileUseCase
from src.application.use_cases.process_tts import ProcessTTSUseCase
from src.application.use_cases.record_voice import RecordVoiceUseCase
from src.application.use_cases.scrape_article import ScrapeArticleUseCase
from src.application.use_cases.summarize_clipboard import SummarizeClipboardUseCase
from src.application.use_cases.transcribe_clipboard import TranscribeClipboardUseCase
from src.application.use_cases.transcribe_file import TranscribeFileUseCase
from src.application.use_cases.transcribe_youtube import TranscribeYouTubeUseCase
from src.core.dtos import (
    CacheEntry,
    ManagedModel,
)
from src.env_config import (
    get as env_get,
    load_env,
)
from src.hotkeys import bindings
from src.infrastructure.ai.faster_whisper_transcriber import FasterWhisperTranscriber
from src.infrastructure.ai.lm_studio import LmStudioClient
from src.infrastructure.ai.local_llm import LocalLlmBackend
from src.infrastructure.ai.omnivoice_local import OmniVoiceLocalBackend
from src.infrastructure.ai.summarizer import (
    FallbackSummarizerBackend,
    GeminiSummarizerBackend,
    OpenAICompatibleSummarizerBackend,
    Summarizer,
)
from src.infrastructure.ai.tts_engine import (
    EdgeTTSBackend,
    GeminiTTSBackend,
    OmniVoiceBackend,
    OpenAICompatibleBackend,
    TTSEngine,
)
from src.infrastructure.system.audio_devices import AudioDeviceSettings
from src.infrastructure.system.audio_recorder import AudioRecorder
from src.infrastructure.system.audio_encoder import AudioEncoder
from src.infrastructure.system import app_settings
from src.infrastructure.system.local_file_processor import LocalFileProcessor
from src.infrastructure.system.os_clipboard import OsClipboard
from src.infrastructure.system.web_scraper import ArticleScraper
from src.infrastructure.system.yt_dlp_downloader import YtDlpDownloader
from src.infrastructure.ui.app_window import (
    AppWindow,
    SelectRow,
    VoiceControls,
)
from src.infrastructure.ui.dialogs import (
    show_file_dialog,
    show_youtube_dialog,
)
from src.infrastructure.ui.file_concatenator import ConcatenatorSession
from src.infrastructure.ui.file_concatenator_dialog import show_concatenator_dialog
from src.infrastructure.ui.history_window import HistoryWindow
from src.infrastructure.ui.hotkey_manager import HotkeyManager
from src.infrastructure.ui.tray_icon import TrayIcon
from src.infrastructure.ui.voice_dialog import open_voice_dialog


_QUALITY_STEPS = {"low": 32, "high": 64}
_QUALITY_VALUES = tuple(_QUALITY_STEPS)


def _num_step() -> int:
    explicit = env_get("TTS_NUM_STEP", "")
    if explicit:
        return int(explicit)
    return _QUALITY_STEPS[env_get("TTS_QUALITY", "high")]


def _build_tts_backend(transcribe=None):
    backend = env_get("TTS_BACKEND", "omnivoice")
    if backend == "gemini":
        api_key = env_get("GEMINI_API_KEY", "")
        if not api_key:
            raise RuntimeError("TTS_BACKEND=gemini requires GEMINI_API_KEY to be set.")
        return GeminiTTSBackend(
            api_key=api_key,
            voice=env_get("TTS_GEMINI_VOICE", "Kore"),
            model=env_get("TTS_MODEL", "gemini-2.5-flash-preview-tts"),
        )
    if backend == "edge_tts":
        return EdgeTTSBackend(voice=env_get("TTS_VOICE", "en-US-AriaNeural"))
    if backend == "openai":
        return OpenAICompatibleBackend(
            api_url=env_get("TTS_API_URL", "http://localhost:5959/v1"),
            api_key=env_get("TTS_API_KEY", ""),
            model=env_get("TTS_MODEL", "omnivoice"),
            voice=env_get("TTS_VOICE", "auto"),
        )
    if backend == "omnivoice_local":
        speed_raw = env_get("TTS_SPEED", "")
        return OmniVoiceLocalBackend(
            model_id=env_get("OMNIVOICE_MODEL_ID", "k2-fsa/OmniVoice"),
            num_step=_num_step(),
            speed=float(speed_raw) if speed_raw else None,
            unload_after_seconds=int(env_get("TTS_UNLOAD_AFTER_SECONDS", "1800")),
            transcribe=transcribe,
        )
    speed_raw = env_get("TTS_SPEED", "")
    return OmniVoiceBackend(
        api_url=env_get("TTS_API_URL", "http://localhost:5959"),
        voice=env_get("TTS_VOICE", "a969b458"),
        num_step=_num_step(),
        speed=float(speed_raw) if speed_raw else None,
    )


class LlmModel(NamedTuple):
    repo: str
    model_file: str


_LLM_MODELS = {
    "gemma-4-12b": LlmModel("unsloth/gemma-4-12b-it-GGUF", "gemma-4-12b-it-UD-Q4_K_XL.gguf"),
    "gemma-4-26b-a4b": LlmModel("unsloth/gemma-4-26B-A4B-it-GGUF", "gemma-4-26B-A4B-it-UD-Q4_K_XL.gguf"),
}
class GpuPreset(NamedTuple):
    whisper: str
    llm: str


_GPU_PRESETS = {
    "standard": GpuPreset(whisper="turbo", llm="gemma-4-12b"),
    "high_end": GpuPreset(whisper="large-v3", llm="gemma-4-26b-a4b"),
}
_WHISPER_MODELS = [("turbo", "Turbo (fast)"), ("large-v3", "Large-v3 (best quality)")]


def _saved_llm_key() -> Optional[str]:
    saved = app_settings.get("llm_model")
    return saved if saved in _LLM_MODELS else None


def _local_llm():
    saved = _saved_llm_key()
    if saved:
        repo, model_file = _LLM_MODELS[saved]
    else:
        repo = env_get("SUMM_LOCAL_MODEL_REPO", _LLM_MODELS["gemma-4-12b"][0])
        model_file = env_get("SUMM_LOCAL_MODEL_FILE", _LLM_MODELS["gemma-4-12b"][1])
    return LocalLlmBackend(
        model_repo=repo,
        model_file=model_file,
        context=int(env_get("SUMM_LOCAL_CONTEXT", "32768")),
        unload_after_seconds=int(env_get("SUMM_LOCAL_UNLOAD_AFTER_SECONDS", "1800")),
        device=env_get("SUMM_LOCAL_DEVICE", "auto"),
    )


def _build_summarizer_backend():
    backend = env_get("SUMM_BACKEND", "local")
    local_llm = _local_llm()
    if backend == "local":
        return local_llm, local_llm, None
    if backend == "gemini":
        api_key = env_get("GEMINI_API_KEY", "")
        if not api_key:
            raise RuntimeError("SUMM_BACKEND=gemini requires GEMINI_API_KEY to be set.")
        primary = GeminiSummarizerBackend(
            api_key=api_key,
            model=env_get("SUMM_MODEL", "gemini-3-flash-preview"),
        )
    else:
        lm_api_url = env_get("SUMM_API_URL", "http://localhost:1234/v1")
        primary = OpenAICompatibleSummarizerBackend(
            api_url=lm_api_url,
            api_key=env_get("SUMM_API_KEY", ""),
            model=env_get("SUMM_MODEL", ""),
            timeout=int(env_get("SUMM_TIMEOUT", "600")),
        )
    if backend != "openai":
        return FallbackSummarizerBackend(primary, lambda: local_llm), local_llm, None
    lm_studio = LmStudioClient(lm_api_url, env_get("SUMM_MODEL", ""))
    return FallbackSummarizerBackend(primary, lambda: local_llm, lm_studio.ensure_ready), local_llm, lm_studio


def _managed_models(transcriber, local_llm, tts_backend, lm_studio) -> list:
    models = [
        ManagedModel(
            name=f"Whisper {transcriber.model_size} (transcription)",
            loaded=lambda: transcriber.model is not None,
            load=transcriber.load_model, unload=transcriber.unload_model, state=transcriber.get_model_status,
        ), ManagedModel(
            name=f"Local LLM ({local_llm.model_name})",
            loaded=local_llm.is_loaded, load=local_llm.load, unload=local_llm.unload,
        ),
    ]
    if isinstance(tts_backend, OmniVoiceLocalBackend):
        models.append(
            ManagedModel(
                name="OmniVoice (speech)", loaded=tts_backend.is_loaded, load=tts_backend.load, unload=tts_backend.unload,
            ),
        )
    if lm_studio:
        model_id = env_get("SUMM_MODEL", "")
        models.append(
            ManagedModel(
                name=f"LM Studio: {model_id.split('/')[-1]}",
                loaded=lambda: lm_studio.is_loaded(model_id),
                load=lambda: lm_studio.load(model_id), unload=lambda: lm_studio.unload(model_id),
                state=lambda: lm_studio.state(model_id),
            ),
        )
    return models


def _load_prompt(filename: str) -> str:
    prompt_path = Path(__file__).parent / "prompts" / filename
    if prompt_path.exists():
        return prompt_path.read_text(encoding="utf-8").strip()
    return ""


def _cache_to_history(cache: TranscriptionCacheManager) -> List[Dict]:
    return sorted(
        [
            {
                'key': k, 'text': v.text, 'timestamp': v.timestamp,
                'source_type': v.source_type, 'title': v.title,
            }
            for k, v in cache.get_all().items()
        ],
        key=lambda x: x['timestamp'],
        reverse=True,
    )


def list_devices() -> None:
    from rich.table import Table  # pylint: disable=import-outside-toplevel
    table = Table(title="Dostepne urzadzenia wejsciowe audio", border_style="cyan")
    table.add_column("ID", style="bold cyan", justify="right")
    table.add_column("Nazwa", style="white")
    table.add_column("Kanaly", style="dim", justify="right")
    for i, info in enumerate(sd.query_devices()):
        if info['max_input_channels'] > 0:
            table.add_row(str(i), info['name'], str(info['max_input_channels']))
    log.console.print(table)


def main() -> None:  # pylint: disable=too-many-locals,too-many-statements
    parser = argparse.ArgumentParser(description="AIToys - Voice to text with clipboard")
    parser.add_argument("--keep-model-loaded", action="store_true")
    parser.add_argument("--device", type=int)
    parser.add_argument("--list-devices", action="store_true")
    parser.add_argument("--gpu-profile", type=str, choices=["standard", "high_end"], default="standard")
    args = parser.parse_args()

    if args.list_devices:
        list_devices()
        sys.exit(0)

    load_env()

    clipboard = OsClipboard()
    cache = TranscriptionCacheManager()

    audio_devices = AudioDeviceSettings()
    recorder = AudioRecorder(device_id=args.device if args.device is not None else audio_devices.index("input"))
    gpu_profile = app_settings.get("gpu_profile") or args.gpu_profile
    if gpu_profile not in _GPU_PRESETS:
        gpu_profile = "standard"
    whisper_model = app_settings.get("whisper_model") or _GPU_PRESETS[gpu_profile].whisper
    transcriber = FasterWhisperTranscriber(
        model_size=whisper_model,
        keep_model_loaded=args.keep_model_loaded,
    )
    yt_downloader = YtDlpDownloader(cookies_from_browser=env_get("YT_COOKIES_BROWSER", ""))
    file_processor = LocalFileProcessor()

    def _transcribe_sample(path: str) -> str:
        audio = file_processor.process(path)
        return transcriber.transcribe(audio) if audio else ""

    tts_backend = _build_tts_backend(transcribe=_transcribe_sample)
    tts_engine = TTSEngine()
    tts_engine.set_backend(tts_backend)
    tts_engine.set_device(audio_devices.index("output"))
    tts_audio_cache = TTSAudioCache(profile=tts_backend.cache_profile)
    speech_text_cache = SpeechTextCache()

    summarizer = Summarizer()
    summarizer_backend, local_llm, lm_studio = _build_summarizer_backend()
    summarizer.set_backend(summarizer_backend)
    model_manager = ModelManager(can_unload=lambda: tray.status == "idle")
    model_manager.register(*_managed_models(transcriber, local_llm, tts_backend, lm_studio))
    base_prompt = _load_prompt("summarize.txt")
    if base_prompt:
        summarizer.set_system_prompt(base_prompt)
    tts_extra = _load_prompt("summarize_tts.txt")
    tts_summarize_prompt = f"{base_prompt}\n\n{tts_extra}" if tts_extra else base_prompt
    pre_summarize = env_get("TTS_PRE_SUMMARIZE", "false").lower() == "true"

    prepare_prompt = _load_prompt("prepare_speech.txt")
    normalizer = SpeechNormalizer(summarizer, prepare_prompt, _load_prompt("prepare_speech_en.txt"))
    tts_prepare = env_get("TTS_PREPARE", "true").lower() != "false"
    preparer = SpeechPreparer(normalizer if tts_prepare else None, speech_text_cache)

    speed_control = isinstance(tts_backend, (OmniVoiceLocalBackend, OmniVoiceBackend))
    speed_values = ("0.8", "0.9", "1.0", "1.1", "1.2", "1.5")

    def _current_speed() -> str:
        speed = app_settings.get("tts_speed", env_get("TTS_SPEED", ""))
        return str(float(speed)) if speed else speed_values[2]

    def _set_speed(value: str) -> None:
        tts_backend.set_speed(float(value))
        app_settings.set_value("tts_speed", float(value))
        log.model(f"TTS speed: [bold]{value}[/bold]")
        tray.refresh_menu()

    saved_speed = app_settings.get("tts_speed")
    if speed_control and saved_speed is not None:
        tts_backend.set_speed(float(saved_speed))

    def _current_quality() -> str:
        return app_settings.get("tts_quality", env_get("TTS_QUALITY", "high"))

    def _set_quality(value: str) -> None:
        tts_backend.set_num_step(_QUALITY_STEPS[value])
        app_settings.set_value("tts_quality", value)
        log.model(f"TTS quality: [bold]{value}[/bold] ({_QUALITY_STEPS[value]} steps)")
        tray.refresh_menu()

    if speed_control:
        tts_backend.set_num_step(_QUALITY_STEPS[_current_quality()])

    concat_session = ConcatenatorSession(
        on_complete=clipboard.write_text,
        on_status=log.info,
    )

    shutdown_event = threading.Event()

    def on_quit() -> None:
        log.info("Shutting down...")
        cache.shutdown()
        tts_audio_cache.shutdown()
        speech_text_cache.shutdown()
        hotkeys.stop()
        tts_engine.shutdown()
        transcriber.shutdown()
        yt_downloader.cleanup()
        file_processor.cleanup()
        tray.stop()
        shutdown_event.set()
        sys.exit(0)

    history_window = HistoryWindow(
        get_history=lambda: _cache_to_history(cache),
        copy_from_history=lambda key: _copy_from_cache(key, cache, clipboard),
        delete_from_history=cache.delete,
    )

    def _audio_row(kind: str, title: str, apply) -> SelectRow:
        def choose(name: str) -> None:
            audio_devices.set(kind, name)
            index = audio_devices.index(kind)
            apply(index)
            log.audio_info(f"{title}: {audio_devices.label(kind)}")
        return SelectRow(
            title, [audio_devices.auto_label(kind), *audio_devices.names(kind)], audio_devices.label(kind), choose,
        )

    def _add_voice() -> None:
        open_voice_dialog(tts_backend.voices, tts_backend.create_voice, on_saved=lambda _name: tray.refresh_menu())

    def _delete_voice(name: str) -> None:
        tts_backend.delete_voice(name)
        tray.refresh_menu()

    voice_controls = None
    if isinstance(tts_backend, OmniVoiceLocalBackend):
        voice_controls = VoiceControls(
            names=tts_backend.voices, current=tts_backend.selected_voice, select=tts_backend.select_voice,
            add=_add_voice, delete=_delete_voice,
        )
    app_window = AppWindow(
        model_manager.models(), model_manager.state, model_manager.run,
        selects=lambda: [
            _audio_row("input", "Microphone", recorder.set_device),
            _audio_row("output", "Speakers", tts_engine.set_device),
            *([SelectRow("Speech speed", list(speed_values), _current_speed(), _set_speed)] if speed_control else []),
            *([SelectRow("Speech quality", list(_QUALITY_VALUES), _current_quality(), _set_quality)] if speed_control else []),
        ],
        voice=voice_controls,
    )

    def _apply_gpu_profile(profile: str) -> None:
        app_settings.set_value("gpu_profile", profile)
        preset = _GPU_PRESETS[profile]
        transcriber.set_model_size(preset.whisper)
        local_llm.set_model(*_LLM_MODELS[preset.llm])
        tray.refresh_menu()

    def _apply_whisper_model(model_size: str) -> None:
        app_settings.set_value("whisper_model", model_size)
        transcriber.set_model_size(model_size)
        tray.refresh_menu()

    def _apply_llm_model(model_key: str) -> None:
        app_settings.set_value("llm_model", model_key)
        local_llm.set_model(*_LLM_MODELS[model_key])
        tray.refresh_menu()

    def _current_gpu_profile() -> str:
        return app_settings.get("gpu_profile") or gpu_profile

    def _current_llm_model() -> str:
        return _saved_llm_key() or "gemma-4-12b"

    tray = TrayIcon(
        on_quit=on_quit,
        on_open_app=app_window.show,
        models=model_manager.models(),
        model_state=model_manager.state,
        on_model_action=model_manager.run,
        voices=voice_controls.names if voice_controls else None,
        get_voice=voice_controls.current if voice_controls else None,
        on_select_voice=voice_controls.select if voice_controls else None,
        speeds=speed_values if speed_control else (),
        get_speed=_current_speed if speed_control else None,
        on_set_speed=_set_speed if speed_control else None,
        qualities=_QUALITY_VALUES if speed_control else (),
        get_quality=_current_quality if speed_control else None,
        on_set_quality=_set_quality if speed_control else None,
        on_toggle_recording=None,
        on_toggle_keep_model=lambda: _toggle_keep_model(transcriber, tray),
        get_model_status=transcriber.get_model_status,
        on_transcribe_youtube=lambda: show_youtube_dialog(
            on_url=lambda url: (clipboard.write_text(url), threading.Thread(target=record_yt_uc.execute, daemon=True).start()),
            is_youtube_url=yt_downloader.is_valid_url,
            initial_clipboard=clipboard.read_text(),
        ),
        on_transcribe_file=lambda: show_file_dialog(
            on_paths=lambda paths: (clipboard.write_text(paths), threading.Thread(target=file_uc.execute, daemon=True).start()),
        ),
        on_transcribe_clipboard=lambda: threading.Thread(target=transcribe_uc.execute, daemon=True).start(),
        on_set_gpu_profile=_apply_gpu_profile,
        get_gpu_profile=_current_gpu_profile,
        whisper_models=_WHISPER_MODELS,
        get_whisper_model=lambda: transcriber.model_size,
        on_set_whisper_model=_apply_whisper_model,
        llm_models=[(key, key) for key in _LLM_MODELS],
        get_llm_model=_current_llm_model,
        on_set_llm_model=_apply_llm_model,
        on_show_history=history_window.show,
        on_file_concatenator=lambda: threading.Thread(target=concat_uc.execute, daemon=True).start(),
        on_concat_folder=lambda: threading.Thread(
            target=show_concatenator_dialog, kwargs={"initial_folder": _clip_folder(clipboard)}, daemon=True,
        ).start(),
        on_tts=lambda: threading.Thread(target=tts_uc.toggle, daemon=True).start(),
        on_audio_file=lambda: threading.Thread(target=audio_file_uc.execute, daemon=True).start(),
        on_summarize=lambda: threading.Thread(target=summarize_uc.execute, daemon=True).start(),
    )

    voice_uc = RecordVoiceUseCase(
        recorder=recorder, transcriber=transcriber,
        clipboard=clipboard, cache=cache, notifier=tray,
    )
    tray.on_toggle_recording = voice_uc.toggle

    record_yt_uc = TranscribeYouTubeUseCase(
        clipboard=clipboard, downloader=yt_downloader,
        transcriber=transcriber, cache=cache, notifier=tray,
    )
    file_uc = TranscribeFileUseCase(
        clipboard=clipboard, processor=file_processor,
        transcriber=transcriber, cache=cache, notifier=tray,
    )
    scraper = ArticleScraper(enabled=env_get("SCRAPER_ENABLED", "true").lower() == "true")
    scrape_uc = ScrapeArticleUseCase(
        clipboard=clipboard, scraper=scraper, cache=cache, notifier=tray,
    )
    transcribe_uc = TranscribeClipboardUseCase(
        clipboard=clipboard, downloader=yt_downloader,
        transcribe_url=record_yt_uc.execute, transcribe_paths=file_uc.execute,
        scrape_url=scrape_uc.execute,
    )
    tts_uc = ProcessTTSUseCase(
        clipboard=clipboard, tts=tts_engine, notifier=tray,
        summarizer=summarizer, tts_system_prompt=tts_summarize_prompt,
        pre_summarize=pre_summarize, audio_cache=tts_audio_cache,
        preparer=preparer,
    )
    summarize_uc = SummarizeClipboardUseCase(
        clipboard=clipboard, summarizer=summarizer, notifier=tray,
    )
    audio_file_uc = GenerateAudioFileUseCase(
        clipboard=clipboard, tts=tts_engine, notifier=tray, audio_cache=tts_audio_cache,
        encoder=AudioEncoder(env_get("TTS_AUDIO_FORMAT", "m4a")),
        preparer=preparer,
    )
    concat_uc = ConcatenateFilesUseCase(
        clipboard=clipboard,
        concat_session=concat_session,
        open_dialog=show_concatenator_dialog,
    )

    hotkeys = HotkeyManager()
    for action, callback in (
        ('voice', voice_uc.toggle),
        ('transcribe', transcribe_uc.execute),
        ('concat', concat_uc.execute),
        ('tts', tts_uc.toggle),
        ('summarize', summarize_uc.execute),
        ('audio_file', audio_file_uc.execute),
    ):
        for modifiers, letter in bindings(action):
            hotkeys.bind(letter, callback, modifiers)

    log.startup_banner()

    device_info = recorder.get_device_info()
    if device_info:
        log.audio_device(device_info['name'], recorder.device_sample_rate)
    else:
        log.warn("No audio input device found - check microphone connection")

    log.info("Starting hotkey listener...")
    hotkeys.start()
    log.info("Starting system tray icon...")
    tray.start()

    try:
        while not shutdown_event.is_set():
            shutdown_event.wait(timeout=0.5)
    except KeyboardInterrupt:
        log.info("Ctrl+C received - shutting down...")
        on_quit()


def _clip_folder(clipboard: OsClipboard) -> Optional[str]:
    text = clipboard.read_text().strip().strip('"')
    return text if text and Path(text).is_dir() else None


def _toggle_keep_model(transcriber: FasterWhisperTranscriber, tray: TrayIcon) -> None:
    transcriber.keep_model_loaded = not transcriber.keep_model_loaded
    status = "enabled" if transcriber.keep_model_loaded else "disabled"
    log.model(f"Keep model loaded: {status}")
    tray.keep_model_enabled = transcriber.keep_model_loaded


def _copy_from_cache(key: str, cache: TranscriptionCacheManager, clipboard: OsClipboard) -> bool:
    entry: Optional[CacheEntry] = cache.get_all().get(key)
    if entry:
        clipboard.write_text(entry.text)
        log.clip(f"Copied from history: {entry.title}")
        return True
    return False


if __name__ == "__main__":
    main()
