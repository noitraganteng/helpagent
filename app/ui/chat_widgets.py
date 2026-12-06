"""Reusable chat widgets: markdown messages, code blocks and the composer."""

from __future__ import annotations

import re

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.ui.theme import COLORS
from app.ui.widgets import Badge
from app.utils.formatting import to_local

_FENCE = re.compile(r"```([^\n`]*)\n(.*?)(?:```|$)", re.DOTALL)

MARKDOWN_CSS = f"""
body {{ color: {COLORS['text']}; }}
p {{ margin: 0 0 6px 0; }}
h1, h2, h3, h4 {{ font-weight: 600; margin: 8px 0 4px 0; }}
a {{ color: {COLORS['accent']}; text-decoration: none; }}
code {{ font-family: Consolas, monospace; }}
pre {{ background-color: {COLORS['surface_muted']}; border: 1px solid {COLORS['border']}; padding: 8px; }}
table {{ border-collapse: collapse; }}
th, td {{ border: 1px solid {COLORS['border']}; padding: 4px 8px; }}
blockquote {{ color: {COLORS['text_muted']}; margin-left: 8px; }}
"""


def split_markdown(text: str) -> list[tuple[str, str, str]]:
    """Split content into ('text', '', text) and ('code', language, code) parts."""
    segments: list[tuple[str, str, str]] = []
    position = 0
    for match in _FENCE.finditer(text or ""):
        before = text[position : match.start()]
        if before.strip():
            segments.append(("text", "", before))
        segments.append(("code", match.group(1).strip(), match.group(2)))
        position = match.end()
    tail = (text or "")[position:]
    if tail.strip():
        segments.append(("text", "", tail))
    if not segments and (text or "").strip():
        segments.append(("text", "", text))
    return segments


class CodeBlock(QFrame):
    def __init__(self, language: str, code: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("codeBlock")
        self._code = code

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QWidget()
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 6, 8, 2)
        header_layout.setSpacing(8)
        lang = QLabel((language or "code").upper()[:20])
        lang.setObjectName("codeLang")
        header_layout.addWidget(lang)
        header_layout.addStretch(1)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setObjectName("codeCopyButton")
        self.copy_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_button.clicked.connect(self._copy)
        header_layout.addWidget(self.copy_button)
        layout.addWidget(header)

        code_label = QLabel(code.rstrip("\n"))
        code_label.setObjectName("codeText")
        code_label.setTextFormat(Qt.TextFormat.PlainText)
        code_label.setWordWrap(True)
        code_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        code_label.setContentsMargins(12, 0, 12, 10)
        layout.addWidget(code_label)

    def _copy(self) -> None:
        QApplication.clipboard().setText(self._code)
        self.copy_button.setText("Copied")
        QTimer.singleShot(
            1400,
            lambda: self.copy_button.setText("Copy") if self.copy_button else None,
        )


class MarkdownView(QWidget):
    """Renders markdown text and fenced code blocks in stacked widgets."""

    def __init__(self, markdown: str, parent: QWidget | None = None):
        super().__init__(parent)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.setSpacing(8)

        for kind, language, payload in split_markdown(markdown):
            if kind == "code":
                self._layout.addWidget(CodeBlock(language, payload))
            else:
                self._add_text(payload)

    def _add_text(self, text: str) -> None:
        document = QTextDocument()
        document.setDefaultStyleSheet(MARKDOWN_CSS)
        document.setMarkdown(text.strip())
        label = QLabel(document.toHtml())
        label.setObjectName("markdownText")
        label.setTextFormat(Qt.TextFormat.RichText)
        label.setWordWrap(True)
        label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
            | Qt.TextInteractionFlag.LinksAccessibleByMouse
        )
        label.setOpenExternalLinks(True)
        label.setContentsMargins(0, 0, 0, 0)
        self._layout.addWidget(label)


class StreamingBubble(QFrame):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("assistantBubble")
        self._started = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 12)
        self.label = QLabel("Thinking…")
        self.label.setObjectName("streamingText")
        self.label.setWordWrap(True)
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.label.setStyleSheet(f"color: {COLORS['text_muted']};")
        layout.addWidget(self.label)

    def set_text(self, text: str) -> None:
        if not self._started:
            self._started = True
            self.label.setStyleSheet("")
        self.label.setText(text + " ▍")


class MessageBubble(QFrame):
    retry_requested = Signal()

    def __init__(
        self,
        role: str,
        content: str,
        *,
        status: str = "complete",
        error: str = "",
        created_at=None,
        retryable: bool = False,
        attachments: list[dict] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName(
            "errorBubble"
            if status == "error"
            else ("userBubble" if role == "user" else "assistantBubble")
        )
        self.setMaximumWidth(580 if role == "user" else 760)
        if role == "user":
            self.setMinimumWidth(240)
        self.setSizePolicy(
            QSizePolicy.Policy.Maximum if role == "user" else QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 10)
        layout.setSpacing(8)

        for attachment in attachments or []:
            name = str(attachment.get("name") or "document")
            short_name = name if len(name) <= 42 else name[:39] + "…"
            try:
                characters = int(attachment.get("characters") or 0)
            except (TypeError, ValueError):
                characters = 0
            label_text = f"{short_name} · {characters:,} chars"
            if attachment.get("truncated"):
                label_text += " · truncated"
            chip = QLabel(label_text)
            chip.setObjectName("attachmentChip")
            chip.setToolTip(name)
            chip.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
            layout.addWidget(chip, 0, Qt.AlignmentFlag.AlignLeft)

        if status == "error" and error:
            error_label = QLabel(error)
            error_label.setObjectName("chatErrorText")
            error_label.setWordWrap(True)
            layout.addWidget(error_label)

        if (content or "").strip():
            layout.addWidget(MarkdownView(content))
        elif status == "error":
            pass
        elif status == "stopped":
            hint = QLabel("Stopped before any text was produced.")
            hint.setObjectName("muted")
            layout.addWidget(hint)

        footer = QHBoxLayout()
        footer.setSpacing(6)
        timestamp = ""
        local = to_local(created_at)
        if local is not None:
            timestamp = local.strftime("%H:%M")
        time_label = QLabel(timestamp)
        time_label.setObjectName("meta")
        footer.addWidget(time_label)

        if status == "stopped":
            footer.addWidget(Badge("Stopped", "neutral"))

        footer.addStretch(1)

        self.copy_button = QPushButton("Copy")
        self.copy_button.setObjectName("quietButton")
        self.copy_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.copy_button.clicked.connect(lambda: self._copy(content))
        self.copy_button.setEnabled(bool(content.strip()))
        footer.addWidget(self.copy_button)

        if retryable and status in ("error", "stopped"):
            retry = QPushButton("Retry")
            retry.setObjectName("quietButton")
            retry.setCursor(Qt.CursorShape.PointingHandCursor)
            retry.clicked.connect(self.retry_requested.emit)
            footer.addWidget(retry)

        layout.addLayout(footer)

    def _copy(self, content: str) -> None:
        QApplication.clipboard().setText(content)
        self.copy_button.setText("Copied")
        QTimer.singleShot(
            1400,
            lambda: self.copy_button.setText("Copy") if self.copy_button else None,
        )


class ComposerEdit(QPlainTextEdit):
    submitted = Signal()

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (
            event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            self.submitted.emit()
            event.accept()
            return
        super().keyPressEvent(event)
