"""Validation rules for drafts."""

from app.quiz.schemas import (
    OptionDraft,
    QuestionDraft,
    QuizDraft,
    change_question_type,
    new_question,
)
from app.quiz.validation import normalise_text, validate_draft


def mcq(prompt="What is 2 + 2?", options=("3", "4", "5", "6"), correct=1):
    return QuestionDraft(
        type="mcq",
        prompt=prompt,
        options=[
            OptionDraft(text=text, is_correct=index == correct)
            for index, text in enumerate(options)
        ],
    )


def test_valid_quiz_has_no_issues():
    draft = QuizDraft(title="Arithmetic", questions=[mcq()])
    assert validate_draft(draft) == []


def test_requires_title_and_questions():
    issues = validate_draft(QuizDraft())
    assert "Give the quiz a title." in issues
    assert "Add at least one question." in issues


def test_requires_exactly_one_correct_answer():
    question = mcq()
    question.options[0].is_correct = True  # now two
    issues = validate_draft(QuizDraft(title="T", questions=[question]))
    assert any("exactly one correct answer" in issue for issue in issues)

    for option in question.options:
        option.is_correct = False
    issues = validate_draft(QuizDraft(title="T", questions=[question]))
    assert any("exactly one correct answer" in issue for issue in issues)


def test_rejects_empty_and_duplicate_options():
    question = mcq(options=("4", "4", "", "6"), correct=0)
    issues = validate_draft(QuizDraft(title="T", questions=[question]))
    assert any("every option needs text" in issue for issue in issues)
    assert any("must be unique" in issue for issue in issues)


def test_flags_duplicate_prompts():
    draft = QuizDraft(
        title="T",
        questions=[mcq(prompt="What is 2 + 2?"), mcq(prompt="  what is 2 + 2?  ")],
    )
    issues = validate_draft(draft)
    assert any("duplicates question 1" in issue for issue in issues)


def test_true_false_needs_true_and_false_options():
    question = new_question("true_false")
    question.options = [OptionDraft("Yes", True), OptionDraft("No", False)]
    issues = validate_draft(QuizDraft(title="T", questions=[question]))
    assert any("need True and False" in issue for issue in issues)


def test_switching_question_type_resets_options_safely():
    question = mcq()
    change_question_type(question, "true_false")
    assert question.type == "true_false"
    assert [option.text for option in question.options] == ["True", "False"]
    assert question.correct_index() == 0

    change_question_type(question, "mcq")
    assert question.type == "mcq"
    assert len(question.options) == 2
    assert question.correct_index() == 0


def test_normalise_text_collapses_case_and_punctuation():
    assert normalise_text("  What   IS this?! ") == "what is this"
