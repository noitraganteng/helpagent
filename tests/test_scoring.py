"""Deterministic scoring and attempt review."""

from datetime import timedelta

from app.database.models import utcnow
from app.quiz.schemas import OptionDraft, QuestionDraft, QuizDraft
from app.quiz.scoring import grade_quiz, percentage_for, result_from_attempt


def _seed_quiz(repo, count=3):
    questions = []
    for index in range(count):
        questions.append(
            QuestionDraft(
                type="mcq",
                prompt=f"Question number {index + 1}?",
                options=[
                    OptionDraft("Right", True),
                    OptionDraft("Wrong", False),
                ],
            )
        )
    return repo.save(QuizDraft(title="Scoring", questions=questions))


def test_percentage_rounds_and_handles_empty():
    assert percentage_for(3, 4) == 75
    assert percentage_for(2, 3) == 67
    assert percentage_for(0, 0) == 0


def test_grade_counts_correct_incorrect_and_unanswered(db):
    from app.database.repository import QuizRepository

    quiz = _seed_quiz(QuizRepository(db), 3)
    first, second, third = quiz.questions
    answers = {
        first.id: first.correct_option.id,
        second.id: second.options[1].id,
    }
    result = grade_quiz(quiz, answers)
    assert (result.total, result.correct, result.incorrect, result.unanswered) == (3, 1, 1, 1)
    assert result.percentage == 33
    assert result.items[2].answered is False
    assert result.items[2].selected_text is None

    # A selected option that no longer exists counts as unanswered, not correct.
    result = grade_quiz(quiz, {first.id: 999999})
    assert result.correct == 0
    assert result.items[0].answered is False


def test_attempt_review_is_frozen_after_quiz_edits(db):
    from app.database.repository import AttemptRepository, QuizRepository

    quizzes = QuizRepository(db)
    attempts = AttemptRepository(db)
    quiz = _seed_quiz(quizzes, 2)
    result = grade_quiz(quiz, {quiz.questions[0].id: quiz.questions[0].correct_option.id})
    started = utcnow() - timedelta(seconds=42)
    attempt = attempts.record(quiz.id, result, started)

    loaded = attempts.get(attempt.id)
    review = result_from_attempt(loaded)
    assert review.total == 2
    assert review.correct == 1
    assert review.items[0].is_correct is True
    assert review.items[0].selected_text == "Right"
    assert loaded.duration_seconds == 42

    # Editing option text must not rewrite the historical review.
    draft = QuizDraft.from_quiz(quizzes.get(quiz.id))
    draft.questions[0].options[0].text = "Correct answer"
    draft.questions[0].options[1].text = "Distractor"
    quizzes.save(draft)

    review = result_from_attempt(attempts.get(attempt.id))
    assert review.items[0].selected_text == "Right"
    assert review.items[0].is_correct is True

    # Deleting a question keeps its snapshot in the attempt.
    draft = QuizDraft.from_quiz(quizzes.get(quiz.id))
    draft.questions.pop(1)
    quizzes.save(draft)

    loaded = attempts.get(attempt.id)
    review = result_from_attempt(loaded)
    assert len(loaded.answers) == 2
    assert review.total == 2
    assert review.items[1].prompt == "Question number 2?"
    assert review.items[1].answered is False
