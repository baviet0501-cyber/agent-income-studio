"""Zero-dependency LLM client (Gemini Free Tier / OpenAI-compatible / Offline) & Telegram alerts."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from .config import Settings

logger = logging.getLogger(__name__)

DEFAULT_MAX_OUTPUT_TOKENS = 2400


def _sanitize_error(msg: str, secrets: tuple[str, ...]) -> str:
    """Redact configured secrets (literal, full, mixed-case, or partial URL-encoded) before logging."""
    cleaned = msg
    for secret in secrets:
        if not secret:
            continue
        if urllib.parse.quote(secret, safe="") == secret:
            cleaned = cleaned.replace(secret, "[REDACTED]")
            continue
        atoms: list[str] = []
        for ch in secret:
            quoted = urllib.parse.quote(ch, safe="")
            if quoted != ch:
                pct_pattern = "".join(
                    f"%{''.join(f'[{c.lower()}{c.upper()}]' if c.isalpha() else c for c in part[1:])}"
                    if re.fullmatch(r"%[0-9A-F]{2}", part)
                    else re.escape(part)
                    for part in re.split(r"(%[0-9A-F]{2})", quoted)
                    if part
                )
                atoms.append(f"(?:{pct_pattern}|{re.escape(ch)})")
            else:
                atoms.append(re.escape(ch))
        cleaned = re.sub("".join(atoms), "[REDACTED]", cleaned)
    return cleaned


def extract_gemini_text(data: dict[str, Any]) -> str:
    """Extract only visible output text from a Gemini generateContent response.

    Filters out reasoning/thinking parts (`part.get("thought") is True`) emitted by
    thinking-capable Gemini models (e.g., Gemini 3 Flash / 2.5 Flash) so internal
    reasoning never leaks into user-facing copy.
    """
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object, got {type(data).__name__}")
    candidates = data.get("candidates")
    if not isinstance(candidates, list) or not candidates:
        feedback = data.get("promptFeedback")
        raise ValueError(f"Gemini returned no candidates (promptFeedback={feedback})")

    first = candidates[0] if isinstance(candidates[0], dict) else {}
    finish_reason = first.get("finishReason", "")
    content = first.get("content") or {}
    parts = content.get("parts") if isinstance(content, dict) else None
    if not isinstance(parts, list) or not parts:
        raise ValueError(
            f"Gemini candidate has no content parts (finishReason={finish_reason or 'UNKNOWN'})"
        )

    visible_chunks: list[str] = []
    saw_thought = False
    for part in parts:
        if not isinstance(part, dict):
            continue
        if part.get("thought") is True:
            saw_thought = True
            continue
        text = part.get("text")
        if isinstance(text, str) and text:
            visible_chunks.append(text)

    output = "".join(visible_chunks).strip()
    if not output:
        kind = "thought-only" if saw_thought else "empty"
        raise ValueError(
            f"Gemini returned {kind} response "
            f"(finishReason={finish_reason or 'UNKNOWN'}, parts={len(parts)})"
        )
    return output


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    used_fallback: bool = False
    error: str = ""


class LLMClient:
    """Calls Gemini Developer API (supports Free Tier) or OpenAI-compatible APIs.

    Falls back gracefully to offline mode if no API key is configured, if a call
    exceeds the per-run safety budget, or if an upstream request fails — logging
    structured sanitized diagnostics instead of swallowing failures silently.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.calls_this_run = 0
        self.last_error: str = ""

    def reset_run_budget(self) -> None:
        self.calls_this_run = 0

    def _secrets(self) -> tuple[str, ...]:
        return (self.settings.gemini_api_key, self.settings.openai_api_key)

    def generate(self, system_prompt: str, user_prompt: str, fallback_text: str) -> LLMResponse:
        self.last_error = ""
        provider = (self.settings.llm_provider or "offline").strip().lower()

        if provider == "offline":
            return LLMResponse(
                text=fallback_text,
                provider="offline",
                model="deterministic-template",
                used_fallback=True,
                error="",
            )

        if self.calls_this_run >= self.settings.max_llm_calls_per_run:
            return LLMResponse(
                text=fallback_text,
                provider=provider,
                model="budget-capped-fallback",
                used_fallback=True,
                error="",
            )

        if provider == "gemini" and not self.settings.gemini_api_key:
            self.last_error = "gemini API key missing"
            logger.warning("LLMClient %s missing API key; using deterministic fallback", provider)
            return LLMResponse(
                text=fallback_text,
                provider=provider,
                model="missing-key-fallback",
                used_fallback=True,
                error=self.last_error,
            )

        if provider == "openai" and not self.settings.openai_api_key:
            self.last_error = "openai API key missing"
            logger.warning("LLMClient %s missing API key; using deterministic fallback", provider)
            return LLMResponse(
                text=fallback_text,
                provider=provider,
                model="missing-key-fallback",
                used_fallback=True,
                error=self.last_error,
            )

        if provider not in {"gemini", "openai"}:
            self.last_error = f"Unsupported LLM provider: {provider}"
            logger.warning("LLMClient unsupported provider '%s'; using fallback", provider)
            return LLMResponse(
                text=fallback_text,
                provider=provider,
                model="unsupported-provider-fallback",
                used_fallback=True,
                error=self.last_error,
            )

        self.calls_this_run += 1
        active_model = (
            self.settings.gemini_model if provider == "gemini" else self.settings.openai_model
        )
        try:
            if provider == "gemini":
                text = self._call_gemini(system_prompt, user_prompt)
            else:
                text = self._call_openai(system_prompt, user_prompt)
            return LLMResponse(
                text=text,
                provider=provider,
                model=active_model,
                used_fallback=False,
                error="",
            )
        except (
            urllib.error.HTTPError,
            urllib.error.URLError,
            TimeoutError,
            OSError,
            KeyError,
            IndexError,
            TypeError,
            json.JSONDecodeError,
            ValueError,
            RecursionError,
        ) as exc:
            if isinstance(exc, urllib.error.HTTPError):
                detail = ""
                try:
                    raw_err = exc.read()
                    if isinstance(raw_err, bytes):
                        decoded = raw_err[:4096].decode("utf-8", errors="replace")
                        detail = _sanitize_error(decoded, self._secrets())[:300].strip()
                except Exception:
                    detail = _sanitize_error(str(exc.reason or ""), self._secrets())[:300].strip()
                fallback_reason = _sanitize_error(str(exc.reason or ""), self._secrets())[:300].strip()
                err_raw = f"HTTP {exc.code}: {detail or fallback_reason}"
            else:
                err_raw = f"{type(exc).__name__}: {exc}"
            err_msg = _sanitize_error(err_raw, self._secrets())
            self.last_error = err_msg
            logger.warning(
                "LLMClient %s (%s) failed; falling back to template: %s",
                provider,
                active_model,
                err_msg,
            )
            return LLMResponse(
                text=fallback_text,
                provider=provider,
                model="error-fallback",
                used_fallback=True,
                error=err_msg,
            )

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> str:
        model = urllib.parse.quote(self.settings.gemini_model, safe="")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": DEFAULT_MAX_OUTPUT_TOKENS,
            },
        }
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.settings.gemini_api_key,
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return extract_gemini_text(data)

    def _call_openai(self, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.settings.openai_base_url.rstrip('/')}/chat/completions"
        payload = {
            "model": self.settings.openai_model,
            "temperature": 0.4,
            "max_tokens": DEFAULT_MAX_OUTPUT_TOKENS,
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

        if not isinstance(data, dict):
            raise ValueError(f"Expected JSON object, got {type(data).__name__}")
        choices = data.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ValueError("OpenAI-compatible API returned no choices")
        first = choices[0] if isinstance(choices[0], dict) else {}
        message = first.get("message") if isinstance(first.get("message"), dict) else {}
        content = message.get("content")

        if isinstance(content, str):
            text = content.strip()
        elif isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if (
                    isinstance(item, dict)
                    and item.get("type") in {"text", "output_text"}
                    and isinstance(item.get("text"), str)
                ):
                    parts.append(item["text"])
            text = "".join(parts).strip()
        else:
            text = ""

        if not text:
            raise ValueError("OpenAI-compatible API returned empty content")
        return text


class TelegramNotifier:
    """Sends lightweight status updates to the owner's phone via Telegram Bot API."""

    def __init__(self, settings: Settings) -> None:
        self.token = settings.telegram_bot_token
        self.chat_id = settings.telegram_chat_id
        self.last_error: str = ""

    @property
    def enabled(self) -> bool:
        return bool(self.token and self.chat_id)

    def send(self, message: str) -> bool:
        self.last_error = ""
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
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
            err_msg = _sanitize_error(f"{type(exc).__name__}: {exc}", (self.token,))
            self.last_error = err_msg
            logger.warning("TelegramNotifier.send failed: %s", err_msg)
            return False
