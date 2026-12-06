"""Persistent always-on-top screen reader overlay with the answer."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QGuiApplication,
    QImage,
    QPainter,
    QPen,
    QPixmap,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.core.screen_reader import OcrResult, detect_question, recognize_array
from app.ui.chat_widgets import MARKDOWN_CSS
from app.ui.screen_capture import capture_screen_region
from app.ui.theme import COLORS, app_icon
from app.workers.task import Task


class _ResizeGrip(QWidget):
    """Small painted corner grip that resizes the overlay."""

    def __init__(self, target: QWidget):
        super().__init__(target)
        self._target = target
        self._start = None
        self._start_size = None
        self.setFixedSize(20, 20)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.setToolTip("Drag to resize")

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton:
            self._start = event.globalPosition().toPoint()
            self._start_size = self._target.size()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._start is None or self._start_size is None:
            return
        delta = event.globalPosition().toPoint() - self._start
        width = max(
            self._target.minimumWidth(), self._start_size.width() + delta.x()
        )
        height = max(
            self._target.minimumHeight(), self._start_size.height() + delta.y()
        )
        self._target.resize(width, height)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._start = None
        self._start_size = None

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor(COLORS["text_faint"]), 1.5)
        painter.setPen(pen)
        width, height = self.width(), self.height()
        for offset in (5, 11, 17):
            painter.drawLine(
                width - offset, height - 3, width - 3, height - offset
            )


class ScreenReaderOverlay(QWidget):
    """Floating reader that stays on top, shows the answer, and can be resized."""

    send_text = Signal(str)
    stop_requested = Signal()

    EXPANDED_SIZE = QSize(620, 720)
    COLLAPSED_SIZE = QSize(380, 46)
    MIN_SIZE = QSize(460, 420)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setObjectName("screenOverlay")
        self.setWindowTitle("Screen reader")
        self.setWindowIcon(app_icon())
        self.setMinimumSize(self.MIN_SIZE)
        self.resize(self.EXPANDED_SIZE)

        self._task: Task | None = None
        self._busy = False
        self._answering = False
        self._detected = ""
        self._full = ""
        self._answer_text = ""
        self._preview_pixmap: QPixmap | None = None
        self._collapsed = False
        self._positioned = False
        self._drag_offset = None
        self._expanded_size = QSize(self.EXPANDED_SIZE)
        self._show_animation = None
        self._focus_transition = False

        self._answer_timer = QTimer(self)
        self._answer_timer.setSingleShot(True)
        self._answer_timer.setInterval(60)
        self._answer_timer.timeout.connect(self._flush_answer)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.header = QFrame()
        self.header.setObjectName("overlayHeader")
        self.header.setFixedHeight(46)
        header = QHBoxLayout(self.header)
        header.setContentsMargins(14, 7, 8, 7)
        header.setSpacing(6)

        dot = QLabel("●")
        dot.setObjectName("overlayDot")
        dot.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        header.addWidget(dot)

        title = QLabel("Screen reader")
        title.setObjectName("overlayTitle")
        title.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        header.addWidget(title)
        header.addStretch(1)

        self.capture_button = QPushButton("Capture")
        self.capture_button.setObjectName("overlayCapture")
        self.capture_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.capture_button.clicked.connect(self.capture)
        header.addWidget(self.capture_button)

        self.min_button = QPushButton("—")
        self.min_button.setObjectName("overlayButton")
        self.min_button.setFixedSize(26, 26)
        self.min_button.setToolTip("Minimize")
        self.min_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.min_button.clicked.connect(self._toggle_collapsed)
        header.addWidget(self.min_button)

        self.close_button = QPushButton("×")
        self.close_button.setObjectName("overlayButton")
        self.close_button.setFixedSize(26, 26)
        self.close_button.setToolTip("Hide the screen reader")
        self.close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.close_button.clicked.connect(self.hide)
        header.addWidget(self.close_button)
        outer.addWidget(self.header)

        self.body = QWidget()
        body = QVBoxLayout(self.body)
        body.setContentsMargins(14, 12, 14, 12)
        body.setSpacing(0)

        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setHandleWidth(8)

        question_panel = QWidget()
        question = QVBoxLayout(question_panel)
        question.setContentsMargins(0, 0, 0, 0)
        question.setSpacing(8)

        self.preview = QLabel("No capture yet")
        self.preview.setObjectName("overlayPreview")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumHeight(80)
        self.preview.setMaximumHeight(140)
        question.addWidget(self.preview)

        self.editor = QPlainTextEdit()
        self.editor.setObjectName("overlayEditor")
        self.editor.setReadOnly(True)
        self.editor.setPlaceholderText(
            "The recognized question appears here. Press Edit text to make changes."
        )
        self.editor.setMinimumHeight(96)
        self.editor.textChanged.connect(self._update_buttons)
        question.addWidget(self.editor, 1)

        self.all_check = QCheckBox("Use all recognized text")
        self.all_check.setEnabled(False)
        self.all_check.toggled.connect(self._toggle_full_text)
        question.addWidget(self.all_check)

        self.status = QLabel("Press Capture and drag over a question.")
        self.status.setObjectName("overlayStatus")
        self.status.setWordWrap(True)
        question.addWidget(self.status)

        actions = QHBoxLayout()
        actions.setSpacing(8)
        self.copy_button = QPushButton("Copy")
        self.copy_button.setObjectName("quietButton")
        self.copy_button.setEnabled(False)
        self.copy_button.clicked.connect(self._copy)
        actions.addWidget(self.copy_button)
        self.edit_button = QPushButton("Edit text")
        self.edit_button.setObjectName("quietButton")
        self.edit_button.setToolTip(
            "Take keyboard focus to correct the recognized text. "
            "This switches focus away from the game."
        )
        self.edit_button.clicked.connect(self._begin_edit)
        actions.addWidget(self.edit_button)
        actions.addStretch(1)
        self.send_button = QPushButton("Send to chat")
        self.send_button.setObjectName("primaryButton")
        self.send_button.setEnabled(False)
        self.send_button.clicked.connect(self._send)
        actions.addWidget(self.send_button)
        question.addLayout(actions)
        self.splitter.addWidget(question_panel)

        answer_panel = QWidget()
        answer_layout = QVBoxLayout(answer_panel)
        answer_layout.setContentsMargins(0, 0, 0, 0)
        answer_layout.setSpacing(6)

        answer_header = QHBoxLayout()
        answer_header.setSpacing(6)
        answer_title = QLabel("Answer")
        answer_title.setObjectName("overlayAnswerTitle")
        answer_header.addWidget(answer_title)
        answer_header.addStretch(1)
        self.stop_button = QPushButton("Stop")
        self.stop_button.setObjectName("overlayStop")
        self.stop_button.setVisible(False)
        self.stop_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.stop_button.clicked.connect(self.stop_requested.emit)
        answer_header.addWidget(self.stop_button)
        self.answer_copy = QPushButton("Copy")
        self.answer_copy.setObjectName("quietButton")
        self.answer_copy.setEnabled(False)
        self.answer_copy.clicked.connect(self._copy_answer)
        answer_header.addWidget(self.answer_copy)
        answer_layout.addLayout(answer_header)

        self.answer = QTextBrowser()
        self.answer.setObjectName("overlayAnswer")
        self.answer.setOpenExternalLinks(True)
        self.answer.setPlaceholderText("The assistant's answer appears here.")
        self.answer.setMinimumHeight(100)
        answer_layout.addWidget(self.answer, 1)
        self.splitter.addWidget(answer_panel)

        self.splitter.setSizes([420, 240])
        body.addWidget(self.splitter, 1)
        outer.addWidget(self.body, 1)

        self.size_grip = _ResizeGrip(self)
        self.size_grip.raise_()

        self._update_buttons()

    # --------------------------------------------------------------- showing

    def show_overlay(self) -> None:
        if self._collapsed:
            self._expand()
        if not self._positioned:
            self._place_default()
        was_visible = self.isVisible()
        self.show()
        self.raise_()
        if not was_visible:
            self.setWindowOpacity(0.0)
            animation = QPropertyAnimation(self, b"windowOpacity", self)
            animation.setDuration(220)
            animation.setStartValue(0.0)
            animation.setEndValue(1.0)
            animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._show_animation = animation
            animation.start()

    def _place_default(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            area = screen.availableGeometry()
            self.move(area.right() - self.width() - 40, area.top() + 60)
        self._positioned = True

    # -------------------------------------------------------------- capture

    def capture(self) -> None:
        if self._busy or self._answering:
            return
        if self._collapsed:
            self._expand()

        self.hide()
        QApplication.processEvents()
        try:
            pixmap, error = capture_screen_region()
        finally:
            self.show()
            self.raise_()

        if error:
            self._set_status(error, "error")
            return
        if pixmap is None:
            return

        self._preview_pixmap = pixmap
        self._set_preview(pixmap)
        self._start_ocr(pixmap)

    @staticmethod
    def _run_ocr(image) -> OcrResult:
        return recognize_array(image)

    def _start_ocr(self, pixmap: QPixmap) -> None:
        image = pixmap.toImage().convertToFormat(QImage.Format.Format_RGB888)
        width, height = image.width(), image.height()
        if width <= 0 or height <= 0:
            self._set_status("The screen image could not be prepared for reading.", "error")
            return
        stride = image.bytesPerLine()
        raw = np.frombuffer(image.constBits(), dtype=np.uint8, count=stride * height)
        rgb = raw.reshape(height, stride)[:, : width * 3].reshape(height, width, 3)
        bgr = np.ascontiguousarray(rgb[:, :, ::-1])

        self._set_busy(True)
        self._set_status("Reading the screen…", "muted")
        self._task = Task(lambda: self._run_ocr(bgr), self)
        self._task.succeeded.connect(self._on_ocr_ready)
        self._task.failed.connect(self._on_ocr_failed)
        self._task.finished.connect(self._on_ocr_finished)
        self._task.start()

    def _on_ocr_ready(self, result: OcrResult) -> None:
        self._set_busy(False)
        detected = detect_question(result.text)
        self._apply_result(
            self._preview_pixmap,
            detected,
            result.text,
            result.lines,
            result.confidence,
        )
        if self.editor.toPlainText().strip():
            self._send()

    def _on_ocr_failed(self, message: str) -> None:
        self._set_status(message, "error")

    def _on_ocr_finished(self) -> None:
        self._set_busy(False)
        if self._task is not None:
            self._task.deleteLater()
            self._task = None

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.capture_button.setEnabled(not busy and not self._answering)
        self.capture_button.setText("Reading…" if busy else "Capture")
        self._update_buttons()

    def notify(self, message: str, tone: str = "info") -> None:
        self._set_status(message, tone)

    # ------------------------------------------------------------- results

    def _apply_result(
        self,
        preview: QPixmap | None,
        detected: str,
        full_text: str,
        lines: int,
        confidence: float,
    ) -> None:
        self._detected = (detected or "").strip()
        self._full = (full_text or "").strip()
        if preview is not None:
            self._set_preview(preview)

        self.all_check.blockSignals(True)
        self.all_check.setChecked(bool(self._full) and not self._detected)
        self.all_check.setEnabled(
            bool(self._detected and self._full and self._detected != self._full)
        )
        self.all_check.blockSignals(False)

        self.editor.setPlainText(self._detected or self._full)
        self._update_buttons()

        if not self._full:
            self._set_status(
                "No text was recognized. Try a larger, clearer selection.", "error"
            )
            return
        detail = f"{lines} line{'s' if lines != 1 else ''} recognized"
        if confidence:
            detail += f" · {confidence:.0%} confidence"
        self._set_status(detail, "ok")

    def _set_preview(self, pixmap: QPixmap) -> None:
        scaled = pixmap.scaled(
            560,
            100,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.preview.setPixmap(scaled)
        self.preview.setMinimumHeight(max(80, scaled.height() + 4))

    def _set_status(self, text: str, tone: str = "muted") -> None:
        colors = {
            "muted": COLORS["text_muted"],
            "ok": COLORS["success"],
            "error": COLORS["danger"],
            "info": COLORS["accent"],
            "warning": COLORS["warning"],
        }
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {colors.get(tone, colors['muted'])};")

    def _update_buttons(self) -> None:
        has_text = bool(self.editor.toPlainText().strip())
        self.copy_button.setEnabled(has_text)
        self.send_button.setEnabled(
            has_text and not self._answering and not self._busy
        )

    def _toggle_full_text(self, checked: bool) -> None:
        if checked:
            self.editor.setPlainText(self._full)
        else:
            self.editor.setPlainText(self._detected or self._full)

    def _copy(self) -> None:
        text = self.editor.toPlainText().strip()
        if not text:
            return
        QApplication.clipboard().setText(text)
        self._set_status("Copied to the clipboard.", "info")

    def _begin_edit(self) -> None:
        if not self.editor.isReadOnly():
            return
        self._focus_transition = True
        try:
            self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
            self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, False)
            self.show()
            self.raise_()
            self.activateWindow()
        finally:
            self._focus_transition = False
        self.editor.setReadOnly(False)
        self.editor.setFocus()
        self.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.edit_button.setText("Editing")
        self.edit_button.setEnabled(False)

    def _lock_focus(self) -> None:
        if not self.editor.isReadOnly():
            self.editor.setReadOnly(True)
            self.edit_button.setText("Edit text")
            self.edit_button.setEnabled(True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        if not (self.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus):
            self.setWindowFlag(Qt.WindowType.WindowDoesNotAcceptFocus, True)

    def hideEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().hideEvent(event)
        if not self._focus_transition:
            self._lock_focus()

    def _send(self) -> None:
        if self._busy or self._answering:
            return
        text = self.editor.toPlainText().strip()
        if not text:
            return
        self._set_status("Sending to chat…", "info")
        self.send_text.emit(text)

    # --------------------------------------------------------------- answer

    def begin_answer(self) -> None:
        self._answering = True
        self._answer_text = ""
        self._answer_timer.stop()
        self.answer.clear()
        self.answer_copy.setEnabled(False)
        self.stop_button.setVisible(True)
        self.stop_button.setEnabled(True)
        self.capture_button.setEnabled(False)
        self.send_button.setEnabled(False)
        self._set_status("Answering…", "info")

    def append_answer(self, piece: str) -> None:
        if not piece:
            return
        self._answer_text += piece
        if not self._answer_timer.isActive():
            self._answer_timer.start()

    def _flush_answer(self) -> None:
        self.answer.setPlainText(self._answer_text)
        bar = self.answer.verticalScrollBar()
        bar.setValue(bar.maximum())
        self.answer_copy.setEnabled(bool(self._answer_text.strip()))

    def finish_answer(self, content: str, status: str, error: str = "") -> None:
        self._answer_timer.stop()
        if content:
            self._answer_text = content
        self._answering = False
        self.stop_button.setVisible(False)
        self.capture_button.setEnabled(not self._busy)
        self._update_buttons()
        self.answer_copy.setEnabled(bool(self._answer_text.strip()))

        document = self.answer.document()
        document.setDefaultStyleSheet(MARKDOWN_CSS)
        if self._answer_text.strip():
            self.answer.setMarkdown(self._answer_text)
            self.answer.verticalScrollBar().setValue(0)
        elif error:
            self.answer.setPlainText(error)

        if status == "complete":
            self._set_status("Answered.", "ok")
        elif status == "stopped":
            self._set_status("Stopped — partial answer kept.", "warning")
        elif error:
            self._set_status(error, "error")
        else:
            self._set_status("No answer was produced.", "error")

    def _copy_answer(self) -> None:
        if not self._answer_text.strip():
            return
        QApplication.clipboard().setText(self._answer_text)
        self._set_status("Answer copied to the clipboard.", "info")

    # --------------------------------------------------------- collapsing

    def _toggle_collapsed(self) -> None:
        if self._collapsed:
            self._expand()
        else:
            self._collapse()

    def _collapse(self) -> None:
        self._expanded_size = self.size()
        self._collapsed = True
        self.body.setVisible(False)
        self.size_grip.hide()
        self.setFixedSize(self.COLLAPSED_SIZE)
        self.min_button.setText("↑")
        self.min_button.setToolTip("Restore")

    def _expand(self) -> None:
        self._collapsed = False
        self.body.setVisible(True)
        self.setMinimumSize(self.MIN_SIZE)
        self.setMaximumSize(16777215, 16777215)
        self.resize(self._expanded_size)
        self.size_grip.show()
        self.min_button.setText("—")
        self.min_button.setToolTip("Minimize")

    # ------------------------------------------------------------ lifecycle

    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() <= 46:
            self._drag_offset = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        self._drag_offset = None
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.key() == Qt.Key.Key_Escape:
            self._collapse()
            return
        super().keyPressEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt API
        super().resizeEvent(event)
        if not self._collapsed:
            self._expanded_size = self.size()
        if hasattr(self, "size_grip"):
            self.size_grip.move(self.width() - 22, self.height() - 22)
            self.size_grip.raise_()

    def is_busy(self) -> bool:
        return self._task is not None

    def shutdown(self, timeout_ms: int = 5000) -> bool:
        if self._task is None:
            return True
        self._task.requestInterruption()
        return self._task.wait(timeout_ms)

    def force_stop(self) -> None:
        if self._task is not None:
            self._task.terminate()
            self._task.wait(1000)
