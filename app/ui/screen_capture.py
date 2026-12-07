"""Screen capture helpers: instant full-screen, region selector, cyan scan beam."""

from __future__ import annotations

import base64
import os

from PySide6.QtCore import (
    QBuffer,
    QEasingCurve,
    QIODevice,
    QPoint,
    QRect,
    QRectF,
    Qt,
    QVariantAnimation,
)
from PySide6.QtGui import (
    QColor,
    QCursor,
    QFont,
    QGuiApplication,
    QLinearGradient,
    QPainter,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import QDialog, QWidget

from app.core.window_privacy import apply_window_privacy
from app.ui.theme import COLORS, resolved_fonts


def _active_screen():
    return QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()


def _is_offscreen() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").lower() in {"offscreen", "minimal"}


class ScanBeamOverlay(QWidget):
    """Brief, click-through cyan gradient beam sweeping top-to-bottom on scan."""

    BEAM_HEIGHT = 76

    def __init__(self, geometry: QRect, *, private: bool = True, parent=None) -> None:
        super().__init__(parent)
        self._progress = 0.0
        self._private = private
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setGeometry(geometry)

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(520)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._anim.valueChanged.connect(self._on_tick)
        self._anim.finished.connect(self.close)

    def start(self) -> None:
        self.show()
        self.raise_()
        if self._private:
            apply_window_privacy(self, True)
        self._anim.start()

    def _on_tick(self, value) -> None:
        self._progress = float(value)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        w, h = self.width(), self.height()
        if w <= 0 or h <= 0:
            return

        # Fade subtly in/out at top and bottom edges.
        edge_alpha = 1.0
        if self._progress < 0.12:
            edge_alpha = self._progress / 0.12
        elif self._progress > 0.85:
            edge_alpha = max(0.0, (1.0 - self._progress) / 0.15)

        beam_bottom = self._progress * (h + self.BEAM_HEIGHT)
        beam_top = beam_bottom - self.BEAM_HEIGHT

        gradient = QLinearGradient(0, beam_top, 0, beam_bottom)
        gradient.setColorAt(0.0, QColor(59, 130, 246, 0))
        gradient.setColorAt(0.55, QColor(59, 130, 246, int(36 * edge_alpha)))
        gradient.setColorAt(0.92, QColor(56, 207, 255, int(72 * edge_alpha)))
        gradient.setColorAt(1.0, QColor(56, 207, 255, int(115 * edge_alpha)))
        painter.fillRect(QRectF(0, beam_top, w, self.BEAM_HEIGHT), gradient)

        # Crisp 2px #38CFFF leading edge matching ScreenHelp hero scan beam.
        if 0 <= beam_bottom <= h:
            pen = QPen(QColor(56, 207, 255, int(235 * edge_alpha)), 2)
            painter.setPen(pen)
            painter.drawLine(0, int(beam_bottom), w, int(beam_bottom))

        # Faint electric-blue perimeter flash.
        border_pen = QPen(QColor(59, 130, 246, int(88 * edge_alpha)), 2)
        painter.setPen(border_pen)
        painter.drawRect(1, 1, w - 2, h - 2)
        painter.end()


_active_beams: list[ScanBeamOverlay] = []


def play_scan_beam(geometry: QRect | None = None, *, private: bool = True) -> None:
    """Launch a non-blocking cyan scan beam across the active monitor."""
    if _is_offscreen():
        return
    if geometry is None:
        screen = _active_screen()
        if screen is None:
            return
        geometry = screen.geometry()
    beam = ScanBeamOverlay(geometry, private=private)
    _active_beams.append(beam)
    beam.destroyed.connect(lambda: _active_beams.remove(beam) if beam in _active_beams else None)
    beam.start()


class ScreenCaptureDialog(QDialog):
    """Full-screen overlay: drag a rectangle to crop the screenshot."""

    def __init__(self, screenshot: QPixmap, parent=None, *, private: bool = True):
        super().__init__(parent)
        self._private = private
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
        self._origin: QPoint | None = None
        self._selection = QRect()
        self._dragging = False
        self.result_pixmap: QPixmap | None = None

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        self.raise_()
        if self._private:
            apply_window_privacy(self, True)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.drawPixmap(self.rect(), self._shot)
        # Deep ScreenHelp obsidian scrim.
        painter.fillRect(self.rect(), QColor(6, 8, 15, 148))

        if self._selection.width() > 2 and self._selection.height() > 2:
            source = self._source_rect(self._selection)
            painter.drawPixmap(self._selection, self._shot, source)

            # Soft outer electric-blue glow ring.
            glow_pen = QPen(QColor(59, 130, 246, 95), 5)
            painter.setPen(glow_pen)
            painter.drawRect(self._selection.adjusted(-1, -1, 1, 1))

            # Crisp selection outline.
            pen = QPen(QColor(COLORS["accent"]), 1.8)
            painter.setPen(pen)
            painter.drawRect(self._selection.adjusted(0, 0, -1, -1))

            # Cyan L-shaped viewfinder corner brackets.
            self._draw_corners(painter, self._selection)
            self._draw_size(painter)

        self._draw_hint(painter)
        painter.end()

    @staticmethod
    def _draw_corners(painter: QPainter, rect: QRect) -> None:
        arm = min(14, max(6, min(rect.width(), rect.height()) // 3))
        pen = QPen(QColor(COLORS["cyan"]), 2.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        left, top, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
        painter.drawLine(left, top, left + arm, top)
        painter.drawLine(left, top, left, top + arm)
        painter.drawLine(right, top, right - arm, top)
        painter.drawLine(right, top, right, top + arm)
        painter.drawLine(left, bottom, left + arm, bottom)
        painter.drawLine(left, bottom, left, bottom - arm)
        painter.drawLine(right, bottom, right - arm, bottom)
        painter.drawLine(right, bottom, right, bottom - arm)

    def _draw_hint(self, painter: QPainter) -> None:
        fonts = resolved_fonts()
        text = "Drag to select screen region  ·  Esc or Right-click to cancel"
        font = QFont(fonts["font_ui"], 10)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(text) + 46
        rect = QRect((self.width() - width) // 2, 28, width, 40)

        painter.setPen(QPen(QColor(59, 130, 246, 118), 1.2))
        painter.setBrush(QColor(14, 19, 31, 236))
        painter.drawRoundedRect(rect, 20, 20)

        # Glowing cyan indicator dot inside hint pill.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(COLORS["cyan"]))
        painter.drawEllipse(rect.left() + 16, rect.center().y() - 3, 7, 7)

        painter.setPen(QColor(COLORS["text"]))
        painter.drawText(rect.adjusted(14, 0, 0, 0), Qt.AlignmentFlag.AlignCenter, text)

    def _draw_size(self, painter: QPainter) -> None:
        fonts = resolved_fonts()
        selection = self._selection
        source = self._source_rect(selection)
        text = f"{source.width()}×{source.height()}"
        font = QFont(fonts["font_mono"], 9)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(text) + 18
        top = selection.bottom() + 9
        if top + 24 > self.height():
            top = selection.top() - 31
        rect = QRect(selection.left(), max(8, top), width, 24)
        painter.setPen(QPen(QColor(140, 165, 225, 62), 1))
        painter.setBrush(QColor(14, 19, 31, 234))
        painter.drawRoundedRect(rect, 6, 6)
        painter.setPen(QColor(COLORS["accent_text"]))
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


def capture_full_screen(*, show_beam: bool = True, private: bool = True) -> tuple[QPixmap | None, str]:
    """Capture the entire monitor under the cursor immediately (zero clicks)."""
    screen = _active_screen()
    if screen is None:
        return None, "No screen is available to capture."
    screenshot = screen.grabWindow(0)
    if screenshot.isNull():
        return None, "The screen could not be captured. Check your display settings."
    if show_beam:
        play_scan_beam(screen.geometry(), private=private)
    return screenshot, ""


def capture_screen_region(parent=None, *, private: bool = True) -> tuple[QPixmap | None, str]:
    """Capture the screen under the cursor after the user selects a region."""
    screen = _active_screen()
    if screen is None:
        return None, "No screen is available to capture."
    screenshot = screen.grabWindow(0)
    if screenshot.isNull():
        return None, "The screen could not be captured. Check your display settings."

    dialog = ScreenCaptureDialog(screenshot, parent, private=private)
    dialog.setGeometry(screen.geometry())
    if dialog.exec() == QDialog.DialogCode.Accepted and dialog.result_pixmap is not None:
        return dialog.result_pixmap, ""
    return None, ""


def pixmap_to_jpeg_data_url(
    pixmap: QPixmap,
    *,
    max_side: int = 1600,
    quality: int = 84,
) -> str:
    """Resize and JPEG-encode a QPixmap into an OpenAI-compatible data URL."""
    if pixmap.isNull():
        return ""
    scaled = pixmap
    if max(pixmap.width(), pixmap.height()) > max_side:
        scaled = pixmap.scaled(
            max_side,
            max_side,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    ok = scaled.save(buf, "JPEG", quality)
    raw = bytes(buf.data())
    buf.close()
    if not ok or not raw:
        return ""
    encoded = base64.b64encode(raw).decode("ascii")
    return f"data:image/jpeg;base64,{encoded}"
