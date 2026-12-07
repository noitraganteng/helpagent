"""ScreenHelp-inspired chat & live screen companion workspace."""

from __future__ import annotations

import logging
import threading
from typing import TYPE_CHECKING

from PySide6.QtCore import QSize, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.ai.providers import get_provider
from app.chat.context import build_chat_messages, conversation_title
from app.chat.documents import (
    MAX_FILES,
    DocumentText,
    build_attachment_context,
    extract_many,
    message_attachments,
)
from app.core.context import AppContext
from app.core.errors import NotFoundError, QuizAIError
from app.core.prompts_store import (
    compose_screen_context,
    get_active_prompt,
    get_standing_instructions,
    load_prompts,
    set_active_prompt_id,
)
from app.ui import dialogs
from app.ui.animations import (
    animate_panel_width,
    fade_in,
    install_card_hover,
    stagger_fade_in,
)
from app.ui.chat_widgets import ComposerEdit, MessageBubble, StreamingBubble
from app.ui.theme import COLORS, tinted_icon
from app.ui.widgets import (
    Alert,
    IconTile,
    PulsingDot,
    apply_accent_glow,
    build_shortcut_row,
    clear_layout,
)
from app.utils.formatting import relative_time
from app.workers.task import Task

if TYPE_CHECKING:
    from app.ui.screen_overlay import ScreenReaderOverlay

logger = logging.getLogger("quizai.chat")

EXAMPLES = (
    "Explain how photosynthesis works, simply.",
    "Help me debug a Python list comprehension.",
    "Draft a short email asking for a deadline extension.",
    "Compare SQLite and PostgreSQL for a desktop app.",
)

RETRYABLE_STATUSES = ("error", "stopped")


class ChatTask(QThread):
    """Runs one streaming chat request off the UI thread."""

    delta = Signal(str)
    succeeded = Signal(str)
    stopped = Signal(str)
    failed = Signal(str, str)

    def __init__(self, ctx: AppContext, messages, cancel_event, parent=None) -> None:
        super().__init__(parent)
        self._ctx = ctx
        self._messages = messages
        self._cancel = cancel_event
        self._partial = ""

    def _on_delta(self, piece: str) -> None:
        self._partial += piece
        self.delta.emit(piece)

    def run(self) -> None:  # pragma: no cover - exercised through the UI
        client = None
        try:
            client = self._ctx.make_client(cancel_check=self._cancel.is_set)
            content = client.stream_chat(
                self._messages, self._on_delta, self._cancel.is_set
            )
        except QuizAIError as exc:
            if self._cancel.is_set():
                self.stopped.emit(self._partial)
            else:
                self.failed.emit(exc.message, self._partial)
        except Exception as exc:  # noqa: BLE001 - boundary reports to the user
            logger.exception("Chat request failed")
            if self._cancel.is_set():
                self.stopped.emit(self._partial)
            else:
                self.failed.emit(f"Something went wrong: {exc}", self._partial)
        else:
            if self._cancel.is_set():
                self.stopped.emit(content)
            else:
                self.succeeded.emit(content)
        finally:
            if client is not None:
                client.close()


class _StepCard(QFrame):
    """Clickable ScreenHelp 01/02/03 workflow mini-card."""

    clicked = Signal()

    def __init__(
        self,
        number: str,
        icon_kind: str,
        title: str,
        subtitle: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("stepCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(IconTile(icon_kind, size=34, icon_size=16))
        top.addStretch(1)
        num = QLabel(number)
        num.setObjectName("stepNumber")
        top.addWidget(num, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(top)

        heading = QLabel(title)
        heading.setObjectName("h3")
        layout.addWidget(heading)

        desc = QLabel(subtitle)
        desc.setObjectName("meta")
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {COLORS['text_faint']}; font-size: 11.5px;")
        layout.addWidget(desc)
        layout.addStretch(1)
        install_card_hover(self, color="#3B82F6", radius=14.0)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class ChatPage(QWidget):
    open_settings_requested = Signal()
    open_prompts_requested = Signal()
    toast_requested = Signal(str)
    overlay_visibility_changed = Signal(bool)
    prompts_updated = Signal()

    def __init__(self, ctx: AppContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._conversations: list = []
        self._conversation = None
        self._messages: list = []
        self._task: ChatTask | None = None
        self._cancel = threading.Event()
        self._stream_text = ""
        self._stream_bubble: StreamingBubble | None = None
        self._stream_row: QWidget | None = None
        self._active_model = ""
        self._generating = False
        self._scroll_pending = False
        self._attachments: list[DocumentText] = []
        self._file_task: Task | None = None
        self._reading = False
        self._screen_overlay: ScreenReaderOverlay | None = None
        self._answer_overlay: ScreenReaderOverlay | None = None
        self._list_signature: list[tuple] = []
        self._welcome_widgets: list[QWidget] = []

        self._scroll_timer = QTimer(self)
        self._scroll_timer.setSingleShot(True)
        self._scroll_timer.setInterval(0)
        self._scroll_timer.timeout.connect(self._apply_scroll)

        # Coalesce rapid SSE streaming tokens (~30Hz) to avoid layout thrash.
        self._stream_timer = QTimer(self)
        self._stream_timer.setSingleShot(True)
        self._stream_timer.setInterval(33)
        self._stream_timer.timeout.connect(self._flush_stream)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        self.list_panel = self._build_list_panel()
        outer.addWidget(self.list_panel)
        outer.addWidget(self._build_chat_column(), 1)

        self._screen_shortcut = QShortcut(QKeySequence("Ctrl+Shift+S"), self)
        self._screen_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._screen_shortcut.activated.connect(self._show_screen_reader)

        self._refresh_hero_shortcuts()
        self.refresh()
        if self._conversations:
            self._open_conversation(self._conversations[0].id)
        else:
            self._render_messages()
            self._update_header()
        self.composer.setFocus()

    # ----------------------------------------------------------------- build

    def _build_list_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("chatListPanel")
        panel.setFixedWidth(248)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 16, 12, 14)
        layout.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(6)
        title = QLabel("CONVERSATIONS")
        title.setObjectName("eyebrow")
        title.setStyleSheet(f"color: {COLORS['text_faint']}; letter-spacing: 1.2px;")
        head.addWidget(title)
        head.addStretch(1)

        self.new_button = QPushButton("+ New")
        self.new_button.setObjectName("primaryButton")
        self.new_button.setStyleSheet("padding: 5px 12px; font-size: 12px;")
        self.new_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.new_button.setToolTip("Start a new chat (Ctrl+Shift+N)")
        self.new_button.clicked.connect(self.new_chat)
        head.addWidget(self.new_button)
        layout.addLayout(head)

        self.conversation_list = QListWidget()
        self.conversation_list.setObjectName("chatList")
        self.conversation_list.setSelectionMode(
            QListWidget.SelectionMode.SingleSelection
        )
        self.conversation_list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.conversation_list.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu
        )
        self.conversation_list.customContextMenuRequested.connect(self._list_menu)
        self.conversation_list.currentItemChanged.connect(self._on_conversation_changed)
        layout.addWidget(self.conversation_list, 1)

        self.list_empty = QLabel(
            "No threads yet.\nCapture your screen or ask anything below."
        )
        self.list_empty.setObjectName("meta")
        self.list_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.list_empty.setWordWrap(True)
        layout.addWidget(self.list_empty)
        return panel

    def _build_chat_column(self) -> QWidget:
        self.chat_column = QWidget()
        layout = QVBoxLayout(self.chat_column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("chatHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 11, 24, 10)
        header_layout.setSpacing(10)

        self.toggle_rail_btn = QPushButton("")
        self.toggle_rail_btn.setObjectName("quietButton")
        self.toggle_rail_btn.setIcon(tinted_icon("sidebar", COLORS["text_muted"], 16))
        self.toggle_rail_btn.setIconSize(QSize(16, 16))
        self.toggle_rail_btn.setFixedSize(32, 32)
        self.toggle_rail_btn.setToolTip("Show or hide conversations panel")
        self.toggle_rail_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.toggle_rail_btn.clicked.connect(
            lambda: animate_panel_width(
                self.list_panel,
                opening=not self.list_panel.isVisible(),
                expanded_width=248,
                duration=190,
            )
        )
        header_layout.addWidget(self.toggle_rail_btn, 0, Qt.AlignmentFlag.AlignVCenter)

        title_block = QVBoxLayout()
        title_block.setSpacing(1)
        self.title_label = QLabel("New chat")
        self.title_label.setObjectName("chatTitle")
        self.title_label.setWordWrap(True)
        title_block.addWidget(self.title_label)
        self.meta_label = QLabel("")
        self.meta_label.setObjectName("monoMeta")
        title_block.addWidget(self.meta_label)
        header_layout.addLayout(title_block, 1)

        self.rename_button = QPushButton("Rename")
        self.rename_button.setObjectName("quietButton")
        self.rename_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.rename_button.clicked.connect(self._rename)
        header_layout.addWidget(self.rename_button, 0, Qt.AlignmentFlag.AlignVCenter)

        self.delete_button = QPushButton("Delete")
        self.delete_button.setObjectName("dangerLink")
        self.delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.delete_button.clicked.connect(self._delete)
        header_layout.addWidget(self.delete_button, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        layout.addWidget(self.scroll, 1)

        content = QWidget()
        self.messages_layout = QVBoxLayout(content)
        self.messages_layout.setContentsMargins(28, 10, 28, 16)
        self.messages_layout.setSpacing(14)
        self.messages_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll.setWidget(content)

        self.welcome = self._build_welcome()
        self.messages_layout.addWidget(self.welcome)

        self.messages_host = QWidget()
        self.messages_host_layout = QVBoxLayout(self.messages_host)
        self.messages_host_layout.setContentsMargins(0, 0, 0, 0)
        self.messages_host_layout.setSpacing(14)
        self.messages_layout.addWidget(self.messages_host)
        self.messages_layout.addStretch(1)

        composer_wrapper = QWidget()
        self.composer_outer = QVBoxLayout(composer_wrapper)
        self.composer_outer.setContentsMargins(28, 0, 28, 16)
        self.composer_outer.setSpacing(6)

        self.key_banner = Alert()
        self.composer_outer.addWidget(self.key_banner)

        self.file_alert = Alert()
        self.composer_outer.addWidget(self.file_alert)

        self.attachments_row = QWidget()
        self.attachments_layout = QHBoxLayout(self.attachments_row)
        self.attachments_layout.setContentsMargins(0, 0, 0, 0)
        self.attachments_layout.setSpacing(6)
        self.attachments_row.setVisible(False)
        self.composer_outer.addWidget(self.attachments_row)

        frame = QFrame()
        frame.setObjectName("composerFrame")
        frame_layout = QHBoxLayout(frame)
        frame_layout.setContentsMargins(10, 7, 10, 7)
        frame_layout.setSpacing(6)

        self.attach_button = QPushButton("Attach")
        self.attach_button.setObjectName("quietButton")
        self.attach_button.setIcon(tinted_icon("paperclip", COLORS["text_muted"], 14))
        self.attach_button.setToolTip("Attach a PDF, DOCX, TXT, Markdown or code file")
        self.attach_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.attach_button.clicked.connect(self._pick_files)
        frame_layout.addWidget(self.attach_button, 0, Qt.AlignmentFlag.AlignBottom)

        self.screen_button = QPushButton("Screen")
        self.screen_button.setObjectName("quietButton")
        self.screen_button.setIcon(tinted_icon("eye", COLORS["accent_text"], 14))
        self.screen_button.setToolTip("Open the floating Screen AI overlay")
        self.screen_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.screen_button.clicked.connect(self._show_screen_reader)
        frame_layout.addWidget(self.screen_button, 0, Qt.AlignmentFlag.AlignBottom)

        self.composer = ComposerEdit()
        self.composer.setObjectName("composerInput")
        self.composer.setPlaceholderText("Ask anything or capture your screen…")
        self.composer.setFixedHeight(46)
        self.composer.submitted.connect(self._send)
        self.composer.textChanged.connect(self._on_composer_text)
        frame_layout.addWidget(self.composer, 1)

        self.send_button = QPushButton("Send")
        self.send_button.setObjectName("primaryButton")
        self.send_button.setIcon(tinted_icon("send", "#FFFFFF", 13))
        self.send_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.send_button.clicked.connect(self._send)
        frame_layout.addWidget(self.send_button, 0, Qt.AlignmentFlag.AlignBottom)

        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("dangerButton")
        self.stop_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop_button.clicked.connect(self._stop)
        self.stop_button.setVisible(False)
        frame_layout.addWidget(self.stop_button, 0, Qt.AlignmentFlag.AlignBottom)

        self.composer_outer.addWidget(frame)

        self.composer_hint = QLabel(
            "Enter to send  ·  Shift+Enter for new line  ·  Conversations stay local"
        )
        self.composer_hint.setObjectName("monoMeta")
        self.composer_outer.addWidget(self.composer_hint)
        layout.addWidget(composer_wrapper)
        return self.chat_column

    def _build_welcome(self) -> QWidget:
        welcome = QWidget()
        layout = QVBoxLayout(welcome)
        layout.setContentsMargins(0, 12, 0, 8)
        layout.setSpacing(10)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)

        # Top pill badge matching ScreenHelp hero eyebrow pill.
        badge = QFrame()
        badge.setObjectName("heroBadge")
        badge.setFixedHeight(28)
        b_layout = QHBoxLayout(badge)
        b_layout.setContentsMargins(12, 0, 14, 0)
        b_layout.setSpacing(7)
        b_layout.addWidget(PulsingDot(COLORS["success"], size=10), 0, Qt.AlignmentFlag.AlignVCenter)
        b_text = QLabel("Private Overlay  ·  OCR & Vision  ·  Local Storage")
        b_text.setObjectName("monoMeta")
        b_text.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 11px; background: transparent;")
        b_layout.addWidget(b_text, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(badge, 0, Qt.AlignmentFlag.AlignHCenter)

        # Two-tone ScreenHelp display headline.
        title = QLabel(
            'AI That <span style="color:#93B4FD;">Sees</span> Your Screen<br/>'
            'and <span style="color:#38CFFF;">Solves</span> Your Problems'
        )
        title.setObjectName("chatWelcomeTitle")
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel(
            "One shortcut captures what you're looking at and streams the answer into a private\n"
            "overlay only you see — no window switching, no copy-paste."
        )
        subtitle.setObjectName("chatWelcomeSub")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)

        # Primary hero CTAs.
        cta_row = QHBoxLayout()
        cta_row.setSpacing(10)
        cta_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        scan_btn = QPushButton("Scan screen now")
        scan_btn.setObjectName("primaryButton")
        scan_btn.setIcon(tinted_icon("scan", "#FFFFFF", 15))
        scan_btn.setMinimumHeight(40)
        scan_btn.setStyleSheet("padding: 9px 18px; font-size: 13.5px;")
        scan_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        scan_btn.clicked.connect(lambda: self.trigger_screen_capture(mode="fullscreen"))
        apply_accent_glow(scan_btn, blur=24.0, alpha=95)
        cta_row.addWidget(scan_btn)

        region_btn = QPushButton("Select region")
        region_btn.setObjectName("secondaryHeroBtn")
        region_btn.setIcon(tinted_icon("region", COLORS["accent_text"], 15))
        region_btn.setMinimumHeight(40)
        region_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        region_btn.clicked.connect(lambda: self.trigger_screen_capture(mode="region"))
        cta_row.addWidget(region_btn)

        pill_btn = QPushButton("Standby pill")
        pill_btn.setObjectName("secondaryHeroBtn")
        pill_btn.setIcon(tinted_icon("eye", COLORS["cyan"], 15))
        pill_btn.setMinimumHeight(40)
        pill_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        pill_btn.clicked.connect(lambda: self.show_overlay(as_pill=True))
        cta_row.addWidget(pill_btn)

        layout.addSpacing(2)
        layout.addLayout(cta_row)

        # Live shortcut keycap row.
        self.hero_shortcuts_row = QHBoxLayout()
        self.hero_shortcuts_row.setSpacing(7)
        self.hero_shortcuts_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addLayout(self.hero_shortcuts_row)

        layout.addSpacing(4)

        # 3-step "HOW IT WORKS" micro-cards echoing ScreenHelp's workflow band.
        steps_wrap = QWidget()
        steps_wrap.setMaximumWidth(780)
        steps_row = QHBoxLayout(steps_wrap)
        steps_row.setContentsMargins(0, 0, 0, 0)
        steps_row.setSpacing(12)

        step1 = _StepCard(
            "01",
            "eye",
            "Launch overlay",
            "Park a minimal standby pill on top — watching nothing until you ask.",
        )
        step1.clicked.connect(lambda: self.show_overlay(as_pill=True))
        step2 = _StepCard(
            "02",
            "keyboard",
            "Press a shortcut",
            "One key combo grabs a screenshot and fires the prompt you chose.",
        )
        step2.clicked.connect(self.open_prompts_requested.emit)
        step3 = _StepCard(
            "03",
            "spark",
            "Stream the answer",
            "Replies stream privately into the floating card with follow-up chat.",
        )
        step3.clicked.connect(lambda: self.show_overlay(as_pill=False))

        for card in (step1, step2, step3):
            steps_row.addWidget(card, 1)
        layout.addWidget(steps_wrap, 0, Qt.AlignmentFlag.AlignHCenter)

        layout.addSpacing(2)

        # 2x2 starter prompt grid for direct text chat.
        ask_label = QLabel("OR START A CONVERSATION")
        ask_label.setObjectName("eyebrow")
        ask_label.setStyleSheet(f"color: {COLORS['text_faint']};")
        ask_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(ask_label)

        examples_wrap = QWidget()
        examples_wrap.setMaximumWidth(780)
        examples_grid = QGridLayout(examples_wrap)
        examples_grid.setContentsMargins(0, 0, 0, 0)
        examples_grid.setHorizontalSpacing(10)
        examples_grid.setVerticalSpacing(8)
        for index, example in enumerate(EXAMPLES):
            button = QPushButton(example)
            button.setObjectName("exampleCard")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(42)
            install_card_hover(button, color="#3B82F6", radius=12.0)
            button.clicked.connect(
                lambda _=False, text=example: self._use_example(text)
            )
            examples_grid.addWidget(button, index // 2, index % 2)
        examples_grid.setColumnStretch(0, 1)
        examples_grid.setColumnStretch(1, 1)
        layout.addWidget(examples_wrap, 0, Qt.AlignmentFlag.AlignHCenter)

        self._welcome_widgets = [
            badge,
            title,
            subtitle,
            step1,
            step2,
            step3,
            ask_label,
            examples_wrap,
        ]
        return welcome

    def play_welcome_animation(self) -> None:
        if not self.welcome.isVisible() or not self._welcome_widgets:
            return
        stagger_fade_in(self._welcome_widgets, step_ms=34, duration=215, start=0.06)

    def _refresh_hero_shortcuts(self) -> None:
        clear_layout(self.hero_shortcuts_row)
        capture_key = self.ctx.settings.get("hotkey_capture", "Ctrl+Shift+Space")
        region_key = self.ctx.settings.get("hotkey_region", "Ctrl+Shift+S")
        lbl1 = QLabel("Trigger with")
        lbl1.setObjectName("meta")
        self.hero_shortcuts_row.addWidget(lbl1)
        self.hero_shortcuts_row.addWidget(
            build_shortcut_row(capture_key or "Ctrl+Shift+Space", accent_first=True)
        )
        sep = QLabel("  ·  Region")
        sep.setObjectName("meta")
        self.hero_shortcuts_row.addWidget(sep)
        self.hero_shortcuts_row.addWidget(
            build_shortcut_row(region_key or "Ctrl+Shift+S")
        )

    # ---------------------------------------------------------------- helpers

    def _avatar(self) -> QFrame:
        avatar = QFrame()
        avatar.setObjectName("avatar")
        avatar.setFixedSize(28, 28)
        layout = QVBoxLayout(avatar)
        layout.setContentsMargins(0, 0, 0, 0)
        label = QLabel("AI")
        label.setObjectName("avatarText")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)
        return avatar

    def _set_generating(self, generating: bool) -> None:
        self._generating = generating
        self.send_button.setVisible(not generating)
        self.stop_button.setVisible(generating)
        self.stop_button.setEnabled(True)
        self.stop_button.setText("Stop")
        self._refresh_controls()

    def _update_send_state(self) -> None:
        has_content = bool(self.composer.toPlainText().strip()) or bool(self._attachments)
        busy = self._generating or self._reading
        self.send_button.setEnabled(
            has_content and not busy and self.ctx.has_api_key
        )

    def _refresh_controls(self) -> None:
        busy = self._generating or self._reading
        self.attach_button.setEnabled(not busy)
        self.screen_button.setEnabled(not busy)
        self.new_button.setEnabled(not busy)
        self.conversation_list.setEnabled(not busy)
        has_conversation = self._conversation is not None
        self.rename_button.setEnabled(has_conversation and not busy)
        self.delete_button.setEnabled(has_conversation and not busy)
        self._update_send_state()

    def _on_composer_text(self) -> None:
        lines = self.composer.document().blockCount()
        line_height = self.composer.fontMetrics().lineSpacing()
        self.composer.setFixedHeight(max(46, min(140, 20 + lines * line_height)))
        self._update_send_state()

    def _use_example(self, text: str) -> None:
        self.composer.setPlainText(text)
        self.composer.setFocus()
        cursor = self.composer.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.composer.setTextCursor(cursor)
        self._update_send_state()

    # ------------------------------------------------------------ attachments

    def _pick_files(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Attach documents",
            "",
            "Documents (*.pdf *.docx *.txt *.md *.markdown *.csv *.json *.py *.js *.ts "
            "*.html *.css *.xml *.yaml *.yml *.log *.sql);;All files (*)",
        )
        if paths:
            self.add_documents(paths)

    def add_documents(self, paths: list[str]) -> None:
        if self._generating or self._reading or self._file_task is not None:
            return
        paths = [path for path in paths if path]
        if not paths:
            return

        slots = MAX_FILES - len(self._attachments)
        if slots <= 0:
            self.file_alert.show_message(
                f"You can attach up to {MAX_FILES} documents per message.", "warning"
            )
            return

        chosen = paths[:slots]
        self.file_alert.clear()
        if len(paths) > slots:
            self.file_alert.show_message(
                f"Only the first {slots} file(s) were added; the limit is {MAX_FILES}.",
                "warning",
            )

        self._set_reading(True)
        self._file_task = Task(lambda: extract_many(chosen), self)
        self._file_task.succeeded.connect(self._on_files_ready)
        self._file_task.failed.connect(self._on_files_failed)
        self._file_task.finished.connect(self._on_files_finished)
        self._file_task.start()

    def _on_files_ready(self, result) -> None:
        documents, errors = result
        self._attachments.extend(documents)
        if errors:
            self.file_alert.show_message("\n".join(errors), "error")
        elif not documents:
            self.file_alert.show_message("No documents could be read.", "warning")
        self._render_attachments()
        self._update_send_state()

    def _on_files_failed(self, message: str) -> None:
        self.file_alert.show_message(message, "error")

    def _on_files_finished(self) -> None:
        self._set_reading(False)
        if self._file_task is not None:
            self._file_task.deleteLater()
            self._file_task = None

    def _set_reading(self, reading: bool) -> None:
        self._reading = reading
        self._render_attachments()
        self._refresh_controls()

    def _render_attachments(self) -> None:
        clear_layout(self.attachments_layout)
        visible = bool(self._attachments) or self._reading
        self.attachments_row.setVisible(visible)
        if not visible:
            return

        if self._reading:
            reading = QLabel("Reading document…")
            reading.setObjectName("monoMeta")
            self.attachments_layout.addWidget(reading)

        for index, document in enumerate(self._attachments):
            chip = QFrame()
            chip.setObjectName("attachmentChip")
            layout = QHBoxLayout(chip)
            layout.setContentsMargins(8, 3, 4, 3)
            layout.setSpacing(4)

            name = document.name
            if len(name) > 34:
                name = name[:31] + "…"
            info = f"{name} · {document.included_chars:,} chars"
            if document.truncated:
                info += " · truncated"
            label = QLabel(info)
            label.setObjectName("attachmentName")
            label.setToolTip(document.name)
            layout.addWidget(label)

            remove = QPushButton("×")
            remove.setObjectName("quietButton")
            remove.setFixedWidth(18)
            remove.setToolTip("Remove attachment")
            remove.clicked.connect(
                lambda _=False, position=index: self._remove_attachment(position)
            )
            layout.addWidget(remove)
            self.attachments_layout.addWidget(chip)

        self.attachments_layout.addStretch(1)

    def _remove_attachment(self, index: int) -> None:
        if 0 <= index < len(self._attachments):
            del self._attachments[index]
            self._render_attachments()
            self._update_send_state()

    def _clear_attachments(self) -> None:
        self._attachments = []
        self._render_attachments()
        self._update_send_state()

    # ---------------------------------------------------------- screen overlay

    def _ensure_overlay(self) -> ScreenReaderOverlay:
        if self._screen_overlay is None:
            from app.ui.screen_overlay import ScreenReaderOverlay

            overlay = ScreenReaderOverlay()
            overlay.send_text.connect(self._on_screen_text)
            overlay.vision_capture_ready.connect(self._on_vision_capture)
            overlay.followup_submitted.connect(self._on_overlay_followup)
            overlay.prompt_selected.connect(self._on_overlay_prompt_selected)
            overlay.new_thread_requested.connect(self.new_chat)
            overlay.privacy_toggled.connect(self._on_overlay_privacy_toggled)
            overlay.visibility_changed.connect(self.overlay_visibility_changed.emit)
            overlay.stop_requested.connect(self._stop)
            self._screen_overlay = overlay
            self.sync_overlay_config()
        return self._screen_overlay

    def sync_overlay_config(self) -> None:
        self._refresh_hero_shortcuts()
        if self._screen_overlay is None:
            return
        settings = self.ctx.settings
        prompts = load_prompts(settings)
        active = get_active_prompt(settings)
        self._screen_overlay.configure(
            prompts=prompts,
            active_prompt_id=active.id,
            capture_mode=settings.get("capture_mode", "fullscreen"),
            capture_engine=settings.get("capture_engine", "ocr"),
            capture_shortcut=settings.get("hotkey_capture", "Ctrl+Shift+Space"),
            region_shortcut=settings.get("hotkey_region", "Ctrl+Shift+S"),
            privacy_enabled=settings.get_bool("overlay_invisible", True),
            opacity_percent=settings.get_int("overlay_opacity", 96),
            show_scan_beam=settings.get_bool("show_scan_beam", True),
        )
        self._sync_overlay_turns()

    def _sync_overlay_turns(self) -> None:
        if self._screen_overlay is None:
            return
        turns = sum(1 for msg in self._messages if msg.role == "user")
        self._screen_overlay.set_turn_count(turns)

    def show_overlay(self, *, as_pill: bool = False) -> None:
        overlay = self._ensure_overlay()
        self.sync_overlay_config()
        overlay.show_overlay(as_pill=as_pill)

    def toggle_overlay(self, *, as_pill: bool = False) -> None:
        if self._screen_overlay is not None and self._screen_overlay.isVisible():
            self._screen_overlay.dismiss_animated()
            return
        self.show_overlay(as_pill=as_pill)

    def trigger_screen_capture(
        self, *, mode: str | None = None, prompt_id: str | None = None
    ) -> None:
        overlay = self._ensure_overlay()
        self.sync_overlay_config()
        chosen_mode = mode or self.ctx.settings.get("capture_mode", "fullscreen")
        if chosen_mode == "region":
            overlay.capture(prompt_id=prompt_id)
        else:
            overlay.capture_fullscreen(prompt_id=prompt_id)

    def _show_screen_reader(self) -> None:
        start_pill = self.ctx.settings.get_bool("overlay_start_pill", False)
        self.show_overlay(as_pill=start_pill)

    def _on_overlay_prompt_selected(self, prompt_id: str) -> None:
        set_active_prompt_id(self.ctx.settings, prompt_id)
        self.prompts_updated.emit()

    def _on_overlay_privacy_toggled(self, enabled: bool) -> None:
        self.ctx.settings.set_bool("overlay_invisible", enabled)
        msg = "Overlay hidden from screen capture" if enabled else "Overlay visible to screen capture"
        self.toast_requested.emit(msg)

    def _on_screen_text(self, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        if not self._check_overlay_ready():
            return
        if self._send_screen_text(text):
            return
        self._notify_overlay("Could not send — check the chat for details.", "error")

    def _on_vision_capture(
        self, image_data_url: str, dimensions: str, prompt_id: str
    ) -> None:
        if not self._check_overlay_ready():
            return
        prompts = load_prompts(self.ctx.settings)
        prompt = next((p for p in prompts if p.id == prompt_id), None) or get_active_prompt(
            self.ctx.settings
        )
        standing = get_standing_instructions(self.ctx.settings)
        context_text = compose_screen_context(
            "Respond to the attached screenshot according to the task above.",
            prompt=prompt,
            standing_instructions=standing,
        )
        display_text = prompt.title
        metadata = [
            {
                "kind": "screen",
                "name": f"Vision capture · {dimensions}",
                "characters": 0,
                "truncated": False,
            }
        ]
        ok = self._submit_message(
            display_text,
            show_in_overlay=True,
            custom_context=context_text,
            extra_metadata=metadata,
            pending_image_url=image_data_url,
            thinking_label="reading your screen..",
        )
        if not ok:
            self._notify_overlay("Could not send vision capture — check Settings.", "error")

    def _on_overlay_followup(self, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        if not self._check_overlay_ready():
            return
        ok = self._submit_message(
            text,
            show_in_overlay=True,
            thinking_label="thinking..",
        )
        if not ok:
            self._notify_overlay("Could not send follow-up.", "error")

    def _check_overlay_ready(self) -> bool:
        if self._generating or self._reading or self._file_task is not None:
            self._notify_overlay(
                "Not sent — wait for the current reply, then press Send to chat.",
                "warning",
            )
            return False
        if not self.ctx.has_api_key:
            self._refresh_key_banner()
            self._notify_overlay(
                "Not sent — add an API key in Settings, then press Send to chat.",
                "warning",
            )
            return False
        if self._attachments:
            self._notify_overlay(
                "Not sent — clear pending attachments in Chat, then press Send to chat.",
                "info",
            )
            return False
        return True

    def _notify_overlay(self, message: str, tone: str = "info") -> None:
        if self._screen_overlay is not None:
            self._screen_overlay.notify(message, tone)

    def _refresh_key_banner(self) -> None:
        if self.ctx.has_api_key:
            self.key_banner.clear()
            return
        provider = self.ctx.provider()
        self.key_banner.show_message(
            f"Add your {provider.label} API key to chat and analyze your screen.",
            "info",
            "Open settings",
            self.open_settings_requested.emit,
        )

    def _update_header(self) -> None:
        provider = self.ctx.provider()
        if self._conversation is not None:
            self.title_label.setText(self._conversation.title)
            used = get_provider(self._conversation.provider_id)
            model = self._conversation.model or self.ctx.settings.ai_model(
                provider.id, provider.default_model
            )
            self.meta_label.setText(f"{used.label} · {model}" if model else used.label)
        else:
            self.title_label.setText("New chat")
            model = self.ctx.settings.ai_model(provider.id, provider.default_model)
            self.meta_label.setText(
                f"{provider.label} · {model}" if model else provider.label
            )
        self._refresh_controls()

    def _scroll_to_bottom(self) -> None:
        if self._scroll_pending:
            return
        self._scroll_pending = True
        self._scroll_timer.start()

    def _apply_scroll(self) -> None:
        self._scroll_pending = False
        bar = self.scroll.verticalScrollBar()
        bar.setValue(bar.maximum())

    # --------------------------------------------------------------- history

    def refresh(self) -> None:
        self._refresh_key_banner()
        self._refresh_hero_shortcuts()
        if self._generating:
            return
        self._refresh_list()
        if self._conversation is not None:
            try:
                conversation = self.ctx.chat.get_conversation(self._conversation.id)
            except NotFoundError:
                self._conversation = None
                self._messages = []
                self._render_messages()
                self._update_header()
                return
            incoming = list(conversation.messages)
            self._conversation = conversation
            if [message.id for message in incoming] != [
                message.id for message in self._messages
            ]:
                self._messages = incoming
                self._render_messages()
            self._update_header()
        self._update_send_state()
        self._sync_overlay_turns()

    def on_shown(self) -> None:
        self.refresh()

    def refresh_key_state(self) -> None:
        self._refresh_key_banner()
        self._update_send_state()
        if self._conversation is None:
            self._update_header()

    def _refresh_list(self) -> None:
        try:
            conversations = self.ctx.chat.list_conversations()
        except QuizAIError:
            conversations = []
        self._conversations = conversations
        signature = [
            (c.id, c.title, c.updated_at, c.model) for c in conversations
        ]
        if (
            signature == self._list_signature
            and self.conversation_list.count() == len(conversations)
        ):
            self.conversation_list.blockSignals(True)
            if self._conversation is not None:
                for row in range(self.conversation_list.count()):
                    item = self.conversation_list.item(row)
                    if item.data(Qt.ItemDataRole.UserRole) == self._conversation.id:
                        self.conversation_list.setCurrentItem(item)
                        break
            else:
                self.conversation_list.clearSelection()
                self.conversation_list.setCurrentRow(-1)
            self.conversation_list.blockSignals(False)
            self.list_empty.setVisible(not conversations)
            self.conversation_list.setVisible(bool(conversations))
            return

        self._list_signature = signature
        self.conversation_list.blockSignals(True)
        self.conversation_list.clear()
        for conversation in conversations:
            item = QListWidgetItem(conversation.title)
            item.setData(Qt.ItemDataRole.UserRole, conversation.id)
            detail = f"Updated {relative_time(conversation.updated_at)}"
            if conversation.model:
                detail += f" · {conversation.model}"
            item.setToolTip(detail)
            self.conversation_list.addItem(item)
            if (
                self._conversation is not None
                and conversation.id == self._conversation.id
            ):
                self.conversation_list.setCurrentItem(item)
        self.conversation_list.blockSignals(False)

        self.list_empty.setVisible(not conversations)
        self.conversation_list.setVisible(bool(conversations))

    def _open_conversation(self, conversation_id: int) -> None:
        if self._generating or self._reading:
            return
        try:
            conversation = self.ctx.chat.get_conversation(conversation_id)
        except NotFoundError:
            self._refresh_list()
            return
        self._conversation = conversation
        self._messages = list(conversation.messages)
        self._select_in_list(conversation_id)
        self._render_messages()
        self._update_header()
        self._sync_overlay_turns()
        self._scroll_to_bottom()
        self.composer.setFocus()

    def _select_in_list(self, conversation_id: int) -> None:
        self.conversation_list.blockSignals(True)
        for row in range(self.conversation_list.count()):
            item = self.conversation_list.item(row)
            if item.data(Qt.ItemDataRole.UserRole) == conversation_id:
                self.conversation_list.setCurrentItem(item)
                break
        self.conversation_list.blockSignals(False)

    def _on_conversation_changed(self, current, _previous) -> None:
        if current is None or self._generating:
            return
        conversation_id = current.data(Qt.ItemDataRole.UserRole)
        if self._conversation is not None and conversation_id == self._conversation.id:
            return
        self._open_conversation(int(conversation_id))

    def new_chat(self) -> None:
        if self._generating or self._reading:
            return
        self._conversation = None
        self._messages = []
        self.conversation_list.blockSignals(True)
        self.conversation_list.clearSelection()
        self.conversation_list.setCurrentRow(-1)
        self.conversation_list.blockSignals(False)
        self._render_messages()
        if self.isVisible():
            self.play_welcome_animation()
        self._update_header()
        self._sync_overlay_turns()
        self.composer.clear()
        self._clear_attachments()
        self.file_alert.clear()
        self.composer.setFocus()

    # ---------------------------------------------------------------- render

    def _render_messages(self) -> None:
        clear_layout(self.messages_host_layout)
        self._stream_row = None
        self._stream_bubble = None
        last = self._messages[-1] if self._messages else None
        for message in self._messages:
            retryable = message is last and message.status in RETRYABLE_STATUSES
            self._append_message(message, retryable=retryable, animate=False)
        self.welcome.setVisible(not self._messages)
        self.messages_host.setVisible(bool(self._messages))

    def _append_message(
        self, message, retryable: bool = False, animate: bool = True
    ) -> None:
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        bubble = MessageBubble(
            message.role,
            message.content,
            status=message.status,
            error=message.error,
            created_at=message.created_at,
            retryable=retryable,
            attachments=message_attachments(message.attachments),
        )
        if retryable:
            bubble.retry_requested.connect(self._retry_last)

        if message.role == "user":
            layout.addStretch(1)
            layout.addWidget(bubble, 0, Qt.AlignmentFlag.AlignTop)
        else:
            layout.addWidget(self._avatar(), 0, Qt.AlignmentFlag.AlignTop)
            layout.addWidget(bubble, 1, Qt.AlignmentFlag.AlignTop)

        self.messages_host_layout.addWidget(row)
        self.welcome.setVisible(False)
        self.messages_host.setVisible(True)
        if animate:
            fade_in(row, 160)

    def _append_streaming(self, label: str = "thinking..") -> None:
        self._remove_streaming()
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(self._avatar(), 0, Qt.AlignmentFlag.AlignTop)
        self._stream_bubble = StreamingBubble(thinking_text=label)
        layout.addWidget(self._stream_bubble, 1, Qt.AlignmentFlag.AlignTop)
        self.messages_host_layout.addWidget(row)
        self._stream_row = row
        self.welcome.setVisible(False)
        self.messages_host.setVisible(True)
        fade_in(row, 140)

    def _remove_streaming(self) -> None:
        self._stream_timer.stop()
        if self._stream_row is not None:
            self._stream_row.setParent(None)
            self._stream_row.deleteLater()
        self._stream_row = None
        self._stream_bubble = None

    # ------------------------------------------------------------------ send

    def _send(self) -> None:
        if self._generating or self._reading:
            return
        text = self.composer.toPlainText().strip()
        if not text and not self._attachments:
            return
        if self._submit_message(text):
            self.composer.clear()
            self._clear_attachments()
            self.file_alert.clear()

    def _send_screen_text(self, text: str) -> bool:
        if self._generating or self._reading or self._file_task is not None:
            return False
        if self._attachments:
            return False
        prompt = (
            self._screen_overlay.active_prompt()
            if self._screen_overlay is not None
            else get_active_prompt(self.ctx.settings)
        )
        standing = get_standing_instructions(self.ctx.settings)
        context_text = compose_screen_context(
            text, prompt=prompt, standing_instructions=standing
        )
        metadata = [
            {
                "kind": "screen",
                "name": f"Screen · {prompt.short_label}",
                "characters": len(text),
                "truncated": False,
            }
        ]
        return self._submit_message(
            text,
            show_in_overlay=True,
            custom_context=context_text,
            extra_metadata=metadata,
            thinking_label="reading your screen..",
        )

    def _submit_message(
        self,
        text: str,
        show_in_overlay: bool = False,
        *,
        custom_context: str = "",
        extra_metadata: list[dict] | None = None,
        pending_image_url: str = "",
        thinking_label: str = "thinking..",
    ) -> bool:
        if self._generating or self._reading:
            return False
        if not self.ctx.has_api_key:
            self._refresh_key_banner()
            return False
        try:
            config = self.ctx.ai_config()
        except QuizAIError as exc:
            self.key_banner.show_message(
                exc.message,
                "error",
                "Open settings",
                self.open_settings_requested.emit,
            )
            return False

        question = (text or "").strip() or "Please read the attached document."
        context_text = custom_context
        metadata: list[dict] = list(extra_metadata or [])
        if self._attachments:
            context_text, doc_meta = build_attachment_context(
                question, self._attachments
            )
            metadata.extend(doc_meta)

        provider = self.ctx.provider()
        try:
            if self._conversation is None:
                conversation = self.ctx.chat.create_conversation(
                    conversation_title(question), provider.id, config.model
                )
                self._conversation = conversation
            else:
                conversation = self._conversation
                self.ctx.chat.touch(conversation.id, provider.id, config.model)
            user_message = self.ctx.chat.add_message(
                conversation.id,
                "user",
                question,
                attachments=metadata,
                context_text=context_text,
            )
        except QuizAIError as exc:
            dialogs.error(self, "Could not save message", exc.message)
            return False

        self._messages.append(user_message)
        self._append_message(user_message)
        self._refresh_list()
        self._update_header()
        self._sync_overlay_turns()
        self._begin_response(
            config,
            show_in_overlay=show_in_overlay,
            pending_image_url=pending_image_url,
            thinking_label=thinking_label,
        )
        return True

    def _begin_response(
        self,
        config,
        show_in_overlay: bool = False,
        *,
        pending_image_url: str = "",
        thinking_label: str = "thinking..",
    ) -> None:
        self._answer_overlay = None
        if self._conversation is None:
            return
        try:
            conversation = self.ctx.chat.get_conversation(self._conversation.id)
        except QuizAIError as exc:
            self.key_banner.show_message(exc.message, "error")
            if show_in_overlay and self._screen_overlay is not None:
                self._screen_overlay.finish_answer("", "error", exc.message)
            return

        self._conversation = conversation
        self._messages = list(conversation.messages)
        self._active_model = config.model
        messages = build_chat_messages(
            conversation,
            conversation.messages,
            pending_image_url=pending_image_url,
        )

        self._cancel.clear()
        self._stream_text = ""
        if show_in_overlay and self._screen_overlay is not None:
            self._answer_overlay = self._screen_overlay
            self._screen_overlay.begin_answer(label=thinking_label)
        self._append_streaming(label=thinking_label)
        self._set_generating(True)
        self._scroll_to_bottom()

        self._task = ChatTask(self.ctx, messages, self._cancel, self)
        self._task.delta.connect(self._on_delta)
        self._task.succeeded.connect(self._on_succeeded)
        self._task.stopped.connect(self._on_stopped)
        self._task.failed.connect(self._on_failed)
        self._task.finished.connect(self._on_finished)
        self._task.start()

    def _on_delta(self, piece: str) -> None:
        was_empty = not self._stream_text
        self._stream_text += piece
        if self._answer_overlay is not None:
            self._answer_overlay.append_answer(piece)
        if was_empty:
            self._flush_stream()
        elif not self._stream_timer.isActive():
            self._stream_timer.start()

    def _flush_stream(self) -> None:
        if self._stream_bubble is not None and self._stream_text:
            self._stream_bubble.set_text(self._stream_text)
            bar = self.scroll.verticalScrollBar()
            if bar.value() >= bar.maximum() - 120:
                self._scroll_to_bottom()

    def _on_succeeded(self, content: str) -> None:
        self._finish_response("complete", content, "")

    def _on_stopped(self, content: str) -> None:
        self._finish_response("stopped", content or self._stream_text, "")

    def _on_failed(self, error: str, partial: str) -> None:
        self._finish_response("error", partial or self._stream_text, error)

    def _finish_response(self, status: str, content: str, error: str) -> None:
        self._stream_timer.stop()
        if self._conversation is None:
            self._remove_streaming()
            self._finish_overlay_answer(content, "error", error)
            return
        try:
            message = self.ctx.chat.add_message(
                self._conversation.id,
                "assistant",
                content,
                status=status,
                error=error,
                model=self._active_model,
            )
        except QuizAIError as exc:
            self.toast_requested.emit(exc.message)
            self._remove_streaming()
            self._finish_overlay_answer(content, "error", exc.message)
            return

        self._messages.append(message)
        self._remove_streaming()
        self._append_message(message, retryable=status in RETRYABLE_STATUSES)
        self._refresh_list()
        self._update_header()
        self._sync_overlay_turns()
        self._scroll_to_bottom()
        self._finish_overlay_answer(content, status, error)

    def _finish_overlay_answer(self, content: str, status: str, error: str) -> None:
        if self._answer_overlay is not None:
            self._answer_overlay.finish_answer(content, status, error)
            self._answer_overlay = None

    def _on_finished(self) -> None:
        self._stream_timer.stop()
        if self._task is not None:
            self._task.deleteLater()
            self._task = None
        self._stream_text = ""
        self._set_generating(False)

    def _stop(self) -> None:
        if self._task is None:
            return
        self._cancel.set()
        self._task.requestInterruption()
        self.stop_button.setEnabled(False)
        self.stop_button.setText("Stopping…")

    def _retry_last(self) -> None:
        if self._generating or self._conversation is None or not self._messages:
            return
        last = self._messages[-1]
        if last.role != "assistant" or last.status not in RETRYABLE_STATUSES:
            return
        if not self.ctx.has_api_key:
            self._refresh_key_banner()
            return
        try:
            config = self.ctx.ai_config()
            self.ctx.chat.delete_message(last.id)
            self.ctx.chat.touch(
                self._conversation.id, self.ctx.provider().id, config.model
            )
            conversation = self.ctx.chat.get_conversation(self._conversation.id)
        except QuizAIError as exc:
            dialogs.error(self, "Could not retry", exc.message)
            return

        self._conversation = conversation
        self._messages = list(conversation.messages)
        self._render_messages()
        self._update_header()
        self._begin_response(config)

    # ---------------------------------------------------------------- actions

    def _rename(self) -> None:
        if self._conversation is None or self._generating:
            return
        title, accepted = QInputDialog.getText(
            self,
            "Rename conversation",
            "Conversation title",
            text=self._conversation.title,
        )
        if not accepted:
            return
        try:
            updated = self.ctx.chat.rename_conversation(self._conversation.id, title)
        except QuizAIError as exc:
            dialogs.error(self, "Could not rename", exc.message)
            return
        self._conversation.title = updated.title
        self._update_header()
        self._refresh_list()

    def _delete(self) -> None:
        if self._conversation is None or self._generating:
            return
        title = self._conversation.title
        if not dialogs.confirm(
            self,
            "Delete conversation",
            f'Delete "{title}" and all of its messages? This cannot be undone.',
            confirm_label="Delete chat",
            destructive=True,
        ):
            return
        try:
            self.ctx.chat.delete_conversation(self._conversation.id)
        except QuizAIError as exc:
            dialogs.error(self, "Could not delete", exc.message)
            return
        self._conversation = None
        self._messages = []
        self._render_messages()
        self._update_header()
        self._sync_overlay_turns()
        self._refresh_list()

    def _list_menu(self, position) -> None:
        item = self.conversation_list.itemAt(position)
        if item is None or self._generating:
            return
        self.conversation_list.setCurrentItem(item)
        menu = QMenu(self)
        rename_action = menu.addAction("Rename")
        delete_action = menu.addAction("Delete")
        chosen = menu.exec(self.conversation_list.mapToGlobal(position))
        if chosen is rename_action:
            self._rename()
        elif chosen is delete_action:
            self._delete()

    # ------------------------------------------------------------- lifecycle

    def is_busy(self) -> bool:
        overlay_busy = self._screen_overlay is not None and (
            self._screen_overlay.is_busy() or self._screen_overlay.isVisible()
        )
        return (
            self._task is not None
            or self._file_task is not None
            or overlay_busy
        )

    def shutdown(self, timeout_ms: int = 5000) -> bool:
        file_task = self._file_task
        if file_task is not None:
            file_task.requestInterruption()
            if not file_task.wait(timeout_ms):
                return False
        if self._screen_overlay is not None:
            if not self._screen_overlay.shutdown(timeout_ms):
                return False
            self._screen_overlay.close()
        if self._task is None:
            return True
        self._cancel.set()
        self._task.requestInterruption()
        return self._task.wait(timeout_ms)

    def force_stop(self) -> None:
        if self._screen_overlay is not None:
            self._screen_overlay.force_stop()
            self._screen_overlay.close()
        for task in (self._file_task, self._task):
            if task is not None:
                task.terminate()
                task.wait(1000)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        width = self.chat_column.width()
        extra = max(0, width - 920)
        side = 28 + extra // 2
        self.messages_layout.setContentsMargins(side, 10, side, 16)
        self.composer_outer.setContentsMargins(side, 0, side, 16)
