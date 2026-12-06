"""Soft pastel backdrop used behind the whole window."""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QPainter, QRadialGradient
from PySide6.QtWidgets import QWidget


class AppBackdrop(QWidget):
    """Paints the four-corner glow from the Fetch reference over a deep base."""

    GLOWS = (
        (0.0, 0.0, "#60A5FA", 0.16),
        (1.0, 0.0, "#A78BFA", 0.16),
        (0.0, 1.0, "#F472B6", 0.15),
        (1.0, 1.0, "#2DD4BF", 0.13),
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("appRoot")
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = self.rect()
        painter.fillRect(rect, QColor("#0D1017"))

        radius = max(rect.width(), rect.height()) * 0.78
        for x, y, color_name, alpha in self.GLOWS:
            color = QColor(color_name)
            color.setAlphaF(alpha)
            faded = QColor(color_name)
            faded.setAlphaF(0.0)
            gradient = QRadialGradient(
                QPointF(rect.width() * x, rect.height() * y),
                radius,
            )
            gradient.setColorAt(0.0, color)
            gradient.setColorAt(0.62, faded)
            gradient.setColorAt(1.0, faded)
            painter.fillRect(rect, gradient)
        painter.end()
