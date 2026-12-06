"""Logging setup with API-key redaction."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from pathlib import Path

_SECRET_PATTERN = re.compile(r"sk-[A-Za-z0-9_\-]{8,}")


class _RedactSecrets(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            if isinstance(record.msg, str):
                record.msg = _SECRET_PATTERN.sub("sk-***", record.msg)
            if record.args:
                record.args = tuple(
                    _SECRET_PATTERN.sub("sk-***", arg) if isinstance(arg, str) else arg
                    for arg in record.args
                )
        except Exception:  # logging must never raise into application code
            pass
        return True


def setup_logging(log_path: Path, level: int = logging.INFO) -> logging.Logger:
    logger = logging.getLogger("quizai")
    if logger.handlers:
        return logger

    logger.setLevel(level)
    logger.propagate = False
    formatter = logging.Formatter("%(asctime)s  %(levelname)-8s %(name)s: %(message)s")

    try:
        file_handler = RotatingFileHandler(
            log_path, maxBytes=1_000_000, backupCount=2, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        file_handler.addFilter(_RedactSecrets())
        logger.addHandler(file_handler)
    except OSError:
        pass

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    console.addFilter(_RedactSecrets())
    logger.addHandler(console)
    return logger
