"""Concrete model providers.

Google Gemini, Groq and Ollama all expose an OpenAI-compatible
``/chat/completions`` endpoint, so they share one parent class and only differ
in their base URL and name (inheritance). ``OfflineClient`` lets the company
run without any key (useful for testing); it is clearly marked in every log.
"""
from __future__ import annotations

import time

import requests

from .base import LLMClient, LLMError


class OpenAICompatibleClient(LLMClient):
    base_url: str = ""
    max_retries: int = 3

    def _complete(self, system_prompt: str, user_message: str) -> str:
        payload = {
            "model": self.model,
            "temperature": self._temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message},
            ],
        }
        url = f"{self.base_url.rstrip('/')}/chat/completions"
        last_error = "unknown error"
        for attempt in range(1, self.max_retries + 1):
            try:
                resp = requests.post(url, json=payload, headers=self._auth_headers(),
                                     timeout=self._timeout)
            except requests.RequestException as exc:
                last_error = f"network error: {exc.__class__.__name__}"
            else:
                if resp.status_code == 200:
                    try:
                        return resp.json()["choices"][0]["message"]["content"] or ""
                    except (KeyError, IndexError, ValueError) as exc:
                        raise LLMError(f"{self.provider}: unexpected response format") from exc
                if resp.status_code in (429, 500, 502, 503):  # rate limit / busy: retry
                    last_error = f"HTTP {resp.status_code}"
                else:
                    raise LLMError(f"{self.provider}: HTTP {resp.status_code} {resp.text[:200]}")
            time.sleep(2 * attempt)
        raise LLMError(f"{self.provider}: gave up after {self.max_retries} tries ({last_error})")


class GeminiClient(OpenAICompatibleClient):
    provider_name = "gemini"
    base_url = "https://generativelanguage.googleapis.com/v1beta/openai"


class GroqClient(OpenAICompatibleClient):
    provider_name = "groq"
    base_url = "https://api.groq.com/openai/v1"


class OllamaClient(OpenAICompatibleClient):
    """Local models, no key needed (e.g. `ollama pull llama3.2`)."""
    provider_name = "ollama"

    def __init__(self, model: str, base_url: str = "http://localhost:11434/v1", **kw) -> None:
        super().__init__(model, api_key=None, **kw)
        self.base_url = base_url


class OfflineClient(LLMClient):
    """Stand-in used when no API key is configured or --offline is given.

    It does not generate text itself: agents notice ``is_live == False`` and
    use their own rule-based draft instead. The intended real model is kept so
    the log shows which model *would* have answered.
    """
    provider_name = "offline"

    def __init__(self, stands_in_for: str) -> None:
        super().__init__(model=f"simulated[{stands_in_for}]")

    @property
    def is_live(self) -> bool:
        return False

    def _complete(self, system_prompt: str, user_message: str) -> str:
        raise LLMError("OfflineClient cannot generate text")
