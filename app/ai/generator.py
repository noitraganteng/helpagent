"""Quiz generation service: prompt, request, repair, validate."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from app.ai.client import OpenAIClient
from app.ai.prompts import PROMPT_VERSION, SYSTEM_PROMPT, build_user_prompt
from app.ai.validator import parse_generated_quiz
from app.core.config import DIFFICULTIES, QUESTION_TYPES
from app.core.errors import (
    AIInvalidJSONError,
    AIResponseError,
    ValidationError,
)
from app.quiz.schemas import QuizDraft

logger = logging.getLogger("quizai.generator")

MAX_QUESTIONS = 30
MIN_QUESTIONS = 1


@dataclass(frozen=True)
class GenerationRequest:
    topic: str = ""
    count: int = 8
    difficulty: str = "medium"
    types: tuple[str, ...] = ("mcq", "true_false")
    instructions: str = ""

    def normalised(self) -> GenerationRequest:
        topic = " ".join(self.topic.split())
        if len(topic) < 3:
            raise ValidationError("Enter a topic, prompt, or learning objective first.")
        if len(topic) > 600:
            raise ValidationError("The topic is too long. Keep it under 600 characters.")
        count = max(MIN_QUESTIONS, min(MAX_QUESTIONS, int(self.count)))
        difficulty = self.difficulty if self.difficulty in DIFFICULTIES else "medium"
        types = tuple(t for t in self.types if t in QUESTION_TYPES)
        if not types:
            raise ValidationError("Select at least one question type.")
        instructions = " ".join(self.instructions.split())[:600]
        return GenerationRequest(topic, count, difficulty, types, instructions)


@dataclass(frozen=True)
class GenerationOutcome:
    draft: QuizDraft
    issues: tuple[str, ...] = field(default_factory=tuple)
    model: str = ""
    prompt_version: str = PROMPT_VERSION


class QuizGenerator:
    def __init__(self, client: OpenAIClient) -> None:
        self._client = client

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> QuizGenerator:
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()

    def generate(self, request: GenerationRequest) -> GenerationOutcome:
        request = request.normalised()
        user_prompt = build_user_prompt(
            topic=request.topic,
            count=request.count,
            difficulty=request.difficulty,
            types=list(request.types),
            instructions=request.instructions,
        )
        logger.info(
            "Generating quiz (model=%s, count=%d, difficulty=%s, types=%s, prompt=%s)",
            self._client.config.model,
            request.count,
            request.difficulty,
            ",".join(request.types),
            PROMPT_VERSION,
        )

        repair_suffix = (
            "\n\nYour previous reply could not be parsed as JSON. "
            "Reply with one valid JSON object only — no prose, no markdown fences."
        )

        data = None
        for attempt in range(2):
            prompt = user_prompt + (repair_suffix if attempt else "")
            try:
                data = self._client.create_json(SYSTEM_PROMPT, prompt)
                break
            except AIInvalidJSONError:
                if attempt == 1:
                    raise AIResponseError(
                        "The AI kept returning an invalid format. Try generating again."
                    ) from None

        if data is None:  # pragma: no cover - loop guarantees a value or raises
            raise AIResponseError("Generation failed. Try again.")

        draft, issues = parse_generated_quiz(data, request)
        logger.info(
            "Generation complete: %d questions, %d issue(s)", len(draft.questions), len(issues)
        )
        return GenerationOutcome(
            draft=draft,
            issues=tuple(issues),
            model=self._client.config.model,
            prompt_version=PROMPT_VERSION,
        )
