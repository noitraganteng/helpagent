"""Reusable widgets: cards, headers, stat tiles, badges, alerts, rows."""

from __future__ import annotations

import re
from collections.abc import Callable

from PySide6.QtCore import QEasingCurve, QRectF, Qt, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.ui.theme import COLORS

TONES = {"accent", "neutral", "success", "danger", "warning", "dark"}


def clear_layout(layout) -> None:
    """Remove and delete every child widget/layout from a layout.

    The widget is unparented immediately so it stops painting before Qt's
    deferred delete runs.
    """
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
            continue
        child = item.layout()
        if child is not None:
            clear_layout(child)
            child.deleteLater()


class Card(QFrame):
    def __init__(self, parent: QWidget | None = None, padding: int = 20, spacing: int = 12):
        super().__init__(parent)
        self.setObjectName("card")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(padding, padding, padding, padding)
        self.body.setSpacing(spacing)


class PageHeader(QWidget):
    def __init__(
        self,
        title: str,
        subtitle: str = "",
        eyebrow: str = "",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        text_column = QVBoxLayout()
        text_column.setSpacing(3)
        if eyebrow:
            self.eyebrow_label = QLabel(eyebrow.upper())
            self.eyebrow_label.setObjectName("eyebrow")
            text_column.addWidget(self.eyebrow_label)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("h1")
        text_column.addWidget(self.title_label)
        self.subtitle_label = QLabel(subtitle)
        self.subtitle_label.setObjectName("muted")
        self.subtitle_label.setWordWrap(True)
        self.subtitle_label.setVisible(bool(subtitle))
        text_column.addWidget(self.subtitle_label)
        layout.addLayout(text_column, 1)

        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        layout.addLayout(self.actions)

    def set_subtitle(self, text: str) -> None:
        self.subtitle_label.setText(text)
        self.subtitle_label.setVisible(bool(text))

    def add_action(self, widget: QWidget) -> QWidget:
        self.actions.addWidget(widget)
        return widget


class StatCard(QFrame):
    def __init__(self, label: str, value: str, hint: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("statCard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(4)
        self.value_label = QLabel(value)
        self.value_label.setObjectName("statValue")
        self.label_label = QLabel(label)
        self.label_label.setObjectName("statLabel")
        self.hint_label = QLabel(hint)
        self.hint_label.setObjectName("meta")
        self.hint_label.setVisible(bool(hint))
        layout.addWidget(self.value_label)
        layout.addWidget(self.label_label)
        layout.addWidget(self.hint_label)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(96)
        self._value_animation = None

    def set_value(self, value: str) -> None:
        text = str(value)
        match = re.match(r"^(\d+)(.*)$", text)
        if match is None:
            self.value_label.setText(text)
            return

        target = int(match.group(1))
        suffix = match.group(2)
        if not self.isVisible():
            self.value_label.setText(text)
            return

        if self._value_animation is not None:
            self._value_animation.stop()
        animation = QVariantAnimation(self)
        animation.setDuration(650)
        animation.setStartValue(0)
        animation.setEndValue(target)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(
            lambda current, suffix=suffix: self.value_label.setText(
                f"{int(current)}{suffix}"
            )
        )
        animation.finished.connect(lambda: self.value_label.setText(text))
        self._value_animation = animation
        animation.start()


class Badge(QFrame):
    """Small status pill: a frame with a centred label (reliable padding)."""

    def __init__(self, text: str = "", tone: str = "neutral", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("badge")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 3, 10, 4)
        layout.setSpacing(0)
        self._label = QLabel(text)
        self._label.setObjectName("badgeText")
        self._label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        layout.addWidget(self._label)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.set_tone(tone)

    def setText(self, text: str) -> None:  # noqa: N802 - matches QLabel API
        self._label.setText(text)

    def text(self) -> str:
        return self._label.text()

    def set_tone(self, tone: str) -> None:
        tone = tone if tone in TONES else "neutral"
        self.setProperty("tone", tone)
        self._label.setProperty("tone", tone)
        for widget in (self, self._label):
            widget.style().unpolish(widget)
            widget.style().polish(widget)


class Alert(QFrame):
    """Inline message strip. Hidden until a message is shown."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("alert")
        self.setVisible(False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(12)
        self.text_label = QLabel("")
        self.text_label.setObjectName("alertText")
        self.text_label.setWordWrap(True)
        layout.addWidget(self.text_label, 1)
        self.action_button = QPushButton("")
        self.action_button.setObjectName("linkButton")
        self.action_button.setVisible(False)
        layout.addWidget(self.action_button, 0, Qt.AlignmentFlag.AlignTop)
        self._tone = "info"
        self._action_connected = False

    def show_message(
        self,
        text: str,
        tone: str = "error",
        action_text: str = "",
        action: Callable[[], None] | None = None,
    ) -> None:
        self._tone = tone
        self.text_label.setText(text)
        self.text_label.setProperty("tone", tone)
        self.text_label.style().unpolish(self.text_label)
        self.text_label.style().polish(self.text_label)
        self.setProperty("tone", tone)
        self.style().unpolish(self)
        self.style().polish(self)
        self.action_button.setVisible(bool(action_text and action))
        if action_text and action:
            if self._action_connected:
                self.action_button.clicked.disconnect()
            self.action_button.setText(action_text)
            self.action_button.clicked.connect(action)
            self._action_connected = True
        self.setVisible(True)

    def clear(self) -> None:
        self.setVisible(False)
        self.text_label.clear()


class EmptyState(QWidget):
    def __init__(
        self,
        glyph: str,
        title: str,
        message: str,
        action_text: str = "",
        action: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setMinimumHeight(300)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 30, 12, 30)
        layout.setSpacing(12)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        glyph_frame = QFrame()
        glyph_frame.setObjectName("emptyCircle")
        glyph_frame.setFixedSize(72, 72)
        glyph_layout = QVBoxLayout(glyph_frame)
        glyph_layout.setContentsMargins(0, 0, 0, 0)
        glyph_label = QLabel(glyph)
        glyph_label.setObjectName("emptyGlyph")
        glyph_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        glyph_layout.addWidget(glyph_label)
        layout.addWidget(glyph_frame, 0, Qt.AlignmentFlag.AlignHCenter)

        title_label = QLabel(title)
        title_label.setObjectName("h2")
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)

        message_label = QLabel(message)
        message_label.setObjectName("muted")
        message_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        message_label.setWordWrap(True)
        message_label.setMaximumWidth(460)
        layout.addWidget(message_label, 0, Qt.AlignmentFlag.AlignCenter)

        if action_text and action:
            layout.addSpacing(6)
            button = QPushButton(action_text)
            button.setObjectName("primaryButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumWidth(180)
            button.clicked.connect(lambda: action())
            layout.addWidget(button, 0, Qt.AlignmentFlag.AlignCenter)


class ListRow(QFrame):
    """A keyboard-accessible, clickable list row."""

    clicked = Signal()

    def __init__(self, title: str, meta: str, trailing: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("listRow")
        self.setProperty("hover", "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(14)
        text_column = QVBoxLayout()
        text_column.setSpacing(2)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("h3")
        self.meta_label = QLabel(meta)
        self.meta_label.setObjectName("meta")
        text_column.addWidget(self.title_label)
        text_column.addWidget(self.meta_label)
        layout.addLayout(text_column, 1)

        self.trailing_label = QLabel(trailing)
        self.trailing_label.setObjectName("h3")
        self.trailing_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        layout.addWidget(self.trailing_label)
        chevron = QLabel("›")
        chevron.setObjectName("chevron")
        layout.addWidget(chevron)

    def _set_hover(self, value: bool) -> None:
        self.setProperty("hover", "true" if value else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def enterEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._set_hover(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._set_hover(False)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit()
            return
        super().keyPressEvent(event)


class ScoreRing(QWidget):
    """Painted percentage ring for the results screen."""

    def __init__(self, percentage: int = 0, parent: QWidget | None = None):
        super().__init__(parent)
        self._percentage = max(0, min(100, int(percentage)))
        self._ring_animation = None
        self.setMinimumSize(168, 168)
        self.setMaximumSize(168, 168)

    def set_percentage(self, value: int) -> None:
        if self._ring_animation is not None:
            self._ring_animation.stop()
            self._ring_animation = None
        self._percentage = max(0, min(100, int(value)))
        self.update()

    def animate_to(self, value: int, duration: int = 800) -> None:
        target = max(0, min(100, int(value)))
        if self._ring_animation is not None:
            self._ring_animation.stop()
        animation = QVariantAnimation(self)
        animation.setDuration(duration)
        animation.setStartValue(0)
        animation.setEndValue(target)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(self._set_animated)
        animation.finished.connect(lambda: self._set_animated(target))
        self._ring_animation = animation
        animation.start()

    def _set_animated(self, value) -> None:
        self._percentage = int(value)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        side = min(self.width(), self.height())
        rect = QRectF(
            (self.width() - side) / 2 + 9,
            (self.height() - side) / 2 + 9,
            side - 18,
            side - 18,
        )

        track = QPen(QColor(COLORS["border"]), 13)
        track.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(track)
        painter.drawArc(rect, 0, 360 * 16)

        if self._percentage >= 80:
            color = COLORS["success"]
        elif self._percentage >= 60:
            color = COLORS["accent"]
        elif self._percentage >= 40:
            color = COLORS["warning"]
        else:
            color = COLORS["danger"]

        progress = QPen(QColor(color), 13)
        progress.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(progress)
        span = int(-360 * 16 * self._percentage / 100)
        painter.drawArc(rect, 90 * 16, span)

        painter.setPen(QColor(COLORS["text"]))
        font = QFont("Segoe UI", 30)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(rect.adjusted(0, -6, 0, -6), Qt.AlignmentFlag.AlignCenter, f"{self._percentage}%")

        painter.setPen(QColor(COLORS["text_muted"]))
        small = QFont("Segoe UI", 9)
        painter.setFont(small)
        painter.drawText(rect.adjusted(0, 44, 0, 44), Qt.AlignmentFlag.AlignCenter, "score")


def field_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("fieldLabel")
    return label


def muted(text: str, wrap: bool = True) -> QLabel:
    label = QLabel(text)
    label.setObjectName("muted")
    label.setWordWrap(wrap)
    return label


def divider() -> QFrame:
    line = QFrame()
    line.setObjectName("divider")
    line.setFixedHeight(1)
    return line
