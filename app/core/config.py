"""Filesystem locations and application-wide constants."""

from __future__ import annotations

import contextlib
import os
import shutil
import sys
from pathlib import Path

APP_NAME = "HelpAgent"
LEGACY_APP_NAME = "QuizAI"
APP_VERSION = "2.0.0"
ORGANISATION = "HelpAgent"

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


def _platform_data_base() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")


def app_data_dir() -> Path:
    """Per-user directory for the database and logs."""
    base = _platform_data_base()
    path = base / APP_NAME
    path.mkdir(parents=True, exist_ok=True)

    # Preserve existing user data seamlessly after renaming from QuizAI -> HelpAgent.
    target_db = path / "helpagent.db"
    legacy_db = base / LEGACY_APP_NAME / "quizai.db"
    if not target_db.exists() and legacy_db.is_file():
        with contextlib.suppress(OSError):
            shutil.copy2(legacy_db, target_db)
    return path


DATA_DIR = app_data_dir()
DB_PATH = DATA_DIR / "helpagent.db"
LOG_PATH = DATA_DIR / "helpagent.log"
ASSETS_DIR = project_root() / "assets"
