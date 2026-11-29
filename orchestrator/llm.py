"""Zero-dependency LLM client (Gemini Free Tier / OpenAI-compatible / Offline) & Telegram alerts."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from .config import Settings


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    used_fallback: bool = False


class LLMClient:
    """Calls Gemini Developer API (supports Free Tier) or OpenAI-compatible APIs.

    Falls back gracefully to offline mode if no API key is configured or if a call
    exceeds the per-run safety budget.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.calls_this_run = 0

    def reset_run_budget(self) -> None:
        self.calls_this_run = 0

    def generate(self, system_prompt: str, user_prompt: str, fallback_text: str) -> LLMResponse:
        if self.settings.llm_provider == "offline":
            return LLMResponse(
                text=fallback_text,
                provider="offline",
                model="deterministic-template",
                used_fallback=True,
            )

        if self.calls_this_run >= self.settings.max_llm_calls_per_run:
            return LLMResponse(
                text=fallback_text,
                provider=self.settings.llm_provider,
                model="budget-capped-fallback",
                used_fallback=True,
            )

        self.calls_this_run += 1
        try:
            if self.settings.llm_provider == "gemini" and self.settings.gemini_api_key:
                text = self._call_gemini(system_prompt, user_prompt)
                return LLMResponse(
                    text=text,
                    provider="gemini",
                    model=self.settings.gemini_model,
                    used_fallback=False,
                )
            if self.settings.llm_provider == "openai" and self.settings.openai_api_key:
                text = self._call_openai(system_prompt, user_prompt)
                return LLMResponse(
                    text=text,
                    provider="openai",
                    model=self.settings.openai_model,
                    used_fallback=False,
                )
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError, ValueError):
            pass

        return LLMResponse(
            text=fallback_text,
            provider=self.settings.llm_provider,
            model="error-fallback",
            used_fallback=True,
        )

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> str:
        model = urllib.parse.quote(self.settings.gemini_model, safe="")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            f"?key={urllib.parse.quote(self.settings.gemini_api_key, safe='')}"
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.4, "maxOutputTokens": 1200},
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        parts = data["candidates"][0]["content"]["parts"]
        return "".join(p.get("text", "") for p in parts).strip()

    def _call_openai(self, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.settings.openai_base_url.rstrip('/')}/chat/completions"
        payload = {
            "model": self.settings.openai_model,
            "temperature": 0.4,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.settings.openai_api_key}",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"].strip()


class TelegramNotifier:
    """Sends lightweight status updates to the owner's phone via Telegram Bot API."""

    def __init__(self, settings: Settings) -> None:
        self.token = settings.telegram_bot_token
        self.chat_id = settings.telegram_chat_id

    @property
    def enabled(self) -> bool:
        return bool(self.token and self.chat_id)

    def send(self, message: str) -> bool:
        if not self.enabled:
            return False
        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": message[:3900],
            "disable_web_page_preview": True,
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.status == 200
        except (urllib.error.URLError, TimeoutError):
            return False
