"""Library overview: saved items, statistics, and companion quick launch."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.core.context import AppContext
from app.ui.animations import install_card_hover, stagger_fade_in
from app.ui.theme import COLORS, tinted_icon
from app.ui.widgets import (
    Alert,
    Card,
    EmptyState,
    IconTile,
    ListRow,
    PageHeader,
    StatCard,
    build_shortcut_row,
    clear_layout,
)
from app.utils.formatting import relative_time


class DashboardPage(QWidget):
    settings_requested = Signal()
    launch_overlay_requested = Signal()
    open_quiz_requested = Signal(int)
    take_quiz_requested = Signal(int)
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
        layout.setContentsMargins(36, 28, 36, 36)
        layout.setSpacing(18)
        scroll.setWidget(content)

        header = PageHeader(
            "Your library",
            "Overview of your locally stored workspace, saved sets, and scores.",
            eyebrow="LIBRARY",
        )
        overlay_button = QPushButton("Open overlay")
        overlay_button.setObjectName("primaryButton")
        overlay_button.setIcon(tinted_icon("eye", "#FFFFFF", 14))
        overlay_button.setCursor(Qt.CursorShape.PointingHandCursor)
        overlay_button.clicked.connect(self.launch_overlay_requested.emit)
        header.add_action(overlay_button)
        layout.addWidget(header)

        self.banner = Alert()
        layout.addWidget(self.banner)

        # Compact ScreenHelp companion launch strip.
        companion_banner = QFrame()
        companion_banner.setObjectName("heroBanner")
        cb = QHBoxLayout(companion_banner)
        cb.setContentsMargins(20, 14, 20, 14)
        cb.setSpacing(14)
        cb.addWidget(IconTile("eye", size=40, icon_size=19, tone="cyan"))
        cb_text = QVBoxLayout()
        cb_text.setSpacing(2)
        cb_title = QLabel("Live screen help on demand")
        cb_title.setObjectName("h3")
        cb_sub = QLabel(
            "Trigger HelpAgent from any app to capture your screen and stream answers privately."
        )
        cb_sub.setObjectName("muted")
        cb_sub.setWordWrap(True)
        cb_text.addWidget(cb_title)
        cb_text.addWidget(cb_sub)
        cb.addLayout(cb_text, 1)
        self.banner_shortcut_host = QHBoxLayout()
        self.banner_shortcut_host.setSpacing(4)
        cb.addLayout(self.banner_shortcut_host)
        launch_btn = QPushButton("Launch")
        launch_btn.setObjectName("secondaryHeroBtn")
        launch_btn.setIcon(tinted_icon("eye", COLORS["cyan"], 14))
        launch_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        launch_btn.clicked.connect(self.launch_overlay_requested.emit)
        cb.addWidget(launch_btn)
        self.companion_banner = companion_banner
        install_card_hover(companion_banner, color="#38CFFF", radius=18.0)
        layout.addWidget(companion_banner)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(14)
        self.quizzes_stat = StatCard("Saved sets", "0", icon_kind="dashboard")
        self.questions_stat = StatCard("Questions", "0", icon_kind="list")
        self.attempts_stat = StatCard("Attempts", "0", icon_kind="history")
        self.average_stat = StatCard("Average score", "—", icon_kind="spark")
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

        self.recent_quizzes = self._build_section("Saved sets")
        self.recent_attempts = self._build_section("Recent attempts")
        columns.addWidget(self.recent_quizzes[0], 3)
        columns.addWidget(self.recent_attempts[0], 2)
        layout.addLayout(columns)

        layout.addStretch(1)
        self._initialized = False

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if not self._initialized:
            self.refresh()

    def play_entrance(self) -> None:
        stagger_fade_in(
            [
                self.companion_banner,
                self.quizzes_stat,
                self.questions_stat,
                self.attempts_stat,
                self.average_stat,
                self.recent_quizzes[0],
                self.recent_attempts[0],
            ],
            step_ms=36,
            duration=210,
            start=0.1,
        )

    def _build_section(self, title: str) -> tuple[Card, QVBoxLayout]:
        card = Card()
        head = QHBoxLayout()
        head.setSpacing(8)
        title_label = QLabel(title)
        title_label.setObjectName("h2")
        head.addWidget(title_label)
        head.addStretch(1)
        card.body.addLayout(head)
        listing = QVBoxLayout()
        listing.setSpacing(2)
        card.body.addLayout(listing)
        card.body.addStretch(1)
        return card, listing

    # ------------------------------------------------------------------ data

    def refresh(self) -> None:
        self._initialized = True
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
                f"Add your {provider.label} API key in Settings to start using HelpAgent.",
                "info",
                "Open settings",
                self.settings_requested.emit,
            )

        quizzes = self.ctx.quizzes.list_all()
        self._fill_quizzes(quizzes)
        self._fill_attempts(self.ctx.attempts.list_recent(limit=10))
        clear_layout(self.banner_shortcut_host)
        hotkey = self.ctx.settings.get("hotkey_capture", "Ctrl+Shift+Space")
        if hotkey:
            self.banner_shortcut_host.addWidget(build_shortcut_row(hotkey))

    def _fill_quizzes(self, quizzes) -> None:
        listing = self.recent_quizzes[1]
        clear_layout(listing)
        if not quizzes:
            listing.addWidget(
                EmptyState(
                    "✦",
                    "No saved sets",
                    "Any previously saved question sets on this device will appear here.",
                )
            )
            return
        for quiz in quizzes:
            q_count = len(quiz.questions)
            meta = (
                f"{q_count} question{'s' if q_count != 1 else ''} · {quiz.difficulty.title()} · "
                f"{relative_time(quiz.updated_at)}"
            )
            row = ListRow(quiz.title, meta)
            row.clicked.connect(
                lambda quiz_id=quiz.id: self.open_quiz_requested.emit(quiz_id)
            )
            listing.addWidget(row)

    def _fill_attempts(self, attempts) -> None:
        listing = self.recent_attempts[1]
        clear_layout(listing)
        if not attempts:
            listing.addWidget(
                EmptyState(
                    "0",
                    "No attempts yet",
                    "Completed review scores saved on this device appear here.",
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
                lambda attempt_id=attempt.id: self.open_attempt_requested.emit(
                    attempt_id
                )
            )
            listing.addWidget(row)
