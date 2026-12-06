"""Results: score summary and per-question review of a stored attempt."""

from __future__ import annotations

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.config import TYPE_LABELS
from app.core.context import AppContext
from app.core.errors import NotFoundError
from app.quiz.scoring import QuizResult, result_from_attempt
from app.ui import dialogs
from app.ui.theme import COLORS
from app.ui.widgets import (
    Badge,
    Card,
    PageHeader,
    ScoreRing,
    clear_layout,
    divider,
    muted,
)
from app.utils.formatting import format_duration, relative_time


class ResultsPage(QWidget):
    retake_requested = Signal(int)
    dashboard_requested = Signal()

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._attempt = None
        self._result: QuizResult | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(16)
        scroll.setWidget(content)

        self.header = PageHeader("Result", "", eyebrow="Results")
        dashboard_button = QPushButton("Dashboard")
        dashboard_button.clicked.connect(self.dashboard_requested.emit)
        self.header.add_action(dashboard_button)
        self.retake_button = QPushButton("Retake quiz")
        self.retake_button.setObjectName("primaryButton")
        self.retake_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.retake_button.clicked.connect(self._retake)
        self.header.add_action(self.retake_button)
        layout.addWidget(self.header)
        self.scroll = scroll

        self.summary_card = Card(padding=26, spacing=20)
        layout.addWidget(self.summary_card)

        summary_row = QHBoxLayout()
        summary_row.setSpacing(28)
        self.ring = ScoreRing(0)
        summary_row.addWidget(self.ring, 0, Qt.AlignmentFlag.AlignVCenter)

        details = QVBoxLayout()
        details.setSpacing(8)
        self.headline = QLabel("")
        self.headline.setObjectName("h2")
        self.headline.setWordWrap(True)
        details.addWidget(self.headline)
        self.detail_label = QLabel("")
        self.detail_label.setObjectName("muted")
        self.detail_label.setWordWrap(True)
        details.addWidget(self.detail_label)
        details.addSpacing(6)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(26)
        self.correct_stat = self._stat_block("Correct", COLORS["success"])
        self.incorrect_stat = self._stat_block("Incorrect", COLORS["danger"])
        self.unanswered_stat = self._stat_block("Unanswered", COLORS["text_muted"])
        self.time_stat = self._stat_block("Time", COLORS["text"])
        for block in (
            self.correct_stat,
            self.incorrect_stat,
            self.unanswered_stat,
            self.time_stat,
        ):
            stats_row.addWidget(block[0])
        stats_row.addStretch(1)
        details.addLayout(stats_row)
        self._stat_rows = {
            "correct": self.correct_stat,
            "incorrect": self.incorrect_stat,
            "unanswered": self.unanswered_stat,
            "time": self.time_stat,
        }
        summary_row.addLayout(details, 1)
        self.summary_card.body.addLayout(summary_row)

        self.review_heading = QLabel("Review answers")
        self.review_heading.setObjectName("h2")
        layout.addWidget(self.review_heading)

        self.review_meta = QLabel("")
        self.review_meta.setObjectName("meta")
        layout.addWidget(self.review_meta)

        self.review_host = QWidget()
        self.review_layout = QVBoxLayout(self.review_host)
        self.review_layout.setContentsMargins(0, 0, 0, 0)
        self.review_layout.setSpacing(10)
        layout.addWidget(self.review_host)
        layout.addStretch(1)

    @staticmethod
    def _stat_block(label: str, color: str):
        block = QWidget()
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        value = QLabel("0")
        value.setObjectName("h2")
        value.setStyleSheet(f"color: {color};")
        caption = QLabel(label)
        caption.setObjectName("meta")
        layout.addWidget(value)
        layout.addWidget(caption)
        return block, value

    # ------------------------------------------------------------------ load

    def load(self, attempt_id: int) -> bool:
        try:
            attempt = self.ctx.attempts.get(attempt_id)
        except NotFoundError as exc:
            dialogs.error(self, "Attempt unavailable", exc.message)
            return False
        self._attempt = attempt
        self._result = result_from_attempt(attempt)
        self._render()
        self.scroll.verticalScrollBar().setValue(0)
        QTimer.singleShot(
            140, lambda: self.ring.animate_to(self._result.percentage)
        )
        return True

    def _render(self) -> None:
        if self._attempt is None or self._result is None:
            return
        result = self._result
        attempt = self._attempt

        self.header.title_label.setText("Result")
        self.header.set_subtitle(
            f"{attempt.quiz.title} · completed {relative_time(attempt.completed_at)}"
        )
        self.ring.set_percentage(result.percentage)

        if result.percentage >= 80:
            headline = "Excellent work."
            tone = "You have a strong grasp of this material."
        elif result.percentage >= 60:
            headline = "Nice job."
            tone = "A quick review of the misses will lock it in."
        elif result.percentage >= 40:
            headline = "Good start."
            tone = "Review the explanations below, then try again."
        else:
            headline = "Keep practising."
            tone = "Read through each explanation and give it another go."
        self.headline.setText(headline)
        self.detail_label.setText(
            f"{tone} You answered {result.correct} of {result.total} "
            f"question{'s' if result.total != 1 else ''} correctly."
        )

        self._stat_rows["correct"][1].setText(str(result.correct))
        self._stat_rows["incorrect"][1].setText(str(result.incorrect))
        self._stat_rows["unanswered"][1].setText(str(result.unanswered))
        self._stat_rows["time"][1].setText(format_duration(attempt.duration_seconds))

        self.review_meta.setText(
            f"{len(result.items)} question{'s' if len(result.items) != 1 else ''} · "
            f"{attempt.score}/{attempt.total_questions} points"
        )

        clear_layout(self.review_layout)
        for index, item in enumerate(result.items, start=1):
            self.review_layout.addWidget(self._review_card(index, item))

    def _review_card(self, index: int, item) -> Card:
        card = Card(padding=18, spacing=10)
        header = QHBoxLayout()
        header.setSpacing(8)
        number = Badge(f"Q{index}", "neutral")
        header.addWidget(number)
        type_badge = Badge(TYPE_LABELS.get(item.question_type, "Question"), "neutral")
        header.addWidget(type_badge)
        header.addStretch(1)

        if not item.answered:
            status = Badge("Skipped", "neutral")
        elif item.is_correct:
            status = Badge("Correct", "success")
        else:
            status = Badge("Incorrect", "danger")
        header.addWidget(status)
        card.body.addLayout(header)

        prompt = QLabel(item.prompt)
        prompt.setObjectName("h3")
        prompt.setWordWrap(True)
        card.body.addWidget(prompt)

        card.body.addWidget(divider())

        answer_row = QHBoxLayout()
        answer_row.setSpacing(10)
        your_label = QLabel("Your answer")
        your_label.setObjectName("meta")
        your_label.setFixedWidth(96)
        answer_row.addWidget(your_label, 0, Qt.AlignmentFlag.AlignTop)
        your_value = QLabel(item.selected_text or "Not answered")
        if not item.answered:
            your_value.setObjectName("muted")
        elif item.is_correct:
            your_value.setStyleSheet(f"color: {COLORS['success']}; font-weight: 600;")
        else:
            your_value.setStyleSheet(f"color: {COLORS['danger']}; font-weight: 600;")
        your_value.setWordWrap(True)
        answer_row.addWidget(your_value, 1)
        card.body.addLayout(answer_row)

        if not item.is_correct:
            correct_row = QHBoxLayout()
            correct_row.setSpacing(10)
            correct_label = QLabel("Correct answer")
            correct_label.setObjectName("meta")
            correct_label.setFixedWidth(96)
            correct_row.addWidget(correct_label, 0, Qt.AlignmentFlag.AlignTop)
            correct_value = QLabel(item.correct_text or "—")
            correct_value.setStyleSheet(f"color: {COLORS['success']}; font-weight: 600;")
            correct_value.setWordWrap(True)
            correct_row.addWidget(correct_value, 1)
            card.body.addLayout(correct_row)

        if item.explanation:
            card.body.addWidget(muted(item.explanation))

        return card

    def _retake(self) -> None:
        if self._attempt is not None:
            self.retake_requested.emit(self._attempt.quiz_id)
