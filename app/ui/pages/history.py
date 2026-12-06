"""History: saved quizzes and completed attempts."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.context import AppContext
from app.core.errors import QuizAIError
from app.ui import dialogs
from app.ui.theme import COLORS
from app.ui.widgets import Card, EmptyState, PageHeader
from app.utils.formatting import format_duration, relative_time


class HistoryPage(QWidget):
    new_quiz_requested = Signal()
    edit_quiz_requested = Signal(int)
    take_quiz_requested = Signal(int)
    view_attempt_requested = Signal(int)

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx

        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(16)

        header = PageHeader(
            "History",
            "Everything is stored on this device. Open a quiz to edit it, or review a past score.",
            eyebrow="Library",
        )
        new_button = QPushButton("New quiz")
        new_button.setObjectName("primaryButton")
        new_button.setCursor(Qt.CursorShape.PointingHandCursor)
        new_button.clicked.connect(self.new_quiz_requested.emit)
        header.add_action(new_button)
        layout.addWidget(header)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_quizzes_tab(), "Quizzes")
        self.tabs.addTab(self._build_attempts_tab(), "Attempts")
        self.tabs.currentChanged.connect(lambda _: self._update_actions())
        layout.addWidget(self.tabs, 1)

        self.refresh()

    # ----------------------------------------------------------------- build

    def _build_quizzes_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 14, 0, 0)
        layout.setSpacing(10)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.edit_button = QPushButton("Edit quiz")
        self.edit_button.clicked.connect(self._open_quiz)
        self.take_button = QPushButton("Take quiz")
        self.take_button.clicked.connect(self._take_quiz)
        self.delete_quiz_button = QPushButton("Delete")
        self.delete_quiz_button.setObjectName("dangerButton")
        self.delete_quiz_button.clicked.connect(self._delete_quiz)
        actions.addWidget(self.edit_button)
        actions.addWidget(self.take_button)
        actions.addWidget(self.delete_quiz_button)
        actions.addStretch(1)
        hint = QLabel("Select a quiz to edit or take it.")
        hint.setObjectName("meta")
        actions.addWidget(hint)
        layout.addLayout(actions)

        card = Card(padding=8, spacing=0)
        layout.addWidget(card, 1)

        self.quizzes_table = self._make_table(
            ["Quiz", "Questions", "Difficulty", "Updated"]
        )
        self.quizzes_table.itemActivated.connect(lambda _: self._open_quiz())
        self.quizzes_table.itemSelectionChanged.connect(self._update_actions)
        card.body.addWidget(self.quizzes_table, 1)

        self.quizzes_empty = EmptyState(
            "+",
            "No saved quizzes",
            "Generate a quiz, review the questions, then save it to see it here.",
            "Create a quiz",
            self.new_quiz_requested.emit,
        )
        card.body.addWidget(self.quizzes_empty, 1)
        return tab

    def _build_attempts_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(0, 14, 0, 0)
        layout.setSpacing(10)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.view_button = QPushButton("View results")
        self.view_button.clicked.connect(self._open_attempt)
        self.delete_attempt_button = QPushButton("Delete")
        self.delete_attempt_button.setObjectName("dangerButton")
        self.delete_attempt_button.clicked.connect(self._delete_attempt)
        actions.addWidget(self.view_button)
        actions.addWidget(self.delete_attempt_button)
        actions.addStretch(1)
        hint = QLabel("Open an attempt to review answers and explanations.")
        hint.setObjectName("meta")
        actions.addWidget(hint)
        layout.addLayout(actions)

        card = Card(padding=8, spacing=0)
        layout.addWidget(card, 1)

        self.attempts_table = self._make_table(["Quiz", "Score", "Correct", "Taken", "Time"])
        self.attempts_table.itemActivated.connect(lambda _: self._open_attempt())
        self.attempts_table.itemSelectionChanged.connect(self._update_actions)
        card.body.addWidget(self.attempts_table, 1)

        self.attempts_empty = EmptyState(
            "0",
            "No attempts yet",
            "Take a quiz and your result will be saved here for later review.",
        )
        card.body.addWidget(self.attempts_empty, 1)
        return tab

    def _make_table(self, columns: list[str]) -> QTableWidget:
        table = QTableWidget(0, len(columns))
        table.setHorizontalHeaderLabels(columns)
        table.verticalHeader().setVisible(False)
        table.setShowGrid(False)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        table.setWordWrap(False)
        header = table.horizontalHeader()
        header.setHighlightSections(False)
        header.setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for column in range(1, len(columns)):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.ResizeToContents)
        table.setColumnWidth(0, 320)
        return table

    # ------------------------------------------------------------------ data

    def refresh(self) -> None:
        quizzes = self.ctx.quizzes.list_all()
        attempts = self.ctx.attempts.list_recent()

        self._fill_quizzes(quizzes)
        self._fill_attempts(attempts)

        self.tabs.setTabText(0, f"Quizzes ({len(quizzes)})")
        self.tabs.setTabText(1, f"Attempts ({len(attempts)})")

        self.quizzes_empty.setVisible(not quizzes)
        self.quizzes_table.setVisible(bool(quizzes))
        self.attempts_empty.setVisible(not attempts)
        self.attempts_table.setVisible(bool(attempts))
        self._update_actions()

    def _fill_quizzes(self, quizzes) -> None:
        table = self.quizzes_table
        table.setRowCount(len(quizzes))
        for row, quiz in enumerate(quizzes):
            title = QTableWidgetItem(quiz.title)
            title.setData(Qt.ItemDataRole.UserRole, quiz.id)
            if quiz.description:
                title.setToolTip(quiz.description)
            table.setItem(row, 0, title)
            table.setItem(row, 1, self._cell(str(len(quiz.questions))))
            table.setItem(row, 2, self._cell(quiz.difficulty.title()))
            table.setItem(row, 3, self._cell(relative_time(quiz.updated_at)))
            table.setRowHeight(row, 42)

    def _fill_attempts(self, attempts) -> None:
        table = self.attempts_table
        table.setRowCount(len(attempts))
        for row, attempt in enumerate(attempts):
            title = QTableWidgetItem(attempt.quiz.title)
            title.setData(Qt.ItemDataRole.UserRole, attempt.id)
            table.setItem(row, 0, title)

            score = self._cell(f"{attempt.percentage}%")
            score.setForeground(
                QColor(COLORS["success"] if attempt.percentage >= 60 else COLORS["danger"])
            )
            table.setItem(row, 1, score)
            table.setItem(
                row, 2, self._cell(f"{attempt.score}/{attempt.total_questions}")
            )
            table.setItem(row, 3, self._cell(relative_time(attempt.completed_at)))
            table.setItem(row, 4, self._cell(format_duration(attempt.duration_seconds)))
            table.setRowHeight(row, 42)

    @staticmethod
    def _cell(text: str) -> QTableWidgetItem:
        item = QTableWidgetItem(text)
        item.setTextAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        return item

    # --------------------------------------------------------------- actions

    def _selected_id(self, table: QTableWidget) -> int | None:
        row = table.currentRow()
        if row < 0:
            return None
        item = table.item(row, 0)
        if item is None:
            return None
        value = item.data(Qt.ItemDataRole.UserRole)
        return int(value) if value is not None else None

    def _update_actions(self) -> None:
        quiz_id = self._selected_id(self.quizzes_table)
        attempt_id = self._selected_id(self.attempts_table)
        for button in (self.edit_button, self.take_button, self.delete_quiz_button):
            button.setEnabled(quiz_id is not None)
        for button in (self.view_button, self.delete_attempt_button):
            button.setEnabled(attempt_id is not None)

    def _open_quiz(self) -> None:
        quiz_id = self._selected_id(self.quizzes_table)
        if quiz_id is not None:
            self.edit_quiz_requested.emit(quiz_id)

    def _take_quiz(self) -> None:
        quiz_id = self._selected_id(self.quizzes_table)
        if quiz_id is not None:
            self.take_quiz_requested.emit(quiz_id)

    def _open_attempt(self) -> None:
        attempt_id = self._selected_id(self.attempts_table)
        if attempt_id is not None:
            self.view_attempt_requested.emit(attempt_id)

    def _delete_quiz(self) -> None:
        quiz_id = self._selected_id(self.quizzes_table)
        if quiz_id is None:
            return
        try:
            quiz = self.ctx.quizzes.get(quiz_id)
        except QuizAIError as exc:
            dialogs.error(self, "Quiz unavailable", exc.message)
            return
        attempts = self.ctx.quizzes.attempt_count(quiz_id)
        extra = (
            f"\n\nThis also deletes {attempts} saved attempt(s) for this quiz."
            if attempts
            else ""
        )
        if not dialogs.confirm(
            self,
            "Delete quiz",
            f'Delete "{quiz.title}"? This cannot be undone.{extra}',
            confirm_label="Delete quiz",
            destructive=True,
        ):
            return
        try:
            self.ctx.quizzes.delete(quiz_id)
        except QuizAIError as exc:
            dialogs.error(self, "Could not delete quiz", exc.message)
            return
        self.refresh()

    def _delete_attempt(self) -> None:
        attempt_id = self._selected_id(self.attempts_table)
        if attempt_id is None:
            return
        if not dialogs.confirm(
            self,
            "Delete attempt",
            "Delete this attempt and its answers? The quiz itself is kept. This cannot be undone.",
            confirm_label="Delete attempt",
            destructive=True,
        ):
            return
        try:
            self.ctx.attempts.delete(attempt_id)
        except QuizAIError as exc:
            dialogs.error(self, "Could not delete attempt", exc.message)
            return
        self.refresh()
