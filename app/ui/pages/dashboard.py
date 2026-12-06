"""Dashboard: library statistics, recent quizzes and recent attempts."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.context import AppContext
from app.ui.theme import COLORS
from app.ui.widgets import (
    Alert,
    Card,
    EmptyState,
    ListRow,
    PageHeader,
    StatCard,
    clear_layout,
)
from app.utils.formatting import relative_time


class DashboardPage(QWidget):
    create_requested = Signal()
    history_requested = Signal()
    settings_requested = Signal()
    open_quiz_requested = Signal(int)
    open_attempt_requested = Signal(int)

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(32, 28, 32, 32)
        layout.setSpacing(18)
        scroll.setWidget(content)

        header = PageHeader(
            "Your library",
            "Create a quiz from any topic, or revisit a saved one.",
            eyebrow="Workspace",
        )
        history_button = QPushButton("History")
        history_button.clicked.connect(self.history_requested.emit)
        create_button = QPushButton("Create quiz")
        create_button.setObjectName("primaryButton")
        create_button.setCursor(Qt.CursorShape.PointingHandCursor)
        create_button.clicked.connect(self.create_requested.emit)
        header.add_action(history_button)
        header.add_action(create_button)
        layout.addWidget(header)

        self.banner = Alert()
        layout.addWidget(self.banner)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(14)
        self.quizzes_stat = StatCard("Quizzes", "0")
        self.questions_stat = StatCard("Questions", "0")
        self.attempts_stat = StatCard("Attempts", "0")
        self.average_stat = StatCard("Average score", "—")
        for card in (
            self.quizzes_stat,
            self.questions_stat,
            self.attempts_stat,
            self.average_stat,
        ):
            stats_row.addWidget(card)
        layout.addLayout(stats_row)

        columns = QHBoxLayout()
        columns.setSpacing(18)

        self.recent_quizzes = self._build_section("Recent quizzes", "View all", self.history_requested.emit)
        self.recent_attempts = self._build_section("Recent attempts", "", lambda: None)
        columns.addWidget(self.recent_quizzes[0], 3)
        columns.addWidget(self.recent_attempts[0], 2)
        layout.addLayout(columns)

        layout.addStretch(1)

        self.refresh()

    def _build_section(self, title: str, link_text: str, on_link) -> tuple[Card, QVBoxLayout]:
        card = Card()
        head = QHBoxLayout()
        head.setSpacing(8)
        title_label = QLabel(title)
        title_label.setObjectName("h2")
        head.addWidget(title_label)
        head.addStretch(1)
        if link_text:
            link = QPushButton(link_text)
            link.setObjectName("linkButton")
            link.setCursor(Qt.CursorShape.PointingHandCursor)
            link.clicked.connect(on_link)
            head.addWidget(link)
        card.body.addLayout(head)
        listing = QVBoxLayout()
        listing.setSpacing(2)
        card.body.addLayout(listing)
        card.body.addStretch(1)
        return card, listing

    # ------------------------------------------------------------------ data

    def refresh(self) -> None:
        stats = self.ctx.attempts.stats()
        self.quizzes_stat.set_value(str(stats.quizzes))
        self.questions_stat.set_value(str(stats.questions))
        self.attempts_stat.set_value(str(stats.attempts))
        self.average_stat.set_value(
            f"{stats.average_score}%" if stats.average_score is not None else "—"
        )

        if self.ctx.has_api_key:
            self.banner.clear()
        else:
            provider = self.ctx.provider()
            self.banner.show_message(
                f"Add your {provider.label} API key to generate quizzes with AI.",
                "info",
                "Open settings",
                self.settings_requested.emit,
            )

        quizzes = self.ctx.quizzes.list_all()
        self._fill_quizzes(quizzes[:5])
        self._fill_attempts(self.ctx.attempts.list_recent(limit=5))

    def _fill_quizzes(self, quizzes) -> None:
        listing = self.recent_quizzes[1]
        clear_layout(listing)
        if not quizzes:
            listing.addWidget(
                EmptyState(
                    "+",
                    "No quizzes yet",
                    "Generate a quiz from any topic. Every question stays editable before you save it.",
                    "Create your first quiz",
                    self.create_requested.emit,
                )
            )
            return
        for quiz in quizzes:
            meta = (
                f"{len(quiz.questions)} questions · {quiz.difficulty.title()} · "
                f"{relative_time(quiz.updated_at)}"
            )
            row = ListRow(quiz.title, meta)
            row.clicked.connect(lambda quiz_id=quiz.id: self.open_quiz_requested.emit(quiz_id))
            listing.addWidget(row)

    def _fill_attempts(self, attempts) -> None:
        listing = self.recent_attempts[1]
        clear_layout(listing)
        if not attempts:
            listing.addWidget(
                EmptyState(
                    "0",
                    "No attempts yet",
                    "Take a saved quiz and your scores will show up here.",
                )
            )
            return
        for attempt in attempts:
            meta = (
                f"{attempt.score}/{attempt.total_questions} correct · "
                f"{relative_time(attempt.completed_at)}"
            )
            row = ListRow(attempt.quiz.title, meta, trailing=f"{attempt.percentage}%")
            color = COLORS["success"] if attempt.percentage >= 60 else COLORS["danger"]
            row.trailing_label.setStyleSheet(f"color: {color};")
            row.clicked.connect(
                lambda attempt_id=attempt.id: self.open_attempt_requested.emit(attempt_id)
            )
            listing.addWidget(row)
