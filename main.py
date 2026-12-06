"""QuizAI — AI-powered desktop quiz generator and evaluator."""

from __future__ import annotations

import logging
import sys
import threading
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from app.core.config import APP_NAME, APP_VERSION, ORGANISATION
from app.core.context import AppContext
from app.core.screen_reader import warm_engine
from app.ui.main_window import MainWindow
from app.ui.theme import apply_theme


def _install_exception_hook() -> None:
    logger = logging.getLogger("quizai")

    def hook(exc_type, exc_value, exc_traceback) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        logger.error(
            "Unhandled exception",
            exc_info=(exc_type, exc_value, exc_traceback),
        )
        QMessageBox.critical(
            None,
            "QuizAI hit an unexpected error",
            f"{exc_type.__name__}: {exc_value}\n\n"
            "Your saved quizzes are safe. If this keeps happening, check the log file.",
        )

    sys.excepthook = hook


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(ORGANISATION)
    app.setDesktopFileName("QuizAI")

    apply_theme(app)
    _install_exception_hook()

    try:
        ctx = AppContext.create()
    except Exception as exc:  # pragma: no cover - depends on host
        QMessageBox.critical(
            None,
            "QuizAI could not start",
            f"The local database could not be opened:\n\n{exc}",
        )
        return 1

    window = MainWindow(ctx)
    window.show()

    def preload_ocr() -> None:
        time.sleep(1.0)
        warm_engine()

    threading.Thread(target=preload_ocr, name="quizai-ocr-preload", daemon=True).start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
