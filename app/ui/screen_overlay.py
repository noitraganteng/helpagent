"""ScreenHelp-inspired floating answer overlay and compact standby pill."""

from __future__ import annotations

import contextlib
import math

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QImage,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.core.prompts_store import DEFAULT_PROMPTS, ScreenPrompt
from app.core.screen_reader import OcrResult, detect_question, recognize_array
from app.core.window_privacy import apply_window_privacy, is_privacy_supported
from app.ui.animations import (
    animate_drawer_height,
    animate_geometry,
    animate_slide_fade,
    animations_active,
    fade_in,
)
from app.ui.chat_widgets import MARKDOWN_CSS
from app.ui.screen_capture import (
    capture_full_screen,
    capture_screen_region,
    pixmap_to_jpeg_data_url,
)
from app.ui.theme import COLORS, app_icon, eye_pixmap, glyph_pixmap, tinted_icon
from app.ui.widgets import (
    PulsingDot,
    ThinkingDots,
    apply_accent_glow,
    build_shortcut_row,
    clear_layout,
)
from app.workers.task import Task

_GLOW_PAD = 8

_OVERLAY_MARKDOWN_CSS = MARKDOWN_CSS + """
body { color: #DCE5F8; font-size: 13.5px; line-height: 1.55; }
p { margin: 0 0 8px 0; }
strong { color: #EBF1FD; }
"""


class _ResizeGrip(QWidget):
    """Subtle painted bottom-right corner grip that resizes the overlay."""

    def __init__(self, target: QWidget):
        super().__init__(target)
        self._target = target
        self._start = None
        self._start_size = None
        self.setFixedSize(18, 18)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setToolTip("Drag to resize")

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton:
            self._start = event.globalPosition().toPoint()
            self._start_size = self._target.size()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._start is None or self._start_size is None:
            return
        delta = event.globalPosition().toPoint() - self._start
        width = max(self._target.minimumWidth(), self._start_size.width() + delta.x())
        height = max(self._target.minimumHeight(), self._start_size.height() + delta.y())
        self._target.resize(width, height)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._start = None
        self._start_size = None

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor(140, 165, 225, 110), 1.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        w, h = self.width(), self.height()
        for offset in (5, 10):
            painter.drawLine(w - offset, h - 3, w - 3, h - offset)
        painter.end()


class _FollowupInput(QLineEdit):
    """Follow-up field that requests focus unlock when clicked."""

    focus_requested = Signal()

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        self.focus_requested.emit()
        super().mousePressEvent(event)


class ScreenReaderOverlay(QWidget):
    """Floating glassmorphic answer card & compact standby pill.

    Stays always on top without appearing in Alt+Tab or stealing focus until
    the user explicitly clicks Edit text or types a follow-up question.
    """

    send_text = Signal(str)
    vision_capture_ready = Signal(str, str, str)  # image_data_url, dimensions, prompt_id
    followup_submitted = Signal(str)
    prompt_selected = Signal(str)
    new_thread_requested = Signal()
    privacy_toggled = Signal(bool)
    visibility_changed = Signal(bool)
    stop_requested = Signal()

    EXPANDED_SIZE = QSize(456, 492)
    COLLAPSED_SIZE = QSize(316, 56)
    MIN_SIZE = QSize(368, 300)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setObjectName("screenOverlay")
        self.setWindowTitle("HelpAgent Overlay")
        self.setWindowIcon(app_icon())
        self.setMinimumSize(self.MIN_SIZE)
        self.resize(self.EXPANDED_SIZE)

        self._task: Task | None = None
        self._busy = False
        self._answering = False
        self._detected = ""
        self._full = ""
        self._answer_text = ""
        self._last_dims = ""
        self._last_engine = "ocr"
        self._preview_pixmap: QPixmap | None = None
        self._collapsed = False
        self._morphing = False
        self._positioned = False
        self._drag_offset = None
        self._expanded_size = QSize(self.EXPANDED_SIZE)
        self._win_anim = None
        self._morph_anim = None
        self._focus_transition = False
        self._target_opacity = 0.96
        self._privacy_enabled = True
        self._show_scan_beam = True
        self._capture_engine = "ocr"
        self._default_mode = "fullscreen"
        self._capture_shortcut = "Ctrl+Shift+Space"
        self._region_shortcut = "Ctrl+Shift+S"
        self._prompts: list[ScreenPrompt] = list(DEFAULT_PROMPTS)
        self._active_prompt: ScreenPrompt = self._prompts[0]
        self._source_open = False
        self._caret_on = True
        self._turn_count = 0
        self._shimmer_phase = 0.0

        self._answer_timer = QTimer(self)
        self._answer_timer.setSingleShot(True)
        self._answer_timer.setInterval(36)
        self._answer_timer.timeout.connect(self._flush_answer)

        self._caret_timer = QTimer(self)
        self._caret_timer.setInterval(450)
        self._caret_timer.timeout.connect(self._blink_caret)

        # Active cyan/blue travelling shimmer while reading or streaming (0% idle CPU).
        self._shimmer_timer = QTimer(self)
        self._shimmer_timer.setInterval(33)
        self._shimmer_timer.timeout.connect(self._tick_shimmer)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(_GLOW_PAD, _GLOW_PAD, _GLOW_PAD, _GLOW_PAD)
        outer.setSpacing(0)

        self.pill_bar = self._build_pill_bar()
        self.pill_bar.setVisible(False)
        outer.addWidget(self.pill_bar)

        self.card_shell = QWidget()
        self.card_shell.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        card_layout = QVBoxLayout(self.card_shell)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        self.header = self._build_header()
        card_layout.addWidget(self.header)

        self.body = self._build_body()
        card_layout.addWidget(self.body, 1)

        self.footer = self._build_footer()
        card_layout.addWidget(self.footer)

        outer.addWidget(self.card_shell, 1)

        self.size_grip = _ResizeGrip(self)
        self.size_grip.raise_()

        self._rebuild_quick_prompts()
        self._rebuild_idle_shortcuts()
        self._sync_privacy_ui()
        self._update_footer_meta()
        self._update_buttons()

    # --------------------------------------------------------------- painting

    def _sync_shimmer(self) -> None:
        active = (self._busy or self._answering) and self.isVisible() and animations_active()
        if active:
            if not self._shimmer_timer.isActive():
                self._shimmer_timer.start()
        else:
            self._shimmer_timer.stop()

    def _tick_shimmer(self) -> None:
        self._shimmer_phase = (self._shimmer_phase + 0.085) % (math.pi * 2)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        card = QRectF(self.rect()).adjusted(_GLOW_PAD, _GLOW_PAD, -_GLOW_PAD, -_GLOW_PAD)
        radius = card.height() / 2.0 if self._collapsed else 19.0
        active = self._busy or self._answering
        pulse = 0.5 + 0.5 * math.sin(self._shimmer_phase) if active else 0.0

        # Multi-ring electric-blue ambient drop glow matching ScreenHelp overlay.
        glow_rings = (
            (7.0, QColor(2, 5, 14, 72)),
            (5.0, QColor(59, 130, 246, int(34 + 26 * pulse) if active else 22)),
            (2.5, QColor(56, 207, 255, int(40 + 34 * pulse) if active else 24)),
        )
        painter.setPen(Qt.PenStyle.NoPen)
        for spread, color in glow_rings:
            painter.setBrush(color)
            painter.drawRoundedRect(
                card.adjusted(-spread, -spread, spread, spread),
                radius + spread * 0.65,
                radius + spread * 0.65,
            )

        # Glassmorphic dark obsidian-navy fill.
        bg = QLinearGradient(card.topLeft(), card.bottomLeft())
        bg.setColorAt(0.0, QColor(20, 28, 48, 242))
        bg.setColorAt(0.45, QColor(14, 20, 35, 244))
        bg.setColorAt(1.0, QColor(10, 14, 26, 248))
        painter.setBrush(bg)
        border_color = (
            QColor(59, 130, 246, int(148 + 75 * pulse))
            if active
            else QColor(140, 165, 225, 62)
        )
        painter.setPen(QPen(border_color, 1.2 if active else 1.15))
        painter.drawRoundedRect(card, radius, radius)

        # Crisp top inner highlight sheen (gliding cyan beam while active!).
        sheen_pad = radius * 0.55 if self._collapsed else 20.0
        left_x = card.left() + sheen_pad
        right_x = card.right() - sheen_pad
        if active and right_x > left_x:
            t = 0.5 + 0.5 * math.sin(self._shimmer_phase)
            cx = left_x + (right_x - left_x) * t
            half = max(36.0, (right_x - left_x) * 0.34)
            sheen = QLinearGradient(cx - half, card.top(), cx + half, card.top())
            sheen.setColorAt(0.0, QColor(59, 130, 246, 28))
            sheen.setColorAt(0.5, QColor(56, 207, 255, 245))
            sheen.setColorAt(1.0, QColor(59, 130, 246, 28))
            painter.setPen(QPen(sheen, 2.0))
        else:
            painter.setPen(QPen(QColor(180, 204, 255, 36), 1.0))
        painter.drawLine(
            QPointF(left_x, card.top() + 1.2),
            QPointF(right_x, card.top() + 1.2),
        )
        painter.end()

    # ------------------------------------------------------------------ build

    def _build_pill_bar(self) -> QWidget:
        pill = QWidget()
        pill.setFixedHeight(self.COLLAPSED_SIZE.height() - _GLOW_PAD * 2)
        layout = QHBoxLayout(pill)
        layout.setContentsMargins(12, 0, 8, 0)
        layout.setSpacing(8)

        eye = QLabel()
        eye.setPixmap(eye_pixmap(18))
        eye.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(eye)

        self.pill_dot = PulsingDot(COLORS["success"], size=11)
        layout.addWidget(self.pill_dot)

        self.pill_label = QLabel("Standby")
        self.pill_label.setObjectName("pillLabel")
        self.pill_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self.pill_label, 1)

        self.pill_scan_btn = QPushButton("Scan")
        self.pill_scan_btn.setObjectName("overlayCapture")
        self.pill_scan_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pill_scan_btn.setToolTip("Capture screen now")
        self.pill_scan_btn.clicked.connect(self.trigger_default_capture)
        layout.addWidget(self.pill_scan_btn)

        self.pill_expand_btn = QPushButton("↑")
        self.pill_expand_btn.setObjectName("overlayButton")
        self.pill_expand_btn.setFixedSize(26, 26)
        self.pill_expand_btn.setToolTip("Expand overlay")
        self.pill_expand_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pill_expand_btn.clicked.connect(self._expand)
        layout.addWidget(self.pill_expand_btn)

        pill_close = QPushButton("×")
        pill_close.setObjectName("overlayButton")
        pill_close.setFixedSize(24, 24)
        pill_close.setToolTip("Hide overlay")
        pill_close.setCursor(Qt.CursorShape.PointingHandCursor)
        pill_close.clicked.connect(self.dismiss_animated)
        layout.addWidget(pill_close)
        return pill

    def _build_header(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("overlayHeader")
        frame.setFixedHeight(48)
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(14, 7, 10, 7)
        layout.setSpacing(6)

        eye = QLabel()
        eye.setPixmap(eye_pixmap(20))
        eye.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(eye)

        self.prompt_button = QPushButton(self._active_prompt.title)
        self.prompt_button.setObjectName("overlayPromptBtn")
        self.prompt_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.prompt_button.setToolTip("Switch active screen prompt")
        self.prompt_button.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.prompt_button.clicked.connect(self._open_prompt_menu)
        layout.addWidget(self.prompt_button, 1)

        ai_badge = QFrame()
        ai_badge.setObjectName("overlayAiBadge")
        ai_badge.setFixedHeight(22)
        ai_badge.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        badge_layout = QHBoxLayout(ai_badge)
        badge_layout.setContentsMargins(8, 0, 8, 0)
        badge_layout.setSpacing(3)
        badge_txt = QLabel("✦ AI")
        badge_txt.setObjectName("overlayAiBadgeText")
        badge_txt.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge_layout.addWidget(badge_txt)
        layout.addWidget(ai_badge)

        self.region_button = QPushButton("")
        self.region_button.setObjectName("overlayButton")
        self.region_button.setIcon(tinted_icon("region", COLORS["text_muted"], size=15))
        self.region_button.setIconSize(QSize(15, 15))
        self.region_button.setFixedSize(26, 26)
        self.region_button.setToolTip("Drag to capture a screen region")
        self.region_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.region_button.clicked.connect(self.capture)
        layout.addWidget(self.region_button)

        self.capture_button = QPushButton("Scan")
        self.capture_button.setObjectName("overlayCapture")
        self.capture_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.capture_button.setToolTip("Instant capture with active prompt")
        self.capture_button.clicked.connect(self.trigger_default_capture)
        layout.addWidget(self.capture_button)

        self.min_button = QPushButton("—")
        self.min_button.setObjectName("overlayButton")
        self.min_button.setFixedSize(26, 26)
        self.min_button.setToolTip("Collapse to standby pill (Esc)")
        self.min_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.min_button.clicked.connect(self._toggle_collapsed)
        layout.addWidget(self.min_button)

        self.close_button = QPushButton("×")
        self.close_button.setObjectName("overlayButton")
        self.close_button.setFixedSize(26, 26)
        self.close_button.setToolTip("Hide overlay")
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self.dismiss_animated)
        layout.addWidget(self.close_button)
        return frame

    def _build_body(self) -> QWidget:
        container = QWidget()
        container.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        layout = QVBoxLayout(container)
        layout.setContentsMargins(15, 12, 15, 10)
        layout.setSpacing(9)

        self.stage_stack = QStackedWidget()
        self.stage_stack.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        # ---- Stage 0: Standby / Idle ----
        idle = QWidget()
        idle_layout = QVBoxLayout(idle)
        idle_layout.setContentsMargins(6, 18, 6, 10)
        idle_layout.setSpacing(10)
        idle_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        idle_eye = QLabel()
        idle_eye.setPixmap(eye_pixmap(44, tile=True))
        idle_eye.setAlignment(Qt.AlignmentFlag.AlignCenter)
        idle_layout.addWidget(idle_eye, 0, Qt.AlignmentFlag.AlignHCenter)

        idle_title = QLabel("Watching nothing until you ask")
        idle_title.setObjectName("h3")
        idle_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        idle_layout.addWidget(idle_title)

        idle_sub = QLabel(
            "Press your shortcut or click Scan to stream an instant answer."
        )
        idle_sub.setObjectName("muted")
        idle_sub.setStyleSheet(f"color: {COLORS['text_faint']}; font-size: 12px;")
        idle_sub.setWordWrap(True)
        idle_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        idle_sub.setMinimumWidth(290)
        idle_sub.setMaximumWidth(360)
        idle_layout.addWidget(idle_sub, 0, Qt.AlignmentFlag.AlignHCenter)

        cta_row = QHBoxLayout()
        cta_row.setSpacing(8)
        cta_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        scan_btn = QPushButton("Scan screen")
        scan_btn.setObjectName("primaryButton")
        scan_btn.setIcon(tinted_icon("scan", "#FFFFFF", size=14))
        scan_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        scan_btn.clicked.connect(self.capture_fullscreen)
        apply_accent_glow(scan_btn, blur=18.0, alpha=84)
        cta_row.addWidget(scan_btn)

        region_btn = QPushButton("Select region")
        region_btn.setObjectName("secondaryHeroBtn")
        region_btn.setIcon(tinted_icon("region", COLORS["accent_text"], size=14))
        region_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        region_btn.clicked.connect(self.capture)
        cta_row.addWidget(region_btn)
        idle_layout.addSpacing(2)
        idle_layout.addLayout(cta_row)

        self.idle_shortcut_host = QHBoxLayout()
        self.idle_shortcut_host.setSpacing(6)
        self.idle_shortcut_host.setAlignment(Qt.AlignmentFlag.AlignCenter)
        idle_layout.addSpacing(2)
        idle_layout.addLayout(self.idle_shortcut_host)

        self.quick_prompts_host = QHBoxLayout()
        self.quick_prompts_host.setSpacing(5)
        self.quick_prompts_host.setAlignment(Qt.AlignmentFlag.AlignCenter)
        idle_layout.addSpacing(6)
        idle_layout.addLayout(self.quick_prompts_host)

        self.stage_stack.addWidget(idle)

        # ---- Stage 1: Reading / Scanning ----
        reading = QWidget()
        reading_layout = QVBoxLayout(reading)
        reading_layout.setContentsMargins(4, 14, 4, 14)
        reading_layout.setSpacing(12)
        self.thinking = ThinkingDots("reading your screen..")
        reading_layout.addWidget(self.thinking)
        self.reading_hint = QLabel("")
        self.reading_hint.setObjectName("monoMeta")
        self.reading_hint.setWordWrap(True)
        reading_layout.addWidget(self.reading_hint)
        reading_layout.addStretch(1)
        reading_actions = QHBoxLayout()
        reading_actions.addStretch(1)
        self.reading_stop_btn = QPushButton("Stop")
        self.reading_stop_btn.setObjectName("overlayStop")
        self.reading_stop_btn.setVisible(False)
        self.reading_stop_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reading_stop_btn.clicked.connect(self.stop_requested.emit)
        reading_actions.addWidget(self.reading_stop_btn)
        reading_layout.addLayout(reading_actions)
        self.stage_stack.addWidget(reading)

        # ---- Stage 2: Streamed / Final Answer ----
        answer_stage = QWidget()
        answer_layout = QVBoxLayout(answer_stage)
        answer_layout.setContentsMargins(0, 0, 0, 0)
        answer_layout.setSpacing(6)

        bar = QHBoxLayout()
        bar.setSpacing(5)
        self.turn_label = QLabel("✦ ANSWER")
        self.turn_label.setObjectName("eyebrow")
        bar.addWidget(self.turn_label)
        bar.addStretch(1)

        self.source_toggle = QPushButton("Source")
        self.source_toggle.setObjectName("overlayMiniBtn")
        self.source_toggle.setCheckable(True)
        self.source_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.source_toggle.setToolTip("Inspect or edit captured OCR text")
        self.source_toggle.toggled.connect(self._set_source_open)
        bar.addWidget(self.source_toggle)

        self.new_thread_btn = QPushButton("New")
        self.new_thread_btn.setObjectName("overlayMiniBtn")
        self.new_thread_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_thread_btn.setToolTip("Start a fresh chat context")
        self.new_thread_btn.clicked.connect(self._on_new_thread)
        bar.addWidget(self.new_thread_btn)

        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("overlayStop")
        self.stop_button.setVisible(False)
        self.stop_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop_button.clicked.connect(self.stop_requested.emit)
        bar.addWidget(self.stop_button)

        self.answer_copy = QPushButton("Copy")
        self.answer_copy.setObjectName("overlayMiniBtn")
        self.answer_copy.setEnabled(False)
        self.answer_copy.setCursor(Qt.CursorShape.PointingHandCursor)
        self.answer_copy.clicked.connect(self._copy_answer)
        bar.addWidget(self.answer_copy)
        answer_layout.addLayout(bar)

        self.answer = QTextBrowser()
        self.answer.setObjectName("overlayAnswer")
        self.answer.setOpenExternalLinks(True)
        self.answer.setPlaceholderText("The assistant's answer streams here.")
        self.answer.setMinimumHeight(90)
        answer_layout.addWidget(self.answer, 1)
        self.stage_stack.addWidget(answer_stage)

        layout.addWidget(self.stage_stack, 1)

        # ---- Collapsible OCR / Source Inspection Drawer ----
        self.source_drawer = QFrame()
        self.source_drawer.setObjectName("overlaySourceDrawer")
        self.source_drawer.setVisible(False)
        drawer = QVBoxLayout(self.source_drawer)
        drawer.setContentsMargins(10, 9, 10, 9)
        drawer.setSpacing(6)

        self.preview = QLabel("No capture yet")
        self.preview.setObjectName("overlayPreview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setFixedHeight(66)
        drawer.addWidget(self.preview)

        self.editor = QPlainTextEdit()
        self.editor.setObjectName("overlayEditor")
        self.editor.setReadOnly(True)
        self.editor.setPlaceholderText(
            "Recognized screen text appears here. Press Edit text to adjust."
        )
        self.editor.setMinimumHeight(64)
        self.editor.setMaximumHeight(110)
        self.editor.textChanged.connect(self._update_buttons)
        drawer.addWidget(self.editor)

        self.all_check = QCheckBox("Use all recognized text")
        self.all_check.setEnabled(False)
        self.all_check.toggled.connect(self._toggle_full_text)
        drawer.addWidget(self.all_check)

        actions = QHBoxLayout()
        actions.setSpacing(6)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setObjectName("quietButton")
        self.copy_button.setEnabled(False)
        self.copy_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_button.clicked.connect(self._copy)
        actions.addWidget(self.copy_button)

        self.edit_button = QPushButton("Edit text")
        self.edit_button.setObjectName("quietButton")
        self.edit_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.edit_button.setToolTip(
            "Take keyboard focus to correct the recognized text."
        )
        self.edit_button.clicked.connect(self._begin_edit)
        actions.addWidget(self.edit_button)

        actions.addStretch(1)

        self.send_button = QPushButton("Send to chat")
        self.send_button.setObjectName("overlayCapture")
        self.send_button.setEnabled(False)
        self.send_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_button.clicked.connect(self._send)
        actions.addWidget(self.send_button)
        drawer.addLayout(actions)
        layout.addWidget(self.source_drawer)

        # Compact inline alert/status line (shown for errors/warnings/feedback).
        self.status = QLabel("")
        self.status.setObjectName("overlayStatus")
        self.status.setWordWrap(True)
        self.status.setVisible(False)
        layout.addWidget(self.status)

        # ---- Inline Follow-up Chat Input ----
        self.followup_frame = QFrame()
        self.followup_frame.setObjectName("overlayFollowupFrame")
        follow_layout = QHBoxLayout(self.followup_frame)
        follow_layout.setContentsMargins(6, 3, 4, 3)
        follow_layout.setSpacing(4)

        self.followup_input = _FollowupInput()
        self.followup_input.setObjectName("overlayFollowupInput")
        self.followup_input.setPlaceholderText("Ask a follow-up…")
        self.followup_input.focus_requested.connect(self._unlock_focus_for_followup)
        self.followup_input.returnPressed.connect(self._submit_followup)
        self.followup_input.textChanged.connect(self._update_buttons)
        follow_layout.addWidget(self.followup_input, 1)

        self.followup_send_btn = QPushButton("")
        self.followup_send_btn.setObjectName("overlayButton")
        self.followup_send_btn.setIcon(tinted_icon("send", COLORS["accent_text"], size=14))
        self.followup_send_btn.setIconSize(QSize(14, 14))
        self.followup_send_btn.setFixedSize(28, 28)
        self.followup_send_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.followup_send_btn.setToolTip("Send follow-up question")
        self.followup_send_btn.setEnabled(False)
        self.followup_send_btn.clicked.connect(self._submit_followup)
        follow_layout.addWidget(self.followup_send_btn)
        layout.addWidget(self.followup_frame)

        return container

    def _build_footer(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("overlayFooter")
        frame.setFixedHeight(32)
        layout = QHBoxLayout(frame)
        layout.setContentsMargins(14, 0, 18, 0)
        layout.setSpacing(6)

        cam = QLabel()
        cam.setPixmap(glyph_pixmap("camera", COLORS["text_faint"], size=13, stroke=1.6))
        cam.setStyleSheet("background: transparent;")
        layout.addWidget(cam)

        self.footer_meta = QLabel("standby · ocr")
        self.footer_meta.setObjectName("overlayFooterMeta")
        self.footer_meta.setCursor(Qt.CursorShape.PointingHandCursor)
        self.footer_meta.setToolTip("Click to toggle captured text source")
        self.footer_meta.mousePressEvent = lambda _e: self.source_toggle.toggle()  # type: ignore[method-assign]
        layout.addWidget(self.footer_meta)

        layout.addStretch(1)

        self.privacy_button = QPushButton("only you see this")
        self.privacy_button.setObjectName("overlayPrivacyBtn")
        self.privacy_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.privacy_button.setToolTip(
            "Toggle hiding this overlay from screen sharing & recordings"
        )
        self.privacy_button.clicked.connect(self._toggle_privacy)
        layout.addWidget(self.privacy_button)
        return frame

    def _switch_stage(self, index: int) -> None:
        if self.stage_stack.currentIndex() == index:
            return
        self.stage_stack.setCurrentIndex(index)
        page = self.stage_stack.widget(index)
        if self.isVisible() and page is not None:
            fade_in(page, duration=175, start=0.25)

    # ------------------------------------------------------------ configuration

    def configure(
        self,
        *,
        prompts: list[ScreenPrompt] | None = None,
        active_prompt_id: str | None = None,
        capture_mode: str | None = None,
        capture_engine: str | None = None,
        capture_shortcut: str | None = None,
        region_shortcut: str | None = None,
        privacy_enabled: bool | None = None,
        opacity_percent: int | None = None,
        show_scan_beam: bool | None = None,
    ) -> None:
        if prompts:
            self._prompts = list(prompts)
        if active_prompt_id is not None:
            for item in self._prompts:
                if item.id == active_prompt_id:
                    self._active_prompt = item
                    break
            else:
                self._active_prompt = self._prompts[0]
        elif self._active_prompt.id not in {p.id for p in self._prompts}:
            self._active_prompt = self._prompts[0]

        if capture_mode in {"fullscreen", "region"}:
            self._default_mode = capture_mode
        if capture_engine in {"ocr", "vision"}:
            self._capture_engine = capture_engine
        if capture_shortcut is not None:
            self._capture_shortcut = capture_shortcut
        if region_shortcut is not None:
            self._region_shortcut = region_shortcut
        if show_scan_beam is not None:
            self._show_scan_beam = bool(show_scan_beam)
        if opacity_percent is not None:
            self._target_opacity = max(0.65, min(1.0, opacity_percent / 100.0))
            if self.isVisible():
                self.setWindowOpacity(self._target_opacity)
        if privacy_enabled is not None:
            self._privacy_enabled = bool(privacy_enabled)
            self._apply_privacy_flag()
            self._sync_privacy_ui()

        self._sync_prompt_title()
        self._rebuild_quick_prompts()
        self._rebuild_idle_shortcuts()
        self._update_footer_meta()
        self._sync_shimmer()

    def set_turn_count(self, turns: int) -> None:
        self._turn_count = max(0, int(turns))
        if self._turn_count > 1:
            self.turn_label.setText(f"✦ ANSWER · {self._turn_count} TURNS")
        else:
            self.turn_label.setText("✦ ANSWER")

    def active_prompt(self) -> ScreenPrompt:
        return self._active_prompt

    def set_active_prompt(self, prompt_id: str) -> None:
        for item in self._prompts:
            if item.id == prompt_id:
                self._active_prompt = item
                self._sync_prompt_title()
                self._rebuild_quick_prompts()
                self.prompt_selected.emit(item.id)
                return

    def _sync_prompt_title(self) -> None:
        title = self._active_prompt.title
        elided = self.prompt_button.fontMetrics().elidedText(
            title, Qt.TextElideMode.ElideRight, 195
        )
        self.prompt_button.setText(f"{elided} ▾")
        self.prompt_button.setToolTip(f"{title} — click to switch prompt")

    def _open_prompt_menu(self) -> None:
        menu = QMenu(self)
        for prompt in self._prompts:
            label = prompt.title
            if prompt.shortcut:
                label += f"    {prompt.shortcut}"
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(prompt.id == self._active_prompt.id)
            action.triggered.connect(
                lambda _=False, pid=prompt.id: self.set_active_prompt(pid)
            )
        menu.exec(self.prompt_button.mapToGlobal(self.prompt_button.rect().bottomLeft()))

    def _rebuild_quick_prompts(self) -> None:
        clear_layout(self.quick_prompts_host)
        for prompt in self._prompts[:4]:
            btn = QPushButton(prompt.short_label)
            btn.setObjectName("chipButton")
            btn.setCheckable(True)
            btn.setChecked(prompt.id == self._active_prompt.id)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setToolTip(prompt.title)
            btn.clicked.connect(
                lambda _=False, pid=prompt.id: self.set_active_prompt(pid)
            )
            self.quick_prompts_host.addWidget(btn)

    def _rebuild_idle_shortcuts(self) -> None:
        clear_layout(self.idle_shortcut_host)
        shortcut = self._capture_shortcut or "Ctrl+Shift+Space"
        lbl = QLabel("Trigger with")
        lbl.setObjectName("meta")
        lbl.setStyleSheet(f"color: {COLORS['text_faint']}; font-size: 11px;")
        self.idle_shortcut_host.addWidget(lbl)
        self.idle_shortcut_host.addWidget(build_shortcut_row(shortcut, accent_first=True))

    def _toggle_privacy(self) -> None:
        self._privacy_enabled = not self._privacy_enabled
        self._apply_privacy_flag()
        self._sync_privacy_ui()
        self.privacy_toggled.emit(self._privacy_enabled)

    def _apply_privacy_flag(self) -> None:
        if self.isVisible():
            apply_window_privacy(self, self._privacy_enabled)

    def _sync_privacy_ui(self) -> None:
        if self._privacy_enabled:
            self.privacy_button.setText("only you see this")
            self.privacy_button.setIcon(
                tinted_icon("eye_off", "#7AA2E8", size=12, stroke=1.7)
            )
            self.privacy_button.setProperty("private", "true")
            if not is_privacy_supported():
                self.privacy_button.setToolTip(
                    "Capture exclusion uses Windows 10/11 SetWindowDisplayAffinity."
                )
        else:
            self.privacy_button.setText("screen visible")
            self.privacy_button.setIcon(
                tinted_icon("eye", COLORS["text_faint"], size=12, stroke=1.7)
            )
            self.privacy_button.setProperty("private", "false")
        self.privacy_button.setIconSize(QSize(13, 13))
        self.privacy_button.style().unpolish(self.privacy_button)
        self.privacy_button.style().polish(self.privacy_button)

    def _update_footer_meta(self) -> None:
        engine_tag = "vision" if self._last_engine == "vision" else "ocr"
        if self._last_dims:
            self.footer_meta.setText(f"captured · {self._last_dims}")
            self.footer_meta.setToolTip(
                f"Captured {self._last_dims} ({engine_tag}) — click to view/edit source text"
            )
        else:
            mode_tag = "vision" if self._capture_engine == "vision" else "ocr"
            self.footer_meta.setText(f"standby · {mode_tag}")

    # --------------------------------------------------------------- showing

    def show_overlay(self, *, as_pill: bool = False) -> None:
        if as_pill and not self._collapsed:
            self._collapse(animate=False)
        elif not as_pill and self._collapsed:
            self._expand(animate=False)
        if not self._positioned:
            self._place_default()
        was_visible = self.isVisible()
        target_pos = self.pos()
        if self._win_anim is not None:
            with contextlib.suppress(RuntimeError):
                self._win_anim.stop()
            self._win_anim = None
        self.show()
        self.raise_()
        self._apply_privacy_flag()
        self.visibility_changed.emit(True)
        if not was_visible:
            self._win_anim = animate_slide_fade(
                self,
                target_pos=target_pos,
                start_offset=QPoint(0, 18),
                duration=220,
                start_opacity=0.0,
                end_opacity=self._target_opacity,
                curve=QEasingCurve.Type.OutCubic,
                on_finished=lambda: setattr(self, "_win_anim", None),
            )
        self._sync_shimmer()

    def dismiss_animated(self) -> None:
        """Slide gently down and fade out when dismissed by the user."""
        if not self.isVisible():
            return
        if not animations_active():
            self.hide()
            return
        origin = self.pos()
        if self._win_anim is not None:
            with contextlib.suppress(RuntimeError):
                self._win_anim.stop()
            self._win_anim = None

        def finish() -> None:
            self._win_anim = None
            self.hide()
            self.move(origin)
            self.setWindowOpacity(self._target_opacity)

        self._win_anim = animate_slide_fade(
            self,
            target_pos=origin + QPoint(0, 14),
            start_offset=QPoint(0, -14),
            duration=150,
            start_opacity=self.windowOpacity(),
            end_opacity=0.0,
            curve=QEasingCurve.Type.InCubic,
            on_finished=finish,
        )

    def show_pill(self) -> None:
        self.show_overlay(as_pill=True)

    def _place_default(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            x = area.right() - self.width() - 28
            y = area.bottom() - self.height() - 28
            self.move(max(area.left() + 16, x), max(area.top() + 16, y))
        self._positioned = True

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        self._apply_privacy_flag()
        self._sync_shimmer()
        self.visibility_changed.emit(True)

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().hideEvent(event)
        self._shimmer_timer.stop()
        if not self._focus_transition:
            self._lock_focus()
            self.visibility_changed.emit(False)

    # -------------------------------------------------------------- capture

    def trigger_default_capture(self) -> None:
        """Run whichever capture mode the user configured (fullscreen or region)."""
        if self._default_mode == "region":
            self.capture()
        else:
            self.capture_fullscreen()

    def capture_fullscreen(self, prompt_id: str | None = None) -> None:
        """One-shot full-screen capture with optional sweeping cyan scan beam."""
        if self._busy or self._answering:
            return
        if prompt_id:
            self.set_active_prompt(prompt_id)
        if self._collapsed:
            self._expand(animate=False)
        if not self._positioned:
            self._place_default()

        was_visible = self.isVisible()
        if was_visible:
            self.hide()
            QApplication.processEvents()
        try:
            pixmap, error = capture_full_screen(
                show_beam=self._show_scan_beam,
                private=self._privacy_enabled,
            )
        finally:
            self.show()
            self.raise_()
            self._apply_privacy_flag()
            self.setWindowOpacity(self._target_opacity)

        if error:
            self._set_status(error, "error")
            return
        if pixmap is None:
            return
        self._process_captured_pixmap(pixmap)

    def capture(self, prompt_id: str | None = None) -> None:
        """Drag-select a screen region and analyze it."""
        if self._busy or self._answering:
            return
        if prompt_id:
            self.set_active_prompt(prompt_id)
        if self._collapsed:
            self._expand(animate=False)
        if not self._positioned:
            self._place_default()

        self.hide()
        QApplication.processEvents()
        try:
            pixmap, error = capture_screen_region()
        finally:
            self.show()
            self.raise_()
            self._apply_privacy_flag()
            self.setWindowOpacity(self._target_opacity)

        if error:
            self._set_status(error, "error")
            return
        if pixmap is None:
            return
        self._process_captured_pixmap(pixmap)

    def _process_captured_pixmap(self, pixmap: QPixmap) -> None:
        self._preview_pixmap = pixmap
        self._last_dims = f"{pixmap.width()}×{pixmap.height()}"
        self._last_engine = self._capture_engine
        self._set_preview(pixmap)
        self._update_footer_meta()
        self.status.setVisible(False)

        if self._capture_engine == "vision":
            data_url = pixmap_to_jpeg_data_url(pixmap)
            if not data_url:
                self._set_status("Could not encode the captured image.", "error")
                return
            self.thinking.set_text("reading your screen..")
            self.reading_hint.setText(
                f"{self._active_prompt.title}  ·  {self._last_dims} vision"
            )
            self._switch_stage(1)
            self.editor.setPlainText(f"[Screen capture · {self._last_dims}]")
            self.vision_capture_ready.emit(
                data_url, self._last_dims, self._active_prompt.id
            )
            return

        self._start_ocr(pixmap)

    @staticmethod
    def _run_ocr(image) -> OcrResult:
        return recognize_array(image)

    def _start_ocr(self, pixmap: QPixmap) -> None:
        import numpy as np  # Lazy import so startup & Vision mode skip numpy cost.

        image = pixmap.toImage().convertToFormat(QImage.Format.Format_RGB888)
        width, height = image.width(), image.height()
        if width <= 0 or height <= 0:
            self._set_status(
                "The screen image could not be prepared for reading.", "error"
            )
            return
        stride = image.bytesPerLine()
        raw = np.frombuffer(image.constBits(), dtype=np.uint8, count=stride * height)
        rgb = raw.reshape(height, stride)[:, : width * 3].reshape(height, width, 3)
        bgr = np.ascontiguousarray(rgb[:, :, ::-1])

        self._set_busy(True)
        self.thinking.set_text("reading your screen..")
        self.reading_hint.setText(f"{self._active_prompt.title}  ·  {self._last_dims}")
        self._switch_stage(1)
        self._set_status("Reading the screen…", "muted", show=False)

        self._task = Task(lambda: self._run_ocr(bgr), self)
        self._task.succeeded.connect(self._on_ocr_ready)
        self._task.failed.connect(self._on_ocr_failed)
        self._task.finished.connect(self._on_ocr_finished)
        self._task.start()

    def _on_ocr_ready(self, result: OcrResult) -> None:
        self._set_busy(False)
        detected = detect_question(result.text)
        self._apply_result(
            self._preview_pixmap,
            detected,
            result.text,
            result.lines,
            result.confidence,
        )
        if self.editor.toPlainText().strip():
            self._send()
        else:
            self.source_toggle.setChecked(True)
            self._switch_stage(2)

    def _on_ocr_failed(self, message: str) -> None:
        self._set_status(message, "error", show=True)
        self.source_toggle.setChecked(True)
        self._switch_stage(2)

    def _on_ocr_finished(self) -> None:
        self._set_busy(False)
        if self._task is not None:
            self._task.deleteLater()
            self._task = None

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        enabled = not busy and not self._answering
        self.capture_button.setEnabled(enabled)
        self.region_button.setEnabled(enabled)
        self.pill_scan_btn.setEnabled(enabled)
        self.capture_button.setText("Reading…" if busy else "Scan")
        self.pill_label.setText(
            "Reading…" if busy else ("Answering…" if self._answering else "Standby")
        )
        self.pill_dot.set_color(
            COLORS["cyan"] if (busy or self._answering) else COLORS["success"]
        )
        self._update_buttons()
        self._sync_shimmer()
        self.update()

    def notify(self, message: str, tone: str = "info") -> None:
        self._set_status(message, tone, show=True)
        if tone in {"warning", "error"} and self.editor.toPlainText().strip():
            self.source_toggle.setChecked(True)
            if self.stage_stack.currentIndex() == 1:
                self._switch_stage(2)

    # ------------------------------------------------------------- results

    def _apply_result(
        self,
        preview: QPixmap | None,
        detected: str,
        full_text: str,
        lines: int,
        confidence: float,
    ) -> None:
        self._detected = (detected or "").strip()
        self._full = (full_text or "").strip()
        if preview is not None:
            self._last_dims = f"{preview.width()}×{preview.height()}"
            self._set_preview(preview)
            self._update_footer_meta()

        self.all_check.blockSignals(True)
        self.all_check.setChecked(bool(self._full) and not self._detected)
        self.all_check.setEnabled(
            bool(self._detected and self._full and self._detected != self._full)
        )
        self.all_check.blockSignals(False)

        self.editor.setPlainText(self._detected or self._full)
        self._update_buttons()

        if not self._full:
            self._set_status(
                "No text was recognized. Try Vision mode or drag a clearer region.",
                "error",
                show=True,
            )
            return
        detail = f"{lines} line{'s' if lines != 1 else ''}"
        if confidence:
            detail += f" · {confidence:.0%}"
        self._set_status(f"{detail} recognized", "ok", show=False)

    def _set_preview(self, pixmap: QPixmap) -> None:
        scaled = pixmap.scaled(
            380,
            60,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.preview.setPixmap(scaled)

    def _set_source_open(self, opened: bool) -> None:
        self._source_open = bool(opened)
        animate_drawer_height(
            self.source_drawer,
            opening=self._source_open,
            target_height=255,
            duration=180,
        )

    def _set_status(self, text: str, tone: str = "muted", *, show: bool = True) -> None:
        colors = {
            "muted": COLORS["text_muted"],
            "ok": COLORS["success"],
            "error": COLORS["danger"],
            "info": COLORS["accent_text"],
            "warning": COLORS["warning"],
        }
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {colors.get(tone, colors['muted'])};")
        self.status.setVisible(bool(show and text))

    def _update_buttons(self) -> None:
        has_text = bool(self.editor.toPlainText().strip())
        self.copy_button.setEnabled(has_text)
        self.send_button.setEnabled(has_text and not self._answering and not self._busy)
        has_followup = bool(self.followup_input.text().strip())
        self.followup_send_btn.setEnabled(
            has_followup and not self._answering and not self._busy
        )

    def _toggle_full_text(self, checked: bool) -> None:
        if checked:
            self.editor.setPlainText(self._full)
        else:
            self.editor.setPlainText(self._detected or self._full)

    def _copy(self) -> None:
        text = self.editor.toPlainText().strip()
        if not text:
            return
        QApplication.clipboard().setText(text)
        self._set_status("Captured text copied.", "info", show=True)

    def _unlock_focus_window(self) -> None:
        if not (self.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus):
            self.activateWindow()
            return
        self._focus_transition = True
        try:
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
            self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, False)
            self.show()
            self.raise_()
            self.activateWindow()
            self._apply_privacy_flag()
        finally:
            self._focus_transition = False

    def _begin_edit(self) -> None:
        if not self.editor.isReadOnly():
            return
        self._unlock_focus_window()
        self.editor.setReadOnly(False)
        self.editor.setFocus()
        self.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.edit_button.setText("Editing")
        self.edit_button.setEnabled(False)

    def _unlock_focus_for_followup(self) -> None:
        self._unlock_focus_window()
        self.followup_input.setFocus()

    def _lock_focus(self) -> None:
        if not self.editor.isReadOnly():
            self.editor.setReadOnly(True)
            self.edit_button.setText("Edit text")
            self.edit_button.setEnabled(True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        if not (self.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus):
            self._focus_transition = True
            try:
                was_visible = self.isVisible()
                self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)
                if was_visible:
                    self.show()
                    self.raise_()
                    self._apply_privacy_flag()
            finally:
                self._focus_transition = False

    def _send(self) -> None:
        if self._busy or self._answering:
            return
        text = self.editor.toPlainText().strip()
        if not text:
            return
        self._set_status("Sending…", "info", show=False)
        self.send_text.emit(text)

    def _submit_followup(self) -> None:
        if self._busy or self._answering:
            return
        text = self.followup_input.text().strip()
        if not text:
            return
        self.followup_input.clear()
        self._lock_focus()
        self.followup_submitted.emit(text)

    def _on_new_thread(self) -> None:
        if self._busy or self._answering:
            return
        self._answer_text = ""
        self._detected = ""
        self._full = ""
        self._last_dims = ""
        self._turn_count = 0
        self.answer.clear()
        self.editor.clear()
        self.preview.setPixmap(QPixmap())
        self.preview.setText("No capture yet")
        self.answer_copy.setEnabled(False)
        self.source_toggle.setChecked(False)
        self.status.setVisible(False)
        self.turn_label.setText("✦ ANSWER")
        self._switch_stage(0)
        self._update_footer_meta()
        self.new_thread_requested.emit()

    # --------------------------------------------------------------- answer

    def begin_answer(self, *, label: str = "") -> None:
        self._answering = True
        self._answer_text = ""
        self._caret_on = True
        self._answer_timer.stop()
        self.answer.clear()
        self.answer_copy.setEnabled(False)
        self.stop_button.setVisible(True)
        self.stop_button.setEnabled(True)
        self.reading_stop_btn.setVisible(True)
        self.capture_button.setEnabled(False)
        self.region_button.setEnabled(False)
        self.pill_scan_btn.setEnabled(False)
        self.send_button.setEnabled(False)
        self.followup_send_btn.setEnabled(False)
        self.status.setVisible(False)
        self.thinking.set_text(label or "reading your screen..")
        self._switch_stage(1)
        self.pill_label.setText("Answering…")
        self.pill_dot.set_color(COLORS["cyan"])
        self._caret_timer.start()
        self._sync_shimmer()
        self.update()

    def append_answer(self, piece: str) -> None:
        if not piece:
            return
        self._answer_text += piece
        if self.stage_stack.currentIndex() != 2:
            self._switch_stage(2)
        if not self._answer_timer.isActive():
            self._answer_timer.start()

    def _blink_caret(self) -> None:
        if not self._answering or not self._answer_text:
            return
        self._caret_on = not self._caret_on
        self._flush_answer()

    def _flush_answer(self) -> None:
        caret = " ▍" if (self._answering and self._caret_on) else ""
        self.answer.setPlainText(self._answer_text + caret)
        bar = self.answer.verticalScrollBar()
        bar.setValue(bar.maximum())
        self.answer_copy.setEnabled(bool(self._answer_text.strip()))

    def finish_answer(self, content: str, status: str, error: str = "") -> None:
        self._answer_timer.stop()
        self._caret_timer.stop()
        if content:
            self._answer_text = content
        self._answering = False
        self.stop_button.setVisible(False)
        self.reading_stop_btn.setVisible(False)
        enabled = not self._busy
        self.capture_button.setEnabled(enabled)
        self.region_button.setEnabled(enabled)
        self.pill_scan_btn.setEnabled(enabled)
        self.pill_label.setText("Standby")
        self.pill_dot.set_color(COLORS["success"])
        self._update_buttons()
        self.answer_copy.setEnabled(bool(self._answer_text.strip()))
        self._switch_stage(2)

        document = self.answer.document()
        document.setDefaultStyleSheet(_OVERLAY_MARKDOWN_CSS)
        if self._answer_text.strip():
            self.answer.setMarkdown(self._answer_text)
            self.answer.verticalScrollBar().setValue(0)
        elif error:
            self.answer.setPlainText(error)

        if status == "complete":
            self._set_status("", "ok", show=False)
        elif status == "stopped":
            self._set_status("Stopped — partial answer kept.", "warning", show=True)
        elif error:
            self._set_status(error, "error", show=True)
        else:
            self._set_status("No answer was produced.", "error", show=True)
        self._sync_shimmer()
        self.update()

    def _copy_answer(self) -> None:
        if not self._answer_text.strip():
            return
        QApplication.clipboard().setText(self._answer_text)
        self.answer_copy.setText("Copied")
        QTimer.singleShot(
            1300,
            lambda: self.answer_copy.setText("Copy") if self.answer_copy else None,
        )

    # --------------------------------------------------------- collapsing

    def _toggle_collapsed(self) -> None:
        if self._collapsed:
            self._expand()
        else:
            self._collapse()

    def _collapse(self, *, animate: bool = True) -> None:
        if not self._collapsed:
            self._expanded_size = self.size()
        self._collapsed = True
        self._lock_focus()
        self.card_shell.setVisible(False)
        self.size_grip.hide()
        self.min_button.setText("↑")
        self.min_button.setToolTip("Expand overlay")

        if self._morph_anim is not None:
            with contextlib.suppress(RuntimeError):
                self._morph_anim.stop()
            self._morph_anim = None

        if animate and self.isVisible() and animations_active():
            start_rect = self.geometry()
            end_w = self.COLLAPSED_SIZE.width()
            end_h = self.COLLAPSED_SIZE.height()
            # Keep bottom-right edge anchored smoothly while collapsing into pill.
            end_rect = QRect(
                start_rect.right() - end_w + 1,
                start_rect.bottom() - end_h + 1,
                end_w,
                end_h,
            )
            self._morphing = True
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)
            self.pill_bar.setVisible(True)

            def done() -> None:
                self._morphing = False
                self._morph_anim = None
                self.setFixedSize(self.COLLAPSED_SIZE)
                self.update()

            self._morph_anim = animate_geometry(
                self, start=start_rect, end=end_rect, duration=200, on_finished=done
            )
        else:
            self.pill_bar.setVisible(True)
            self.setFixedSize(self.COLLAPSED_SIZE)
            self.update()

    def _expand(self, *, animate: bool = True) -> None:
        self._collapsed = False
        self.pill_bar.setVisible(False)
        self.min_button.setText("—")
        self.min_button.setToolTip("Collapse to standby pill (Esc)")

        if self._morph_anim is not None:
            with contextlib.suppress(RuntimeError):
                self._morph_anim.stop()
            self._morph_anim = None

        target_size = QSize(
            max(self.MIN_SIZE.width(), self._expanded_size.width()),
            max(self.MIN_SIZE.height(), self._expanded_size.height()),
        )

        if animate and self.isVisible() and animations_active():
            start_rect = self.geometry()
            end_x = start_rect.right() - target_size.width() + 1
            end_y = start_rect.bottom() - target_size.height() + 1
            screen = QGuiApplication.screenAt(start_rect.center()) or QGuiApplication.primaryScreen()
            if screen is not None:
                area = screen.availableGeometry()
                end_x = max(area.left() + 8, min(end_x, area.right() - target_size.width() - 8))
                end_y = max(area.top() + 8, min(end_y, area.bottom() - target_size.height() - 8))
            end_rect = QRect(end_x, end_y, target_size.width(), target_size.height())

            self._morphing = True
            self.setMinimumSize(0, 0)
            self.setMaximumSize(16777215, 16777215)

            def done() -> None:
                self._morphing = False
                self._morph_anim = None
                self.setMinimumSize(self.MIN_SIZE)
                self.card_shell.setVisible(True)
                self.size_grip.show()
                fade_in(self.body, duration=150, start=0.35)
                self.update()

            self._morph_anim = animate_geometry(
                self, start=start_rect, end=end_rect, duration=215, on_finished=done
            )
        else:
            self.card_shell.setVisible(True)
            self.setMinimumSize(self.MIN_SIZE)
            self.setMaximumSize(16777215, 16777215)
            self.resize(target_size)
            self.size_grip.show()
            self.update()

    # ------------------------------------------------------------ lifecycle

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton and (
            self._collapsed or event.position().y() <= 48 + _GLOW_PAD
        ):
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            return
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._collapsed and event.button() == Qt.MouseButton.LeftButton:
            self._expand()
            return
        super().mouseDoubleClickEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.key() == Qt.Key.Key_Escape:
            self._collapse()
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        if not self._collapsed and not self._morphing:
            self._expanded_size = self.size()
        if hasattr(self, "size_grip"):
            self.size_grip.move(
                self.width() - _GLOW_PAD - 19,
                self.height() - _GLOW_PAD - 19,
            )
            self.size_grip.raise_()

    def is_busy(self) -> bool:
        return self._task is not None

    def shutdown(self, timeout_ms: int = 5000) -> bool:
        if self._task is None:
            return True
        self._task.requestInterruption()
        return self._task.wait(timeout_ms)

    def force_stop(self) -> None:
        if self._task is not None:
            self._task.terminate()
            self._task.wait(1000)
