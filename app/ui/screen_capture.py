"""Full-screen region selection used by the screen reader overlay."""

from __future__ import annotations

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QGuiApplication,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QDialog

from app.ui.theme import COLORS


class ScreenCaptureDialog(QDialog):
    """Full-screen overlay: drag a rectangle to crop the screenshot."""

    def __init__(self, screenshot: QPixmap, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setWindowTitle("Select a screen region")
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self._shot = screenshot
        self._origin = None
        self._selection = QRect()
        self._dragging = False
        self.result_pixmap: QPixmap | None = None

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        self.raise_()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.drawPixmap(self.rect(), self._shot)
        painter.fillRect(self.rect(), QColor(8, 10, 20, 130))

        if self._selection.width() > 2 and self._selection.height() > 2:
            source = self._source_rect(self._selection)
            painter.drawPixmap(self._selection, self._shot, source)
            pen = QPen(QColor(COLORS["accent"]), 2)
            painter.setPen(pen)
            painter.drawRect(self._selection.adjusted(1, 1, -1, -1))
            self._draw_size(painter)

        self._draw_hint(painter)

    def _draw_hint(self, painter: QPainter) -> None:
        text = "Drag to select a question  ·  Right-click to cancel"
        font = QFont("Segoe UI", 11)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(text) + 36
        rect = QRect((self.width() - width) // 2, 30, width, 38)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(16, 20, 38, 228))
        painter.drawRoundedRect(rect, 10, 10)
        painter.setPen(QColor("#FFFFFF"))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def _draw_size(self, painter: QPainter) -> None:
        selection = self._selection
        text = f"{selection.width()} × {selection.height()}"
        painter.setFont(QFont("Segoe UI", 9))
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(text) + 16
        top = selection.bottom() + 8
        if top + 24 > self.height():
            top = selection.top() - 30
        rect = QRect(selection.left(), top, width, 22)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(16, 20, 38, 220))
        painter.drawRoundedRect(rect, 5, 5)
        painter.setPen(QColor("#E6E9F5"))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, text)

    def _source_rect(self, target: QRect) -> QRect:
        scale_x = self._shot.width() / max(1, self.width())
        scale_y = self._shot.height() / max(1, self.height())
        return QRect(
            round(target.x() * scale_x),
            round(target.y() * scale_y),
            max(1, round(target.width() * scale_x)),
            max(1, round(target.height() * scale_y)),
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.RightButton:
            self.reject()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._origin = event.position().toPoint()
            self._selection = QRect(self._origin, self._origin)
            self._dragging = True
            self.update()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._dragging and self._origin is not None:
            self._selection = QRect(
                self._origin, event.position().toPoint()
            ).normalized()
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() != Qt.MouseButton.LeftButton or not self._dragging:
            return
        self._dragging = False
        if self._origin is None:
            return
        self._selection = QRect(
            self._origin, event.position().toPoint()
        ).normalized()
        if self._selection.width() < 12 or self._selection.height() < 12:
            self._selection = QRect()
            self.update()
            return

        source = self._source_rect(self._selection)
        if source.width() < 2 or source.height() < 2:
            self.reject()
            return
        self.result_pixmap = self._shot.copy(source)
        self.accept()

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)


def capture_screen_region(parent=None) -> tuple[QPixmap | None, str]:
    """Capture the screen under the cursor after the user selects a region."""
    screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
    if screen is None:
        return None, "No screen is available to capture."
    screenshot = screen.grabWindow(0)
    if screenshot.isNull():
        return None, "The screen could not be captured. Check your display settings."

    dialog = ScreenCaptureDialog(screenshot, parent)
    dialog.setGeometry(screen.geometry())
    if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result_pixmap is not None:
        return dialog.result_pixmap, ""
    return None, ""
