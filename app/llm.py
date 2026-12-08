"""Thin, provider-agnostic LLM client (plain HTTP via `requests`)."""
import os
import time
from typing import Protocol

import requests

TIMEOUT = 25  # seconds per request, so a slow server can't hang the app
RETRY_STATUSES = {429, 500, 502, 503, 504}  # temporary server-side problems
MAX_RETRIES = 2


def post_with_retry(url, **kwargs):
    """POST with retries (waits 2s, then 4s) on temporary errors.

    Worst case is about 3 x TIMEOUT + 6s, so the app always answers or errors in
    well under two minutes instead of spinning forever.
    """
    kwargs.setdefault("timeout", TIMEOUT)
    for attempt in range(MAX_RETRIES + 1):
        try:
            r = requests.post(url, **kwargs)
        except requests.Timeout as e:
            if attempt == MAX_RETRIES:
                raise LLMError("The AI service timed out. Please try again in a minute.") from e
            time.sleep(2 ** (attempt + 1))
            continue
        except requests.ConnectionError as e:
            raise LLMError("Could not reach the AI service. Check your internet connection.") from e
        if r.status_code not in RETRY_STATUSES or attempt == MAX_RETRIES:
            return r
        time.sleep(2 ** (attempt + 1))
    return r


class LLM(Protocol):
    def complete(self, system: str, prompt: str) -> str: ...


class LLMError(RuntimeError):
    pass


class GeminiLLM:
    def __init__(self):
        self.key = os.getenv("GEMINI_API_KEY", "")
        self.model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

    def complete(self, system: str, prompt: str) -> str:
        if not self.key:
            raise LLMError("GEMINI_API_KEY is not set.")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0},
        }
        r = post_with_retry(url, json=body, headers={"x-goog-api-key": self.key}, timeout=TIMEOUT)
        if r.status_code != 200:
            raise LLMError(f"Gemini error {r.status_code}: {r.text[:200]}")
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]


class AnthropicLLM:
    def __init__(self):
        self.key = os.getenv("ANTHROPIC_API_KEY", "")
        self.model = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")

    def complete(self, system: str, prompt: str) -> str:
        if not self.key:
            raise LLMError("ANTHROPIC_API_KEY is not set.")
        r = post_with_retry(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": self.key, "anthropic-version": "2023-06-01"},
            json={
                "model": self.model,
                "max_tokens": 1000,
                "temperature": 0,
                "system": system,
                "messages": [{"role": "user", "content": prompt}],
            },
            timeout=TIMEOUT,
        )
        if r.status_code != 200:
            raise LLMError(f"Anthropic error {r.status_code}: {r.text[:200]}")
        return r.json()["content"][0]["text"]


class OllamaLLM:
    def __init__(self):
        self.host = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.model = os.getenv("OLLAMA_MODEL", "llama3.2")

    def complete(self, system: str, prompt: str) -> str:
        try:
            r = post_with_retry(
                f"{self.host}/api/chat",
                json={
                    "model": self.model,
                    "stream": False,
                    "options": {"temperature": 0},
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=120,
            )
        except requests.ConnectionError as e:
            raise LLMError("Cannot reach Ollama. Is it running (`ollama serve`)?") from e
        if r.status_code != 200:
            raise LLMError(f"Ollama error {r.status_code}: {r.text[:200]}")
        return r.json()["message"]["content"]


def get_llm() -> LLM:
    provider = os.getenv("LLM_PROVIDER", "gemini").lower()
    providers = {"gemini": GeminiLLM, "anthropic": AnthropicLLM, "ollama": OllamaLLM}
    if provider not in providers:
        raise LLMError(f"Unknown LLM_PROVIDER '{provider}'. Use: {', '.join(providers)}")
    return providers[provider]()
