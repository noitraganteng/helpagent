"""Persistence for quizzes and attempts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import selectinload

from app.core.errors import NotFoundError
from app.database.db import Database
from app.database.models import Answer, Attempt, Option, Question, Quiz, utcnow
from app.quiz.schemas import OptionDraft, QuizDraft
from app.quiz.scoring import QuizResult


@dataclass(frozen=True)
class LibraryStats:
    quizzes: int = 0
    questions: int = 0
    attempts: int = 0
    average_score: int | None = None


class QuizRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def list_all(self) -> list[Quiz]:
        with self._db.session() as session:
            quizzes = session.scalars(
                select(Quiz)
                .options(selectinload(Quiz.questions).selectinload(Question.options))
                .order_by(Quiz.updated_at.desc())
            ).all()
            return list(quizzes)

    def get(self, quiz_id: int) -> Quiz:
        with self._db.session() as session:
            quiz = session.get(Quiz, quiz_id)
            if quiz is None:
                raise NotFoundError("That quiz no longer exists.")
            _ = quiz.questions, quiz.attempts  # force selectin eager loads
            return quiz

    def save(self, draft: QuizDraft) -> Quiz:
        with self._db.session() as session:
            if draft.id is not None:
                quiz = session.get(Quiz, draft.id)
                if quiz is None:
                    raise NotFoundError("That quiz no longer exists.")
                _ = quiz.questions
            else:
                quiz = Quiz(title="", source_type=draft.source_type)
                session.add(quiz)
                session.flush()

            quiz.title = draft.title.strip() or "Untitled quiz"
            quiz.description = (draft.description or "").strip()
            quiz.difficulty = draft.difficulty
            quiz.source_type = draft.source_type
            quiz.updated_at = utcnow()

            self._sync_questions(session, quiz, draft)
            session.flush()
            quiz.questions.sort(key=lambda question: question.order_index)
            _ = quiz.questions
            return quiz

    def _sync_questions(self, session, quiz: Quiz, draft: QuizDraft) -> None:
        existing = {question.id: question for question in quiz.questions}
        kept: set[int] = set()

        for index, question_draft in enumerate(draft.questions):
            question = existing.get(question_draft.id) if question_draft.id else None
            if question is None:
                question = Question(quiz=quiz)
                session.add(question)
            else:
                kept.add(question.id)

            question.type = question_draft.type
            question.prompt = question_draft.prompt.strip()
            question.explanation = (question_draft.explanation or "").strip()
            question.order_index = index
            question.difficulty = question_draft.difficulty or draft.difficulty
            self._sync_options(session, question, question_draft.options)

        for question in list(quiz.questions):
            if question.id is not None and question.id not in kept and question in quiz.questions:
                quiz.questions.remove(question)

    def _sync_options(self, session, question: Question, drafts: list[OptionDraft]) -> None:
        existing = list(question.options)
        for index, option_draft in enumerate(drafts):
            if index < len(existing):
                option = existing[index]
                option.text = (option_draft.text or "").strip()
                option.is_correct = bool(option_draft.is_correct)
                option.order_index = index
            else:
                question.options.append(
                    Option(
                        text=(option_draft.text or "").strip(),
                        is_correct=bool(option_draft.is_correct),
                        order_index=index,
                    )
                )
        for option in existing[len(drafts):]:
            question.options.remove(option)

    def delete(self, quiz_id: int) -> None:
        with self._db.session() as session:
            quiz = session.get(Quiz, quiz_id)
            if quiz is None:
                raise NotFoundError("That quiz no longer exists.")
            session.delete(quiz)

    def count(self) -> int:
        with self._db.session() as session:
            return int(session.scalar(select(func.count(Quiz.id))) or 0)

    def attempt_count(self, quiz_id: int) -> int:
        with self._db.session() as session:
            return int(
                session.scalar(
                    select(func.count(Attempt.id)).where(
                        Attempt.quiz_id == quiz_id, Attempt.status == "completed"
                    )
                )
                or 0
            )


class AttemptRepository:
    def __init__(self, db: Database) -> None:
        self._db = db

    def record(
        self,
        quiz_id: int,
        result: QuizResult,
        started_at: datetime,
        completed_at: datetime | None = None,
    ) -> Attempt:
        completed_at = completed_at or utcnow()
        duration = max(0, int((completed_at - started_at).total_seconds()))
        with self._db.session() as session:
            attempt = Attempt(
                quiz_id=quiz_id,
                started_at=started_at,
                completed_at=completed_at,
                score=result.correct,
                total_questions=result.total,
                status="completed",
                duration_seconds=duration,
            )
            session.add(attempt)
            session.flush()
            for order, item in enumerate(result.items):
                session.add(
                    Answer(
                        attempt_id=attempt.id,
                        question_id=item.question_id or None,
                        order_index=order,
                        question_type=item.question_type,
                        prompt=item.prompt,
                        explanation=item.explanation,
                        correct_text=item.correct_text,
                        selected_text=item.selected_text or "",
                        selected_option_id=item.selected_option_id,
                        is_correct=item.is_correct,
                        awarded_score=1 if item.is_correct else 0,
                    )
                )
            session.flush()
            _ = attempt.answers
            return attempt

    def list_recent(self, limit: int | None = None) -> list[Attempt]:
        statement = (
            select(Attempt)
            .where(Attempt.status == "completed")
            .options(
                selectinload(Attempt.quiz),
                selectinload(Attempt.answers),
            )
            .order_by(Attempt.completed_at.desc())
        )
        if limit:
            statement = statement.limit(limit)
        with self._db.session() as session:
            return list(session.scalars(statement).all())

    def get(self, attempt_id: int) -> Attempt:
        with self._db.session() as session:
            attempt = session.get(Attempt, attempt_id)
            if attempt is None:
                raise NotFoundError("That attempt no longer exists.")
            _ = attempt.answers, attempt.quiz
            return attempt

    def delete(self, attempt_id: int) -> None:
        with self._db.session() as session:
            attempt = session.get(Attempt, attempt_id)
            if attempt is None:
                raise NotFoundError("That attempt no longer exists.")
            session.delete(attempt)

    def stats(self) -> LibraryStats:
        with self._db.session() as session:
            quizzes = int(session.scalar(select(func.count(Quiz.id))) or 0)
            questions = int(session.scalar(select(func.count(Question.id))) or 0)
            attempts = int(
                session.scalar(
                    select(func.count(Attempt.id)).where(Attempt.status == "completed")
                )
                or 0
            )
            average = session.scalar(
                select(func.avg(Attempt.score * 100.0 / Attempt.total_questions)).where(
                    Attempt.total_questions > 0
                )
            )
            return LibraryStats(
                quizzes=quizzes,
                questions=questions,
                attempts=attempts,
                average_score=round(float(average)) if average is not None else None,
            )

    def delete_for_quiz(self, quiz_id: int) -> None:  # pragma: no cover - maintenance helper
        with self._db.session() as session:
            session.execute(delete(Attempt).where(Attempt.quiz_id == quiz_id))
