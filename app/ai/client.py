"""HTTP client for OpenAI-compatible chat completion APIs."""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import DEFAULT_BASE_URL, DEFAULT_MODEL
from app.core.errors import (
    AIAuthError,
    AIConfigError,
    AIError,
    AIInvalidJSONError,
    AINetworkError,
    AIRateLimitError,
    AIResponseError,
    AITimeoutError,
    Cancelled,
)

logger = logging.getLogger("quizai.ai")

RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3


@dataclass(frozen=True)
class AIConfig:
    api_key: str
    model: str = DEFAULT_MODEL
    base_url: str = DEFAULT_BASE_URL
    timeout: float = 90.0
    provider_name: str = "The AI provider"
    allow_empty_key: bool = False
    supports_json_mode: bool = True


def parse_json_object(content: str) -> dict[str, Any]:
    """Extract a JSON object from model output, tolerating code fences."""
    text = (content or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1] if "\n" in text else text
        if text.rstrip().endswith("```"):
            text = text.rstrip()[:-3]
        text = text.strip()
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise AIInvalidJSONError(
                "The AI response was not valid JSON. Try generating again."
            ) from None
        try:
            parsed = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            raise AIInvalidJSONError(
                "The AI response was not valid JSON. Try generating again."
            ) from None
    if not isinstance(parsed, dict):
        raise AIInvalidJSONError("The AI response was not a JSON object.")
    return parsed


class OpenAIClient:
    def __init__(
        self,
        config: AIConfig,
        *,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
        cancel_check: Callable[[], bool] | None = None,
    ) -> None:
        api_key = (config.api_key or "").strip()
        if not api_key and not config.allow_empty_key:
            raise AIConfigError(
                f"No API key configured for {config.provider_name}. Add one in Settings."
            )
        base_url = (config.base_url or "").strip()
        if not base_url:
            raise AIConfigError(
                f"No API base URL configured for {config.provider_name}."
            )
        if not base_url.startswith(("http://", "https://")):
            raise AIConfigError("The API base URL must start with http:// or https://.")
        if not base_url.endswith("/"):
            base_url += "/"

        self.config = AIConfig(
            api_key=api_key,
            model=config.model or DEFAULT_MODEL,
            base_url=base_url.rstrip("/"),
            timeout=config.timeout,
            provider_name=config.provider_name,
            allow_empty_key=config.allow_empty_key,
            supports_json_mode=config.supports_json_mode,
        )
        self._sleep = sleep
        self._cancel_check = cancel_check or (lambda: False)

        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        self._http = httpx.Client(
            base_url=base_url,
            headers=headers,
            timeout=httpx.Timeout(config.timeout, connect=15.0),
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> OpenAIClient:
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    # ------------------------------------------------------------------ API

    def create_json(self, system: str, user: str) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.config.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if self.config.supports_json_mode:
            payload["response_format"] = {"type": "json_object"}

        try:
            data = self._request("POST", "chat/completions", json=payload)
        except AIResponseError as exc:
            # Some compatible providers reject response_format outright. The
            # prompt already asks for JSON, so retry once without it.
            if (
                not self.config.supports_json_mode
                or "response_format" not in str(exc).lower()
                or "response_format" not in payload
            ):
                raise
            logger.info(
                "Provider %s rejected response_format; retrying without it",
                self.config.provider_name,
            )
            payload.pop("response_format", None)
            data = self._request("POST", "chat/completions", json=payload)

        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise AIResponseError(
                "The AI provider returned an unexpected response shape."
            ) from None
        if not isinstance(content, str) or not content.strip():
            raise AIResponseError("The AI returned an empty response. Try again.")
        logger.info(
            "Completion received (provider=%s, model=%s, prompt_tokens=%s, completion_tokens=%s)",
            self.config.provider_name,
            self.config.model,
            (data.get("usage") or {}).get("prompt_tokens"),
            (data.get("usage") or {}).get("completion_tokens"),
        )
        return parse_json_object(content)

    def list_models(self) -> list[str]:
        data = self._request("GET", "models")
        items = data.get("data")
        if not isinstance(items, list):
            raise AIResponseError(
                f"{self.config.provider_name} did not return a model list."
            )
        model_ids = {
            str(item.get("id")).strip()
            for item in items
            if isinstance(item, dict) and item.get("id")
        }
        return sorted(model_ids, key=str.lower)

    def test_connection(self) -> str:
        try:
            data = self._request("GET", "models")
        except AIError as exc:
            if exc.status_code == 404:
                return (
                    f"Connected to {self.config.provider_name}. "
                    "This endpoint does not list models; try generating a quiz."
                )
            raise
        models = data.get("data")
        if isinstance(models, list):
            return (
                f"Connected to {self.config.provider_name}. "
                f"{len(models)} models available."
            )
        return f"Connected to {self.config.provider_name}."

    # ------------------------------------------------------------------ chat

    def chat_completion(self, messages: list[dict[str, Any]]) -> str:
        """Non-streaming completion used for chat and as a streaming fallback."""
        data = self._request(
            "POST",
            "chat/completions",
            json={"model": self.config.model, "messages": messages},
        )
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError):
            raise AIResponseError(
                "The AI provider returned an unexpected response shape."
            ) from None
        if not isinstance(content, str) or not content.strip():
            raise AIResponseError("The AI returned an empty response. Try again.")
        return content

    def stream_chat(
        self,
        messages: list[dict[str, Any]],
        on_delta: Callable[[str], None],
        cancel_check: Callable[[], bool] | None = None,
    ) -> str:
        """Stream a chat completion, calling ``on_delta`` for each text chunk.

        Falls back to one non-streaming request if the provider rejects
        streaming or returns no chunks at all.
        """
        if cancel_check and cancel_check():
            return ""

        emitted = False

        def handle(piece: str) -> None:
            nonlocal emitted
            if piece:
                emitted = True
                on_delta(piece)

        try:
            content = self._stream_once(messages, handle, cancel_check)
        except AIResponseError as exc:
            if emitted or "stream" not in str(exc).lower():
                raise
            logger.info(
                "Provider %s rejected streaming; retrying without it",
                self.config.provider_name,
            )
            content = self.chat_completion(messages)
            if content:
                on_delta(content)
            return content

        if not content and not (cancel_check and cancel_check()):
            content = self.chat_completion(messages)
            if content:
                on_delta(content)
        return content

    def _stream_once(
        self,
        messages: list[dict[str, Any]],
        on_delta: Callable[[str], None],
        cancel_check: Callable[[], bool] | None,
    ) -> str:
        payload = {
            "model": self.config.model,
            "messages": messages,
            "stream": True,
        }
        parts: list[str] = []
        try:
            with self._http.stream("POST", "chat/completions", json=payload) as response:
                if response.status_code >= 400:
                    response.read()
                    raise self._error_for(response)

                for line in response.iter_lines():
                    if cancel_check and cancel_check():
                        break
                    if not line:
                        continue
                    text = line.strip()
                    if not text.startswith("data:"):
                        continue
                    data = text[5:].strip()
                    if not data:
                        continue
                    if data == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data)
                    except ValueError:
                        continue
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    piece = (choices[0].get("delta") or {}).get("content")
                    if isinstance(piece, str) and piece:
                        parts.append(piece)
                        on_delta(piece)
        except httpx.TimeoutException:
            raise AITimeoutError(
                f"{self.config.provider_name} did not respond in time. Try again.",
            ) from None
        except httpx.TransportError:
            raise AINetworkError(
                f"Could not reach {self.config.provider_name}. "
                "Check your internet connection and the API base URL.",
            ) from None
        return "".join(parts)

    # ------------------------------------------------------------- internals

    def _request(self, method: str, path: str, **kwargs) -> dict[str, Any]:
        last_error: Exception | None = None
        for attempt in range(MAX_ATTEMPTS):
            if self._cancel_check():
                raise Cancelled("Generation cancelled.")
            try:
                response = self._http.request(method, path, **kwargs)
            except httpx.TimeoutException:
                last_error = AITimeoutError(
                    f"{self.config.provider_name} did not respond in time. "
                    "Check your connection and try again."
                )
            except httpx.TransportError:
                last_error = AINetworkError(
                    f"Could not reach {self.config.provider_name}. "
                    "Check your internet connection and the API base URL."
                )
            else:
                if response.status_code < 400:
                    try:
                        return response.json()
                    except ValueError:
                        raise AIResponseError(
                            "The AI provider returned a response that is not JSON."
                        ) from None
                last_error = self._error_for(response)
                if (
                    not isinstance(last_error, AIRateLimitError)
                    and response.status_code not in RETRYABLE_STATUS
                ):
                    raise last_error

            if attempt < MAX_ATTEMPTS - 1:
                delay = 1.5 * (2**attempt)
                logger.info("Retrying AI request in %.1fs after: %s", delay, last_error)
                self._sleep(delay)

        assert last_error is not None
        raise last_error

    def _error_for(self, response: httpx.Response) -> AIError:
        status = response.status_code
        detail = _provider_message(response)
        name = self.config.provider_name
        if status in (401, 403):
            return AIAuthError(
                f"The {name} API key was rejected. Open Settings and check the key.",
                status,
            )
        if status == 429:
            return AIRateLimitError(
                f"{name} is rate limited or out of quota. "
                "Wait a moment and try again, or check your provider plan.",
                status,
            )
        if status == 404:
            return AIResponseError(
                f"The endpoint or model was not found at {name}. "
                "Check the model name and base URL in Settings.",
                status,
            )
        if status >= 500:
            return AINetworkError(
                f"{name} is temporarily unavailable. Try again in a moment.",
                status,
            )
        if 400 <= status < 500:
            return AIResponseError(
                detail or f"{name} rejected the request (HTTP {status}).", status
            )
        return AIError(detail or f"{name} returned HTTP {status}.", status)


def _provider_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
        if isinstance(payload, dict):
            error = payload.get("error")
            if isinstance(error, dict):
                message = str(error.get("message") or "").strip()
            else:
                message = str(error or "").strip()
            if message:
                return message[:400]
    except ValueError:
        pass
    text = (response.text or "").strip()
    return text[:300] if text else ""
