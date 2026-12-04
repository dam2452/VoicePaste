import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import (
    List,
    Optional,
)

import requests

from src import log

_NO_WINDOW = 0x08000000
_DETACHED = 0x00000008
_START_TIMEOUT = 120
_LOAD_TIMEOUT = 900


def _first_existing(paths: List[Path]) -> Optional[str]:
    return next((str(path) for path in paths if path.is_file()), None)


def _lms_path() -> Optional[str]:
    found = shutil.which("lms")
    if found:
        return found
    return _first_existing([Path.home() / ".lmstudio" / "bin" / name for name in ("lms.exe", "lms")])


def _studio_exe() -> Optional[str]:
    roots = [os.environ.get("LOCALAPPDATA", ""), os.environ.get("ProgramFiles", "")]
    return _first_existing([Path(root) / "Programs" / "LM Studio" / "LM Studio.exe" for root in roots if root])


def _popen_options() -> dict:
    return {"creationflags": _NO_WINDOW} if sys.platform == "win32" else {}


class LmStudioClient:
    def __init__(self, api_url: str, model_id: str = "") -> None:
        base = api_url.rstrip("/")
        self._base = base[:-3].rstrip("/") if base.endswith("/v1") else base
        self.__model_id = model_id

    def is_running(self) -> bool:
        try:
            requests.get(f"{self._base}/api/v0/models", timeout=3).raise_for_status()
            return True
        except requests.RequestException:
            return False

    def state(self, model_id: str) -> str:
        try:
            response = requests.get(f"{self._base}/api/v0/models", timeout=5)
            response.raise_for_status()
        except requests.RequestException:
            return "LM Studio is not running"
        found = next((m for m in response.json().get("data", []) if m.get("id") == model_id), None)
        if found is None:
            return "Not found in LM Studio"
        return found.get("state", "unknown").replace("-", " ")

    def is_loaded(self, model_id: str) -> bool:
        return self.state(model_id) == "loaded"

    def ensure_ready(self) -> bool:
        if not self.__ensure_server():
            return False
        if self.__model_id and not self.is_loaded(self.__model_id):
            log.model(f"Loading [bold]{self.__model_id}[/bold] in LM Studio...")
            self.load(self.__model_id)
        return True

    def __ensure_server(self) -> bool:
        if self.is_running():
            return True
        return self.start_server()

    def start_server(self) -> bool:
        lms = _lms_path()
        if lms:
            log.model("Starting the LM Studio server...")
            try:
                self.__run([lms, "server", "start"], _START_TIMEOUT)
            except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
                log.warn(f"lms server start failed: {str(exc)[:120]}")
            if self.__wait_for_server(_START_TIMEOUT):
                return True
        exe = _studio_exe()
        if not exe:
            log.error("LM Studio was not found on this computer")
            return False
        log.model("Starting LM Studio...")
        options = {"creationflags": _NO_WINDOW | _DETACHED} if sys.platform == "win32" else {}
        try:
            subprocess.Popen([exe], **options)  # pylint: disable=consider-using-with
        except OSError as exc:
            log.error(f"Could not start LM Studio: {exc}")
            return False
        return self.__wait_for_server(_START_TIMEOUT)

    def load(self, model_id: str) -> None:
        if not self.__ensure_server():
            raise RuntimeError("LM Studio did not start")
        self.__run([self.__lms(), "load", model_id, "--yes"], _LOAD_TIMEOUT)

    def unload(self, model_id: str) -> None:
        self.__run([self.__lms(), "unload", model_id], _LOAD_TIMEOUT)

    def __lms(self) -> str:
        lms = _lms_path()
        if not lms:
            raise RuntimeError("lms command not found - install the LM Studio CLI or add its bin folder to PATH")
        return lms

    def __wait_for_server(self, timeout: int) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.is_running():
                return True
            time.sleep(1)
        return False

    @staticmethod
    def __run(command: List[str], timeout: int) -> None:
        result = subprocess.run(
            command, capture_output=True, encoding="utf-8", errors="replace", timeout=timeout, check=False,
            **_popen_options(),
        )
        if result.returncode != 0:
            raise RuntimeError((result.stderr or result.stdout).strip()[:200] or f"{command[1]} failed")
