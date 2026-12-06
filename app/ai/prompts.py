"""Prompt construction for quiz generation (versioned for reproducibility)."""

from __future__ import annotations

from app.core.config import TYPE_LABELS

PROMPT_VERSION = "quizgen-v1"

SYSTEM_PROMPT = """You are an expert assessment designer who writes clear, fair, unambiguous quiz questions.

Return only a single JSON object. Do not wrap it in markdown fences and do not add commentary.

Required JSON shape:
{
  "title": "short, specific quiz title",
  "description": "one sentence describing what the quiz covers",
  "questions": [
    {
      "type": "mcq",
      "prompt": "question text",
      "options": ["first option", "second option", "third option", "fourth option"],
      "correct_index": 0,
      "explanation": "one or two sentences explaining why the answer is correct"
    },
    {
      "type": "true_false",
      "prompt": "a statement the learner must judge",
      "correct_answer": true,
      "explanation": "one or two sentences explaining why the statement is true or false"
    }
  ]
}

Rules:
- "correct_index" is zero-based and must identify exactly one option.
- Multiple-choice questions have 4 options (minimum 3) with exactly one correct answer.
- Distractors must be plausible but unambiguously wrong to an expert.
- Never use "all of the above", "none of the above", or joke options.
- Each question must be self-contained, answerable from established knowledge, and have exactly one defensible answer.
- Do not repeat or rephrase another question in the same quiz.
- Prompts must not start with a number or bullet.
- Explanations explain the reasoning; they do not simply restate the options.
- Match the requested difficulty and the requested question types exactly.
- Write in the same language as the topic and additional instructions.
- Produce exactly the requested number of questions.
"""


def build_user_prompt(
    topic: str,
    count: int,
    difficulty: str,
    types: list[str],
    instructions: str = "",
) -> str:
    type_names = [TYPE_LABELS.get(t, t) for t in types]
    lines = [
        "Create a quiz with these parameters.",
        f"Topic / learning objective: {topic.strip()}",
        f"Number of questions: {count}",
        f"Difficulty: {difficulty}",
        f"Question types allowed: {', '.join(type_names)}",
    ]
    if len(types) > 1:
        lines.append(
            "Mix the types: roughly 60% multiple choice and 40% true/false, in varied order."
        )
    else:
        lines.append(f"Use only {type_names[0].lower()} questions.")
    lines.append(
        "Difficulty guidance: easy = recall and definitions; medium = understanding and "
        "application; hard = analysis, edge cases, and multi-step reasoning."
    )
    if instructions.strip():
        lines.append(f"Additional instructions: {instructions.strip()}")
    lines.append(
        "Return the JSON object now, with exactly "
        f"{count} questions in the \"questions\" array."
    )
    return "\n".join(lines)
