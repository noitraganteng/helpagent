"""Streaming chat client behaviour."""

from __future__ import annotations

import json

import httpx
import pytest

from app.ai.client import AIConfig, OpenAIClient
from app.core.errors import AINetworkError

CONFIG = AIConfig(
    api_key="sk-test",
    model="gpt-test",
    base_url="https://api.test/v1",
    provider_name="Test provider",
)


def sse(*pieces: str) -> bytes:
    lines = []
    for piece in pieces:
        payload = {"choices": [{"delta": {"content": piece}}]}
        lines.append(f"data: {json.dumps(payload)}\n\n")
    lines.append("data: [DONE]\n\n")
    return "".join(lines).encode()


def make_client(handler, **kwargs) -> OpenAIClient:
    return OpenAIClient(
        CONFIG,
        transport=httpx.MockTransport(handler),
        sleep=lambda _: None,
        **kwargs,
    )


def test_stream_chat_emits_chunks():
    def handler(request):
        body = json.loads(request.content)
        assert body["stream"] is True
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=sse("Hel", "lo", " there"),
        )

    received: list[str] = []
    with make_client(handler) as api:
        text = api.stream_chat([{"role": "user", "content": "hi"}], received.append)
    assert received == ["Hel", "lo", " there"]
    assert text == "Hello there"


def test_stream_chat_stops_when_cancelled():
    def handler(_request):
        return httpx.Response(
            200,
            headers={"content-type": "text/event-stream"},
            content=sse("one", "two", "three", "four"),
        )

    received: list[str] = []
    state = {"cancel": False}

    def on_delta(piece: str) -> None:
        received.append(piece)
        state["cancel"] = True

    with make_client(handler) as api:
        text = api.stream_chat(
            [{"role": "user", "content": "hi"}],
            on_delta,
            cancel_check=lambda: state["cancel"],
        )
    assert received == ["one"]
    assert text == "one"


def test_stream_chat_can_be_cancelled_before_starting():
    calls = {"n": 0}

    def handler(_request):
        calls["n"] += 1
        return httpx.Response(200, content=sse("x"))

    with make_client(handler) as api:
        assert api.stream_chat([{"role": "user", "content": "hi"}], lambda _: None, lambda: True) == ""
    assert calls["n"] == 0


def test_stream_chat_falls_back_when_streaming_is_rejected():
    bodies: list[dict] = []

    def handler(request):
        body = json.loads(request.content)
        bodies.append(body)
        if body.get("stream"):
            return httpx.Response(
                400, json={"error": {"message": "streaming is not supported"}}
            )
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "Fallback answer"}}]}
        )

    received: list[str] = []
    with make_client(handler) as api:
        text = api.stream_chat([{"role": "user", "content": "hi"}], received.append)
    assert text == "Fallback answer"
    assert received == ["Fallback answer"]
    assert len(bodies) == 2
    assert "stream" not in bodies[1]


def test_stream_chat_falls_back_on_an_empty_stream():
    def handler(request):
        body = json.loads(request.content)
        if body.get("stream"):
            return httpx.Response(200, content=b"data: [DONE]\n\n")
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "Non-stream answer"}}]}
        )

    received: list[str] = []
    with make_client(handler) as api:
        text = api.stream_chat([{"role": "user", "content": "hi"}], received.append)
    assert text == "Non-stream answer"
    assert received == ["Non-stream answer"]


def test_stream_error_is_mapped():
    def handler(_request):
        return httpx.Response(503, text="unavailable")

    with make_client(handler) as api, pytest.raises(AINetworkError):
        api.stream_chat([{"role": "user", "content": "hi"}], lambda _: None)
