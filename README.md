<p align="center"><img src="logo.png" alt="AIToys logo" width="300" /></p>

# 🎤 AIToys


Voice-to-text application with real-time transcription, TTS playback, and automatic clipboard integration.

**Press Ctrl+Win+Alt+V, speak, press Ctrl+Win+Alt+V again - your text is ready to paste.**

## ✨ Features

- **Voice recording** - Simple Ctrl+Win+Alt+V hotkey to start/stop recording
- **Transcribe** - Press Ctrl+Win+Alt+F to transcribe whatever is in the clipboard: a link (YouTube and any site supported by yt-dlp) or an audio/video file. If the link is not a media file (an article, a news page), the page is read with a stealth browser and the article text is extracted
- **Read aloud (TTS)** - Press Ctrl+Win+Alt+L to listen to clipboard content, press again to stop
- **Audio file from text** - Press Ctrl+Win+Alt+A to turn clipboard text into an audio file ready to paste into a chat
- **Summarize** - Press Ctrl+Win+Alt+S to summarize clipboard content via LLM
- **Batch processing** - Select and transcribe multiple files at once, each cached separately
- **File Concatenator** - Press Ctrl+Win+Alt+K to concatenate source files for LLM context
- **Real-time transcription** - OpenAI Whisper (Turbo by default, Large-v3 on high-end GPUs)
- **GPU acceleration** - CUDA support for fast transcription (CPU fallback available)
- **GPU profiles** - one preset for 12 GB cards (Whisper Turbo + Gemma 4 12B) and one for 24 GB (Whisper Large-v3 + Gemma 4 26B-A4B), each component switchable in the tray menu
- **Automatic clipboard** - Transcribed text instantly available for pasting
- **Persistent caching** - All transcriptions cached 24h, survives restarts (avoid re-processing)
- **System tray integration** - Runs quietly in background with functional menu
- **Smart memory management** - Auto-loads/unloads model to save GPU memory
- **Virtual audio support** - Works with NVIDIA Broadcast, VB-Cable, Krisp, etc.
- **Cross-platform** - Windows, Linux, macOS

## 🚀 Quick Start

> **⭐ Recommended:** Windows with NVIDIA GPU for best performance

### 🪟 Windows

Wymagane uprzednio: Python **3.13** lub **3.14** (z python.org, z opcja `Add python.exe to PATH`), sterownik NVIDIA, Git.

```bash
# 1. Sprawdz wersje
python --version    # 3.13 albo 3.14
git --version

# 2. FFmpeg - tylko jesli `ffmpeg -version` nie dziala.
#    Po instalacji zamknij wszystkie okna terminala i otworz nowe.
winget install ffmpeg

# 3. Projekt
git clone https://github.com/dam2452/VoicePaste.git
cd VoicePaste
python -m venv .venv
.venv\Scripts\activate

# 4. Zaleznosci (faster-whisper + biblioteki CUDA z pip, bez PyTorch)
pip install -r requirements.txt

# 5. Czytanie na głos i pliki audio (Ctrl+Win+Alt+L, Ctrl+Win+Alt+A) - lokalny model TTS
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu130
pip install -r requirements-tts.txt

# 6. Konfiguracja
copy .env.example .env

# 7. Uruchom
python main.py
```

Nic wiecej nie trzeba konfigurowac. Modele (Whisper, OmniVoice, Gemma 4 12B do streszczen) pobieraja sie
same przy pierwszym uzyciu. Zeby trzymac je na innym dysku niz systemowy, ustaw zmienna srodowiskowa
`HF_HOME` (np. `F:\Modele_AI\HuggingFace`) przed pierwszym uruchomieniem. Streszczenia uzywaja gotowego
llama.cpp, ktory aplikacja sama pobiera do `AIToys\llama.cpp` obok `HF_HOME`.

Krok 5 jest potrzebny tylko do Ctrl+Win+Alt+L i Ctrl+Win+Alt+A. Bez niego reszta dziala, a te dwa skroty
pokazuja instrukcje instalacji.

**Weryfikacja GPU po instalacji:**

```bash
python -c "import ctranslate2; print(ctranslate2.get_cuda_device_count())"
# oczekiwane: 1 lub wiecej; 0 = transkrypcja bedzie dzialac na CPU
```

**Rozwiązywanie problemów (Windows):**

- `Library cublas64_12.dll is not found` — nie zainstalowałeś `nvidia-cublas-cu12` /
  `nvidia-cudnn-cu12` z requirements.txt, albo uruchamiasz moduły transkrypcji z
  pominięciem `main.py` (bootstrap DLL jest w `main.py::_setup_cuda_dlls`).
- YouTube: `Sign in to confirm you're not a bot` — ustaw `YT_COOKIES_BROWSER` w `.env` (np. `firefox`);
  narzędzie pobierze wtedy cookies z tej przeglądarki, więc musi w niej być zalogowana sesja YouTube.
- YouTube: puste formaty / `n challenge solving failed` — yt-dlp wymaga runtime JS
  (Node.js ≥ 22 w PATH). `main.py` ustawia to automatycznie przez
  `js_runtimes={'node': {}}`; przy ręcznym użyciu yt-dlp dodaj `--js-runtimes node`.
- `.venv` po reinstalacji OS — jeśli venv wskazuje na nieistniejącego Pythona
  (`No Python at '...\Python312\python.exe'`), usuń `.venv` i przejdź Quick Start
  od punktu 3.

### 🐧 Linux

```bash
# Check Python version (must be 3.13)
python3.13 --version

# Install system dependencies
sudo apt update && sudo apt install ffmpeg portaudio19-dev python3-tk

# Setup project
git clone https://github.com/dam2452/VoicePaste.git
cd VoicePaste
python3.13 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run
python main.py
```

### 🍎 macOS

```bash
# Check Python version (must be 3.13)
python3.13 --version

# Install system dependencies
brew install ffmpeg portaudio

# Setup project
git clone https://github.com/dam2452/VoicePaste.git
cd VoicePaste
python3.13 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run
python main.py
```

---

**Usage:**
- Press `Ctrl+Win+Alt+V` → speak → press `Ctrl+Win+Alt+V` → text in clipboard ✅
- Copy a link (YouTube, any site supported by yt-dlp) → press `Ctrl+Win+Alt+F` → media transcribed → text in clipboard ✅
- Copy a file or file path → press `Ctrl+Win+Alt+F` → file transcribed → text in clipboard ✅
- Copy file(s) → `Ctrl+Win+Alt+K` → exactly those files are concatenated → text in clipboard
- Copy folder path → `Ctrl+Win+Alt+K` opens the folder dialog
- Copy any text → press `Ctrl+Win+Alt+S` → summary in clipboard
- Copy any text → press `Ctrl+Win+Alt+L` → listen to it, press `Ctrl+Win+Alt+L` again to stop (the text is automatically prepared for speech: Markdown cleaned, numbers spelled out, abbreviations expanded by the LLM)
- Copy any text → press `Ctrl+Win+Alt+A` → audio file in clipboard (same speech preparation) → paste it into any chat with `Ctrl+V`

## 🎯 Usage

### Basic
```bash
python main.py
```

### 🎤 Select microphone
List available devices:
```bash
python main.py --list-devices
```

Use specific device:
```bash
python main.py --device 6
```

### 🖱️ AIToys panel
Left-click the tray icon (or click "AIToys - open panel" in the tray menu).
- **Models** - Load / Unload for Whisper, the local LLM, OmniVoice and the LM Studio model. The same is in tray menu → Models.
- **Audio** - Microphone and Speakers. Both default to NVIDIA Broadcast when it is installed; the choice is remembered
  in `%LOCALAPPDATA%\AIToys\audio_devices.json`.

### 🚀 Keep model in memory
```bash
python main.py --keep-model-loaded
```

### 🎮 GPU Profile
Pick the preset matching your GPU - it selects the Whisper and summarization LLM models:

```bash
# Standard profile (12 GB VRAM, e.g. RTX 3060) - default
python main.py --gpu-profile standard

# High-End profile (24 GB VRAM, e.g. RTX 3090) - best quality
python main.py --gpu-profile high_end
```

**Standard profile (12 GB VRAM):**
- Whisper Turbo (fast, good quality)
- Gemma 4 12B for summarization and speech preparation
- Recommended for RTX 3060, 4060, 5060 and similar

**High-End profile (24 GB VRAM):**
- Whisper Large-v3 (best accuracy, notably better on Polish)
- Gemma 4 26B-A4B for summarization and speech preparation
- Recommended for RTX 3090, 4090, 5090

You can also switch the profile in the tray menu (right-click → GPU profile), and override each
component independently: tray → **Whisper model** (Turbo / Large-v3) and tray → **Prep LLM**
(Gemma 4 12B / 26B-A4B). The choices are saved in `%LOCALAPPDATA%\AIToys\settings.json`.
Transcription uses beam_size=5 regardless of the profile.

### ⌨️ Skróty

Domyślny prefiks to `Ctrl+Win+Alt+` - Windows zajmuje kombinacje `Ctrl+Win+<litera>` (np. `Ctrl+Win+L`
włącza napisy na żywo). Zmień prefiks lub pojedynczy skrót w `.env`:

```
HOTKEY_PREFIX=Ctrl+Win+Shift+
HOTKEY_VOICE=Ctrl+Alt+V
```

Zmienną `HOTKEY_<AKCJA>` można nadpisać każdą akcję: `VOICE`, `TRANSCRIBE`, `CONCAT`, `TTS`, `SUMMARIZE`,
`AUDIO_FILE`, `PREPARE_SPEECH`.

### 🚪 Exit
- Press `Ctrl+C` in terminal
- Right-click tray icon → Exit

## 🔄 How it works

### 🎤 Voice Recording

1. 🚀 Start application - tray icon appears in system tray
2. ⌨️ Press `Ctrl+Win+Alt+V` - recording starts (icon turns red)
3. 🎤 Speak into microphone
4. ⌨️ Press `Ctrl+Win+Alt+V` again - recording stops
5. ⏳ Wait for transcription (icon turns orange)
6. 📋 Text automatically copied to clipboard
7. ✨ Paste anywhere with `Ctrl+V`

### 📺 Link Transcription

Works with YouTube and with any other site supported by yt-dlp. The hotkey is the same as for local files: the app picks the path from the clipboard content.

1. 📋 Copy the media URL to clipboard
2. ⌨️ Press `Ctrl+Win+Alt+F` - downloading starts (icon turns blue)
3. ⏳ Wait for download and transcription (icon shows download arrow)
4. 📝 Transcription automatically copied to clipboard
5. ✨ Paste anywhere with `Ctrl+V`
6. 💾 Transcription cached for 24h - next use instant, even after restart!

### 📁 Local File Transcription

**Single file:**
1. 📋 Copy file from File Explorer (Ctrl+C on file) OR copy file path as text
2. ⌨️ Press `Ctrl+Win+Alt+F` - processing starts (icon turns orange)
3. ⏳ Wait for audio extraction and transcription
4. 📝 Transcription automatically copied to clipboard
5. ✨ Paste anywhere with `Ctrl+V`
6. 💾 Transcription cached for 24h - next use instant, even after restart!

**Multiple files:**
1. 📋 Select and copy multiple files from File Explorer (Ctrl+C on multiple files)
2. ⌨️ Press `Ctrl+Win+Alt+F` - processing starts for all files
3. ⏳ Each file processed and transcribed separately
4. 📝 All transcriptions concatenated with filename headers
5. ✨ Paste anywhere with `Ctrl+V`
6. 💾 Each file cached separately for 24h - can use individually later, survives restarts!

**Supported formats:**
- Audio: `.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`, `.aac`, `.wma`
- Video: `.mp4`, `.avi`, `.mkv`, `.mov`, `.wmv`, `.flv`, `.webm`, `.m4v`

### 📰 Article reading (web pages)

If the clipboard link is not media, the app opens the page in an invisible stealth browser
([scrapling](https://github.com/D4Vinci/Scrapling) with a patched Firefox - real fingerprint, no User-Agent spoofing,
JavaScript rendered, ad/tracker domains blocked) and extracts the article text with [trafilatura](https://github.com/adbar/trafilatura).
The text goes to the clipboard and to history (source: File).

1. Copy an article link → `Ctrl+Win+Alt+F` → article text in clipboard
2. The stealth browser (~120 MB) downloads automatically on the first use
3. Disable with `SCRAPER_ENABLED=false` in `.env`

### 📄 File Concatenator (for LLM context)

Concatenate source code files into a single text for LLM context.

**Hotkey method (Ctrl+Win+Alt+K):**
- 📋 Copy one or more files (Ctrl+C in Explorer or their paths as text) → ⌨️ `Ctrl+Win+Alt+K` → exactly those files are concatenated in that order
- 📋 Copy a folder path → ⌨️ `Ctrl+Win+Alt+K` opens the dialog with that folder
- 📋 Result automatically copied to clipboard

**GUI method:**
- Right-click tray icon → Text → "Concatenate a folder..."
- Pick file types (`.py` is preselected) and click "Copy to clipboard"

**CLI method:**
```bash
python src/infrastructure/ui/file_concatenator.py ./src .py .js .ts
python src/infrastructure/ui/file_concatenator.py ./project .py --exclude dist build --output context.txt
python src/infrastructure/ui/file_concatenator.py --gui
```

**Output format:**
```
################################################################################
# FILE: src/main.py
################################################################################
<file content>

################################################################################
# FILE: src/utils/helper.py
################################################################################
<file content>
```

**Icon colors:** dark ready -> red recording -> blue downloading -> orange processing -> purple speaking -> dark ready

### Read Aloud (TTS)

Listen to clipboard content through text-to-speech.

1. Copy any text to clipboard
2. Press `Ctrl+Win+Alt+L` - TTS starts (icon turns purple)
3. Press `Ctrl+Win+Alt+L` again to stop playback

**Audio file instead of playback (`Ctrl+Win+Alt+A`):**

1. Copy any text to clipboard
2. Press `Ctrl+Win+Alt+A` - audio is generated (not played) and the clipboard now holds the file
3. Paste it into Discord, Telegram, Teams etc. with `Ctrl+V`

The file is named after the first keywords of the text - filler words are dropped (`raport-przeglądzie-protokołu-sieci_20261205-140312.m4a`) and saved in `%TEMP%\aitoys_audio`.

**Audio format:** Files are encoded with FFmpeg to `m4a` (AAC 64k) by default - a fraction of the WAV size with no audible quality loss. Set `TTS_AUDIO_FORMAT` to `wav`, `flac` (lossless), `opus` or `mp3` to change it. Cached audio saved as WAV during playback is converted too. FFmpeg must be installed (see installation steps).

**Configuration** (`.env` file, see the table below):
```
TTS_BACKEND=omnivoice_local
```

**Voices (omnivoice_local):**

The app ships with a cloned-voice library. Left-click the tray icon → Voice section:
- **Read aloud with** - pick a voice (`Auto` = the model picks one) or switch it in tray menu → Speech → Voice
- **Add voice...** - clone a new voice from a 5-15 s sample (choose a file or record 8 s from the microphone);
  the reference text is transcribed automatically
- **Delete selected** - remove a voice from the library

Voices are stored in `%LOCALAPPDATA%\AIToys\voices` and survive restarts. The default selection is `arystoteles`
(a low male Polish lector voice). `Auto` and every voice work for both `Ctrl+Win+Alt+L` and `Ctrl+Win+Alt+A`.

**Speech speed:** Tray menu → Speech → *Speech speed* (0.8x-1.5x), also in the panel. The choice is saved in
`%LOCALAPPDATA%\AIToys\settings.json` and applied live; `TTS_SPEED` in `.env` is the initial value.

Backends:
- `omnivoice_local` (default) - model runs in this app's process on your GPU, lazy-loaded on first use, unloaded from VRAM after 30 min idle. Requires the optional install above. Models download to `$HF_HOME` (default `~/.cache/huggingface`).
- `omnivoice` - separate OmniVoice API server (e.g. `http://localhost:5959`)
- `openai` - any OpenAI-compatible TTS API
- `edge_tts` - free, no API key, no GPU
- `gemini` - Google Gemini TTS

**Pre-summarize for TTS:** Set `TTS_PRE_SUMMARIZE=true` in `.env` to have the LLM summarize text before speaking - shorter, cleaner output for listening.

**Markdown in clipboard:** If the clipboard holds Markdown (a `.md` file path, or text with Markdown syntax), it is rendered to plain sentences before speaking or saving - headings, lists, tables, links, code blocks and emoji never reach the TTS model. List items are read as sentences in one breath and table rows as `Column: value` sentences, because short lines one under another make the voice stumble.

**Speech preparation (`Ctrl+Win+Alt+L` and `Ctrl+Win+Alt+A`):** Both speech actions render Markdown to plain text, then write every number as words in code (dates, times, amounts, percentages, versions, units; Polish and English), and only then ask the summarization LLM (`SUMM_BACKEND`, e.g. the local Gemma) to finish the text: abbreviations expanded, URLs dropped, list items turned into full sentences. The model must copy the spelled-out numbers unchanged; if it misspells a number word, the request is repeated. Acronyms and names stay as written. The instructions follow the language of each part of the text (`prompts/prepare_speech.txt` for Polish, `prompts/prepare_speech_en.txt` for everything else). The prepared text is kept out of the clipboard - it shows up in the log and is cached for 7 days (keyed by the original text). Long texts are processed in chunks of about 6000 characters. If the LLM fails, the Markdown-cleaned text is used instead and a warning is logged. Set `TTS_PREPARE=false` in `.env` to skip the LLM step.

### Summarize

Summarize clipboard content via LLM and put result back in clipboard.

By default no server is needed. `SUMM_BACKEND=local` runs Gemma 4 12B (`unsloth/gemma-4-12b-it-GGUF`,
UD-Q4_K_XL, 6.9 GB) through llama.cpp. On the first use the app downloads the model to `$HF_HOME` and
the official llama.cpp build to `AIToys/llama.cpp` next to it, then loads the model on every first use
and removes it from VRAM after 30 min idle. Windows with NVIDIA is the tested configuration; Linux
(CUDA, Vulkan) and other GPUs fall back to CPU automatically when the GPU build does not start.

1. Copy any text to clipboard
2. Press `Ctrl+Win+Alt+S` - summarization starts (icon turns blue), the first call also downloads and loads the model
3. Summary is copied to clipboard - paste with `Ctrl+V`

Own server instead (LM Studio, Ollama, vLLM, cloud APIs - anything OpenAI-compatible):
```
SUMM_BACKEND=openai
SUMM_API_URL=http://localhost:1234/v1
SUMM_MODEL=google/gemma-4-26b-a4b-qat
```
`SUMM_MODEL` must be the exact identifier LM Studio shows (`lms ls`). With LM Studio the app starts its server and
loads the model itself when needed. If the API still fails, the local Gemma from above answers instead and the console
shows one warning line.

**Custom prompts:** Edit `prompts/summarize.txt` for the main summarization prompt. Edit `prompts/summarize_tts.txt` for additional TTS-specific instructions (appended to main prompt when TTS pre-summarize is enabled).

### Configuration (.env)

Copy `.env.example` to `.env` and customize:

| Variable | Default | Description |
|---|---|---|
| `TTS_BACKEND` | `omnivoice_local` | TTS backend: `omnivoice_local`, `omnivoice`, `openai`, `edge_tts`, `gemini` |
| `OMNIVOICE_MODEL_ID` | `k2-fsa/OmniVoice` | HF model id for `omnivoice_local` (downloaded to `$HF_HOME`) |
| `TTS_UNLOAD_AFTER_SECONDS` | `1800` | `omnivoice_local`: unload model from VRAM after this idle time |
| `TTS_API_URL` | `http://localhost:5959` | TTS API endpoint (`openai`: `http://localhost:5959/v1`) |
| `TTS_API_KEY` | (empty) | API key for the `openai` backend |
| `TTS_MODEL` | `omnivoice` | TTS model name (`gemini`: `gemini-2.5-flash-preview-tts`) |
| `TTS_VOICE` | `a969b458` | Voice (`openai`: `auto`, `edge_tts`: `en-US-AriaNeural`) |
| `TTS_GEMINI_VOICE` | `Kore` | Voice for the `gemini` backend |
| `GEMINI_API_KEY` | (empty) | Required by `gemini` TTS and `gemini` summarization |
| `TTS_NUM_STEP` | `32` | OmniVoice diffusion steps: 16 fast, 32 quality (`omnivoice_local` and `omnivoice`) |
| `TTS_SPEED` | (none) | Speech rate multiplier, e.g. `1.2` (`omnivoice_local` and `omnivoice`) |
| `TTS_AUDIO_FORMAT` | `m4a` | Audio file format (`Ctrl+Win+Alt+A`): `m4a`, `wav`, `flac`, `opus`, `mp3`; requires FFmpeg |
| `TTS_PRE_SUMMARIZE` | `false` | Summarize before speaking |
| `SUMM_BACKEND` | `local` | Summarization backend: `local`, `openai`, `gemini` |
| `SUMM_LOCAL_MODEL_REPO` | `unsloth/gemma-4-12b-it-GGUF` | `local`: HF repository of the GGUF model (downloaded to `$HF_HOME`) |
| `SUMM_LOCAL_MODEL_FILE` | `gemma-4-12b-it-UD-Q4_K_XL.gguf` | `local`: GGUF file name in that repository |
| `SUMM_LOCAL_CONTEXT` | `32768` | `local`: context window in tokens |
| `SUMM_LOCAL_UNLOAD_AFTER_SECONDS` | `1800` | `local`: unload model from VRAM after this idle time |
| `SUMM_LOCAL_DEVICE` | `auto` | `local`: `auto` (NVIDIA GPU, else Vulkan, else CPU), `cpu`, `vulkan` |
| `SUMM_API_URL` | `http://localhost:1234/v1` | Summarization API endpoint (`openai`) |
| `SUMM_API_KEY` | (empty) | API key (if required) |
| `SUMM_MODEL` | (empty) | Summarization model (`openai`: e.g. `google/gemma-4-26b-a4b`, `gemini`: `gemini-3-flash-preview`) |
| `YT_COOKIES_BROWSER` | `firefox` | Browser to read YouTube cookies from |

## 🎛️ Advanced Features

### 💾 Persistent Caching (24h)

All transcriptions are automatically cached for 24 hours:
- 📝 **Survives restarts** - Cache stored in `~/.aitoys_cache.json`
- ⚡ **Instant results** - Re-using cached transcription takes <1ms
- 🔄 **Auto-cleanup** - Expired entries removed automatically
- 📊 **All types** - YouTube, single files, batch files all cached equally

**Example:**
```
Day 1, 9:00 AM  → Process 5 lectures (30 mins total)
Day 1, 3:00 PM  → Reopen lecture 3 → Instant from cache ✓
Day 2, 8:00 AM  → Reboot PC, reopen lecture 1 → Still cached ✓
Day 2, 10:00 AM → Reopen all 5 → All instant from cache ✓
Day 3, 9:00 AM  → Cache expired, would re-process if needed
```

### 🧠 Smart Memory Management

Application uses intelligent 3-tier memory management by default:
- ⚡ **Preloading**: Model starts loading to VRAM when you start recording - ready by the time you finish speaking
- 🎮 **VRAM (GPU)**: Model actively used on CUDA for transcription
- 💾 **RAM (CPU)**: After **1 hour** of inactivity, model moves from VRAM to RAM
- 💤 **Disk**: After **5 hours** of inactivity, model fully unloaded from memory
- 🔄 **Auto-recovery**: Model automatically moves back to GPU when needed

Use `--keep-model-loaded` flag if:
- 🔁 You use the app frequently
- 💾 You have plenty of GPU memory
- ⚡ Speed is more important than memory usage

### 🎧 Audio Compatibility

Automatically adapts to your microphone:
- 🔍 Detects native sample rate (e.g. 48kHz for NVIDIA Broadcast)
- 📼 Records at native sample rate for maximum compatibility
- 🔄 Auto-resamples to 16kHz for Whisper processing
- 🎛️ Works with virtual audio devices (NVIDIA Broadcast, VB-Cable, Krisp, etc.)

## 🔧 Troubleshooting

### ⚠️ cuDNN / CUDA errors
Application automatically falls back to CPU if CUDA fails. Slower but works.

### 📺 YouTube: `The page needs to be reloaded`
YouTube changes its site often; update the downloader:
```bash
.venv\Scripts\python.exe -m pip install --upgrade yt-dlp
```

### 🎤 Microphone issues
```bash
python main.py --list-devices
python main.py --device <ID>
```

### ⏱️ "Recording too short, ignoring..."
Speak longer (minimum 1 second) or check if microphone is working.

### 🎬 FFmpeg not found (YouTube and local file transcription)

FFmpeg is a system dependency (not a Python package) and must be installed via system package manager.
On Windows, close all terminal windows and open a new one after installing - terminals already open do not see the new PATH.

**Windows:**
```bash
winget install ffmpeg
ffmpeg -version
```

**Linux:**
```bash
sudo apt update && sudo apt install ffmpeg
```

**macOS:**
```bash
brew install ffmpeg
```

### 🐧 Linux Additional Requirements
For system tray icon support:
```bash
sudo apt-get install gir1.2-appindicator3-0.1 libappindicator3-1
```

### 🍎 macOS Additional Notes
- System tray icon requires Pillow with ImageDraw support (included in requirements)
- Global hotkeys work system-wide but may require accessibility permissions
- Go to System Preferences → Security & Privacy → Privacy → Accessibility
- Add Terminal or your Python interpreter to allowed applications

## 📄 License

MIT License - see LICENSE file for details
