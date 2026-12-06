"""Small reusable animation helpers for the desktop UI."""

from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation
from PySide6.QtWidgets import QGraphicsOpacityEffect, QWidget


def fade_in(widget: QWidget, duration: int = 200, start: float = 0.0):
    """Fade a widget in, then remove the effect so it paints normally."""
    if widget is None:
        return None
    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(start)
    widget.setGraphicsEffect(effect)

    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(duration)
    animation.setStartValue(start)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)

    def finish():
        # The effect is owned by the widget; dropping it restores normal paint.
        widget.setGraphicsEffect(None)

    animation.finished.connect(finish)
    animation.start()
    return animation
