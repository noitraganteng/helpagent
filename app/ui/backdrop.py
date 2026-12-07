"""Cached obsidian backdrop with subtle ambient breathing electric-blue glow."""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRect, Qt, QTimer
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from app.ui.animations import animations_active


class AppBackdrop(QWidget):
    """HiDPI-cached obsidian canvas + ultra-lightweight breathing top aurora strip."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("appRoot")
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, True)
        self._cache: QPixmap | None = None
        self._cache_key: tuple[int, int, float] | None = None
        self._phase = 0.0

        # Repaints only a narrow 4px top shimmer strip (~20fps) -> negligible CPU.
        self._timer = QTimer(self)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self._tick)

    def sync_animation_state(self) -> None:
        if self.isVisible() and animations_active():
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
            self.update(QRect(0, 60, self.width(), 4))

    def showEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().showEvent(event)
        self.sync_animation_state()

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().hideEvent(event)
        self._timer.stop()

    def _tick(self) -> None:
        if not animations_active() or self.window().isMinimized():
            return
        self._phase = (self._phase + 0.045) % (math.pi * 2)
        # Dirty-rect repaint ONLY for the subtle 3px horizon line under the navbar.
        self.update(QRect(0, 59, self.width(), 5))

    def _ensure_cache(self) -> QPixmap:
        w = max(1, self.width())
        h = max(1, self.height())
        dpr = float(self.devicePixelRatioF() or 1.0)
        key = (w, h, round(dpr, 2))
        if self._cache is not None and self._cache_key == key:
            return self._cache

        pix = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
        pix.setDevicePixelRatio(dpr)
        painter = QPainter(pix)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRect(0, 0, w, h)

        # Deep obsidian-navy base (#06080F).
        painter.fillRect(rect, QColor("#06080F"))

        # Top-center radial electric-blue glow matching ScreenHelp hero lighting.
        top_radius = max(w, h) * 0.72
        top_glow = QRadialGradient(QPointF(w * 0.50, h * -0.06), top_radius)
        top_glow.setColorAt(0.0, QColor(59, 130, 246, 44))
        top_glow.setColorAt(0.38, QColor(59, 130, 246, 17))
        top_glow.setColorAt(0.72, QColor(59, 130, 246, 0))
        top_glow.setColorAt(1.0, QColor(59, 130, 246, 0))
        painter.fillRect(rect, top_glow)

        # Subtle secondary cyan highlight on the upper right for depth.
        cyan_radius = max(w, h) * 0.45
        cyan_glow = QRadialGradient(QPointF(w * 0.86, h * 0.14), cyan_radius)
        cyan_glow.setColorAt(0.0, QColor(56, 207, 255, 17))
        cyan_glow.setColorAt(0.60, QColor(56, 207, 255, 0))
        cyan_glow.setColorAt(1.0, QColor(56, 207, 255, 0))
        painter.fillRect(rect, cyan_glow)

        # Ultra-faint architectural grid lines near the top hemisphere.
        step = 44
        grid_limit = min(h, 440)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        for y in range(60, grid_limit, step):
            fade = max(0.0, 1.0 - (y - 60) / max(1, grid_limit - 60))
            alpha = int(9 * fade)
            if alpha <= 0:
                continue
            painter.setPen(QPen(QColor(140, 165, 225, alpha), 1))
            painter.drawLine(0, y, w, y)
        painter.setPen(QPen(QColor(140, 165, 225, 5), 1))
        for x in range(0, w, step):
            painter.drawLine(x, 60, x, grid_limit)

        painter.end()
        self._cache = pix
        self._cache_key = key
        return pix

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        cache = self._ensure_cache()
        painter.drawPixmap(0, 0, cache)

        # Animated subtle aurora beam gliding across the top-bar bottom seam.
        if animations_active() and self.width() > 80:
            w = float(self.width())
            cx = w * (0.5 + 0.34 * math.sin(self._phase))
            span = min(440.0, w * 0.42)
            breath = 0.55 + 0.45 * math.cos(self._phase * 1.5)
            beam = QLinearGradient(cx - span / 2, 60, cx + span / 2, 60)
            beam.setColorAt(0.0, QColor(59, 130, 246, 0))
            beam.setColorAt(0.35, QColor(59, 130, 246, int(72 * breath)))
            beam.setColorAt(0.50, QColor(56, 207, 255, int(135 * breath)))
            beam.setColorAt(0.65, QColor(59, 130, 246, int(72 * breath)))
            beam.setColorAt(1.0, QColor(59, 130, 246, 0))
            painter.setPen(QPen(beam, 1.5))
            painter.drawLine(QPointF(cx - span / 2, 60.5), QPointF(cx + span / 2, 60.5))
        painter.end()
