"""General-purpose assistant chat screen."""

from __future__ import annotations

import logging
import threading

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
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
from app.ui import dialogs
from app.ui.animations import fade_in
from app.ui.chat_widgets import ComposerEdit, MessageBubble, StreamingBubble
from app.ui.screen_overlay import ScreenReaderOverlay
from app.ui.widgets import Alert, clear_layout
from app.utils.formatting import relative_time
from app.workers.task import Task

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


class ChatPage(QWidget):
    open_settings_requested = Signal()
    toast_requested = Signal(str)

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

        self._scroll_pending = False
        self._scroll_timer = QTimer(self)
        self._scroll_timer.setSingleShot(True)
        self._scroll_timer.setInterval(0)
        self._scroll_timer.timeout.connect(self._apply_scroll)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(self._build_list_panel())
        outer.addWidget(self._build_chat_column(), 1)

        self._screen_shortcut = QShortcut(QKeySequence("Ctrl+Shift+S"), self)
        self._screen_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._screen_shortcut.activated.connect(self._show_screen_reader)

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
        panel.setFixedWidth(272)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 20, 14, 16)
        layout.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel("Chats")
        title.setObjectName("h2")
        head.addWidget(title)
        head.addStretch(1)
        self.new_button = QPushButton("New chat")
        self.new_button.setObjectName("primaryButton")
        self.new_button.setMinimumWidth(106)
        self.new_button.setCursor(Qt.CursorShape.PointingHandCursor)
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

        self.list_empty = QLabel("No conversations yet.\nStart one from the chat box.")
        self.list_empty.setObjectName("muted")
        self.list_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.list_empty.setWordWrap(True)
        layout.addWidget(self.list_empty)
        return panel

    def _build_chat_column(self) -> QWidget:
        self.chat_column = QWidget()
        layout = QVBoxLayout(self.chat_column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(30, 22, 30, 10)
        header_layout.setSpacing(8)

        title_block = QVBoxLayout()
        title_block.setSpacing(2)
        eyebrow = QLabel("CHAT")
        eyebrow.setObjectName("eyebrow")
        title_block.addWidget(eyebrow)
        self.title_label = QLabel("New chat")
        self.title_label.setObjectName("chatTitle")
        self.title_label.setWordWrap(True)
        title_block.addWidget(self.title_label)
        self.meta_label = QLabel("")
        self.meta_label.setObjectName("meta")
        title_block.addWidget(self.meta_label)
        header_layout.addLayout(title_block, 1)

        self.rename_button = QPushButton("Rename")
        self.rename_button.setObjectName("quietButton")
        self.rename_button.clicked.connect(self._rename)
        header_layout.addWidget(self.rename_button, 0, Qt.AlignmentFlag.AlignTop)

        self.delete_button = QPushButton("Delete")
        self.delete_button.setObjectName("dangerLink")
        self.delete_button.clicked.connect(self._delete)
        header_layout.addWidget(self.delete_button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addWidget(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        layout.addWidget(self.scroll, 1)

        content = QWidget()
        self.messages_layout = QVBoxLayout(content)
        self.messages_layout.setContentsMargins(28, 4, 28, 16)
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
        self.composer_outer.setContentsMargins(28, 0, 28, 18)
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
        frame_layout.setContentsMargins(10, 8, 10, 8)
        frame_layout.setSpacing(8)

        self.attach_button = QPushButton("Attach")
        self.attach_button.setObjectName("quietButton")
        self.attach_button.setToolTip("Attach a PDF, DOCX, TXT or Markdown document")
        self.attach_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.attach_button.clicked.connect(self._pick_files)
        frame_layout.addWidget(self.attach_button, 0, Qt.AlignmentFlag.AlignBottom)

        self.screen_button = QPushButton("Screen")
        self.screen_button.setObjectName("quietButton")
        self.screen_button.setToolTip("Open the floating screen reader")
        self.screen_button.setMinimumWidth(80)
        self.screen_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.screen_button.clicked.connect(self._show_screen_reader)
        frame_layout.addWidget(self.screen_button, 0, Qt.AlignmentFlag.AlignBottom)

        self.composer = ComposerEdit()
        self.composer.setObjectName("composerInput")
        self.composer.setPlaceholderText("Ask anything…")
        self.composer.setFixedHeight(48)
        self.composer.submitted.connect(self._send)
        self.composer.textChanged.connect(self._on_composer_text)
        frame_layout.addWidget(self.composer, 1)

        self.send_button = QPushButton("Send")
        self.send_button.setObjectName("primaryButton")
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

        hint = QLabel("Enter to send · Shift+Enter for a new line")
        hint.setObjectName("meta")
        self.composer_outer.addWidget(hint)
        layout.addWidget(composer_wrapper)
        return self.chat_column

    def _build_welcome(self) -> QWidget:
        welcome = QWidget()
        layout = QVBoxLayout(welcome)
        layout.setContentsMargins(0, 26, 0, 18)
        layout.setSpacing(10)

        title = QLabel("How can I help?")
        title.setObjectName("chatWelcomeTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel(
            "Ask a question, paste code, draft something, or plan a project."
        )
        subtitle.setObjectName("muted")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        layout.addSpacing(10)

        for example in EXAMPLES:
            button = QPushButton(example)
            button.setObjectName("exampleCard")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumHeight(44)
            button.setMaximumWidth(600)
            button.clicked.connect(lambda _=False, text=example: self._use_example(text))
            layout.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)

        note = QLabel("Conversations are stored on this device.")
        note.setObjectName("meta")
        note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addSpacing(8)
        layout.addWidget(note)
        return welcome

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
        self.composer.setFixedHeight(max(48, min(140, 20 + lines * line_height)))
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
            reading.setObjectName("meta")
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

    # ---------------------------------------------------------- screen reader

    def _show_screen_reader(self) -> None:
        if self._screen_overlay is None:
            self._screen_overlay = ScreenReaderOverlay()
            self._screen_overlay.send_text.connect(self._on_screen_text)
            self._screen_overlay.stop_requested.connect(self._stop)
        self._screen_overlay.show_overlay()

    def _on_screen_text(self, text: str) -> None:
        text = (text or "").strip()
        if not text:
            return
        if self._generating or self._reading or self._file_task is not None:
            self._notify_overlay(
                "Not sent — wait for the current reply, then press Send to chat.",
                "warning",
            )
            return
        if not self.ctx.has_api_key:
            self._refresh_key_banner()
            self._notify_overlay(
                "Not sent — add an API key in Settings, then press Send to chat.",
                "warning",
            )
            return
        if self._attachments:
            self._notify_overlay(
                "Not sent — clear pending attachments in Chat, then press Send to chat.",
                "info",
            )
            return
        if self._send_screen_text(text):
            return
        self._notify_overlay("Could not send — check the chat for details.", "error")

    def _notify_overlay(self, message: str, tone: str = "info") -> None:
        if self._screen_overlay is not None:
            self._screen_overlay.notify(message, tone)

    def _refresh_key_banner(self) -> None:
        if self.ctx.has_api_key:
            self.key_banner.clear()
            return
        provider = self.ctx.provider()
        self.key_banner.show_message(
            f"Add your {provider.label} API key to chat with the assistant.",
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
            self.meta_label.setText(f"{provider.label} · {model}" if model else provider.label)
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
            if self._conversation is not None and conversation.id == self._conversation.id:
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
        self._update_header()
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
            fade_in(row, 180)

    def _append_streaming(self) -> None:
        self._remove_streaming()
        row = QWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        layout.addWidget(self._avatar(), 0, Qt.AlignmentFlag.AlignTop)
        self._stream_bubble = StreamingBubble()
        layout.addWidget(self._stream_bubble, 1, Qt.AlignmentFlag.AlignTop)
        self.messages_host_layout.addWidget(row)
        self._stream_row = row
        self.welcome.setVisible(False)
        self.messages_host.setVisible(True)
        fade_in(row, 150)

    def _remove_streaming(self) -> None:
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
        return self._submit_message(text, show_in_overlay=True)

    def _submit_message(self, text: str, show_in_overlay: bool = False) -> bool:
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
        context_text = ""
        metadata: list[dict] = []
        if self._attachments:
            context_text, metadata = build_attachment_context(
                question, self._attachments
            )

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
        self._begin_response(config, show_in_overlay=show_in_overlay)
        return True

    def _begin_response(self, config, show_in_overlay: bool = False) -> None:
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
        messages = build_chat_messages(conversation, conversation.messages)

        self._cancel.clear()
        self._stream_text = ""
        if show_in_overlay and self._screen_overlay is not None:
            self._answer_overlay = self._screen_overlay
            self._screen_overlay.begin_answer()
        self._append_streaming()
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
        self._stream_text += piece
        if self._stream_bubble is not None:
            self._stream_bubble.set_text(self._stream_text)
        if self._answer_overlay is not None:
            self._answer_overlay.append_answer(piece)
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
        self._scroll_to_bottom()
        self._finish_overlay_answer(content, status, error)

    def _finish_overlay_answer(self, content: str, status: str, error: str) -> None:
        if self._answer_overlay is not None:
            self._answer_overlay.finish_answer(content, status, error)
            self._answer_overlay = None

    def _on_finished(self) -> None:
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
        extra = max(0, width - 960)
        side = 28 + extra // 2
        self.messages_layout.setContentsMargins(side, 4, side, 16)
        self.composer_outer.setContentsMargins(side, 0, side, 18)
