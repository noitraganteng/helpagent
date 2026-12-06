"""Main window: sidebar navigation, page stack, toast and close guards."""

from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QParallelAnimationGroup,
    QPoint,
    QPropertyAnimation,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.core.config import APP_VERSION
from app.core.context import AppContext
from app.ui import dialogs
from app.ui.backdrop import AppBackdrop
from app.ui.pages.chat import ChatPage
from app.ui.pages.dashboard import DashboardPage
from app.ui.pages.editor import EditorPage
from app.ui.pages.generator import GeneratorPage
from app.ui.pages.history import HistoryPage
from app.ui.pages.player import PlayerPage
from app.ui.pages.results import ResultsPage
from app.ui.pages.settings import SettingsPage
from app.ui.theme import app_icon, nav_icon

PAGE_DASHBOARD = 0
PAGE_GENERATOR = 1
PAGE_HISTORY = 2
PAGE_SETTINGS = 3
PAGE_EDITOR = 4
PAGE_PLAYER = 5
PAGE_RESULTS = 6
PAGE_CHAT = 7


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle("QuizAI — AI assistant")
        self.setWindowIcon(app_icon())
        self.resize(1240, 860)
        self.setMinimumSize(1024, 700)

        root = AppBackdrop()
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)

        self.dashboard = DashboardPage(ctx)
        self.generator = GeneratorPage(ctx)
        self.history = HistoryPage(ctx)
        self.settings_page = SettingsPage(ctx)
        self.editor = EditorPage(ctx)
        self.player = PlayerPage(ctx)
        self.results = ResultsPage(ctx)
        self.chat = ChatPage(ctx)

        for page in (
            self.dashboard,
            self.generator,
            self.history,
            self.settings_page,
            self.editor,
            self.player,
            self.results,
            self.chat,
        ):
            self.stack.addWidget(page)

        self._shown_once = False
        self._page_animation = None
        self._window_animation = None
        self._page_veil = QWidget(self.stack)
        self._page_veil.setObjectName("pageVeil")
        self._page_veil.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._page_veil.hide()

        self._toast = QLabel(self.centralWidget())
        self._toast.setObjectName("toast")
        self._toast.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._toast.setVisible(False)
        self._toast_effect = QGraphicsOpacityEffect(self._toast)
        self._toast_effect.setOpacity(0.0)
        self._toast.setGraphicsEffect(self._toast_effect)
        self._toast_anim = None
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._fade_out_toast)

        QShortcut(QKeySequence("Ctrl+N"), self).activated.connect(self.go_generator)
        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self._save_current)
        QShortcut(QKeySequence("Ctrl+Shift+N"), self).activated.connect(self._new_chat)
        QShortcut(QKeySequence("Ctrl+1"), self).activated.connect(self.go_chat)
        QShortcut(QKeySequence("Ctrl+2"), self).activated.connect(self.go_dashboard)
        QShortcut(QKeySequence("Ctrl+3"), self).activated.connect(self.go_generator)
        QShortcut(QKeySequence("Ctrl+4"), self).activated.connect(self.go_history)
        QShortcut(QKeySequence("Ctrl+5"), self).activated.connect(self.go_settings)

        self._connect()
        self._refresh_ai_status()
        self._navigate(PAGE_CHAT, force=True)

    # --------------------------------------------------------------- sidebar

    def _build_sidebar(self) -> QWidget:
        sidebar = QWidget()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(232)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(16, 22, 16, 18)
        layout.setSpacing(4)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        mark = QLabel()
        mark.setPixmap(app_icon().pixmap(32, 32))
        brand_row.addWidget(mark)
        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        name = QLabel("quizai")
        name.setObjectName("brandName")
        tag = QLabel("AI assistant")
        tag.setObjectName("brandTag")
        brand_text.addWidget(name)
        brand_text.addWidget(tag)
        brand_row.addLayout(brand_text)
        brand_row.addStretch(1)
        layout.addLayout(brand_row)
        layout.addSpacing(14)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        layout.addWidget(self._nav_button("Chat", PAGE_CHAT))
        for index, label in enumerate(("Dashboard", "Create quiz", "History")):
            layout.addWidget(self._nav_button(label, index))
        layout.addWidget(self._nav_button("Settings", PAGE_SETTINGS))
        self.nav_group.idClicked.connect(self._navigate)

        layout.addStretch(1)

        status_card = QFrame()
        status_card.setObjectName("sidebarCard")
        status_layout = QVBoxLayout(status_card)
        status_layout.setContentsMargins(12, 10, 12, 10)
        status_layout.setSpacing(3)

        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self.status_dot = QLabel("●")
        self.status_dot.setObjectName("statusDot")
        status_row.addWidget(self.status_dot)
        self.status_label = QLabel("AI ready")
        self.status_label.setObjectName("sidebarStatus")
        status_row.addWidget(self.status_label)
        status_row.addStretch(1)
        status_layout.addLayout(status_row)

        self.model_label = QLabel("")
        self.model_label.setObjectName("sidebarStatusMuted")
        status_layout.addWidget(self.model_label)

        manage = QPushButton("Manage settings")
        manage.setObjectName("sidebarLink")
        manage.setCursor(Qt.CursorShape.PointingHandCursor)
        manage.clicked.connect(self.go_settings)
        status_layout.addWidget(manage)
        layout.addWidget(status_card)

        version = QLabel(f"Version {APP_VERSION}")
        version.setObjectName("versionLabel")
        layout.addWidget(version)
        return sidebar

    def _nav_button(self, text: str, index: int) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("navButton")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        icon_kind = {
            "Chat": "chat",
            "Dashboard": "dashboard",
            "Create quiz": "create",
            "History": "history",
            "Settings": "settings",
        }.get(text, "dashboard")
        button.setIcon(nav_icon(icon_kind))
        button.setIconSize(QSize(20, 20))
        self.nav_group.addButton(button, index)
        return button

    def _refresh_ai_status(self) -> None:
        provider = self.ctx.provider()
        ready = self.ctx.has_api_key
        self.status_dot.setProperty("ok", "true" if ready else "false")
        self.status_dot.style().unpolish(self.status_dot)
        self.status_dot.style().polish(self.status_dot)
        if ready:
            self.status_label.setText("AI ready")
            model = self.ctx.settings.ai_model(provider.id, provider.default_model)
            detail = f"{provider.label} · {model}"
            self.model_label.setText(
                self.model_label.fontMetrics().elidedText(
                    detail, Qt.TextElideMode.ElideRight, 178
                )
            )
            self.model_label.setToolTip(detail)
        else:
            self.status_label.setText(f"{provider.label} key needed")
            self.model_label.setText("Open Settings")
            self.model_label.setToolTip("")

    # ------------------------------------------------------------- navigation

    def _connect(self) -> None:
        self.dashboard.create_requested.connect(self.go_generator)
        self.dashboard.history_requested.connect(self.go_history)
        self.dashboard.settings_requested.connect(self.go_settings)
        self.dashboard.open_quiz_requested.connect(self.open_quiz_editor)
        self.dashboard.open_attempt_requested.connect(self.show_results)

        self.generator.generated.connect(self._open_generated_draft)
        self.generator.open_settings_requested.connect(self.go_settings)

        self.editor.toast_requested.connect(self.toast)
        self.editor.back_requested.connect(self.go_dashboard)

        self.player.submitted.connect(self.show_results)
        self.player.back_requested.connect(self.go_dashboard)

        self.results.retake_requested.connect(self.start_quiz)
        self.results.dashboard_requested.connect(self.go_dashboard)

        self.history.new_quiz_requested.connect(self.go_generator)
        self.history.edit_quiz_requested.connect(self.open_quiz_editor)
        self.history.take_quiz_requested.connect(self.start_quiz)
        self.history.view_attempt_requested.connect(self.show_results)

        self.chat.open_settings_requested.connect(self.go_settings)
        self.chat.toast_requested.connect(self.toast)

        self.settings_page.settings_changed.connect(self._on_settings_changed)
        self.settings_page.toast_requested.connect(self.toast)

    def _can_leave_current(self) -> bool:
        current = self.stack.currentWidget()
        if current is self.editor:
            return self.editor.confirm_leave()
        if current is self.player:
            return self.player.confirm_abandon()
        return True

    def _navigate(self, index: int, force: bool = False) -> bool:
        if not force and index != self.stack.currentIndex() and not self._can_leave_current():
            self._sync_nav()
            return False

        self.stack.setCurrentIndex(index)
        self._sync_nav()
        page = self.stack.currentWidget()

        if page is self.dashboard:
            self.dashboard.refresh()
        elif page is self.history:
            self.history.refresh()
        elif page is self.settings_page:
            self.settings_page.refresh()
        elif page is self.generator:
            self.generator.prepare()
        elif page is self.chat:
            self.chat.on_shown()
        self._fade_page()
        return True

    def _fade_page(self) -> None:
        if not self.isVisible() or self.stack.width() <= 0:
            return
        if self._page_animation is not None:
            self._page_animation.stop()
            self._page_animation.deleteLater()
            self._page_animation = None
        self._page_veil.setGraphicsEffect(None)
        self._page_veil.setGeometry(self.stack.rect())
        self._page_veil.raise_()
        self._page_veil.show()

        effect = QGraphicsOpacityEffect(self._page_veil)
        effect.setOpacity(0.72)
        self._page_veil.setGraphicsEffect(effect)

        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(260)
        animation.setStartValue(0.72)
        animation.setEndValue(0.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.finished.connect(self._end_page_fade)
        self._page_animation = animation
        animation.start()

    def _end_page_fade(self) -> None:
        self._page_veil.hide()
        self._page_veil.setGraphicsEffect(None)
        animation = self._page_animation
        self._page_animation = None
        if animation is not None:
            animation.deleteLater()

    def _sync_nav(self) -> None:
        self.nav_group.setExclusive(False)
        for button in self.nav_group.buttons():
            button.setChecked(self.nav_group.id(button) == self.stack.currentIndex())
        self.nav_group.setExclusive(True)

    def go_dashboard(self) -> None:
        self._navigate(PAGE_DASHBOARD)

    def go_chat(self) -> None:
        self._navigate(PAGE_CHAT)

    def _new_chat(self) -> None:
        if self._navigate(PAGE_CHAT):
            self.chat.new_chat()

    def go_generator(self) -> None:
        self._navigate(PAGE_GENERATOR)

    def go_history(self) -> None:
        self._navigate(PAGE_HISTORY)

    def go_settings(self) -> None:
        self._navigate(PAGE_SETTINGS)

    def _save_current(self) -> None:
        if self.stack.currentWidget() is self.editor:
            self.editor.save()

    # ---------------------------------------------------------------- actions

    def open_quiz_editor(self, quiz_id: int) -> None:
        if not self._can_leave_current():
            return
        if self.editor.load_quiz(quiz_id):
            self._navigate(PAGE_EDITOR, force=True)

    def _open_generated_draft(self, outcome) -> None:
        if self.stack.currentWidget() is self.editor and self.editor.is_dirty():
            if not self._can_leave_current():
                self.toast("Generated quiz not opened — your edits are unsaved")
                return
        elif not self._can_leave_current():
            self.toast("Generated quiz not opened")
            return
        self.editor.load_new_draft(outcome.draft, list(outcome.issues))
        self._navigate(PAGE_EDITOR, force=True)
        self.toast("Quiz draft ready — review and save")

    def start_quiz(self, quiz_id: int) -> None:
        if not self._can_leave_current():
            return
        try:
            quiz = self.ctx.quizzes.get(quiz_id)
        except Exception as exc:
            dialogs.error(self, "Quiz unavailable", getattr(exc, "message", str(exc)))
            return
        if not quiz.questions:
            dialogs.error(
                self,
                "Quiz is empty",
                "This quiz has no questions yet. Open it in the editor and add at least one.",
            )
            return
        self.player.load(quiz)
        self._navigate(PAGE_PLAYER, force=True)

    def show_results(self, attempt_id: int) -> None:
        if not self._can_leave_current():
            return
        if self.results.load(attempt_id):
            self._navigate(PAGE_RESULTS, force=True)
        else:
            self.go_dashboard()

    def _on_settings_changed(self) -> None:
        self._refresh_ai_status()
        self.dashboard.refresh()
        self.chat.refresh_key_state()

    # ------------------------------------------------------------------ toast

    def toast(self, text: str, duration_ms: int = 2800) -> None:
        self._toast_timer.stop()
        if self._toast_anim is not None:
            self._toast_anim.stop()
            self._toast_anim.deleteLater()
            self._toast_anim = None
        self._toast.setText(text)
        self._toast.adjustSize()
        target = self._toast_target()
        self._toast.setVisible(True)
        self._toast.raise_()
        self._toast.move(target.x(), target.y() + 12)
        self._toast_effect.setOpacity(0.0)

        group = QParallelAnimationGroup(self)
        fade = QPropertyAnimation(self._toast_effect, b"opacity", self)
        fade.setDuration(180)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        slide = QPropertyAnimation(self._toast, b"pos", self)
        slide.setDuration(240)
        slide.setStartValue(QPoint(target.x(), target.y() + 12))
        slide.setEndValue(target)
        slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        group.addAnimation(fade)
        group.addAnimation(slide)
        group.start()
        self._toast_anim = group
        self._toast_timer.start(duration_ms)

    def _fade_out_toast(self) -> None:
        if not self._toast.isVisible():
            return
        if self._toast_anim is not None:
            self._toast_anim.stop()
            self._toast_anim.deleteLater()
        animation = QPropertyAnimation(self._toast_effect, b"opacity", self)
        animation.setDuration(180)
        animation.setStartValue(1.0)
        animation.setEndValue(0.0)
        animation.setEasingCurve(QEasingCurve.Type.InCubic)
        animation.finished.connect(self._toast.hide)
        self._toast_anim = animation
        animation.start()

    def _toast_target(self) -> QPoint:
        parent = self.centralWidget()
        if parent is None:
            return QPoint(12, 12)
        return QPoint(
            max(12, parent.width() - self._toast.width() - 28),
            max(12, parent.height() - self._toast.height() - 24),
        )

    def _place_toast(self) -> None:
        self._toast.move(self._toast_target())

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if self._shown_once:
            return
        self._shown_once = True
        self.setWindowOpacity(0.0)
        animation = QPropertyAnimation(self, b"windowOpacity", self)
        animation.setDuration(320)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._window_animation = animation
        animation.start()
        QTimer.singleShot(0, lambda: self._page_veil.setGeometry(self.stack.rect()))

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        if hasattr(self, "_toast") and self._toast.isVisible():
            self._place_toast()
        if hasattr(self, "_page_veil") and self._page_veil.isVisible():
            self._page_veil.setGeometry(self.stack.rect())

    # ------------------------------------------------------------------ close

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        if not self._can_leave_current():
            event.ignore()
            return

        for page in (self.generator, self.settings_page, self.chat):
            if page.is_busy() and not page.shutdown(3000):
                if not dialogs.confirm(
                    self,
                    "AI request still running",
                    "An AI request is still in progress. Closing now may interrupt it.\n\n"
                    "Close anyway?",
                    confirm_label="Close anyway",
                    destructive=True,
                ):
                    event.ignore()
                    return
                page.force_stop()
        event.accept()
