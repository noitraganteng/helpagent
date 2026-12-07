"""Quiz player: one question at a time, answers preserved while navigating."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.config import TYPE_LABELS
from app.core.context import AppContext
from app.core.errors import QuizAIError
from app.database.models import utcnow
from app.quiz.scoring import grade_quiz
from app.ui import dialogs
from app.ui.animations import animate_progress, fade_in
from app.ui.widgets import Badge, Card, clear_layout, divider
from app.utils.formatting import truncate


class PlayerPage(QWidget):
    submitted = Signal(int)
    back_requested = Signal()

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._quiz = None
        self._answers: dict[int, int] = {}
        self._index = 0
        self._started_at = None
        self._finished = False
        self._option_group: QButtonGroup | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        top = QWidget()
        top_layout = QVBoxLayout(top)
        top_layout.setContentsMargins(36, 20, 36, 12)
        top_layout.setSpacing(10)

        top_row = QHBoxLayout()
        top_row.setSpacing(12)
        back = QPushButton("← Exit")
        back.setObjectName("quietButton")
        back.setCursor(Qt.CursorShape.PointingHandCursor)
        back.clicked.connect(self._on_back)
        top_row.addWidget(back)

        self.title_label = QLabel("")
        self.title_label.setObjectName("h2")
        self.title_label.setWordWrap(True)
        top_row.addWidget(self.title_label, 1)

        self.progress_label = QLabel("")
        self.progress_label.setObjectName("monoMeta")
        top_row.addWidget(self.progress_label, 0, Qt.AlignmentFlag.AlignVCenter)
        top_layout.addLayout(top_row)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setTextVisible(False)
        top_layout.addWidget(self.progress_bar)
        outer.addWidget(top)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll, 1)

        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(32, 10, 32, 32)
        body_layout.setSpacing(0)
        body_layout.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(body)

        self.card = Card(padding=26, spacing=16)
        self.card.setMaximumWidth(860)
        self.card.setMinimumWidth(520)
        body_layout.addWidget(self.card)

        meta_row = QHBoxLayout()
        meta_row.setSpacing(8)
        self.number_badge = Badge("Question 1", "accent")
        meta_row.addWidget(self.number_badge)
        self.type_badge = Badge("Multiple choice", "neutral")
        meta_row.addWidget(self.type_badge)
        meta_row.addStretch(1)
        self.answered_label = QLabel("")
        self.answered_label.setObjectName("meta")
        meta_row.addWidget(self.answered_label)
        self.card.body.addLayout(meta_row)

        self.prompt_label = QLabel("")
        self.prompt_label.setObjectName("promptText")
        self.prompt_label.setWordWrap(True)
        self.card.body.addWidget(self.prompt_label)

        self.options_host = QWidget()
        self.options_layout = QVBoxLayout(self.options_host)
        self.options_layout.setContentsMargins(0, 0, 0, 0)
        self.options_layout.setSpacing(9)
        self.card.body.addWidget(self.options_host)

        self.card.body.addWidget(divider())

        footer = QHBoxLayout()
        footer.setSpacing(10)
        self.previous_button = QPushButton("Previous")
        self.previous_button.clicked.connect(self._go_previous)
        footer.addWidget(self.previous_button)

        self.next_button = QPushButton("Next")
        self.next_button.setObjectName("primaryButton")
        self.next_button.clicked.connect(self._go_next)
        footer.addWidget(self.next_button)
        footer.addStretch(1)

        self.submit_button = QPushButton("Submit quiz")
        self.submit_button.setObjectName("primaryButton")
        self.submit_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.submit_button.clicked.connect(self._submit)
        footer.addWidget(self.submit_button)
        self.card.body.addLayout(footer)

        self._prev_shortcut = QShortcut(QKeySequence("Alt+Left"), self)
        self._prev_shortcut.activated.connect(self._go_previous)
        self._next_shortcut = QShortcut(QKeySequence("Alt+Right"), self)
        self._next_shortcut.activated.connect(self._go_next)

    # ------------------------------------------------------------------ load

    def load(self, quiz) -> None:
        self._quiz = quiz
        self._answers = {}
        self._index = 0
        self._started_at = utcnow()
        self._finished = False
        self.title_label.setText(quiz.title)
        self._render()

    def has_active_quiz(self) -> bool:
        return self._quiz is not None and not self._finished

    def confirm_abandon(self) -> bool:
        if not self.has_active_quiz():
            return True
        if dialogs.confirm(
            self,
            "Leave this quiz?",
            "Your answers will be lost and no attempt will be saved.",
            confirm_label="Leave quiz",
            destructive=True,
        ):
            self._finished = True
            return True
        return False

    # --------------------------------------------------------------- render

    def _render(self) -> None:
        if self._quiz is None or not self._quiz.questions:
            return
        questions = self._quiz.questions
        self._index = max(0, min(self._index, len(questions) - 1))
        question = questions[self._index]

        self.progress_label.setText(f"{self._index + 1} / {len(questions)}")
        animate_progress(
            self.progress_bar, round((self._index + 1) * 100 / len(questions))
        )
        self.number_badge.setText(f"QUESTION {self._index + 1} OF {len(questions)}")
        self.type_badge.setText(TYPE_LABELS.get(question.type, "Question"))
        self.prompt_label.setText(question.prompt)
        if self.isVisible():
            fade_in(self.prompt_label, duration=170, start=0.28)
            fade_in(self.options_host, duration=200, start=0.22)

        clear_layout(self.options_layout)
        self._option_group = QButtonGroup(self)
        selected = self._answers.get(question.id)
        letters = "ABCDEFGH"
        for idx, option in enumerate(question.options):
            prefix = f"{letters[idx]}    " if idx < len(letters) else ""
            radio = QRadioButton(f"{prefix}{truncate(option.text, 400)}")
            radio.setObjectName("optionRadio")
            radio.setCursor(Qt.CursorShape.PointingHandCursor)
            radio.setChecked(option.id == selected)
            radio.toggled.connect(
                lambda checked, question_id=question.id, option_id=option.id: self._on_select(
                    question_id, option_id, checked
                )
            )
            self._option_group.addButton(radio)
            self.options_layout.addWidget(radio)

        if not question.options:
            empty = QLabel("This question has no answer options.")
            empty.setObjectName("muted")
            self.options_layout.addWidget(empty)

        self.previous_button.setEnabled(self._index > 0)
        is_last = self._index == len(questions) - 1
        self.next_button.setEnabled(not is_last)
        self._style_submit(is_last)
        self.card.setMaximumWidth(860)
        self._update_answered_label()

    def _style_submit(self, is_last: bool) -> None:
        target = "primaryButton" if is_last else "submitButton"
        if self.submit_button.objectName() != target:
            self.submit_button.setObjectName(target)
            self.submit_button.style().unpolish(self.submit_button)
            self.submit_button.style().polish(self.submit_button)

    def _on_select(self, question_id: int, option_id: int, checked: bool) -> None:
        if not checked:
            return
        self._answers[question_id] = option_id
        self._update_answered_label()

    def _update_answered_label(self) -> None:
        if self._quiz is None:
            return
        unanswered = sum(
            1 for question in self._quiz.questions if question.id not in self._answers
        )
        total = len(self._quiz.questions)
        if unanswered:
            self.answered_label.setText(
                f"{total - unanswered} of {total} answered"
            )
        else:
            self.answered_label.setText("All questions answered")

    def _go_previous(self) -> None:
        if self._index > 0:
            self._index -= 1
            self._render()

    def _go_next(self) -> None:
        if self._quiz is None:
            return
        if self._index < len(self._quiz.questions) - 1:
            self._index += 1
            self._render()

    # --------------------------------------------------------------- submit

    def _submit(self) -> None:
        if self._quiz is None or self._started_at is None:
            return
        unanswered = sum(
            1 for question in self._quiz.questions if question.id not in self._answers
        )
        if unanswered and not dialogs.confirm(
            self,
            "Submit with unanswered questions?",
            f"{unanswered} question{'s' if unanswered != 1 else ''} "
            "left unanswered. They will be marked incorrect.",
            confirm_label="Submit anyway",
        ):
            return

        result = grade_quiz(self._quiz, self._answers)
        try:
            attempt = self.ctx.attempts.record(self._quiz.id, result, self._started_at)
        except QuizAIError as exc:
            dialogs.error(self, "Could not save attempt", exc.message)
            return
        self._finished = True
        self.submitted.emit(attempt.id)

    def _on_back(self) -> None:
        if self.confirm_abandon():
            self._finished = True
            self.back_requested.emit()
