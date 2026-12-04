import ctypes
from ctypes import (
    wintypes,
)
from pathlib import Path
import subprocess
import sys
from types import (
    SimpleNamespace,
)
from unittest.mock import (
    MagicMock,
)

import pytest
import requests

import src.infrastructure.ai.local_llm as llm
from src.infrastructure.system import ttl_timer
from src.infrastructure.ai.local_llm import LocalLlmBackend
from src.infrastructure.ai.summarizer import OpenAICompatibleSummarizerBackend


class FakeProcess:
    def __init__(self, command, **_kwargs):
        self.command = command
        self.returncode = None

    def poll(self):
        return self.returncode

    def kill(self):
        self.returncode = 1

    def wait(self, timeout=None):  # pylint: disable=unused-argument
        return self.returncode


@pytest.fixture
def _server(monkeypatch):
    state = SimpleNamespace(starts=[], healthy=True, model="C:/m/model.gguf", timers=[], broken=set(), returncode=None)
    state.logs = MagicMock()
    state.popens = []

    def install(root, platform, variant):
        state.starts.append(variant)
        if variant in state.broken:
            raise OSError("runtime unavailable")
        return Path(root) / platform / variant / "llama-server"

    def popen(command, **kwargs):
        proc = FakeProcess(command, **kwargs)
        proc.returncode = state.returncode
        state.popens.append(proc)
        return proc

    monkeypatch.setattr(llm, "_install_runtime", install)
    monkeypatch.setattr(llm, "_download_model", lambda repo, name: state.model)
    monkeypatch.setattr(llm, "_kill_with_parent", lambda proc: None)
    monkeypatch.setattr(llm, "_is_healthy", lambda port: state.healthy)
    monkeypatch.setattr(llm, "_free_port", lambda: 54321)
    monkeypatch.setattr(llm, "_driver_major", lambda: 621)
    monkeypatch.setattr(llm.sys, "platform", "win32")
    monkeypatch.setattr(llm.subprocess, "Popen", popen)
    monkeypatch.setattr(llm.log, "warn", state.logs.warn)
    monkeypatch.setattr(llm.log, "error", state.logs.error)
    monkeypatch.setattr(ttl_timer, "restart", lambda timer, ttl, callback: state.timers.append((ttl, callback)) or MagicMock())
    monkeypatch.setattr(OpenAICompatibleSummarizerBackend, "summarize", _fake_summarize)
    return state


def _command(proc):
    return proc.command


def _fake_summarize(self, _text, _prompt):
    return f"summary:{self._api_url}"


def _backend(tmp_path, **kwargs):
    return LocalLlmBackend(runtime_dir=tmp_path, unload_after_seconds=900, **kwargs)


def test_asset_names():
    assert llm._asset_names("win", "cpu") == ["llama-b12776-bin-win-cpu-x64.zip"]
    assert llm._asset_names("win", "vulkan") == ["llama-b12776-bin-win-vulkan-x64.zip"]
    assert llm._asset_names("win", "cuda-13.5") == [
        "llama-b12776-bin-win-cuda-13.5-x64.zip", "cudart-llama-bin-win-cuda-13.5-x64.zip",
    ]
    assert llm._asset_names("ubuntu", "cpu") == ["llama-b12776-bin-ubuntu-x64.tar.gz"]
    assert llm._asset_names("ubuntu", "cuda-12.8") == [
        "llama-b12776-bin-ubuntu-cuda-12.8-x64.tar.gz", "cudart-llama-b12776-bin-ubuntu-cuda-12.8-x64.tar.gz",
    ]


def test_every_asset_name_is_pinned():
    for platform, variants in (("win", ("cpu", "vulkan", "cuda-13.5", "cuda-12.4")), ("ubuntu", ("cpu", "vulkan", "cuda-13.5", "cuda-12.8"))):
        for variant in variants:
            for name in llm._asset_names(platform, variant):
                assert name in llm._ARCHIVES


@pytest.mark.parametrize(
    "driver, platform, expected",
    [(621, "win", "cuda-13.5"), (580, "ubuntu", "cuda-13.5"), (572, "win", "cuda-12.4"), (572, "ubuntu", "cuda-12.8"), (None, "win", "vulkan")],
)
def test_pick_variant(driver, platform, expected):
    assert llm._pick_variant(driver, platform) == expected


@pytest.mark.parametrize(
    "device, driver, expected",
    [
        ("auto", 621, ["cuda-13.5", "cpu"]),
        ("auto", None, ["vulkan", "cpu"]),
        ("cpu", 621, ["cpu"]),
        ("vulkan", 621, ["vulkan", "cpu"]),
    ],
)
def test_variants(monkeypatch, device, driver, expected):
    monkeypatch.setattr(llm, "_driver_major", lambda: driver)

    assert llm._variants(device, "win") == expected


def test_driver_major_without_nvidia_smi(monkeypatch):
    monkeypatch.setattr(llm.shutil, "which", lambda name: None)

    assert llm._driver_major() is None


@pytest.mark.parametrize(
    "stdout, expected",
    [("621.24\n566.10\n", 621), ("N/A\n", None), ("", None)],
)
def test_driver_major_reads_first_gpu(monkeypatch, stdout, expected):
    monkeypatch.setattr(llm.shutil, "which", lambda name: "nvidia-smi")
    monkeypatch.setattr(llm.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=stdout))

    assert llm._driver_major() == expected


class FakeArchive:
    extracted = []

    def __init__(self, path):
        self.path = Path(path)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extractall(self, target, **_kwargs):
        self.extracted.append(self.path.name)
        (Path(target) / ("llama-server.exe" if self.path.suffix == ".zip" else "llama-server")).write_bytes(b"exe")


def _no_download(monkeypatch):
    def download(_url, target, _size, _sha256, _what):
        Path(target).write_bytes(b"archive")

    monkeypatch.setattr(llm, "_download", download)


def test_install_runtime_downloads_extracts_and_marks_done(tmp_path, monkeypatch):
    _no_download(monkeypatch)
    monkeypatch.setattr(llm.zipfile, "ZipFile", FakeArchive)
    monkeypatch.setattr(llm.tarfile, "open", FakeArchive)
    FakeArchive.extracted.clear()

    exe = llm._install_runtime(tmp_path, "win", "cuda-13.5")

    assert exe == tmp_path / "win" / "cuda-13.5" / "llama-server.exe"
    assert exe.read_bytes() == b"exe"
    assert sorted(FakeArchive.extracted) == sorted(llm._asset_names("win", "cuda-13.5"))
    assert (exe.parent / ".installed").read_text(encoding="utf-8") == llm.LLAMA_BUILD


@pytest.mark.skipif(sys.platform == "win32", reason="executable bits exist only on POSIX")
def test_install_runtime_ubuntu_uses_tar_and_sets_executable_bit(tmp_path, monkeypatch):
    _no_download(monkeypatch)
    monkeypatch.setattr(llm.tarfile, "open", FakeArchive)
    FakeArchive.extracted.clear()

    exe = llm._install_runtime(tmp_path, "ubuntu", "cpu")

    assert exe == tmp_path / "ubuntu" / "cpu" / "llama-server"
    assert FakeArchive.extracted == ["llama-b12776-bin-ubuntu-x64.tar.gz"]
    assert exe.stat().st_mode & 0o111


def test_install_runtime_reuses_existing(tmp_path, monkeypatch):
    _no_download(monkeypatch)
    done = tmp_path / "win" / "cpu" / ".installed"
    done.parent.mkdir(parents=True)
    done.write_text("b12776", encoding="utf-8")
    archive = MagicMock()
    monkeypatch.setattr(llm.zipfile, "ZipFile", archive)

    assert llm._install_runtime(tmp_path, "win", "cpu") == done.parent / "llama-server.exe"
    archive.assert_not_called()


def test_install_runtime_missing_exe_is_an_error(tmp_path, monkeypatch):
    _no_download(monkeypatch)
    monkeypatch.setattr(llm.zipfile, "ZipFile", lambda path: MagicMock())

    with pytest.raises(OSError, match="llama-server.exe missing"):
        llm._install_runtime(tmp_path, "win", "cpu")
    assert not (tmp_path / "win" / "cpu" / ".installed").exists()


def test_default_runtime_dir_next_to_hf_home(monkeypatch, tmp_path):
    monkeypatch.setenv("HF_HOME", str(tmp_path / "HuggingFace"))

    assert llm._default_runtime_dir() == tmp_path / "AIToys" / "llama.cpp"


def test_free_ports_are_distinct():
    assert llm._free_port() != llm._free_port()


def test_download_checks_sha256_and_size(tmp_path, monkeypatch):
    target = tmp_path / "a.zip"
    monkeypatch.setattr(llm.urllib.request, "urlretrieve", lambda url, path, reporthook=None: Path(path).write_bytes(b"data"))
    monkeypatch.setattr(llm, "_sha256", lambda path: "good")

    llm._download("http://x/a.zip", target, 4, "good", "a.zip")
    assert target.read_bytes() == b"data"
    retrieve = MagicMock()
    monkeypatch.setattr(llm.urllib.request, "urlretrieve", retrieve)
    llm._download("http://x/a.zip", target, 4, "good", "a.zip")
    retrieve.assert_not_called()

    target.unlink()
    monkeypatch.setattr(llm.urllib.request, "urlretrieve", lambda url, path, reporthook=None: Path(path).write_bytes(b"data"))

    with pytest.raises(OSError, match="sha256"):
        llm._download("http://x/a.zip", target, 4, "other", "a.zip")
    with pytest.raises(OSError, match="size"):
        llm._download("http://x/a.zip", target, 9, "good", "a.zip")
    assert not list(tmp_path.iterdir())


def test_summarize_starts_gpu_server_and_schedules_unload(tmp_path, _server):
    server = _server
    backend = _backend(tmp_path)

    assert backend.summarize("hello", "prompt") == "summary:http://127.0.0.1:54321/v1"

    command = _command(backend._proc)
    assert server.starts == ["cuda-13.5"]
    assert command[command.index("-m") + 1] == server.model
    assert command[command.index("-ngl") + 1] == "99"
    assert command[command.index("-c") + 1] == "32768"
    assert server.timers == [(900, backend.unload)]


def test_request_to_server_disables_thinking(tmp_path, _server, monkeypatch):
    sent = []

    def record(self, text, prompt):
        sent.append((text, prompt, self._model, self._extra_payload, self._timeout))
        return "ok"

    monkeypatch.setattr(OpenAICompatibleSummarizerBackend, "summarize", record)

    assert _backend(tmp_path).summarize("text", "system prompt") == "ok"

    assert sent == [
        (
            "text",
            "system prompt",
            "gemma-4-12b-it-UD-Q4_K_XL.gguf",
            {"chat_template_kwargs": {"enable_thinking": False}},
            600,
        )
    ]


def test_summarize_reuses_running_server(tmp_path, _server):
    server = _server
    backend = _backend(tmp_path)
    backend.summarize("a", "p")
    backend.summarize("b", "p")

    assert server.starts == ["cuda-13.5"] and len(server.popens) == 1


def test_unload_kills_server_and_next_call_starts_a_new_one(tmp_path, _server):
    backend = _backend(tmp_path)
    backend.summarize("a", "p")
    first = backend._proc

    backend.unload()

    assert first.poll() == 1
    assert backend._port is None and backend._proc is None
    backend.summarize("a", "p")
    assert backend._proc is not first and "-ngl" in _command(backend._proc)
    assert _server.starts == ["cuda-13.5", "cuda-13.5"]


def test_server_exit_is_reported(tmp_path, _server):
    server = _server
    server.returncode = 3

    with pytest.raises(RuntimeError, match="Could not start"):
        _backend(tmp_path, device="cpu").summarize("a", "p")

    assert "llama-server exited with code 3" in server.logs.error.call_args_list[0].args[0]


def test_start_timeout_is_reported(tmp_path, _server, monkeypatch):
    server = _server
    server.healthy = False
    monkeypatch.setattr(llm, "_START_TIMEOUT", 0)

    with pytest.raises(RuntimeError, match="Could not start"):
        _backend(tmp_path, device="cpu").summarize("a", "p")

    assert "did not become ready" in server.logs.error.call_args_list[0].args[0]


def test_gpu_failure_falls_back_to_cpu(tmp_path, _server):
    server = _server
    server.broken = {"cuda-13.5"}

    assert _backend(tmp_path).summarize("a", "p").endswith("/v1")

    assert server.starts == ["cuda-13.5", "cpu"]
    assert "-ngl" not in server.popens[-1].command
    assert server.logs.warn.call_args.args[0].startswith("GPU runtime failed (runtime unavailable); falling back to CPU")


def test_all_variants_failing_raise(tmp_path, _server):
    server = _server
    server.broken = {"cuda-13.5", "cpu"}

    with pytest.raises(RuntimeError, match="Could not start"):
        _backend(tmp_path).summarize("a", "p")

    assert len(server.logs.error.call_args_list) == 2
    assert server.timers == []


def test_server_error_becomes_readable_message(tmp_path, _server, monkeypatch):
    server = _server

    def failing(_self, _text, _prompt):
        response = requests.Response()
        response.status_code = 400
        response._content = b'{"error": "exceeds the available context size"}'
        raise requests.HTTPError(response=response)

    monkeypatch.setattr(OpenAICompatibleSummarizerBackend, "summarize", failing)
    backend = _backend(tmp_path)

    with pytest.raises(RuntimeError, match="exceeds the available context size"):
        backend.summarize("a", "p")
    assert server.timers == [(900, backend.unload)]


def test_device_cpu_skips_driver_check(tmp_path, _server, monkeypatch):
    server = _server
    driver = MagicMock(return_value=621)
    monkeypatch.setattr(llm, "_driver_major", driver)

    _backend(tmp_path, device="cpu").summarize("a", "p")

    driver.assert_not_called()
    assert server.starts == ["cpu"]
    server.logs.warn.assert_not_called()


def test_macos_uses_llama_server_installed_in_path(tmp_path, _server, monkeypatch):
    server = _server
    monkeypatch.setattr(llm.sys, "platform", "darwin")
    monkeypatch.setattr(llm.shutil, "which", lambda name: "/opt/homebrew/bin/llama-server")

    assert _backend(tmp_path).summarize("a", "p").endswith("/v1")

    assert server.starts == []
    assert server.popens[0].command[0] == "/opt/homebrew/bin/llama-server"
    assert "-ngl" in server.popens[0].command


def test_macos_without_llama_cpp_explains_how_to_install(tmp_path, _server, monkeypatch):
    server = _server
    monkeypatch.setattr(llm.sys, "platform", "darwin")
    monkeypatch.setattr(llm.shutil, "which", lambda name: None)

    with pytest.raises(RuntimeError, match="Could not start"):
        _backend(tmp_path).summarize("a", "p")

    assert "brew install llama.cpp" in server.logs.error.call_args_list[0].args[0]
    assert not server.popens


@pytest.mark.skipif(sys.platform != "win32", reason="Windows job objects")
def test_process_is_put_in_kill_on_close_job():
    with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"]) as proc:
        llm._kill_with_parent(proc)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.IsProcessInJob.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
        kernel32.IsProcessInJob.restype = wintypes.BOOL
        in_job = wintypes.BOOL()
        assigned = kernel32.IsProcessInJob(wintypes.HANDLE(int(proc._handle)), None, ctypes.byref(in_job))  # pylint: disable=no-member
        assert assigned and in_job.value
        proc.kill()


def test_load_starts_server_and_is_reported_loaded(tmp_path, _server):
    backend = _backend(tmp_path)

    assert backend.is_loaded() is False
    assert backend.model_name == "gemma-4-12b"
    backend.load()

    assert backend.is_loaded() is True
    assert _server.starts == ["cuda-13.5"]
    assert _server.timers[-1][0] == 900
    backend.unload()
    assert backend.is_loaded() is False
