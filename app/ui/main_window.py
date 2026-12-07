"""Main window: ScreenHelp-style top navbar, global hotkeys, tray, and page stack."""

from __future__ import annotations

import os

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QParallelAnimationGroup,
    QPoint,
    QPropertyAnimation,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QPushButton,
    QStackedWidget,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from app.core.config import APP_VERSION
from app.core.context import AppContext
from app.core.hotkeys import GlobalHotkeyManager
from app.core.prompts_store import load_prompts
from app.core.window_privacy import apply_dark_titlebar
from app.ui import dialogs
from app.ui.animations import (
    SlidingNavIndicator,
    SnapshotTransition,
    animations_active,
    set_animations_enabled,
)
from app.ui.backdrop import AppBackdrop
from app.ui.pages.chat import ChatPage
from app.ui.pages.dashboard import DashboardPage
from app.ui.pages.editor import EditorPage
from app.ui.pages.player import PlayerPage
from app.ui.pages.prompts import PromptsPage
from app.ui.pages.results import ResultsPage
from app.ui.pages.settings import SettingsPage
from app.ui.theme import COLORS, app_icon, eye_pixmap, nav_icon, tinted_icon
from app.ui.widgets import apply_accent_glow

PAGE_CHAT = 0
PAGE_PROMPTS = 1
PAGE_DASHBOARD = 2
PAGE_SETTINGS = 3
PAGE_EDITOR = 4
PAGE_PLAYER = 5
PAGE_RESULTS = 6


def _is_offscreen() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").lower() in {"offscreen", "minimal"}


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self._quitting = False
        self._tray: QSystemTrayIcon | None = None
        self._tray_menu: QMenu | None = None
        self._tray_hint_shown = False
        self._allow_offscreen_tray = False
        self._tray_toggle_win_action: QAction | None = None
        self._tray_overlay_action: QAction | None = None
        self._tray_privacy_action: QAction | None = None

        set_animations_enabled(self.ctx.settings.get_bool("animations_enabled", True))
        self.setWindowTitle("HelpAgent — Screen AI companion")
        self.setWindowIcon(app_icon())
        self.resize(1260, 840)
        self.setMinimumSize(1000, 680)

        root = AppBackdrop()
        self._backdrop = root
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_topbar())

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)

        self.chat = ChatPage(ctx)
        self.prompts_page = PromptsPage(ctx)
        self.dashboard = DashboardPage(ctx)
        self.settings_page = SettingsPage(ctx)
        self.editor = EditorPage(ctx)
        self.player = PlayerPage(ctx)
        self.results = ResultsPage(ctx)

        for page in (
            self.chat,
            self.prompts_page,
            self.dashboard,
            self.settings_page,
            self.editor,
            self.player,
            self.results,
        ):
            self.stack.addWidget(page)

        self._shown_once = False
        self._window_animation = None
        self._page_transition = SnapshotTransition(self.stack)
        # Kept for callers/preview tools that ensure transitions settle immediately.
        self._page_veil = self._page_transition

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

        self.hotkeys = GlobalHotkeyManager(self)
        self.hotkeys.triggered.connect(self._on_global_hotkey)

        QShortcut(QKeySequence("Ctrl+S"), self).activated.connect(self._save_current)
        QShortcut(QKeySequence("Ctrl+Shift+N"), self).activated.connect(self._new_chat)
        QShortcut(QKeySequence("Ctrl+Shift+W"), self).activated.connect(self.hide_to_tray)
        QShortcut(QKeySequence("Ctrl+1"), self).activated.connect(self.go_chat)
        QShortcut(QKeySequence("Ctrl+2"), self).activated.connect(self.go_prompts)
        QShortcut(QKeySequence("Ctrl+3"), self).activated.connect(self.go_dashboard)
        QShortcut(QKeySequence("Ctrl+4"), self).activated.connect(self.go_settings)

        self._connect()
        self._setup_tray()
        self._refresh_ai_status()
        self._sync_global_hotkeys()
        self._navigate(PAGE_CHAT, force=True)

    # --------------------------------------------------------------- top bar

    def _build_topbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("topBar")
        bar.setFixedHeight(60)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(20, 0, 20, 0)
        layout.setSpacing(6)

        # Brand mark + two-tone wordmark (echoing ScreenHelp's top navbar).
        brand = QWidget()
        brand_layout = QHBoxLayout(brand)
        brand_layout.setContentsMargins(0, 0, 14, 0)
        brand_layout.setSpacing(9)
        brand.setToolTip(f"HelpAgent v{APP_VERSION} — Screen AI companion")

        mark = QLabel()
        mark.setPixmap(eye_pixmap(26))
        brand_layout.addWidget(mark)

        wordmark = QHBoxLayout()
        wordmark.setContentsMargins(0, 0, 0, 0)
        wordmark.setSpacing(0)
        w_left = QLabel("Help")
        w_left.setObjectName("brandName")
        w_right = QLabel("Agent")
        w_right.setObjectName("brandAccent")
        wordmark.addWidget(w_left)
        wordmark.addWidget(w_right)
        brand_layout.addLayout(wordmark)
        layout.addWidget(brand)

        # Navigation tabs with animated sliding glowing indicator pill.
        self._nav_host = QWidget()
        nav_layout = QHBoxLayout(self._nav_host)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(4)
        self._nav_indicator = SlidingNavIndicator(self._nav_host)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        nav_items = (
            ("Chat", "chat", PAGE_CHAT, "Ctrl+1"),
            ("Prompts", "prompts", PAGE_PROMPTS, "Ctrl+2"),
            ("Library", "dashboard", PAGE_DASHBOARD, "Ctrl+3"),
            ("Settings", "settings", PAGE_SETTINGS, "Ctrl+4"),
        )
        for label, icon_kind, index, shortcut in nav_items:
            btn = self._nav_button(label, icon_kind, index, shortcut)
            btn.setProperty("sliding", "true")
            nav_layout.addWidget(btn)
        self.nav_group.idClicked.connect(self._navigate)
        layout.addWidget(self._nav_host)

        layout.addStretch(1)

        # Right status chip (clickable -> Settings).
        self.status_pill = QPushButton("● AI ready")
        self.status_pill.setObjectName("statusPill")
        self.status_pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_pill.clicked.connect(self.go_settings)
        layout.addWidget(self.status_pill)

        # Hide to system tray button.
        self.tray_button = QPushButton("")
        self.tray_button.setObjectName("quietButton")
        self.tray_button.setIcon(tinted_icon("tray", COLORS["text_muted"], 16))
        self.tray_button.setIconSize(QSize(16, 16))
        self.tray_button.setFixedSize(34, 34)
        self.tray_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.tray_button.setToolTip("Hide to system tray (Ctrl+Shift+W)")
        self.tray_button.clicked.connect(lambda: self.hide_to_tray(notify=True))
        layout.addWidget(self.tray_button)

        # Quick instant-scan button.
        self.quick_scan_btn = QPushButton("")
        self.quick_scan_btn.setObjectName("quietButton")
        self.quick_scan_btn.setIcon(tinted_icon("scan", COLORS["accent_text"], 16))
        self.quick_scan_btn.setIconSize(QSize(16, 16))
        self.quick_scan_btn.setFixedSize(34, 34)
        self.quick_scan_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.quick_scan_btn.setToolTip("Capture screen now with default prompt")
        self.quick_scan_btn.clicked.connect(lambda: self.chat.trigger_screen_capture())
        layout.addWidget(self.quick_scan_btn)

        # Primary glowing CTA: Launch / toggle floating overlay.
        self.overlay_button = QPushButton("Launch overlay")
        self.overlay_button.setObjectName("overlayLaunchBtn")
        self.overlay_button.setProperty("active", "false")
        self.overlay_button.setIcon(tinted_icon("eye", "#FFFFFF", 15))
        self.overlay_button.setIconSize(QSize(15, 15))
        self.overlay_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.overlay_button.clicked.connect(self._toggle_overlay)
        apply_accent_glow(self.overlay_button, blur=20.0, alpha=82)
        layout.addWidget(self.overlay_button)

        return bar

    def _nav_button(
        self, text: str, icon_kind: str, index: int, shortcut: str
    ) -> QPushButton:
        button = QPushButton(text)
        button.setObjectName("navButton")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setIcon(nav_icon(icon_kind))
        button.setIconSize(QSize(16, 16))
        button.setToolTip(f"{text} ({shortcut})")
        self.nav_group.addButton(button, index)
        return button

    def _refresh_ai_status(self) -> None:
        provider = self.ctx.provider()
        ready = self.ctx.has_api_key
        self.status_pill.setProperty("ok", "true" if ready else "false")
        self.status_pill.style().unpolish(self.status_pill)
        self.status_pill.style().polish(self.status_pill)
        if ready:
            model = self.ctx.settings.ai_model(provider.id, provider.default_model)
            short_model = model.split("/")[-1] if model else provider.label
            if len(short_model) > 20:
                short_model = short_model[:19] + "…"
            engine = (
                "Vision"
                if self.ctx.settings.get("capture_engine", "ocr") == "vision"
                else "OCR"
            )
            self.status_pill.setText(f"●  {short_model} · {engine}")
            self.status_pill.setToolTip(
                f"{provider.label} · {model} ({engine} capture)\nClick to open Settings"
            )
        else:
            self.status_pill.setText(f"●  {provider.label} key needed")
            self.status_pill.setToolTip("Add your API key in Settings")

        hotkey = self.ctx.settings.get("hotkey_capture", "Ctrl+Shift+Space")
        toggle_key = self.ctx.settings.get("hotkey_toggle", "Ctrl+Shift+H")
        self.quick_scan_btn.setToolTip(f"Capture screen now ({hotkey})")
        self.overlay_button.setToolTip(f"Toggle private floating overlay ({toggle_key})")

    def _on_overlay_visibility(self, visible: bool) -> None:
        self.overlay_button.setProperty("active", "true" if visible else "false")
        if visible:
            self.overlay_button.setText("Overlay live")
            self.overlay_button.setIcon(tinted_icon("eye", "#6EE7B7", 15))
        else:
            self.overlay_button.setText("Launch overlay")
            self.overlay_button.setIcon(tinted_icon("eye", "#FFFFFF", 15))
        self.overlay_button.style().unpolish(self.overlay_button)
        self.overlay_button.style().polish(self.overlay_button)

    def _toggle_overlay(self) -> None:
        start_pill = self.ctx.settings.get_bool("overlay_start_pill", False)
        self.chat.toggle_overlay(as_pill=start_pill)

    # --------------------------------------------------------- global hotkeys

    def _sync_global_hotkeys(self) -> None:
        settings = self.ctx.settings
        bindings: dict[str, str] = {}
        capture_key = settings.get("hotkey_capture", "Ctrl+Shift+Space").strip()
        region_key = settings.get("hotkey_region", "Ctrl+Shift+S").strip()
        toggle_key = settings.get("hotkey_toggle", "Ctrl+Shift+H").strip()
        if capture_key:
            bindings["capture"] = capture_key
        if region_key:
            bindings["region"] = region_key
        if toggle_key:
            bindings["toggle"] = toggle_key

        for prompt in load_prompts(settings):
            if prompt.shortcut and prompt.shortcut.lower() != capture_key.lower():
                bindings[f"prompt:{prompt.id}"] = prompt.shortcut

        registered, failed = self.hotkeys.sync(bindings)
        self.settings_page.set_hotkey_status(registered, failed)
        self.prompts_page.set_hotkey_failures(failed)

    def _on_global_hotkey(self, action: str) -> None:
        if action == "capture":
            self.chat.trigger_screen_capture()
        elif action == "region":
            self.chat.trigger_screen_capture(mode="region")
        elif action == "toggle":
            self._toggle_overlay()
        elif action.startswith("prompt:"):
            prompt_id = action.split(":", 1)[1]
            self.chat.trigger_screen_capture(prompt_id=prompt_id)

    # ------------------------------------------------------------ system tray

    @property
    def has_tray(self) -> bool:
        return self._tray is not None

    def _build_tray_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.aboutToShow.connect(self._sync_tray_menu)

        self._tray_toggle_win_action = QAction("Open HelpAgent", menu)
        self._tray_toggle_win_action.triggered.connect(self._toggle_window_tray)
        menu.addAction(self._tray_toggle_win_action)

        menu.addSeparator()

        scan_action = QAction("Scan screen now", menu)
        scan_action.triggered.connect(
            lambda: self.chat.trigger_screen_capture(mode="fullscreen")
        )
        menu.addAction(scan_action)

        region_action = QAction("Select region…", menu)
        region_action.triggered.connect(
            lambda: self.chat.trigger_screen_capture(mode="region")
        )
        menu.addAction(region_action)

        menu.addSeparator()

        self._tray_overlay_action = QAction("Show overlay", menu)
        self._tray_overlay_action.triggered.connect(self._toggle_overlay)
        menu.addAction(self._tray_overlay_action)

        pill_action = QAction("Show standby pill", menu)
        pill_action.triggered.connect(lambda: self.chat.show_overlay(as_pill=True))
        menu.addAction(pill_action)

        self._tray_privacy_action = QAction("Privacy mode (only you see this)", menu)
        self._tray_privacy_action.setCheckable(True)
        self._tray_privacy_action.toggled.connect(self._on_tray_privacy_toggled)
        menu.addAction(self._tray_privacy_action)

        menu.addSeparator()

        quit_action = QAction("Quit HelpAgent", menu)
        quit_action.triggered.connect(self._quit_from_tray)
        menu.addAction(quit_action)

        self._tray_menu = menu
        return menu

    def _sync_tray_menu(self) -> None:
        if self._tray_toggle_win_action is not None:
            visible = self.isVisible() and not self.isMinimized()
            self._tray_toggle_win_action.setText(
                "Hide to tray" if visible else "Show HelpAgent"
            )
        if self._tray_overlay_action is not None:
            overlay = self.chat._screen_overlay
            ov_visible = overlay is not None and overlay.isVisible()
            self._tray_overlay_action.setText(
                "Hide overlay" if ov_visible else "Show overlay"
            )
        if self._tray_privacy_action is not None:
            self._tray_privacy_action.blockSignals(True)
            self._tray_privacy_action.setChecked(
                self.ctx.settings.get_bool("overlay_invisible", True)
            )
            self._tray_privacy_action.blockSignals(False)

    def _on_tray_privacy_toggled(self, enabled: bool) -> None:
        self.ctx.settings.set_bool("overlay_invisible", enabled)
        self.chat.sync_overlay_config()
        if self.stack.currentWidget() is self.settings_page:
            self.settings_page.refresh()

    def _setup_tray(self) -> None:
        if _is_offscreen() or not QSystemTrayIcon.isSystemTrayAvailable():
            return
        app = QApplication.instance()
        if app is not None:
            # Keep the event loop running while hidden in the system tray.
            app.setQuitOnLastWindowClosed(False)

        tray = QSystemTrayIcon(app_icon(), self)
        tray.setToolTip("HelpAgent — Screen AI companion")
        tray.setContextMenu(self._build_tray_menu())
        tray.activated.connect(self._on_tray_activated)
        tray.show()
        self._tray = tray

    def _on_tray_activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.restore_from_tray()
        elif reason == QSystemTrayIcon.ActivationReason.MiddleClick:
            self._toggle_overlay()

    def _toggle_window_tray(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide_to_tray(notify=False)
        else:
            self.restore_from_tray()

    def hide_to_tray(self, *, notify: bool = True) -> bool:
        """Hide the main window into the system tray while hotkeys stay active."""
        if self._tray is None:
            self.toast("System tray is unavailable on this desktop")
            return False
        self.hide()
        if notify and not self._tray_hint_shown:
            self._tray_hint_shown = True
            hotkey = self.ctx.settings.get("hotkey_capture", "Ctrl+Shift+Space")
            self._tray.showMessage(
                "HelpAgent is hidden in the tray",
                f"Press {hotkey} anytime to capture your screen. Click the tray icon to reopen.",
                QSystemTrayIcon.MessageIcon.Information,
                2600,
            )
        return True

    def restore_from_tray(self) -> None:
        self.setWindowState(
            (self.windowState() & ~Qt.WindowState.WindowMinimized)
            | Qt.WindowState.WindowActive
        )
        self.showNormal()
        self.setWindowOpacity(1.0)
        self.raise_()
        self.activateWindow()

    def _restore_from_tray(self) -> None:
        self.restore_from_tray()

    def _quit_from_tray(self) -> None:
        self._quitting = True
        self.close()

    # ------------------------------------------------------------- navigation

    def _connect(self) -> None:
        self.dashboard.settings_requested.connect(self.go_settings)
        self.dashboard.open_quiz_requested.connect(self.open_quiz_editor)
        self.dashboard.take_quiz_requested.connect(self.start_quiz)
        self.dashboard.open_attempt_requested.connect(self.show_results)
        self.dashboard.launch_overlay_requested.connect(
            lambda: self.chat.show_overlay(as_pill=False)
        )

        self.editor.toast_requested.connect(self.toast)
        self.editor.back_requested.connect(self.go_dashboard)

        self.player.submitted.connect(self.show_results)
        self.player.back_requested.connect(self.go_dashboard)

        self.results.retake_requested.connect(self.start_quiz)
        self.results.dashboard_requested.connect(self.go_dashboard)

        self.chat.open_settings_requested.connect(self.go_settings)
        self.chat.open_prompts_requested.connect(self.go_prompts)
        self.chat.toast_requested.connect(self.toast)
        self.chat.overlay_visibility_changed.connect(self._on_overlay_visibility)
        self.chat.prompts_updated.connect(self._on_prompts_changed)

        self.prompts_page.prompts_changed.connect(self._on_prompts_changed)
        self.prompts_page.run_prompt_requested.connect(
            lambda pid: self.chat.trigger_screen_capture(prompt_id=pid)
        )
        self.prompts_page.toast_requested.connect(self.toast)

        self.settings_page.settings_changed.connect(self._on_settings_changed)
        self.settings_page.open_prompts_requested.connect(self.go_prompts)
        self.settings_page.toast_requested.connect(self.toast)

    def _can_leave_current(self) -> bool:
        current = self.stack.currentWidget()
        if current is self.editor:
            return self.editor.confirm_leave()
        if current is self.player:
            return self.player.confirm_abandon()
        return True

    def _navigate(self, index: int, force: bool = False) -> bool:
        prev_index = self.stack.currentIndex()
        if (
            not force
            and index != prev_index
            and not self._can_leave_current()
        ):
            self._sync_nav()
            return False

        outgoing = (
            self._page_transition.capture_outgoing()
            if self.isVisible() and index != prev_index
            else None
        )

        self.stack.setCurrentIndex(index)
        self._sync_nav(animate=self.isVisible())
        page = self.stack.currentWidget()

        if page is self.dashboard:
            self.dashboard.refresh()
        elif page is self.settings_page:
            self.settings_page.refresh()
        elif page is self.prompts_page:
            self.prompts_page.refresh()
        elif page is self.chat:
            self.chat.on_shown()

        if outgoing is not None:
            direction = 1 if index >= prev_index else -1
            self._page_transition.start(outgoing, direction=direction)
            if page is self.dashboard:
                QTimer.singleShot(90, self.dashboard.play_entrance)
            elif page is self.prompts_page:
                QTimer.singleShot(90, self.prompts_page.play_entrance)
        return True

    def _sync_nav(self, *, animate: bool = False) -> None:
        current = self.stack.currentIndex()
        active_btn = None
        self.nav_group.setExclusive(False)
        for button in self.nav_group.buttons():
            checked = self.nav_group.id(button) == current
            button.setChecked(checked)
            if checked:
                active_btn = button
        self.nav_group.setExclusive(True)
        if hasattr(self, "_nav_indicator"):
            self._nav_indicator.move_to(active_btn, animate=animate)

    def go_dashboard(self) -> None:
        self._navigate(PAGE_DASHBOARD)

    def go_chat(self) -> None:
        self._navigate(PAGE_CHAT)

    def go_prompts(self) -> None:
        self._navigate(PAGE_PROMPTS)

    def _new_chat(self) -> None:
        if self._navigate(PAGE_CHAT):
            self.chat.new_chat()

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
        set_animations_enabled(self.ctx.settings.get_bool("animations_enabled", True))
        self._backdrop.sync_animation_state()
        self._refresh_ai_status()
        if self.dashboard._initialized:
            self.dashboard.refresh()
        self.chat.refresh_key_state()
        self.chat.sync_overlay_config()
        self._sync_global_hotkeys()

    def _on_prompts_changed(self) -> None:
        self.chat.sync_overlay_config()
        if self.prompts_page._initialized:
            self.prompts_page.refresh()
        self._sync_global_hotkeys()

    # ------------------------------------------------------------------ toast

    def toast(self, text: str, duration_ms: int = 2600) -> None:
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

        if not animations_active():
            self._toast.move(target)
            self._toast_effect.setOpacity(1.0)
            self._toast_timer.start(duration_ms)
            return

        self._toast.move(target.x(), target.y() + 18)
        self._toast_effect.setOpacity(0.0)

        group = QParallelAnimationGroup(self)
        fade = QPropertyAnimation(self._toast_effect, b"opacity", self)
        fade.setDuration(170)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setEasingCurve(QEasingCurve.Type.OutCubic)

        slide = QPropertyAnimation(self._toast, b"pos", self)
        slide.setDuration(270)
        slide.setStartValue(QPoint(target.x(), target.y() + 18))
        slide.setEndValue(target)
        spring = QEasingCurve(QEasingCurve.Type.OutBack)
        spring.setOvershoot(0.75)
        slide.setEasingCurve(spring)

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
            self._toast_anim = None
        if not animations_active():
            self._toast.hide()
            return
        group = QParallelAnimationGroup(self)
        fade = QPropertyAnimation(self._toast_effect, b"opacity", self)
        fade.setDuration(165)
        fade.setStartValue(self._toast_effect.opacity())
        fade.setEndValue(0.0)
        fade.setEasingCurve(QEasingCurve.Type.InCubic)
        slide = QPropertyAnimation(self._toast, b"pos", self)
        slide.setDuration(165)
        slide.setStartValue(self._toast.pos())
        slide.setEndValue(QPoint(self._toast.x(), self._toast.y() + 10))
        slide.setEasingCurve(QEasingCurve.Type.InCubic)
        group.addAnimation(fade)
        group.addAnimation(slide)
        group.finished.connect(self._toast.hide)
        self._toast_anim = group
        group.start()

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
        apply_dark_titlebar(self, "#06080F")
        QTimer.singleShot(0, lambda: self._sync_nav(animate=False))
        if self._shown_once:
            return
        self._shown_once = True
        if animations_active():
            self.setWindowOpacity(0.0)
            animation = QPropertyAnimation(self, b"windowOpacity", self)
            animation.setDuration(240)
            animation.setStartValue(0.0)
            animation.setEndValue(1.0)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._window_animation = animation
            animation.start()
            QTimer.singleShot(60, self.chat.play_welcome_animation)
        QTimer.singleShot(0, lambda: self._page_transition.setGeometry(self.stack.rect()))

    def changeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().changeEvent(event)
        if (
            event.type() == QEvent.Type.WindowStateChange
            and self.isMinimized()
            and self._tray is not None
            and self.ctx.settings.get_bool("hide_on_minimize", False)
            and (self._allow_offscreen_tray or not _is_offscreen())
        ):
            QTimer.singleShot(0, lambda: self.hide_to_tray(notify=True))

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        if hasattr(self, "_nav_indicator"):
            self._sync_nav(animate=False)
        if hasattr(self, "_toast") and self._toast.isVisible():
            self._place_toast()
        if hasattr(self, "_page_transition") and self._page_transition.isVisible():
            self._page_transition.setGeometry(self.stack.rect())

    # ------------------------------------------------------------------ close

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt API
        if (
            not self._quitting
            and self._tray is not None
            and self.ctx.settings.get_bool("minimize_to_tray", True)
            and (self._allow_offscreen_tray or not _is_offscreen())
        ):
            event.ignore()
            self.hide_to_tray(notify=True)
            return

        if not self._can_leave_current():
            event.ignore()
            return

        for page in (self.settings_page, self.chat):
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

        self.hotkeys.shutdown()
        if self._tray is not None:
            self._tray.hide()
            self._tray.deleteLater()
            self._tray = None
        if self._tray_menu is not None:
            self._tray_menu.deleteLater()
            self._tray_menu = None
        app = QApplication.instance()
        if app is not None:
            app.setQuitOnLastWindowClosed(True)
        event.accept()
        if app is not None and not _is_offscreen():
            app.quit()
