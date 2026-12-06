"""Structured output models for the AI provider."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict


class AIQuestion(BaseModel):
    """Loose shape: providers phrase fields differently, so normalise later."""

    model_config = ConfigDict(extra="ignore")

    type: str | None = None
    prompt: str | None = None
    question: str | None = None
    options: list[Any] | None = None
    choices: list[Any] | None = None
    correct_index: int | None = None
    correct_answer: Any | None = None
    answer: Any | None = None
    explanation: str | None = None
    difficulty: str | None = None


class AIQuiz(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str | None = None
    description: str | None = None
    questions: list[AIQuestion] = []
