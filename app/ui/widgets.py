"""Reusable widgets: cards, headers, icon tiles, keycaps, badges, loaders, rows."""

from __future__ import annotations

import math
import re
from collections.abc import Callable

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.core.prompts_store import shortcut_tokens
from app.ui.animations import animations_active, install_card_hover, install_hover_glow
from app.ui.theme import COLORS, glyph_pixmap, resolved_fonts

TONES = {"accent", "neutral", "success", "danger", "warning", "dark"}


def clear_layout(layout) -> None:
    """Remove and delete every child widget/layout from a layout immediately."""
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


def apply_accent_glow(
    widget: QWidget,
    *,
    color: str = "#3B82F6",
    blur: float = 20.0,
    alpha: int = 86,
) -> QGraphicsDropShadowEffect:
    """Apply an interactive electric-blue ambient glow that blooms on hover."""
    return install_hover_glow(
        widget,
        color=color,
        base_blur=blur,
        hover_blur=blur + 14.0,
        base_alpha=alpha,
        hover_alpha=min(220, alpha + 72),
    )


class KeyCap(QLabel):
    """Monospace keyboard keycap badge (e.g. Ctrl / Shift / Space)."""

    def __init__(self, text: str, *, accent: bool = False, parent: QWidget | None = None):
        super().__init__(text, parent)
        self.setObjectName("keyCap")
        self.setProperty("accent", "true" if accent else "false")
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumHeight(22)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)


def build_shortcut_row(shortcut: str, *, accent_first: bool = False) -> QWidget:
    """Render a shortcut like 'Ctrl+Shift+Space' as crisp adjacent keycaps."""
    container = QWidget()
    container.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(4)
    tokens = shortcut_tokens(shortcut)
    for index, token in enumerate(tokens):
        layout.addWidget(KeyCap(token, accent=accent_first and index == 0))
    return container


class IconTile(QFrame):
    """ScreenHelp-style rounded-lg blue glass icon tile (default 40x40)."""

    def __init__(
        self,
        kind: str,
        *,
        size: int = 40,
        icon_size: int = 19,
        tone: str = "accent",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("iconTile")
        if tone != "accent":
            self.setProperty("tone", tone)
        self.setFixedSize(size, size)
        color = {
            "cyan": COLORS["cyan"],
            "success": COLORS["success"],
        }.get(tone, COLORS["accent_text"])
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        label = QLabel()
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setPixmap(glyph_pixmap(kind, color=color, size=icon_size, stroke=1.75))
        label.setStyleSheet("background: transparent;")
        layout.addWidget(label)


class PulsingDot(QWidget):
    """Live emerald/amber status dot with soft breathing halo."""

    def __init__(
        self,
        color: str = COLORS["success"],
        size: int = 12,
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self._color = QColor(color)
        self._phase = 0.0
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)

    def set_color(self, color: str) -> None:
        self._color = QColor(color)
        self.update()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        if animations_active() and not self._timer.isActive():
            self._timer.start()

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().hideEvent(event)
        self._timer.stop()

    def _tick(self) -> None:
        if not animations_active():
            self._timer.stop()
            return
        self._phase = (self._phase + 0.11) % (math.pi * 2)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cx, cy = self.width() / 2.0, self.height() / 2.0
        pulse = 0.5 + 0.5 * math.sin(self._phase)
        halo = QColor(self._color)
        halo.setAlpha(int(28 + 62 * pulse))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(halo)
        core_r = min(self.width(), self.height()) * 0.27
        painter.drawEllipse(QPointF(cx, cy), core_r + 1.8 + 1.1 * pulse, core_r + 1.8 + 1.1 * pulse)
        painter.setBrush(self._color)
        painter.drawEllipse(QPointF(cx, cy), core_r, core_r)
        painter.end()


class _ThreeDots(QWidget):
    """3 blue-to-cyan animated pulsing dots modeled on ScreenHelp's loader."""

    DOT_COLORS = ("#3B82F6", "#4BA8FA", "#38CFFF")

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self._phase = 0.0
        self.setFixedSize(36, 14)
        self._timer = QTimer(self)
        self._timer.setInterval(36)
        self._timer.timeout.connect(self._tick)

    def start(self) -> None:
        if animations_active() and not self._timer.isActive():
            self._timer.start()
        self.update()

    def stop(self) -> None:
        self._timer.stop()

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        self.start()

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().hideEvent(event)
        self.stop()

    def _tick(self) -> None:
        if not animations_active():
            self._timer.stop()
            return
        self._phase = (self._phase + 0.19) % (math.pi * 2)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        cy = self.height() / 2.0
        for idx, hex_color in enumerate(self.DOT_COLORS):
            wave = 0.5 + 0.5 * math.sin(self._phase - idx * 0.95)
            color = QColor(hex_color)
            color.setAlpha(int(65 + 190 * wave))
            radius = 2.4 + 1.2 * wave
            painter.setBrush(color)
            painter.drawEllipse(QPointF(6.0 + idx * 12.0, cy), radius, radius)
        painter.end()


class ThinkingDots(QWidget):
    """Inline 3-dot blue/cyan pulse loader paired with monospace status text."""

    def __init__(self, text: str = "reading your screen..", parent: QWidget | None = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.dots = _ThreeDots()
        layout.addWidget(self.dots, 0, Qt.AlignmentFlag.AlignVCenter)
        self.label = QLabel(text)
        self.label.setObjectName("monoMeta")
        self.label.setStyleSheet(f"color: {COLORS['text_muted']}; font-size: 12px;")
        layout.addWidget(self.label, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addStretch(1)

    def set_text(self, text: str) -> None:
        self.label.setText(text)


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
        text_column.setSpacing(4)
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
    def __init__(
        self,
        label: str,
        value: str,
        hint: str = "",
        *,
        icon_kind: str = "",
        parent: QWidget | None = None,
    ):
        super().__init__(parent)
        self.setObjectName("statCard")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(18, 16, 18, 16)
        outer.setSpacing(14)

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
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
        outer.addLayout(layout, 1)

        if icon_kind:
            outer.addWidget(IconTile(icon_kind, size=38, icon_size=18), 0, Qt.AlignmentFlag.AlignTop)

        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(94)
        self._value_animation = None
        install_card_hover(self, radius=16.0)

    def set_value(self, value: str) -> None:
        text = str(value)
        match = re.match(r"^(\d+)(.*)$", text)
        if match is None:
            self.value_label.setText(text)
            return

        target = int(match.group(1))
        suffix = match.group(2)
        if not self.isVisible() or not animations_active():
            if self._value_animation is not None:
                self._value_animation.stop()
            self.value_label.setText(text)
            return

        if self._value_animation is not None:
            self._value_animation.stop()
        animation = QVariantAnimation(self)
        animation.setDuration(420)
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
        self.action_button.setCursor(Qt.CursorShape.PointingHandCursor)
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
        self.setMinimumHeight(260)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 26, 12, 26)
        layout.setSpacing(11)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        glyph_frame = QFrame()
        glyph_frame.setObjectName("emptyCircle")
        glyph_frame.setFixedSize(60, 60)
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
        message_label.setMaximumWidth(440)
        layout.addWidget(message_label, 0, Qt.AlignmentFlag.AlignCenter)

        if action_text and action:
            layout.addSpacing(6)
            button = QPushButton(action_text)
            button.setObjectName("primaryButton")
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setMinimumWidth(176)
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
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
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

    def animate_to(self, value: int, duration: int = 750) -> None:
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
            (self.width() - side) / 2 + 10,
            (self.height() - side) / 2 + 10,
            side - 20,
            side - 20,
        )

        track = QPen(QColor(COLORS["border"]), 12)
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

        glow_pen = QPen(QColor(color), 18)
        glow_color = QColor(color)
        glow_color.setAlpha(42)
        glow_pen.setColor(glow_color)
        glow_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(glow_pen)
        span = int(-360 * 16 * self._percentage / 100)
        painter.drawArc(rect, 90 * 16, span)

        progress = QPen(QColor(color), 12)
        progress.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(progress)
        painter.drawArc(rect, 90 * 16, span)

        fonts = resolved_fonts()
        painter.setPen(QColor(COLORS["text"]))
        font = QFont(fonts["font_display"], 29)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(
            rect.adjusted(0, -7, 0, -7),
            Qt.AlignmentFlag.AlignCenter,
            f"{self._percentage}%",
        )

        painter.setPen(QColor(COLORS["text_faint"]))
        small = QFont(fonts["font_mono"], 8)
        small.setBold(True)
        painter.setFont(small)
        painter.drawText(
            rect.adjusted(0, 44, 0, 44),
            Qt.AlignmentFlag.AlignCenter,
            "SCORE",
        )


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
