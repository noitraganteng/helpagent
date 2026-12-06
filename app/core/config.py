"""Filesystem locations and application-wide constants."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "QuizAI"
APP_VERSION = "1.9.1"
ORGANISATION = "QuizAI"

DEFAULT_MODEL = "gpt-4o-mini"
DEFAULT_BASE_URL = "https://api.openai.com/v1"
DEFAULT_QUESTION_COUNT = 8
DEFAULT_DIFFICULTY = "medium"

DIFFICULTIES = ("easy", "medium", "hard")
QUESTION_TYPES = ("mcq", "true_false")

TYPE_LABELS = {"mcq": "Multiple choice", "true_false": "True / false"}


def project_root() -> Path:
    """Directory that contains main.py (and the assets folder)."""
    return Path(__file__).resolve().parents[2]


def app_data_dir() -> Path:
    """Per-user directory for the database and logs."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        path = base / APP_NAME
    elif sys.platform == "darwin":
        path = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        path = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share") / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


DATA_DIR = app_data_dir()
DB_PATH = DATA_DIR / "quizai.db"
LOG_PATH = DATA_DIR / "quizai.log"
ASSETS_DIR = project_root() / "assets"










