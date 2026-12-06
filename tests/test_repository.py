"""Persistence behaviour that the UI relies on."""

import pytest

from app.core.errors import NotFoundError
from app.database.repository import AttemptRepository, QuizRepository
from app.quiz.schemas import OptionDraft, QuestionDraft, QuizDraft
from app.quiz.scoring import grade_quiz


def _draft(title="Databases"):
    return QuizDraft(
        title=title,
        description="Storage and retrieval",
        difficulty="hard",
        questions=[
            QuestionDraft(
                "mcq",
                "Which normal form removes transitive dependencies?",
                "Third normal form does.",
                [
                    OptionDraft("1NF", False),
                    OptionDraft("2NF", False),
                    OptionDraft("3NF", True),
                    OptionDraft("BCNF", False),
                ],
            ),
            QuestionDraft(
                "true_false",
                "A primary key may contain NULL values.",
                "Primary keys are NOT NULL by definition.",
                [OptionDraft("True", False), OptionDraft("False", True)],
            ),
        ],
    )


def test_save_and_reload_preserves_order(db):
    repo = QuizRepository(db)
    saved = repo.save(_draft())
    assert saved.id is not None
    assert [question.order_index for question in saved.questions] == [0, 1]
    assert [option.text for option in saved.questions[0].options][2] == "3NF"
    assert saved.questions[1].correct_option.text == "False"

    loaded = repo.get(saved.id)
    assert loaded.title == "Databases"
    assert len(loaded.questions) == 2
    assert loaded.questions[0].correct_option.text == "3NF"


def test_update_keeps_question_and_option_ids(db):
    repo = QuizRepository(db)
    saved = repo.save(_draft())
    question_ids = [question.id for question in saved.questions]
    option_ids = [option.id for option in saved.questions[0].options]

    draft = QuizDraft.from_quiz(repo.get(saved.id))
    draft.title = "Databases, revised"
    draft.questions[0].prompt = "Which normal form removes transitive dependencies?"
    updated = repo.save(draft)

    assert updated.id == saved.id
    assert [question.id for question in updated.questions] == question_ids
    assert [option.id for option in updated.questions[0].options] == option_ids
    assert updated.title == "Databases, revised"


def test_removing_a_question_deletes_it_and_keeps_siblings(db):
    repo = QuizRepository(db)
    saved = repo.save(_draft())
    draft = QuizDraft.from_quiz(repo.get(saved.id))
    draft.questions.pop(0)
    updated = repo.save(draft)
    assert len(updated.questions) == 1
    assert updated.questions[0].type == "true_false"


def test_delete_quiz_cascades_attempts(db):
    quizzes = QuizRepository(db)
    attempts = AttemptRepository(db)
    quiz = quizzes.save(_draft())
    result = grade_quiz(quiz, {quiz.questions[0].id: quiz.questions[0].correct_option.id})
    attempt = attempts.record(quiz.id, result, quiz.created_at)

    quizzes.delete(quiz.id)

    with pytest.raises(NotFoundError):
        quizzes.get(quiz.id)
    with pytest.raises(NotFoundError):
        attempts.get(attempt.id)
    assert attempts.stats().attempts == 0


def test_stats_average_score(db):
    quizzes = QuizRepository(db)
    attempts = AttemptRepository(db)
    quiz = quizzes.save(_draft())

    full = grade_quiz(
        quiz,
        {
            quiz.questions[0].id: quiz.questions[0].correct_option.id,
            quiz.questions[1].id: quiz.questions[1].correct_option.id,
        },
    )
    half = grade_quiz(quiz, {quiz.questions[0].id: quiz.questions[0].correct_option.id})
    attempts.record(quiz.id, full, quiz.created_at)
    attempts.record(quiz.id, half, quiz.created_at)

    stats = attempts.stats()
    assert (stats.quizzes, stats.questions, stats.attempts) == (1, 2, 2)
    assert stats.average_score == 75


def test_saved_title_is_never_blank(db):
    repo = QuizRepository(db)
    draft = _draft(title="   ")
    saved = repo.save(draft)
    assert saved.title == "Untitled quiz"
