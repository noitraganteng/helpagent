"""Interruptible, leak-free Qt motion helpers for the HelpAgent desktop UI."""

from __future__ import annotations

import os
from collections.abc import Iterable

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QObject,
    QParallelAnimationGroup,
    QPoint,
    QPointF,
    QPropertyAnimation,
    QRect,
    QRectF,
    Qt,
    QTimer,
    QVariantAnimation,
)
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QProgressBar,
    QWidget,
)

_animations_enabled = True


def _is_offscreen() -> bool:
    return os.environ.get("QT_QPA_PLATFORM", "").lower() in {"offscreen", "minimal"}


def set_animations_enabled(enabled: bool) -> None:
    global _animations_enabled
    _animations_enabled = bool(enabled)


def animations_active() -> bool:
    """True when smooth UI animations should run (disabled in offscreen tests)."""
    return _animations_enabled and not _is_offscreen()


def _is_alive(obj: QObject | None) -> bool:
    if obj is None:
        return False
    try:
        from shiboken6 import isValid

        return bool(isValid(obj))
    except Exception:  # noqa: BLE001
        return True


def fade_in(
    widget: QWidget | None,
    duration: int = 210,
    start: float = 0.0,
    delay: int = 0,
):
    """Fade a widget in cleanly and drop its graphics effect when complete."""
    if widget is None or not _is_alive(widget):
        return None
    if not animations_active() or duration <= 0:
        if isinstance(widget.graphicsEffect(), QGraphicsOpacityEffect):
            widget.setGraphicsEffect(None)
        return None

    # Stop any previous fade attached to this widget.
    prev = getattr(widget, "_ha_fade_anim", None)
    if prev is not None and _is_alive(prev):
        prev.stop()
        prev.deleteLater()

    effect = QGraphicsOpacityEffect(widget)
    effect.setOpacity(start)
    widget.setGraphicsEffect(effect)

    animation = QPropertyAnimation(effect, b"opacity", widget)
    animation.setDuration(duration)
    animation.setStartValue(start)
    animation.setEndValue(1.0)
    animation.setEasingCurve(QEasingCurve.Type.OutCubic)
    widget._ha_fade_anim = animation  # type: ignore[attr-defined]

    def finish() -> None:
        if _is_alive(widget):
            if widget.graphicsEffect() is effect:
                widget.setGraphicsEffect(None)
            if getattr(widget, "_ha_fade_anim", None) is animation:
                widget._ha_fade_anim = None  # type: ignore[attr-defined]
        if _is_alive(animation):
            animation.deleteLater()

    animation.finished.connect(finish)

    if delay > 0:
        def start_later() -> None:
            if _is_alive(widget) and _is_alive(animation):
                animation.start()

        QTimer.singleShot(delay, start_later)
    else:
        animation.start()
    return animation


def stagger_fade_in(
    widgets: Iterable[QWidget | None],
    *,
    step_ms: int = 38,
    duration: int = 230,
    initial_delay: int = 0,
    start: float = 0.0,
) -> None:
    """Cascade a sequence of sibling widgets into view with staggered fades."""
    items = [w for w in widgets if w is not None and _is_alive(w)]
    if not items:
        return
    if not animations_active():
        for w in items:
            if isinstance(w.graphicsEffect(), QGraphicsOpacityEffect):
                w.setGraphicsEffect(None)
        return
    for index, widget in enumerate(items):
        # Skip widgets that already carry a drop-shadow effect (e.g. hero CTA).
        existing = widget.graphicsEffect()
        if existing is not None and not isinstance(existing, QGraphicsOpacityEffect):
            continue
        fade_in(
            widget,
            duration=duration,
            start=start,
            delay=initial_delay + index * step_ms,
        )


def animate_progress(
    bar: QProgressBar,
    target: int,
    *,
    duration: int = 280,
) -> None:
    """Smoothly animate a QProgressBar from its current value to ``target``."""
    target = max(bar.minimum(), min(bar.maximum(), int(target)))
    if not animations_active() or not bar.isVisible():
        bar.setValue(target)
        return
    prev = getattr(bar, "_ha_prog_anim", None)
    if prev is not None and _is_alive(prev):
        prev.stop()
        prev.deleteLater()
    anim = QPropertyAnimation(bar, b"value", bar)
    anim.setDuration(duration)
    anim.setStartValue(bar.value())
    anim.setEndValue(target)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    bar._ha_prog_anim = anim  # type: ignore[attr-defined]
    anim.finished.connect(anim.deleteLater)
    anim.start()


class _HoverGlowFilter(QObject):
    """Smoothly expands and brightens a widget's drop-shadow glow on hover."""

    def __init__(
        self,
        widget: QWidget,
        effect: QGraphicsDropShadowEffect,
        *,
        color: str,
        base_blur: float,
        hover_blur: float,
        base_alpha: int,
        hover_alpha: int,
    ) -> None:
        super().__init__(widget)
        self._widget = widget
        self._effect = effect
        self._base_color = QColor(color)
        self._base_blur = base_blur
        self._hover_blur = hover_blur
        self._base_alpha = base_alpha
        self._hover_alpha = hover_alpha
        self._progress = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._apply)
        widget.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        widget.installEventFilter(self)

    def _apply(self, value) -> None:
        if not _is_alive(self._effect):
            return
        t = float(value)
        self._progress = t
        blur = self._base_blur + (self._hover_blur - self._base_blur) * t
        alpha = int(self._base_alpha + (self._hover_alpha - self._base_alpha) * t)
        col = QColor(self._base_color)
        col.setAlpha(max(0, min(255, alpha)))
        self._effect.setBlurRadius(blur)
        self._effect.setColor(col)

    def _animate_to(self, target: float, duration: int = 180) -> None:
        if not animations_active():
            self._apply(target)
            return
        self._anim.stop()
        self._anim.setDuration(duration)
        self._anim.setStartValue(self._progress)
        self._anim.setEndValue(target)
        self._anim.start()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt API
        etype = event.type()
        if etype == QEvent.Type.Enter and self._widget.isEnabled():
            self._animate_to(1.0, 170)
        elif etype == QEvent.Type.Leave:
            self._animate_to(0.0, 220)
        elif etype == QEvent.Type.MouseButtonPress and self._widget.isEnabled():
            self._animate_to(0.35, 80)
        elif etype == QEvent.Type.MouseButtonRelease and self._widget.isEnabled():
            inside = self._widget.rect().contains(event.position().toPoint())
            self._animate_to(1.0 if inside else 0.0, 150)
        return False


def install_hover_glow(
    widget: QWidget,
    *,
    color: str = "#3B82F6",
    base_blur: float = 18.0,
    hover_blur: float = 34.0,
    base_alpha: int = 76,
    hover_alpha: int = 152,
    y_offset: float = 2.0,
) -> QGraphicsDropShadowEffect:
    """Attach an electric-blue drop shadow that smoothly blooms on hover."""
    effect = QGraphicsDropShadowEffect(widget)
    qcol = QColor(color)
    qcol.setAlpha(base_alpha)
    effect.setColor(qcol)
    effect.setBlurRadius(base_blur)
    effect.setOffset(0.0, y_offset)
    widget.setGraphicsEffect(effect)
    filt = _HoverGlowFilter(
        widget,
        effect,
        color=color,
        base_blur=base_blur,
        hover_blur=hover_blur,
        base_alpha=base_alpha,
        hover_alpha=hover_alpha,
    )
    widget._ha_glow_filter = filt  # type: ignore[attr-defined]
    return effect


class _CardRimOverlay(QWidget):
    """Lightweight transparent rim painted over a hovered card (zero reflow)."""

    def __init__(self, target: QWidget, *, color: str = "#3B82F6", radius: float = 14.0) -> None:
        super().__init__(target)
        self._target = target
        self._color = QColor(color)
        self._radius = radius
        self._level = 0.0
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setGeometry(target.rect())
        self.hide()

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(190)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._on_tick)
        self._anim.finished.connect(self._on_done)

        target.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        target.installEventFilter(self)

    def _on_tick(self, value) -> None:
        self._level = float(value)
        if self._level > 0.01:
            if not self.isVisible():
                self.setGeometry(self._target.rect())
                self.show()
                self.raise_()
            self.update()

    def _on_done(self) -> None:
        if self._level <= 0.01:
            self.hide()

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 - Qt API
        etype = event.type()
        if etype == QEvent.Type.Resize:
            self.setGeometry(self._target.rect())
        elif etype == QEvent.Type.Enter and animations_active():
            self._anim.stop()
            self._anim.setDuration(160)
            self._anim.setStartValue(self._level)
            self._anim.setEndValue(1.0)
            self._anim.start()
        elif etype == QEvent.Type.Leave:
            if animations_active():
                self._anim.stop()
                self._anim.setDuration(220)
                self._anim.setStartValue(self._level)
                self._anim.setEndValue(0.0)
                self._anim.start()
            else:
                self._level = 0.0
                self.hide()
        return False

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._level <= 0.01:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.8, 0.8, -0.8, -0.8)

        # Subtle top cyan-to-blue highlight sheen + soft electric border.
        tint = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        tint.setColorAt(0.0, QColor(59, 130, 246, int(24 * self._level)))
        tint.setColorAt(0.45, QColor(56, 207, 255, int(7 * self._level)))
        tint.setColorAt(1.0, QColor(59, 130, 246, 0))
        painter.setBrush(tint)

        rim = QColor(self._color)
        rim.setAlpha(int(138 * self._level))
        painter.setPen(QPen(rim, 1.3))
        painter.drawRoundedRect(rect, self._radius, self._radius)

        # Crisp glowing specular line along the top edge.
        sheen_grad = QLinearGradient(rect.left() + 18, rect.top(), rect.right() - 18, rect.top())
        sheen_grad.setColorAt(0.0, QColor(56, 207, 255, 0))
        sheen_grad.setColorAt(0.5, QColor(56, 207, 255, int(175 * self._level)))
        sheen_grad.setColorAt(1.0, QColor(56, 207, 255, 0))
        painter.setPen(QPen(sheen_grad, 1.4))
        painter.drawLine(
            QPointF(rect.left() + 18, rect.top() + 0.6),
            QPointF(rect.right() - 18, rect.top() + 0.6),
        )
        painter.end()


def install_card_hover(
    widget: QWidget,
    *,
    color: str = "#3B82F6",
    radius: float = 14.0,
) -> None:
    """Add a smooth, zero-reflow electric-blue hover rim & top cyan sheen."""
    overlay = _CardRimOverlay(widget, color=color, radius=radius)
    widget._ha_card_rim = overlay  # type: ignore[attr-defined]


class SlidingNavIndicator(QWidget):
    """Animated glowing pill that smoothly glides behind the active navbar tab."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._anim = QPropertyAnimation(self, b"geometry", self)
        self._anim.setDuration(250)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._initialized = False
        self.hide()

    def move_to(self, target: QWidget | None, *, animate: bool = True) -> None:
        if target is None:
            self.hide()
            return
        parent = self.parentWidget()
        if parent is not None and parent.layout() is not None:
            parent.layout().activate()
        if target.width() <= 0 or target.height() <= 0:
            self.hide()
            return
        goal = target.geometry()
        self.lower()
        if not self._initialized or not animate or not animations_active():
            self._anim.stop()
            self.setGeometry(goal)
            self.show()
            self._initialized = True
            return
        if self.geometry() == goal and self.isVisible():
            return
        self.show()
        self._anim.stop()
        self._anim.setStartValue(self.geometry())
        self._anim.setEndValue(goal)
        self._anim.start()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.6, 0.6, -0.6, -0.6)

        bg = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        bg.setColorAt(0.0, QColor(59, 130, 246, 52))
        bg.setColorAt(1.0, QColor(37, 112, 235, 32))
        painter.setBrush(bg)
        painter.setPen(QPen(QColor(59, 130, 246, 128), 1.0))
        painter.drawRoundedRect(rect, 9.0, 9.0)

        # Subtle glowing cyan bottom underline centered inside the pill.
        bar_w = min(rect.width() * 0.44, 30.0)
        cx = rect.center().x()
        glow = QLinearGradient(cx - bar_w / 2, 0, cx + bar_w / 2, 0)
        glow.setColorAt(0.0, QColor(56, 207, 255, 0))
        glow.setColorAt(0.5, QColor(56, 207, 255, 220))
        glow.setColorAt(1.0, QColor(56, 207, 255, 0))
        painter.setPen(QPen(glow, 1.8))
        painter.drawLine(
            QPointF(cx - bar_w / 2, rect.bottom() - 0.8),
            QPointF(cx + bar_w / 2, rect.bottom() - 0.8),
        )
        painter.end()


class SnapshotTransition(QWidget):
    """60fps directional slide + crossfade transition over a QStackedWidget.

    Grabs the outgoing view once as a QPixmap and animates a single painted
    composite, completely avoiding nested QGraphicsEffect clashes or reflows.
    """

    def __init__(self, host: QWidget) -> None:
        super().__init__(host)
        self._host = host
        self._old_pix: QPixmap | None = None
        self._new_pix: QPixmap | None = None
        self._progress = 1.0
        self._direction = 1
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.hide()

        self._anim = QVariantAnimation(self)
        self._anim.setDuration(230)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._anim.valueChanged.connect(self._tick)
        self._anim.finished.connect(self.stop)

    def capture_outgoing(self) -> QPixmap | None:
        if not animations_active() or not self._host.isVisible():
            return None
        if self._host.width() <= 0 or self._host.height() <= 0:
            return None
        return self._host.grab()

    def start(self, outgoing: QPixmap | None, *, direction: int = 1) -> None:
        if outgoing is None or outgoing.isNull() or not animations_active():
            self.stop()
            return
        self._anim.stop()
        self._old_pix = outgoing
        self._new_pix = self._host.grab()
        self._direction = 1 if direction >= 0 else -1
        self._progress = 0.0
        self.setGeometry(self._host.rect())
        self.raise_()
        self.show()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()

    def _tick(self, value) -> None:
        self._progress = float(value)
        self.update()

    def stop(self) -> None:
        self._anim.stop()
        self._old_pix = None
        self._new_pix = None
        self.hide()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._old_pix is None or self._new_pix is None:
            return
        painter = QPainter(self)
        t = self._progress
        shift = 22.0 * self._direction

        # Outgoing page gently recedes & fades.
        painter.setOpacity(max(0.0, 1.0 - t * 1.15))
        painter.drawPixmap(QPointF(-shift * 0.45 * t, 0.0), self._old_pix)

        # Incoming page glides subtly into place & fades in.
        painter.setOpacity(max(0.0, min(1.0, t)))
        painter.drawPixmap(QPointF(shift * (1.0 - t), 0.0), self._new_pix)
        painter.end()


def animate_slide_fade(
    widget: QWidget,
    *,
    target_pos: QPoint,
    start_offset: QPoint,
    duration: int = 220,
    start_opacity: float = 0.0,
    end_opacity: float = 1.0,
    curve: QEasingCurve.Type = QEasingCurve.Type.OutCubic,
    on_finished=None,
) -> QParallelAnimationGroup | None:
    """Animate a top-level window's position and windowOpacity together."""
    if not animations_active():
        widget.move(target_pos)
        widget.setWindowOpacity(end_opacity)
        if on_finished is not None:
            on_finished()
        return None
    widget.move(target_pos + start_offset)
    widget.setWindowOpacity(start_opacity)
    group = QParallelAnimationGroup(widget)

    fade = QPropertyAnimation(widget, b"windowOpacity", group)
    fade.setDuration(max(100, int(duration * 0.85)))
    fade.setStartValue(start_opacity)
    fade.setEndValue(end_opacity)
    fade.setEasingCurve(curve)

    slide = QPropertyAnimation(widget, b"pos", group)
    slide.setDuration(duration)
    slide.setStartValue(target_pos + start_offset)
    slide.setEndValue(target_pos)
    slide.setEasingCurve(curve)

    group.addAnimation(fade)
    group.addAnimation(slide)
    if on_finished is not None:
        group.finished.connect(on_finished)
    group.finished.connect(group.deleteLater)
    group.start()
    return group


def animate_drawer_height(
    widget: QWidget,
    *,
    opening: bool,
    target_height: int,
    duration: int = 190,
) -> None:
    """Smoothly expand or collapse a panel's maximumHeight."""
    prev = getattr(widget, "_ha_drawer_anim", None)
    if prev is not None and _is_alive(prev):
        prev.stop()
        prev.deleteLater()

    if not animations_active():
        widget.setMaximumHeight(16777215 if opening else 0)
        widget.setVisible(opening)
        return

    if opening:
        widget.setMaximumHeight(0)
        widget.setVisible(True)
        start_h, end_h = 0, max(1, target_height)
    else:
        start_h = max(0, widget.height())
        end_h = 0

    anim = QPropertyAnimation(widget, b"maximumHeight", widget)
    anim.setDuration(duration)
    anim.setStartValue(start_h)
    anim.setEndValue(end_h)
    anim.setEasingCurve(
        QEasingCurve.Type.OutCubic if opening else QEasingCurve.Type.InCubic
    )
    widget._ha_drawer_anim = anim  # type: ignore[attr-defined]

    def done() -> None:
        if _is_alive(widget):
            if opening:
                widget.setMaximumHeight(16777215)
            else:
                widget.setVisible(False)
                widget.setMaximumHeight(16777215)
        if _is_alive(anim):
            anim.deleteLater()

    anim.finished.connect(done)
    anim.start()


def animate_panel_width(
    widget: QWidget,
    *,
    opening: bool,
    expanded_width: int,
    duration: int = 190,
) -> None:
    """Smoothly slide a side rail open or closed via maximumWidth."""
    prev = getattr(widget, "_ha_width_anim", None)
    if prev is not None and _is_alive(prev):
        prev.stop()
        prev.deleteLater()

    if not animations_active():
        widget.setFixedWidth(expanded_width)
        widget.setVisible(opening)
        return

    widget.setMinimumWidth(0)
    if opening:
        widget.setMaximumWidth(0)
        widget.setVisible(True)
        start_w, end_w = 0, expanded_width
    else:
        start_w, end_w = widget.width(), 0

    anim = QPropertyAnimation(widget, b"maximumWidth", widget)
    anim.setDuration(duration)
    anim.setStartValue(start_w)
    anim.setEndValue(end_w)
    anim.setEasingCurve(
        QEasingCurve.Type.OutCubic if opening else QEasingCurve.Type.InCubic
    )
    widget._ha_width_anim = anim  # type: ignore[attr-defined]

    def done() -> None:
        if _is_alive(widget):
            if opening:
                widget.setFixedWidth(expanded_width)
            else:
                widget.setVisible(False)
                widget.setFixedWidth(expanded_width)
        if _is_alive(anim):
            anim.deleteLater()

    anim.finished.connect(done)
    anim.start()


def animate_geometry(
    widget: QWidget,
    *,
    start: QRect,
    end: QRect,
    duration: int = 210,
    on_finished=None,
) -> QPropertyAnimation | None:
    """Smoothly morph a floating window's geometry (used by overlay <-> pill)."""
    if not animations_active():
        widget.setGeometry(end)
        if on_finished is not None:
            on_finished()
        return None
    anim = QPropertyAnimation(widget, b"geometry", widget)
    anim.setDuration(duration)
    anim.setStartValue(start)
    anim.setEndValue(end)
    anim.setEasingCurve(QEasingCurve.Type.OutCubic)
    if on_finished is not None:
        anim.finished.connect(on_finished)
    anim.finished.connect(anim.deleteLater)
    anim.start()
    return anim
