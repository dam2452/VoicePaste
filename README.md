<p align="center"><img src="logo.png" alt="AIToys logo" width="300" /></p>

# 🎤 AIToys


Voice-to-text application with real-time transcription, TTS playback, and automatic clipboard integration.

**Press Ctrl+Win+V, speak, press Ctrl+Win+V again - your text is ready to paste.**

## ✨ Features

- **Voice recording** - Simple Ctrl+Win+V hotkey to start/stop recording
- **YouTube transcription** - Press Ctrl+Win+Y to transcribe YouTube videos from clipboard
- **Local file transcription** - Press Ctrl+Win+F to transcribe audio/video files from clipboard
- **Read aloud (TTS)** - Press Ctrl+Win+L to listen to clipboard content, press again to stop
- **Summarize** - Press Ctrl+Win+S to summarize clipboard content via LLM
- **Batch processing** - Select and transcribe multiple files at once, each cached separately
- **File Concatenator** - Press Ctrl+Win+K to concatenate source files for LLM context
- **Real-time transcription** - Using OpenAI Whisper Turbo model
- **GPU acceleration** - CUDA support for fast transcription (CPU fallback available)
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

# 5. Konfiguracja
copy .env.example .env

# 6. Uruchom
python main.py
```

**Weryfikacja GPU po instalacji:**

```bash
python -c "import ctranslate2; print(ctranslate2.get_cuda_device_count())"
# oczekiwane: 1 lub wiecej; 0 = transkrypcja bedzie dzialac na CPU
```

**Rozwiązywanie problemów (Windows):**

- `Library cublas64_12.dll is not found` — nie zainstalowałeś `nvidia-cublas-cu12` /
  `nvidia-cudnn-cu12` z requirements.txt, albo uruchamiasz moduły transkrypcji z
  pominięciem `main.py` (bootstrap DLL jest w `main.py::_setup_cuda_dlls`).
- YouTube: `Sign in to confirm you're not a bot` — narzędzie pobiera cookies z
  Firefoksa (`YtDlpDownloader(cookies_from_browser="firefox")`). Musisz mieć
  Firefoksa z otwartą sesją YouTube, albo zmień przeglądarkę w kodzie.
- YouTube: puste formaty / `n challenge solving failed` — yt-dlp wymaga runtime JS
  (Node.js ≥ 22 w PATH). `main.py` ustawia to automatycznie przez
  `js_runtimes={'node': {}}`; przy ręcznym użyciu yt-dlp dodaj `--js-runtimes node`.
- `.venv` po reinstalacji OS — jeśli venv wskazuje na nieistniejącego Pythona
  (`No Python at '...\Python312\python.exe'`), usuń `.venv` i przejdź Quick Start
  od punktu 3.

### 🐧 Linux

```bash
# Check Python version (must be 3.12)
python3.12 --version

# Install system dependencies
sudo apt update && sudo apt install ffmpeg portaudio19-dev python3-tk

# Setup project
git clone https://github.com/dam2452/VoicePaste.git
cd VoicePaste
python3.12 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run
python main.py
```

### 🍎 macOS

```bash
# Check Python version (must be 3.12)
python3.12 --version

# Install system dependencies
brew install ffmpeg portaudio

# Setup project
git clone https://github.com/dam2452/VoicePaste.git
cd VoicePaste
python3.12 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run
python main.py
```

---

**Usage:**
- Press `Ctrl+Win+V` → speak → press `Ctrl+Win+V` → text in clipboard ✅
- Copy YouTube URL → press `Ctrl+Win+Y` → video transcribed → text in clipboard ✅
- Copy file or file path → press `Ctrl+Win+F` → file transcribed → text in clipboard ✅
- Copy folder path → `Ctrl+Win+K` → copy file path → `Ctrl+Win+K` → files concatenated → text in clipboard
- Copy any text → press `Ctrl+Win+S` → summary in clipboard
- Copy any text → press `Ctrl+Win+L` → listen to it, press `Ctrl+Win+L` again to stop
- Copy any text → press `Ctrl+Win+R` → summarized and read aloud, press again to stop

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

### 🚀 Keep model in memory
```bash
python main.py --keep-model-loaded
```

### 🎮 GPU Profile
Choose quality settings based on your GPU:

```bash
# Standard profile (RTX 2080S 8GB) - default
python main.py --gpu-profile standard

# High-End profile (RTX 3090+ 24GB) - maximum quality
python main.py --gpu-profile high_end
```

**Standard profile (8GB VRAM):**
- beam_size=5, patience=1.0, temperature=0.0
- Good quality, fast transcription
- Recommended for RTX 2060, 2070, 2080, 3060, 3070

**High-End profile (24GB VRAM):**
- beam_size=10, patience=1.5, temperature=0.0
- Maximum quality, **same speed or faster** (better beam search)
- Recommended for RTX 3090, 4090, A5000, A6000

You can also change GPU profile from system tray menu.

### 🚪 Exit
- Press `Ctrl+C` in terminal
- Right-click tray icon → Exit

## 🔄 How it works

### 🎤 Voice Recording

1. 🚀 Start application - tray icon appears in system tray
2. ⌨️ Press `Ctrl+Win+V` - recording starts (icon turns red)
3. 🎤 Speak into microphone
4. ⌨️ Press `Ctrl+Win+V` again - recording stops
5. ⏳ Wait for transcription (icon turns orange)
6. 📋 Text automatically copied to clipboard
7. ✨ Paste anywhere with `Ctrl+V`

### 📺 YouTube Transcription

1. 📋 Copy YouTube video URL to clipboard
2. ⌨️ Press `Ctrl+Win+Y` - downloading starts (icon turns purple)
3. ⏳ Wait for download and transcription (icon shows download arrow)
4. 📝 Transcription automatically copied to clipboard
5. ✨ Paste anywhere with `Ctrl+V`
6. 💾 Transcription cached for 24h - next use instant, even after restart!

### 📁 Local File Transcription

**Single file:**
1. 📋 Copy file from File Explorer (Ctrl+C on file) OR copy file path as text
2. ⌨️ Press `Ctrl+Win+F` - processing starts (icon turns orange)
3. ⏳ Wait for audio extraction and transcription
4. 📝 Transcription automatically copied to clipboard
5. ✨ Paste anywhere with `Ctrl+V`
6. 💾 Transcription cached for 24h - next use instant, even after restart!

**Multiple files:**
1. 📋 Select and copy multiple files from File Explorer (Ctrl+C on multiple files)
2. ⌨️ Press `Ctrl+Win+F` - processing starts for all files
3. ⏳ Each file processed and transcribed separately
4. 📝 All transcriptions concatenated with filename headers
5. ✨ Paste anywhere with `Ctrl+V`
6. 💾 Each file cached separately for 24h - can use individually later, survives restarts!

**Supported formats:**
- Audio: `.mp3`, `.wav`, `.m4a`, `.flac`, `.ogg`, `.aac`, `.wma`
- Video: `.mp4`, `.avi`, `.mkv`, `.mov`, `.wmv`, `.flv`, `.webm`, `.m4v`

### 📄 File Concatenator (for LLM context)

Concatenate source code files from a folder into a single text for LLM context.

**Hotkey method (Ctrl+Win+K):**
1. 📋 Copy folder path to clipboard (e.g. `C:\project\src`)
2. ⌨️ Press `Ctrl+Win+K` - folder is set
3. 📋 Copy any file path to clipboard (e.g. `C:\anywhere\main.py`)
4. ⌨️ Press `Ctrl+Win+K` - extension `.py` is added
5. 📋 (Optional) Copy more files with different extensions → `Ctrl+Win+K` for each
6. ⏳ Wait 2 seconds - all files with selected extensions are concatenated
7. 📋 Result automatically copied to clipboard

**GUI method:**
- Right-click tray icon → "File Concatenator... (Ctrl+Win+K)"
- Select folder, enter extensions, click Run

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

**Icon colors:** green ready -> red recording -> purple downloading -> blue processing -> orange speaking -> green ready

### Read Aloud (TTS)

Listen to clipboard content through text-to-speech.

1. Copy any text to clipboard
2. Press `Ctrl+Win+L` - TTS starts (icon turns orange)
3. Press `Ctrl+Win+L` again to stop playback

**Configuration** (`.env` file, see the table below):
```
TTS_BACKEND=omnivoice
TTS_API_URL=http://localhost:5959
TTS_VOICE=a969b458
```

Backends: `omnivoice` (default), `openai` (any OpenAI-compatible TTS API), `edge_tts` (free, no API key), `gemini`.

**Pre-summarize for TTS:** Set `TTS_PRE_SUMMARIZE=true` in `.env` to have the LLM summarize text before speaking - shorter, cleaner output for listening. `Ctrl+Win+R` always does this, regardless of the setting.

### Summarize

Summarize clipboard content via LLM and put result back in clipboard.

1. Copy any text to clipboard
2. Press `Ctrl+Win+S` - summarization starts (icon turns blue)
3. Summary is copied to clipboard - paste with `Ctrl+V`

**Configuration** (`.env` file, see the table below):
```
SUMM_BACKEND=openai
SUMM_API_URL=http://localhost:1234/v1
SUMM_MODEL=google/gemma-4-26b-a4b
```

Works with any OpenAI-compatible API: LM Studio, Ollama, vLLM, cloud APIs. Transcription (`Ctrl+Win+V`, `Ctrl+Win+Y`, `Ctrl+Win+F`) needs neither TTS nor summarization to be running.

**Custom prompts:** Edit `prompts/summarize.txt` for the main summarization prompt. Edit `prompts/summarize_tts.txt` for additional TTS-specific instructions (appended to main prompt when TTS pre-summarize is enabled).

### Configuration (.env)

Copy `.env.example` to `.env` and customize:

| Variable | Default | Description |
|---|---|---|
| `TTS_BACKEND` | `omnivoice` | TTS backend: `omnivoice`, `openai`, `edge_tts`, `gemini` |
| `TTS_API_URL` | `http://localhost:5959` | TTS API endpoint (`openai`: `http://localhost:5959/v1`) |
| `TTS_API_KEY` | (empty) | API key for the `openai` backend |
| `TTS_MODEL` | `omnivoice` | TTS model name (`gemini`: `gemini-2.5-flash-preview-tts`) |
| `TTS_VOICE` | `a969b458` | Voice (`openai`: `auto`, `edge_tts`: `en-US-AriaNeural`) |
| `TTS_GEMINI_VOICE` | `Kore` | Voice for the `gemini` backend |
| `GEMINI_API_KEY` | (empty) | Required by `gemini` TTS and `gemini` summarization |
| `TTS_NUM_STEP` | `32` | OmniVoice diffusion steps: 16 fast, 32 quality |
| `TTS_SPEED` | (none) | Speech rate multiplier, e.g. `1.2` (OmniVoice only) |
| `TTS_PRE_SUMMARIZE` | `false` | Summarize before speaking |
| `SUMM_BACKEND` | `openai` | Summarization backend: `openai`, `gemini` |
| `SUMM_API_URL` | `http://localhost:1234/v1` | Summarization API endpoint |
| `SUMM_API_KEY` | (empty) | API key (if required) |
| `SUMM_MODEL` | `google/gemma-4-26b-a4b` | Summarization model (`gemini`: `gemini-3-flash-preview`) |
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
