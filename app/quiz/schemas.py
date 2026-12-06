"""In-memory quiz drafts shared by the generator, editor and repository."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.core.config import QUESTION_TYPES


@dataclass
class OptionDraft:
    text: str = ""
    is_correct: bool = False


@dataclass
class QuestionDraft:
    type: str = "mcq"
    prompt: str = ""
    explanation: str = ""
    options: list[OptionDraft] = field(default_factory=list)
    id: int | None = None
    difficulty: str = ""

    @property
    def is_true_false(self) -> bool:
        return self.type == "true_false"

    def correct_index(self) -> int | None:
        for index, option in enumerate(self.options):
            if option.is_correct:
                return index
        return None

    def set_correct(self, index: int) -> None:
        for position, option in enumerate(self.options):
            option.is_correct = position == index

    def option_texts(self) -> list[str]:
        return [option.text.strip() for option in self.options]


@dataclass
class QuizDraft:
    title: str = ""
    description: str = ""
    difficulty: str = "medium"
    source_type: str = "topic"
    questions: list[QuestionDraft] = field(default_factory=list)
    id: int | None = None

    @classmethod
    def from_quiz(cls, quiz) -> QuizDraft:
        return cls(
            id=quiz.id,
            title=quiz.title,
            description=quiz.description or "",
            difficulty=quiz.difficulty,
            source_type=quiz.source_type,
            questions=[
                QuestionDraft(
                    id=question.id,
                    type=question.type,
                    prompt=question.prompt,
                    explanation=question.explanation or "",
                    difficulty=question.difficulty or "",
                    options=[
                        OptionDraft(text=option.text, is_correct=option.is_correct)
                        for option in question.options
                    ],
                )
                for question in quiz.questions
            ],
        )

    def copy_question(self, index: int) -> QuestionDraft:
        """A duplicate of question ``index`` without its database id."""
        source = self.questions[index]
        return QuestionDraft(
            type=source.type,
            prompt=source.prompt,
            explanation=source.explanation,
            difficulty=source.difficulty,
            options=[OptionDraft(text=o.text, is_correct=o.is_correct) for o in source.options],
        )

    def question_count(self) -> int:
        return len(self.questions)


def new_question(question_type: str = "mcq") -> QuestionDraft:
    if question_type == "true_false":
        return QuestionDraft(
            type="true_false",
            options=[OptionDraft("True", True), OptionDraft("False", False)],
        )
    return QuestionDraft(
        type="mcq",
        options=[OptionDraft("", True), OptionDraft("", False), OptionDraft("", False), OptionDraft("", False)],
    )


def change_question_type(question: QuestionDraft, question_type: str) -> None:
    """Switch a question's type, resetting options to a valid shape."""
    if question.type == question_type:
        return
    question.type = question_type
    if question_type == "true_false":
        if len(question.options) == 2 and {
            option.text.strip().lower() for option in question.options
        } == {"true", "false"}:
            question.set_correct(0)
            return
        question.options = [OptionDraft("True", True), OptionDraft("False", False)]
    else:
        if len(question.options) >= 2:
            question.set_correct(0)
            return
        question.options = [OptionDraft("", True), OptionDraft("", False), OptionDraft("", False), OptionDraft("", False)]


def normalise_question_type(value: str | None) -> str | None:
    if not value:
        return None
    key = value.strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "mcq": "mcq",
        "multiple_choice": "mcq",
        "multiplechoice": "mcq",
        "multi_choice": "mcq",
        "true_false": "true_false",
        "truefalse": "true_false",
        "boolean": "true_false",
        "tf": "true_false",
    }
    resolved = aliases.get(key)
    return resolved if resolved in QUESTION_TYPES else None
