import atexit
import ctypes
import hashlib
import os
import shutil
import socket
import subprocess
import sys
import tarfile
import threading
import time
import urllib.request
import zipfile
from ctypes import (
    wintypes,
)
from pathlib import Path
from typing import (
    List,
    NamedTuple,
    Optional,
)

import requests

from src import log
from src.infrastructure.system import ttl_timer
from src.infrastructure.ai.summarizer import (
    OpenAICompatibleSummarizerBackend,
    SummarizerBackend,
)

class _Archive(NamedTuple):
    size: int
    sha256: str


LLAMA_BUILD = "b12776"
_DOWNLOAD_URL = f"https://github.com/ggml-org/llama.cpp/releases/download/{LLAMA_BUILD}/{{name}}"
_ARCHIVES = {
    name: _Archive(int(size), sha256)
    for name, size, sha256 in (
        ("llama-b12776-bin-win-cuda-13.5-x64.zip", "226954424",
         "83085e6e64d2874290e7fa7f8ec9e1a71469ba67d278de473b2a9a413e7fdef6"),
        ("cudart-llama-bin-win-cuda-13.5-x64.zip", "426314199",
         "c2bf4cc202bfbaaa7a0b75f5082457c3811326947bb216059b72839d844e9cba"),
        ("llama-b12776-bin-win-cuda-12.4-x64.zip", "357982680",
         "661637cfc6d75f63fd8bc9e837c70a2221a62eb1c91dea91088681ab878c238e"),
        ("cudart-llama-bin-win-cuda-12.4-x64.zip", "391443627",
         "8c79a9b226de4b3cacfd1f83d24f962d0773be79f1e7b75c6af4ded7e32ae1d6"),
        ("llama-b12776-bin-win-vulkan-x64.zip", "39159731",
         "2202593e579709ed5a30d34604b4e75214cea4bef8d9449b64ef78848c3b52e5"),
        ("llama-b12776-bin-win-cpu-x64.zip", "25287912",
         "bba23437a597b7b346acb87dbac2e5452c7b188cec67ca6315bec513a067ace8"),
        ("llama-b12776-bin-ubuntu-cuda-13.5-x64.tar.gz", "225737288",
         "c1ec29413577f5ddb9f65687da5649b0e0b3a1f820a0bedf1c8b7f2721817144"),
        ("cudart-llama-b12776-bin-ubuntu-cuda-13.5-x64.tar.gz", "444080184",
         "69395ae36b1fc5ef0920f8b1513e4bf0a0a80a6eb15f1907f6986d04727e6db2"),
        ("llama-b12776-bin-ubuntu-cuda-12.8-x64.tar.gz", "220351062",
         "a264116d76b2bf41fdd4ff636fe1218f6dba2167faf2a164016ff48e38b0132a"),
        ("cudart-llama-b12776-bin-ubuntu-cuda-12.8-x64.tar.gz", "594379015",
         "24c0d70f7616fc35707636c6ddb1a2cf5bc5ae569f6d41125fccc22ac7d6c008"),
        ("llama-b12776-bin-ubuntu-vulkan-x64.tar.gz", "37166385",
         "de4b743151f04d616eaadd0bbe962e1b7fb0c6f20edb738878899d3ed465043f"),
        ("llama-b12776-bin-ubuntu-x64.tar.gz", "23454955",
         "27e18f608c7cd1e2f86d70f91bde4299e795113c0065322f6339cbe5135e79c2"),
    )
}
_PLATFORMS = {"win32": "win", "linux": "ubuntu"}
_ARCHIVE_TYPE = {"win": ".zip", "ubuntu": ".tar.gz"}
_NEW_CUDA_DRIVER = 580
_CUDA_FOR_OLD_DRIVER = {"win": "12.4", "ubuntu": "12.8"}
_LABELS = {"cpu": "CPU", "vulkan": "Vulkan", "gpu": "Metal"}
_START_TIMEOUT = 300
_REQUEST_TIMEOUT = 600
_NO_WINDOW = 0x08000000
_KILL_ON_JOB_CLOSE = 0x2000
_EXTENDED_LIMITS_CLASS = 9


def _asset_names(platform: str, variant: str) -> List[str]:
    suffix = _ARCHIVE_TYPE[platform]
    if not variant.startswith("cuda-"):
        part = ("cpu-" if platform == "win" else "") if variant == "cpu" else "vulkan-"
        return [f"llama-{LLAMA_BUILD}-bin-{platform}-{part}x64{suffix}"]
    cuda = variant.removeprefix("cuda-")
    build = "" if platform == "win" else f"{LLAMA_BUILD}-"
    return [
        f"llama-{LLAMA_BUILD}-bin-{platform}-cuda-{cuda}-x64{suffix}",
        f"cudart-llama-{build}bin-{platform}-cuda-{cuda}-x64{suffix}",
    ]


def _pick_variant(driver_major: Optional[int], platform: str) -> str:
    if driver_major is None:
        return "vulkan"
    cuda = "13.5" if driver_major >= _NEW_CUDA_DRIVER else _CUDA_FOR_OLD_DRIVER[platform]
    return f"cuda-{cuda}"


def _variants(device: str, platform: str) -> List[str]:
    if device == "cpu":
        return ["cpu"]
    preferred = "vulkan" if device == "vulkan" else _pick_variant(_driver_major(), platform)
    return [preferred, "cpu"]


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download(url: str, target: Path, size: int, sha256: str, what: str) -> None:
    if target.exists() and target.stat().st_size == size and _sha256(target) == sha256:
        return
    log.model(f"Downloading {what}: {size // (1 << 20)} MB...")

    shown = [-10]

    def report(blocks: int, block_size: int, total: int) -> None:
        percent = min(blocks * block_size, total) * 100 // total
        if percent >= shown[0] + 10:
            shown[0] = percent
            log.model(f"  {what}: {percent}%")

    part = target.with_name(target.name + ".part")
    try:
        urllib.request.urlretrieve(url, part, reporthook=report)
        if part.stat().st_size != size:
            raise OSError(f"downloaded size {part.stat().st_size} != expected {size}")
        actual = _sha256(part)
        if actual != sha256:
            raise OSError(f"sha256 mismatch: {actual} != {sha256}")
        part.replace(target)
    finally:
        part.unlink(missing_ok=True)


def _extract(archive: Path, target: Path) -> None:
    if archive.name.endswith(".zip"):
        with zipfile.ZipFile(archive) as zipped:
            zipped.extractall(target)
    else:
        with tarfile.open(archive) as zipped:
            zipped.extractall(target, filter="data")


def _install_runtime(root: Path, platform: str, variant: str) -> Path:
    target = root / platform / variant
    done = target / ".installed"
    exe = target / ("llama-server.exe" if platform == "win" else "llama-server")
    if done.exists():
        return exe
    target.mkdir(parents=True, exist_ok=True)
    for name in _asset_names(platform, variant):
        spec = _ARCHIVES[name]
        archive = target / name
        _download(_DOWNLOAD_URL.format(name=name), archive, spec.size, spec.sha256, name)
        _extract(archive, target)
    if not exe.exists():
        raise OSError(f"{exe.name} missing after extracting {', '.join(_asset_names(platform, variant))}")
    if platform != "win":
        for path in target.rglob("*"):
            if path.is_file():
                path.chmod(path.stat().st_mode | 0o111)
    done.write_text(LLAMA_BUILD, encoding="utf-8")
    return exe


def _default_runtime_dir() -> Path:
    hf_home = os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface"
    return Path(hf_home).parent / "AIToys" / "llama.cpp"


def _system_server() -> str:
    path = shutil.which("llama-server")
    if not path:
        raise RuntimeError("macOS needs llama.cpp installed first: brew install llama.cpp")
    return path


def _download_model(repo: str, filename: str) -> str:
    from huggingface_hub import hf_hub_download  # pylint: disable=import-outside-toplevel

    return hf_hub_download(repo_id=repo, filename=filename)


def _popen_options() -> dict:
    return {"creationflags": _NO_WINDOW} if sys.platform == "win32" else {}


def _driver_major() -> Optional[int]:
    if shutil.which("nvidia-smi") is None:
        return None
    try:
        output = subprocess.run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=30, check=False, **_popen_options(),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    head = output.stdout.strip().split("\n")[0].split(".")[0]
    return int(head) if head.isdigit() else None


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _is_healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2) as response:
            return response.status == 200
    except OSError:
        return False


def _spawn(*args, **kwargs) -> subprocess.Popen:
    return subprocess.Popen(*args, **kwargs)


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("per_process_time", ctypes.c_longlong),
        ("per_job_time", ctypes.c_longlong),
        ("limit_flags", wintypes.DWORD),
        ("min_working_set", ctypes.c_size_t),
        ("max_working_set", ctypes.c_size_t),
        ("active_processes", wintypes.DWORD),
        ("affinity", ctypes.c_size_t),
        ("priority", wintypes.DWORD),
        ("scheduling", wintypes.DWORD),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [
        ("basic", _BasicLimits),
        ("io_counters", ctypes.c_ulonglong * 6),
        ("process_memory", ctypes.c_size_t),
        ("job_memory", ctypes.c_size_t),
        ("peak_process_memory", ctypes.c_size_t),
        ("peak_job_memory", ctypes.c_size_t),
    ]


def _kill_with_parent(proc: subprocess.Popen) -> None:
    if sys.platform != "win32":
        return
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateJobObjectW.restype = wintypes.HANDLE
    kernel32.CreateJobObjectW.argtypes = [wintypes.LPVOID, wintypes.LPCWSTR]
    kernel32.SetInformationJobObject.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.POINTER(_ExtendedLimits), wintypes.DWORD,
    ]
    kernel32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    job = kernel32.CreateJobObjectW(None, None)
    limits = _ExtendedLimits()
    limits.basic.limit_flags = _KILL_ON_JOB_CLOSE
    ok = (
        kernel32.SetInformationJobObject(job, _EXTENDED_LIMITS_CLASS, ctypes.byref(limits), ctypes.sizeof(limits))
        and kernel32.AssignProcessToJobObject(job, wintypes.HANDLE(int(proc._handle)))
    )
    if not ok:
        raise ctypes.WinError(ctypes.get_last_error())


class LocalLlmBackend(SummarizerBackend):
    def __init__(
        self,
        model_repo: str = "unsloth/gemma-4-12b-it-GGUF",
        model_file: str = "gemma-4-12b-it-UD-Q4_K_XL.gguf",
        runtime_dir: Optional[Path] = None,
        context: int = 32768,
        unload_after_seconds: int = 1800,
        device: str = "auto",
    ) -> None:
        self.__model_repo = model_repo
        self.__model_file = model_file
        self.__runtime_dir = Path(runtime_dir) if runtime_dir else _default_runtime_dir()
        self.__context = context
        self.__unload_after_seconds = unload_after_seconds
        self.__device = device
        self._proc: Optional[subprocess.Popen] = None
        self._port: Optional[int] = None
        self.__lock = threading.Lock()
        self._unload_timer: Optional[threading.Timer] = None
        atexit.register(self.__release)

    def summarize(self, text: str, system_prompt: str) -> str:
        port = self.__ensure_server()
        try:
            return self.__client(port).summarize(text, system_prompt)
        except requests.HTTPError as exc:
            body = exc.response.text[:300] if exc.response is not None else ""
            raise RuntimeError(f"Local LLM rejected the request: {body}") from exc
        finally:
            self.__schedule_unload()

    @property
    def model_name(self) -> str:
        return self.__model_file.split("-UD")[0].removesuffix("-it")

    def set_model(self, model_repo: str, model_file: str) -> None:
        proc = None
        with self.__lock:
            if model_repo == self.__model_repo and model_file == self.__model_file:
                return
            self.__model_repo = model_repo
            self.__model_file = model_file
            proc, self._proc, self._port = self._proc, None, None
        if proc is not None and proc.poll() is None:
            self.__stop(proc)
        log.model(f"Local LLM model set to [bold]{self.model_name}[/bold]")

    def is_loaded(self) -> bool:
        return self._proc is not None and self._proc.poll() is None and self._port is not None

    def load(self) -> None:
        self.__ensure_server()
        self.__schedule_unload()

    def unload(self) -> None:
        if self.__release() is None:
            return
        log.model("Local LLM unloaded")

    def __release(self) -> Optional[subprocess.Popen]:
        with self.__lock:
            ttl_timer.cancel(self._unload_timer)
            self._unload_timer = None
            proc, self._proc, self._port = self._proc, None, None
        if proc is not None and proc.poll() is None:
            self.__stop(proc)
            return proc
        return None

    @staticmethod
    def __stop(proc: Optional[subprocess.Popen]) -> None:
        if proc is None or proc.poll() is not None:
            return
        proc.kill()
        proc.wait(timeout=20)

    def __client(self, port: int) -> OpenAICompatibleSummarizerBackend:
        return OpenAICompatibleSummarizerBackend(
            api_url=f"http://127.0.0.1:{port}/v1",
            model=self.__model_file,
            extra_payload={"chat_template_kwargs": {"enable_thinking": False}},
            timeout=_REQUEST_TIMEOUT,
        )

    def __ensure_server(self) -> int:
        with self.__lock:
            if self._proc is not None and self._proc.poll() is None and self._port is not None:
                ttl_timer.cancel(self._unload_timer)
                self._unload_timer = None
                return self._port
            self._proc, self._port = None, None
            variants = ["gpu"] if sys.platform == "darwin" else _variants(self.__device, _PLATFORMS[sys.platform])
            failure: Optional[Exception] = None
            for index, variant in enumerate(variants):
                label = _LABELS.get(variant) or variant.replace("-", " ").upper()
                if index:
                    log.warn(f"GPU runtime failed ({failure}); falling back to {label}, summaries will be slower")
                try:
                    self.__start(variant, label)
                    return self._port
                except Exception as e:  # pylint: disable=broad-exception-caught
                    failure = e
                    self.__stop(self._proc)
                    self._proc = None
                    log.error(f"Local LLM start on {label} failed: {e}")
            raise RuntimeError("Could not start the local LLM, see errors above") from failure

    def __start(self, variant: str, label: str) -> None:
        platform = _PLATFORMS.get(sys.platform)
        if platform is None:
            exe = _system_server()
        else:
            exe = str(_install_runtime(self.__runtime_dir, platform, variant))
        model = _download_model(self.__model_repo, self.__model_file)
        log.model(f"Loading [bold]{self.__model_file}[/bold] on {label}...")
        self.__runtime_dir.mkdir(parents=True, exist_ok=True)
        port = _free_port()
        command = [exe, "-m", model, "--jinja", "--no-mmproj", "-c", str(self.__context), "-np", "1",
                   "--host", "127.0.0.1", "--port", str(port)]
        if variant != "cpu":
            command += ["-ngl", "99"]
        with (self.__runtime_dir / "llama-server.log").open("ab") as server_log:
            self._proc = _spawn(command, stdout=server_log, stderr=subprocess.STDOUT, cwd=str(Path(exe).parent), **_popen_options())
        _kill_with_parent(self._proc)
        deadline = time.time() + _START_TIMEOUT
        while time.time() < deadline:
            if self._proc.poll() is not None:
                raise RuntimeError(
                    f"llama-server exited with code {self._proc.returncode}, see {self.__runtime_dir / 'llama-server.log'}"
                )
            if _is_healthy(port):
                self._port = port
                log.model(f"Local LLM ready on [bold]{label}[/bold]")
                return
            time.sleep(0.5)
        raise RuntimeError(f"llama-server did not become ready within {_START_TIMEOUT}s")

    def __schedule_unload(self) -> None:
        with self.__lock:
            self._unload_timer = ttl_timer.restart(self._unload_timer, self.__unload_after_seconds, self.unload)
