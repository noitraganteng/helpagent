"""Validate and normalise AI output into a safe quiz draft."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app.ai.schemas import AIQuestion
from app.core.config import TYPE_LABELS
from app.core.errors import AIResponseError
from app.quiz.schemas import (
    OptionDraft,
    QuestionDraft,
    QuizDraft,
    normalise_question_type,
)
from app.quiz.validation import normalise_text

TRUE_WORDS = {"true", "t", "yes", "y", "correct"}
FALSE_WORDS = {"false", "f", "no", "n", "incorrect"}


def parse_generated_quiz(data: dict[str, Any], request) -> tuple[QuizDraft, list[str]]:
    """Turn parsed provider JSON into a validated draft.

    Invalid individual questions are dropped with a human-readable reason so a
    single bad item does not discard an otherwise usable quiz.
    """
    raw_questions = data.get("questions")
    if not isinstance(raw_questions, list) or not raw_questions:
        raise AIResponseError(
            "The AI replied without any questions. Try generating again."
        )

    issues: list[str] = []
    questions: list[QuestionDraft] = []
    seen_prompts: dict[str, int] = {}
    allowed = set(request.types)

    for position, raw in enumerate(raw_questions, start=1):
        if len(questions) >= request.count:
            break
        if not isinstance(raw, dict):
            issues.append(f"Question {position}: skipped — the format was unreadable.")
            continue
        try:
            parsed = AIQuestion.model_validate(raw)
        except ValidationError:
            issues.append(f"Question {position}: skipped — the format was unreadable.")
            continue

        question, error = _normalise_question(parsed, allowed)
        if error:
            issues.append(f"Question {position}: skipped — {error}")
            continue

        problems = _question_problems(question)
        if problems:
            issues.append(f"Question {position}: skipped — {' '.join(problems)}")
            continue

        key = normalise_text(question.prompt)
        if key in seen_prompts:
            issues.append(
                f"Question {position}: skipped — duplicate of question {seen_prompts[key]}."
            )
            continue
        seen_prompts[key] = position
        questions.append(question)

    if not questions:
        detail = "\n".join(issues[:6]) if issues else "No usable questions were returned."
        raise AIResponseError(
            "The AI response did not contain any usable questions.\n\n"
            f"{detail}\n\nTry generating again or simplifying the topic."
        )

    title = str(data.get("title") or "").strip() or _default_title(request.topic)
    description = str(data.get("description") or "").strip()
    draft = QuizDraft(
        title=title[:120],
        description=description[:400],
        difficulty=request.difficulty,
        source_type="topic",
        questions=questions,
    )

    if len(questions) < request.count:
        issues.insert(
            0,
            f"{len(questions)} of {request.count} generated questions passed validation. "
            "Review the quiz before saving.",
        )

    return draft, issues


def _default_title(topic: str) -> str:
    cleaned = " ".join(topic.split())
    return cleaned[:70].rstrip(" .:-") or "Generated quiz"


def _question_problems(question: QuestionDraft) -> list[str]:
    problems: list[str] = []
    if len(question.prompt.strip()) < 8:
        problems.append("The prompt is too short.")
    texts = [option.text.strip() for option in question.options]
    if question.type == "mcq":
        if not 2 <= len(texts) <= 8:
            problems.append("Multiple-choice questions need between 2 and 8 options.")
        if any(not text for text in texts):
            problems.append("An option was empty.")
        unique = {normalise_text(text) for text in texts if text}
        if len(unique) != len([text for text in texts if text]):
            problems.append("Two options are identical.")
    if sum(1 for option in question.options if option.is_correct) != 1:
        problems.append("The answer key is missing or ambiguous.")
    return problems


def _normalise_question(
    raw: AIQuestion, allowed: set[str]
) -> tuple[QuestionDraft | None, str]:
    qtype = normalise_question_type(raw.type)
    if qtype is None:
        if isinstance(raw.correct_answer, bool) and not (raw.options or raw.choices):
            qtype = "true_false"
        elif raw.options or raw.choices:
            qtype = "mcq"
        else:
            return None, "the question type was missing or unknown."

    if qtype not in allowed:
        return None, f"a {TYPE_LABELS[qtype].lower()} question was not requested."

    prompt = (raw.prompt or raw.question or "").strip()
    if not prompt:
        return None, "the prompt was empty."
    explanation = (raw.explanation or "").strip()

    if qtype == "true_false":
        return _normalise_true_false(raw, prompt, explanation)
    return _normalise_mcq(raw, prompt, explanation)


def _normalise_mcq(
    raw: AIQuestion, prompt: str, explanation: str
) -> tuple[QuestionDraft | None, str]:
    options = _normalise_options(raw.options if isinstance(raw.options, list) else raw.choices)
    if options is None:
        return None, "the options were missing or malformed."

    flagged = [index for index, option in enumerate(options) if option.is_correct]
    if len(flagged) > 1:
        return None, "more than one option was marked correct."

    index = flagged[0] if flagged else _index_from_answer(raw, options)
    if index is None:
        return None, "no correct answer could be resolved."
    if not 0 <= index < len(options):
        return None, "the correct-answer index was out of range."

    final_options = [
        OptionDraft(text=option.text, is_correct=position == index)
        for position, option in enumerate(options)
    ]
    return (
        QuestionDraft(
            type="mcq",
            prompt=prompt,
            explanation=explanation,
            options=final_options,
        ),
        "",
    )


def _normalise_true_false(
    raw: AIQuestion, prompt: str, explanation: str
) -> tuple[QuestionDraft | None, str]:
    correct: bool | None = None

    options = _normalise_options(raw.options if isinstance(raw.options, list) else raw.choices)
    if options:
        flagged = [index for index, option in enumerate(options) if option.is_correct]
        if len(flagged) == 1:
            correct = normalise_text(options[flagged[0]].text) in TRUE_WORDS

    if correct is None:
        answer = raw.correct_answer if raw.correct_answer is not None else raw.answer
        correct = _bool_from_answer(answer)

    if correct is None and raw.correct_index is not None:
        correct = raw.correct_index == 0

    if correct is None:
        return None, "the true/false answer key was missing."

    return (
        QuestionDraft(
            type="true_false",
            prompt=prompt,
            explanation=explanation,
            options=[OptionDraft("True", correct), OptionDraft("False", not correct)],
        ),
        "",
    )


def _normalise_options(raw: Any) -> list[OptionDraft] | None:
    if not isinstance(raw, list) or len(raw) < 2:
        return None
    options: list[OptionDraft] = []
    for item in raw:
        if isinstance(item, str):
            text, correct = item.strip(), False
        elif isinstance(item, dict):
            text = str(
                item.get("text")
                or item.get("label")
                or item.get("value")
                or item.get("option")
                or ""
            ).strip()
            correct = bool(item.get("is_correct") or item.get("correct"))
        else:
            return None
        if not text:
            return None
        options.append(OptionDraft(text=text, is_correct=correct))
    return options


def _index_from_answer(raw: AIQuestion, options: list[OptionDraft]) -> int | None:
    correct_index = raw.correct_index
    if isinstance(correct_index, bool):
        correct_index = None
    if isinstance(correct_index, int):
        resolved = _coerce_index(correct_index, len(options))
        if resolved is not None:
            return resolved

    answer = raw.correct_answer if raw.correct_answer is not None else raw.answer
    return _index_from_value(answer, options)


def _index_from_value(answer: Any, options: list[OptionDraft]) -> int | None:
    if isinstance(answer, bool) or answer is None:
        return None
    if isinstance(answer, int):
        return _coerce_index(answer, len(options))
    if isinstance(answer, str):
        text = answer.strip()
        if not text:
            return None
        if text.isdigit():
            return _coerce_index(int(text), len(options))
        key = normalise_text(text)
        matches = [
            index
            for index, option in enumerate(options)
            if normalise_text(option.text) == key
        ]
        if len(matches) == 1:
            return matches[0]
        if len(text) == 1 and text.isalpha() and text.isupper():
            index = ord(text) - ord("A")
            if 0 <= index < len(options):
                return index
    return None


def _coerce_index(value: int, option_count: int) -> int | None:
    if 0 <= value < option_count:
        return value
    if 1 <= value <= option_count:  # tolerate one-based numbering
        return value - 1
    return None


def _bool_from_answer(answer: Any) -> bool | None:
    if isinstance(answer, bool):
        return answer
    if isinstance(answer, int) and answer in (0, 1):
        return bool(answer)
    if isinstance(answer, str):
        key = answer.strip().lower()
        if key in TRUE_WORDS:
            return True
        if key in FALSE_WORDS:
            return False
    return None
