"""Abstract language-model client.

Every provider (Gemini, Groq, Ollama, offline simulator) is a subclass of
``LLMClient``. Agents only depend on this abstract interface, so a provider
can be swapped without touching agent code (Strategy pattern).

Course links: Week 1 "The role stays stable. The model may change." and
MaviFerry style #10 Hexagonal: LLMClient is the port, each provider is an
adapter, and OfflineClient is the fake adapter used for tests.
"""
from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass


class LLMError(RuntimeError):
    """Raised when a provider call fails (network, quota, bad key ...)."""


@dataclass(frozen=True)
class LLMResult:
    text: str
    provider: str
    model: str
    latency_s: float


class LLMClient(ABC):
    """Base class for all model providers."""

    provider_name: str = "abstract"

    def __init__(self, model: str, api_key: str | None = None,
                 temperature: float = 0.4, timeout: int = 90) -> None:
        self._model = model
        self.__api_key = api_key          # private: never printed or logged
        self._temperature = temperature
        self._timeout = timeout

    # ---- read-only public view ------------------------------------------
    @property
    def model(self) -> str:
        return self._model

    @property
    def provider(self) -> str:
        return self.provider_name

    @property
    def is_live(self) -> bool:
        """True if this client really calls a language model."""
        return True

    @property
    def label(self) -> str:
        return f"{self.provider}:{self.model}"

    # ---- protected helpers for subclasses --------------------------------
    def _auth_headers(self) -> dict:
        """Subclasses get headers, never the raw key itself."""
        return {"Authorization": f"Bearer {self.__api_key}"} if self.__api_key else {}

    def _has_key(self) -> bool:
        return bool(self.__api_key)

    # ---- public API --------------------------------------------------------
    def chat(self, system_prompt: str, user_message: str) -> LLMResult:
        start = time.perf_counter()
        text = self._complete(system_prompt, user_message)
        return LLMResult(text=text.strip(), provider=self.provider, model=self.model,
                         latency_s=round(time.perf_counter() - start, 2))

    @abstractmethod
    def _complete(self, system_prompt: str, user_message: str) -> str:
        """Provider-specific call. Must return plain text or raise LLMError."""

    def __repr__(self) -> str:  # the key is masked on purpose
        key = "***" if self._has_key() else "none"
        return f"{type(self).__name__}(model={self._model!r}, key={key})"
