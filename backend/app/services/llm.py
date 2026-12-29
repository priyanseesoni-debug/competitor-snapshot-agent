"""Configurable LLM provider layer (Gemini free tier + optional local Ollama).

Uses plain HTTPS requests so tool calling, token usage metadata, error handling,
and cost tracking remain transparent with zero agent-framework dependencies.
"""

from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Protocol

import requests

from app.core.config import settings

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
DEFAULT_LLM_TIMEOUT_SECONDS = 30

# Free-tier / local models have $0.00 estimated API charge.
# Add paid rates here only if a user intentionally switches to a billed plan.
FREE_TIER_MODELS = {
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-flash-latest",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
    "gemini-2.0-flash-lite",
    "gemini-1.5-flash",
}


def estimate_cost(model_used: str | None, input_tokens: int, output_tokens: int, provider: str) -> Decimal:
    """Return estimated API charge in USD.

    Reports $0.000000 for local Ollama and Google AI Studio free-tier models
    without inventing pricing figures.
    """
    _ = (input_tokens, output_tokens)
    if provider.lower() == "ollama":
        return Decimal("0.000000")
    if model_used and model_used.lower() in FREE_TIER_MODELS:
        return Decimal("0.000000")
    return Decimal("0.000000")


@dataclass
class ToolCall:
    name: str
    args: dict[str, Any]
    call_id: str = field(default_factory=lambda: f"call_{uuid.uuid4().hex[:8]}")


@dataclass
class LLMResponse:
    text: str | None = None
    tool_calls: list[ToolCall] = field(default_factory=list)
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    model_used: str = ""
    estimated_cost: Decimal = Decimal("0.000000")
    raw_assistant_content: dict[str, Any] | None = None
    error: str | None = None
    status_code: int | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


class LLMClient(Protocol):
    model_name: str
    provider_name: str

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        temperature: float = 0.1,
    ) -> LLMResponse: ...


def _to_gemini_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Convert standard lowercase JSON Schema types to Gemini REST uppercase types."""
    converted: dict[str, Any] = {}
    for key, value in schema.items():
        if key == "type" and isinstance(value, str):
            converted[key] = value.upper()
        elif key == "properties" and isinstance(value, dict):
            converted[key] = {k: _to_gemini_schema(v) for k, v in value.items()}
        elif key == "items" and isinstance(value, dict):
            converted[key] = _to_gemini_schema(value)
        else:
            converted[key] = value
    return converted


def _messages_to_gemini_contents(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Translate provider-neutral conversation messages to Gemini `contents`."""
    contents: list[dict[str, Any]] = []
    for msg in messages:
        role = msg["role"]
        if role == "user":
            contents.append({"role": "user", "parts": [{"text": msg["content"]}]})
        elif role == "assistant":
            if msg.get("raw_gemini_content"):
                contents.append(msg["raw_gemini_content"])
            else:
                parts: list[dict[str, Any]] = []
                if msg.get("content"):
                    parts.append({"text": msg["content"]})
                for tc in msg.get("tool_calls", []):
                    parts.append({"functionCall": {"name": tc["name"], "args": tc["args"]}})
                if parts:
                    contents.append({"role": "model", "parts": parts})
        elif role == "tool":
            # Gemini expects tool outputs in a `user` turn as `functionResponse`
            response_payload = msg["content"]
            if not isinstance(response_payload, dict):
                response_payload = {"result": response_payload}
            contents.append(
                {
                    "role": "user",
                    "parts": [
                        {
                            "functionResponse": {
                                "name": msg["name"],
                                "response": response_payload,
                            }
                        }
                    ],
                }
            )
    return contents


class GeminiClient:
    """Google AI Studio Gemini REST client with native function calling."""

    provider_name = "gemini"

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self.api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()
        self.model_name = (model if model is not None else settings.gemini_model).strip()

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        temperature: float = 0.1,
    ) -> LLMResponse:
        if not self.api_key:
            return LLMResponse(
                model_used=self.model_name,
                error="GEMINI_API_KEY is not configured in backend/.env.",
            )

        url = f"{GEMINI_API_BASE}/{self.model_name}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.api_key,  # Keep key in header, never in URL logs
        }

        payload: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": _messages_to_gemini_contents(messages),
            "generationConfig": {"temperature": temperature},
        }
        if tools:
            declarations = [
                {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": _to_gemini_schema(t["parameters"]),
                }
                for t in tools
            ]
            payload["tools"] = [{"functionDeclarations": declarations}]

        # Retry once on transient Gemini server errors (500/502/503/504) or timeout.
        # Never retry auth (401/403), bad request (400/404), or quota/rate-limit (429).
        max_attempts = 2
        response = None
        for attempt in range(1, max_attempts + 1):
            try:
                response = requests.post(
                    url,
                    headers=headers,
                    json=payload,
                    timeout=DEFAULT_LLM_TIMEOUT_SECONDS,
                )
            except requests.Timeout:
                if attempt < max_attempts:
                    time.sleep(1.5)
                    continue
                return LLMResponse(model_used=self.model_name, error="Gemini API request timed out.")
            except requests.RequestException as exc:
                if attempt < max_attempts:
                    time.sleep(1.5)
                    continue
                return LLMResponse(
                    model_used=self.model_name,
                    error=f"Network error contacting Gemini API ({type(exc).__name__}).",
                )

            if response.status_code in {500, 502, 503, 504} and attempt < max_attempts:
                time.sleep(1.5)
                continue
            break

        assert response is not None

        if response.status_code in {401, 403}:
            return LLMResponse(
                model_used=self.model_name,
                status_code=response.status_code,
                error="Gemini API authentication failed. Check GEMINI_API_KEY in backend/.env.",
            )
        if response.status_code == 429:
            return LLMResponse(
                model_used=self.model_name,
                status_code=429,
                error="Gemini free-tier rate limit or quota reached (HTTP 429).",
            )
        if response.status_code >= 400:
            return LLMResponse(
                model_used=self.model_name,
                status_code=response.status_code,
                error=f"Gemini API returned HTTP {response.status_code} for model '{self.model_name}'.",
            )

        try:
            data = response.json()
        except ValueError:
            return LLMResponse(
                model_used=self.model_name,
                status_code=response.status_code,
                error="Gemini API returned invalid JSON.",
            )

        usage = data.get("usageMetadata") or {}
        input_tokens = int(usage.get("promptTokenCount") or 0)
        output_tokens = int(usage.get("candidatesTokenCount") or 0)
        total_tokens = int(usage.get("totalTokenCount") or (input_tokens + output_tokens))

        candidates = data.get("candidates") or []
        if not candidates:
            return LLMResponse(
                model_used=self.model_name,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=total_tokens,
                estimated_cost=estimate_cost(self.model_name, input_tokens, output_tokens, self.provider_name),
                error="Gemini API returned no candidates.",
            )

        content = candidates[0].get("content") or {}
        parts = content.get("parts") or []
        text_parts: list[str] = []
        tool_calls: list[ToolCall] = []

        for part in parts:
            if "text" in part and part["text"]:
                text_parts.append(str(part["text"]))
            if "functionCall" in part:
                fc = part["functionCall"]
                args = fc.get("args") or {}
                if isinstance(args, str):
                    try:
                        args = json.loads(args)
                    except ValueError:
                        args = {}
                tool_calls.append(ToolCall(name=str(fc.get("name") or ""), args=args))

        return LLMResponse(
            text="\n".join(text_parts).strip() or None,
            tool_calls=tool_calls,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            model_used=self.model_name,
            estimated_cost=estimate_cost(self.model_name, input_tokens, output_tokens, self.provider_name),
            raw_assistant_content=content,
        )


def _messages_to_ollama_messages(system_prompt: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ollama_msgs: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    for msg in messages:
        role = msg["role"]
        if role == "user":
            ollama_msgs.append({"role": "user", "content": msg["content"]})
        elif role == "assistant":
            entry: dict[str, Any] = {"role": "assistant", "content": msg.get("content") or ""}
            if msg.get("tool_calls"):
                entry["tool_calls"] = [
                    {"function": {"name": tc["name"], "arguments": tc["args"]}}
                    for tc in msg["tool_calls"]
                ]
            ollama_msgs.append(entry)
        elif role == "tool":
            payload = msg["content"]
            content_str = json.dumps(payload) if isinstance(payload, (dict, list)) else str(payload)
            ollama_msgs.append({"role": "tool", "content": content_str})
    return ollama_msgs


class OllamaClient:
    """Optional local Ollama REST client with native tool calling."""

    provider_name = "ollama"

    def __init__(self, base_url: str | None = None, model: str | None = None) -> None:
        self.base_url = (base_url if base_url is not None else settings.ollama_base_url).rstrip("/")
        self.model_name = (model if model is not None else settings.ollama_model).strip()

    def generate(
        self,
        *,
        system_prompt: str,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]],
        temperature: float = 0.1,
    ) -> LLMResponse:
        ollama_tools = [
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in tools
        ]
        payload = {
            "model": self.model_name,
            "messages": _messages_to_ollama_messages(system_prompt, messages),
            "tools": ollama_tools,
            "stream": False,
            "options": {"temperature": temperature},
        }
        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=60,
            )
        except requests.RequestException:
            return LLMResponse(
                model_used=self.model_name,
                error=f"Could not connect to local Ollama at {self.base_url}. Is Ollama running?",
            )

        if response.status_code >= 400:
            return LLMResponse(
                model_used=self.model_name,
                status_code=response.status_code,
                error=f"Ollama returned HTTP {response.status_code} for model '{self.model_name}'.",
            )

        try:
            data = response.json()
        except ValueError:
            return LLMResponse(model_used=self.model_name, error="Ollama returned invalid JSON.")

        input_tokens = int(data.get("prompt_eval_count") or 0)
        output_tokens = int(data.get("eval_count") or 0)
        total_tokens = input_tokens + output_tokens
        message = data.get("message") or {}

        tool_calls: list[ToolCall] = []
        for tc in message.get("tool_calls") or []:
            fn = tc.get("function") or {}
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except ValueError:
                    args = {}
            tool_calls.append(ToolCall(name=str(fn.get("name") or ""), args=args))

        return LLMResponse(
            text=(message.get("content") or "").strip() or None,
            tool_calls=tool_calls,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=total_tokens,
            model_used=self.model_name,
            estimated_cost=Decimal("0.000000"),
        )


def get_llm_client(provider: str | None = None) -> LLMClient:
    """Factory returning the configured LLM client (defaults to settings.llm_provider)."""
    selected = (provider or settings.llm_provider).strip().lower()
    if selected == "ollama":
        return OllamaClient()
    if selected == "gemini":
        return GeminiClient()
    raise ValueError(f"Unsupported LLM_PROVIDER: {selected!r}. Use 'gemini' or 'ollama'.")
