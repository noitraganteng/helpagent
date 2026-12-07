"""Reusable chat widgets: markdown messages, code blocks, and the composer."""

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
from app.ui.widgets import Badge, ThinkingDots
from app.utils.formatting import to_local

_FENCE = re.compile(r"```([^\n`]*)\n(.*?)(?:```|$)", re.DOTALL)

MARKDOWN_CSS = f"""
body {{ color: {COLORS['text']}; line-height: 1.5; }}
p {{ margin: 0 0 7px 0; }}
h1, h2, h3, h4 {{ font-weight: 600; color: {COLORS['text']}; margin: 9px 0 4px 0; }}
a {{ color: {COLORS['accent_text']}; text-decoration: none; }}
code {{
    font-family: "JetBrains Mono", "Cascadia Mono", Consolas, monospace;
    background-color: {COLORS['sunken']};
    color: {COLORS['accent_text']};
    padding: 1px 4px;
}}
pre {{
    background-color: {COLORS['sunken']};
    border: 1px solid {COLORS['border']};
    padding: 9px;
}}
table {{ border-collapse: collapse; }}
th, td {{ border: 1px solid {COLORS['border']}; padding: 5px 9px; }}
blockquote {{ color: {COLORS['text_muted']}; margin-left: 8px; }}
li {{ margin-bottom: 3px; }}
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

        header = QFrame()
        header.setObjectName("codeHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 6, 8, 5)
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
        code_label.setContentsMargins(12, 9, 12, 11)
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
    def __init__(
        self,
        thinking_text: str = "thinking..",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("assistantBubble")
        self._started = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 13, 16, 13)
        layout.setSpacing(6)

        self.loader = ThinkingDots(thinking_text)
        layout.addWidget(self.loader)

        self.label = QLabel("")
        self.label.setObjectName("streamingText")
        self.label.setWordWrap(True)
        self.label.setTextFormat(Qt.TextFormat.PlainText)
        self.label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.label.setVisible(False)
        layout.addWidget(self.label)

    def set_text(self, text: str) -> None:
        if not self._started:
            self._started = True
            self.loader.setVisible(False)
            self.label.setVisible(True)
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
        self.setMaximumWidth(600 if role == "user" else 780)
        if role == "user":
            self.setMinimumWidth(200)
        self.setSizePolicy(
            QSizePolicy.Policy.Maximum if role == "user" else QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 10)
        layout.setSpacing(8)

        if attachments:
            chips_row = QHBoxLayout()
            chips_row.setContentsMargins(0, 0, 0, 0)
            chips_row.setSpacing(6)
            for attachment in attachments:
                kind = str(attachment.get("kind") or "")
                name = str(attachment.get("name") or "document")
                if kind == "screen" or name.startswith(("Screen ·", "Vision capture ·")):
                    label_text = name
                else:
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
                chips_row.addWidget(chip)
            chips_row.addStretch(1)
            layout.addLayout(chips_row)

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
        time_label.setObjectName("monoMeta")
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
