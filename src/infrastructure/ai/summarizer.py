from abc import (
    ABC,
    abstractmethod,
)
import time
from typing import (
    Callable,
    Optional,
)

import requests

from src import log
from src.infrastructure.ai.gemini_client import generate as gemini_generate

_PRIMARY_RETRY_AFTER = 300

class SummarizerBackend(ABC):
    @abstractmethod
    def summarize(self, text: str, system_prompt: str) -> str:
        pass


class OpenAICompatibleSummarizerBackend(SummarizerBackend):
    def __init__(self, api_url: str, api_key: str = "", model: str = "", extra_payload: Optional[dict] = None, timeout: int = 120):
        self._api_url = api_url.rstrip("/")
        self.__api_key = api_key
        self._model = model
        self._extra_payload = extra_payload or {}
        self._timeout = timeout

    def summarize(self, text: str, system_prompt: str) -> str:
        url = f"{self._api_url}/chat/completions"
        timeout = self._timeout if isinstance(self._timeout, tuple) else (5, self._timeout)
        headers: dict = {"Content-Type": "application/json"}
        if self.__api_key:
            headers["Authorization"] = f"Bearer {self.__api_key}"

        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text},
            ],
            "reasoning_effort": "none",
            **self._extra_payload,
        }

        response = requests.post(url, json=payload, headers=headers, timeout=timeout)
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"].strip()


class FallbackSummarizerBackend(SummarizerBackend):
    def __init__(
        self,
        primary: SummarizerBackend,
        build_fallback: Callable[[], SummarizerBackend],
        prepare: Optional[Callable[[], bool]] = None,
    ):
        self.__primary = primary
        self.__build_fallback = build_fallback
        self._prepare = prepare
        self.__fallback: Optional[SummarizerBackend] = None
        self.__primary_skipped_until = 0.0

    def summarize(self, text: str, system_prompt: str) -> str:
        if time.time() < self.__primary_skipped_until:
            log.info("Summarization API skipped after a recent failure - using the local model")
            return self.__summarize_locally(text, system_prompt)
        try:
            return self.__primary.summarize(text, system_prompt)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            reason = _short_reason(exc)
        if self._prepare and _attempt(self._prepare):
            try:
                return self.__primary.summarize(text, system_prompt)
            except Exception as exc:  # pylint: disable=broad-exception-caught
                reason = _short_reason(exc)
        self.__primary_skipped_until = time.time() + _PRIMARY_RETRY_AFTER
        log.warn(f"Summarization API unavailable ({reason}) - using the local model")
        return self.__summarize_locally(text, system_prompt)

    def __summarize_locally(self, text: str, system_prompt: str) -> str:
        if self.__fallback is None:
            self.__fallback = self.__build_fallback()
        return self.__fallback.summarize(text, system_prompt)


def _attempt(prepare: Callable[[], bool]) -> bool:
    try:
        return prepare()
    except Exception as exc:  # pylint: disable=broad-exception-caught
        log.warn(f"Could not prepare the summarization API ({_short_reason(exc)})")
        return False


def _short_reason(exc: Exception) -> str:
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        return f"HTTP {exc.response.status_code} {exc.response.reason}"
    if isinstance(exc, requests.ConnectionError):
        return "no connection"
    if isinstance(exc, requests.Timeout):
        return "timeout"
    return str(exc)[:120]


class GeminiSummarizerBackend(SummarizerBackend):
    def __init__(self, api_key: str, model: str = "gemini-3-flash-preview"):
        self.__api_key = api_key
        self._model = model

    def summarize(self, text: str, system_prompt: str) -> str:
        from google.genai import types  # pylint: disable=import-outside-toplevel

        config = types.GenerateContentConfig(system_instruction=system_prompt)
        response = gemini_generate(self.__api_key, self._model, text, config)
        return response.text.strip()


class Summarizer:
    __DEFAULT_PROMPT = "Summarize the following text concisely, preserving key information."

    def __init__(self) -> None:
        self._backend: Optional[SummarizerBackend] = None
        self._system_prompt = self.__DEFAULT_PROMPT

    def set_backend(self, backend: SummarizerBackend) -> None:
        self._backend = backend

    def set_system_prompt(self, prompt: str) -> None:
        self._system_prompt = prompt

    def summarize(self, text: str, system_prompt: str = "") -> str:
        if self._backend is None:
            raise RuntimeError("No summarizer backend configured. Call set_backend() first.")
        prompt = system_prompt if system_prompt else self._system_prompt
        return self._backend.summarize(text, prompt)
