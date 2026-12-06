"""Background work helpers."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QThread, Signal

from app.core.errors import QuizAIError

logger = logging.getLogger("quizai.worker")


class Task(QThread):
    """Run a callable off the UI thread and report its result.

    Signals are emitted on the thread's own event loop; Qt queues them to the
    receiving (UI) thread automatically.
    """

    succeeded = Signal(object)
    failed = Signal(str)

    def __init__(self, fn: Callable[[], Any], parent=None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:  # pragma: no cover - exercised through the UI
        try:
            result = self._fn()
        except QuizAIError as exc:
            if self.isInterruptionRequested():
                return
            logger.warning("Background task failed: %s", exc.message)
            self.failed.emit(exc.message)
        except Exception as exc:
            logger.exception("Unexpected background failure")
            if self.isInterruptionRequested():
                return
            self.failed.emit(f"Something went wrong: {exc}")
        else:
            if self.isInterruptionRequested():
                return
            self.succeeded.emit(result)
