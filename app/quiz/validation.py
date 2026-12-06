"""Validation rules for quiz drafts (editor and generated content)."""

from __future__ import annotations

import re

from app.core.config import QUESTION_TYPES
from app.quiz.schemas import QuizDraft

_WHITESPACE = re.compile(r"\s+")
_TRAILING_PUNCTUATION = re.compile(r"[\s\.\?!,;:]+$")


def normalise_text(value: str) -> str:
    """Case- and whitespace-insensitive key used for duplicate detection."""
    text = _WHITESPACE.sub(" ", (value or "").strip().lower())
    return _TRAILING_PUNCTUATION.sub("", text)


def validate_draft(draft: QuizDraft) -> list[str]:
    """Return every problem worth blocking a save for. Empty list means valid."""
    issues: list[str] = []

    if not (draft.title or "").strip():
        issues.append("Give the quiz a title.")

    if not draft.questions:
        issues.append("Add at least one question.")

    seen_prompts: dict[str, int] = {}

    for index, question in enumerate(draft.questions, start=1):
        label = f"Question {index}"
        prompt = (question.prompt or "").strip()
        if not prompt:
            issues.append(f"{label}: add a question prompt.")
        else:
            key = normalise_text(prompt)
            if key in seen_prompts:
                issues.append(f"{label}: duplicates question {seen_prompts[key]}.")
            else:
                seen_prompts[key] = index

        if question.type not in QUESTION_TYPES:
            issues.append(f"{label}: unsupported question type.")
            continue

        options = question.options
        if len(options) < 2:
            issues.append(f"{label}: needs at least two answer options.")
            continue

        texts = [(option.text or "").strip() for option in options]
        if any(not text for text in texts):
            issues.append(f"{label}: every option needs text.")

        seen_options: set[str] = set()
        duplicates = False
        for text in texts:
            key = normalise_text(text)
            if not key:
                continue
            if key in seen_options:
                duplicates = True
            seen_options.add(key)
        if duplicates:
            issues.append(f"{label}: answer options must be unique.")

        correct_count = sum(1 for option in options if option.is_correct)
        if correct_count != 1:
            issues.append(f"{label}: mark exactly one correct answer.")

        if question.type == "true_false" and (
            len(options) != 2 or {normalise_text(text) for text in texts} != {"true", "false"}
        ):
            issues.append(f"{label}: true/false questions need True and False options.")

    return issues


def is_valid(draft: QuizDraft) -> bool:
    return not validate_draft(draft)
