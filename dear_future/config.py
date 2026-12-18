"""Which agent uses which model, and building the clients from .env.

API keys are read ONLY from environment variables (.env file loaded with
python-dotenv). Nothing secret is stored in the source code.
"""
from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

from .llm import GeminiClient, GroqClient, LLMClient, OfflineClient, OllamaClient

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROMPTS_DIR = PROJECT_ROOT / "prompts"
LOGS_DIR = PROJECT_ROOT / "logs"

load_dotenv(PROJECT_ROOT / ".env")

DEFAULT_MODELS = {
    "gemini": lambda: os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
    "groq": lambda: os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    "ollama": lambda: os.getenv("OLLAMA_MODEL", "llama3.2"),
}

# agent key -> default provider. Reasons are explained in the report.
AGENT_PROVIDERS = {
    "ceo": "gemini",          # planning + JSON + long synthesis
    "concierge": "groq",      # fast, warm first contact
    "archivist": "groq",      # short operational plans, low latency
    "vault": "groq",          # technical checklists
    "counsel": "gemini",      # careful legal reasoning
    "cfo": "gemini",          # explains numbers precisely
    "storyteller": "groq",    # creative writing, higher temperature
}

AGENT_TEMPERATURE = {"storyteller": 0.9, "concierge": 0.6}


def _provider_for(agent_key: str) -> str:
    # e.g. COUNSEL_PROVIDER=ollama in .env overrides the default
    return os.getenv(f"{agent_key.upper()}_PROVIDER", AGENT_PROVIDERS[agent_key]).lower()


def build_client(agent_key: str, force_offline: bool = False) -> LLMClient:
    provider = _provider_for(agent_key)
    model = DEFAULT_MODELS[provider]()
    temperature = AGENT_TEMPERATURE.get(agent_key, 0.4)
    if force_offline:
        return OfflineClient(stands_in_for=f"{provider}:{model}")
    if provider == "gemini":
        key = os.getenv("GEMINI_API_KEY")
        return GeminiClient(model, key, temperature) if key else OfflineClient(f"{provider}:{model}")
    if provider == "groq":
        key = os.getenv("GROQ_API_KEY")
        return GroqClient(model, key, temperature) if key else OfflineClient(f"{provider}:{model}")
    if provider == "ollama":
        return OllamaClient(model, os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
                            temperature=temperature)
    raise ValueError(f"Unknown provider '{provider}' for agent '{agent_key}'")
