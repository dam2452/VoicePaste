from src.infrastructure.ui.tray_icon import TrayIcon

WHISPER_MODELS = [("turbo", "Turbo (fast)"), ("large-v3", "Large-v3 (best quality)")]
LLM_MODELS = [("gemma-4-12b", "gemma-4-12b"), ("gemma-4-26b-a4b", "gemma-4-26b-a4b")]


def _menu(tray):
    return tray._menu()


def _find(tray, title):
    return next(item for item in _menu(tray) if str(item.text) == title)


def test_profile_and_model_menus_render_with_string_labels():
    tray = TrayIcon(
        on_quit=lambda: None,
        on_set_gpu_profile=lambda _p: None,
        get_gpu_profile=lambda: "standard",
        whisper_models=WHISPER_MODELS,
        get_whisper_model=lambda: "turbo",
        on_set_whisper_model=lambda _m: None,
        llm_models=LLM_MODELS,
        get_llm_model=lambda: "gemma-4-12b",
        on_set_llm_model=lambda _m: None,
    )

    profile = _find(tray, "GPU profile")
    whisper = _find(tray, "Whisper model")
    llm = _find(tray, "Prep LLM")

    assert [str(i.text) for i in profile.submenu] == [
        "Standard (12 GB VRAM, e.g. RTX 3060)", "High-End (24 GB VRAM, e.g. RTX 3090)",
    ]
    assert [str(i.text) for i in whisper.submenu] == ["Turbo (fast)", "Large-v3 (best quality)"]
    assert [str(i.text) for i in llm.submenu] == ["gemma-4-12b", "gemma-4-26b-a4b"]
    assert [i.checked for i in whisper.submenu] == [True, False]
    assert [i.checked for i in llm.submenu] == [True, False]


def test_model_menus_are_hidden_without_callbacks():
    tray = TrayIcon(on_quit=lambda: None)

    assert all(str(item.text) not in ("Whisper model", "Prep LLM") for item in _menu(tray))


def test_picking_a_model_calls_the_callback():
    state = {"whisper": "turbo", "picked": []}
    tray = TrayIcon(
        on_quit=lambda: None,
        whisper_models=WHISPER_MODELS,
        get_whisper_model=lambda: state["whisper"],
        on_set_whisper_model=lambda value: state.update(picked=[value]),
    )

    items = list(_find(tray, "Whisper model").submenu)
    items[1](None)

    assert state == {"whisper": "turbo", "picked": ["large-v3"]}
