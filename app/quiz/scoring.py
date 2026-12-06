"""Deterministic, local scoring for objective questions."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from app.quiz.schemas import QuestionDraft


@dataclass(frozen=True)
class QuestionResult:
    question_id: int
    prompt: str
    explanation: str
    question_type: str
    selected_option_id: int | None
    selected_text: str | None
    correct_option_id: int | None
    correct_text: str
    is_correct: bool
    answered: bool


@dataclass(frozen=True)
class QuizResult:
    quiz_id: int | None
    total: int
    correct: int
    incorrect: int
    unanswered: int
    percentage: int
    items: tuple[QuestionResult, ...]

    @property
    def passed(self) -> bool:
        return self.percentage >= 60


def percentage_for(correct: int, total: int) -> int:
    if total <= 0:
        return 0
    return round(correct * 100 / total)


def grade_quiz(quiz, answers: Mapping[int, int | None]) -> QuizResult:
    """Score a quiz against its answer key.

    ``answers`` maps question id to the selected option id (or None).
    """
    items: list[QuestionResult] = []
    for question in quiz.questions:
        correct_option = question.correct_option
        selected_id = answers.get(question.id)
        selected_option = next(
            (option for option in question.options if option.id == selected_id), None
        )
        items.append(
            QuestionResult(
                question_id=question.id,
                prompt=question.prompt,
                explanation=question.explanation or "",
                question_type=question.type,
                selected_option_id=selected_id,
                selected_text=selected_option.text if selected_option else None,
                correct_option_id=correct_option.id if correct_option else None,
                correct_text=correct_option.text if correct_option else "",
                is_correct=bool(
                    selected_option
                    and correct_option
                    and selected_option.id == correct_option.id
                ),
                answered=selected_option is not None,
            )
        )
    return _summarise(quiz.id, items)


def grade_draft(quiz_draft, answers: Mapping[int, int | None]) -> QuizResult:
    """Score an in-memory draft (used by tests and pre-save previews)."""
    items: list[QuestionResult] = []
    for index, question in enumerate(quiz_draft.questions):
        correct_index = question.correct_index()
        selected_index = answers.get(index)
        selected_valid = selected_index is not None and 0 <= (selected_index or -1) < len(question.options)
        items.append(
            QuestionResult(
                question_id=index,
                prompt=question.prompt,
                explanation=question.explanation,
                question_type=question.type,
                selected_option_id=selected_index,
                selected_text=question.options[selected_index].text if selected_valid else None,
                correct_option_id=correct_index,
                correct_text=(
                    question.options[correct_index].text if correct_index is not None else ""
                ),
                is_correct=bool(selected_valid and selected_index == correct_index),
                answered=selected_valid,
            )
        )
    return _summarise(quiz_draft.id, items)


def result_from_attempt(attempt) -> QuizResult:
    """Rebuild a review from the attempt's own frozen answer snapshots."""
    items: list[QuestionResult] = [
        QuestionResult(
            question_id=answer.question_id or 0,
            prompt=answer.prompt,
            explanation=answer.explanation or "",
            question_type=answer.question_type,
            selected_option_id=answer.selected_option_id,
            selected_text=answer.selected_text or None,
            correct_option_id=None,
            correct_text=answer.correct_text,
            is_correct=bool(answer.is_correct),
            answered=bool(answer.selected_text),
        )
        for answer in sorted(attempt.answers, key=lambda row: row.order_index)
    ]
    total = attempt.total_questions or len(items)
    correct = attempt.score
    answered = sum(1 for item in items if item.answered)
    return QuizResult(
        quiz_id=attempt.quiz_id,
        total=total,
        correct=correct,
        incorrect=sum(1 for item in items if item.answered and not item.is_correct),
        unanswered=max(0, total - answered),
        percentage=attempt.percentage,
        items=tuple(items),
    )


def _summarise(quiz_id: int | None, items: list[QuestionResult]) -> QuizResult:
    total = len(items)
    correct = sum(1 for item in items if item.is_correct)
    answered = sum(1 for item in items if item.answered)
    return QuizResult(
        quiz_id=quiz_id,
        total=total,
        correct=correct,
        incorrect=answered - correct,
        unanswered=total - answered,
        percentage=percentage_for(correct, total),
        items=tuple(items),
    )


def validate_answer_key(questions: list[QuestionDraft]) -> list[str]:
    """Guard used before scoring: every question needs one correct option."""
    issues = []
    for index, question in enumerate(questions, start=1):
        if question.correct_index() is None:
            issues.append(f"Question {index} has no correct answer selected.")
    return issues
