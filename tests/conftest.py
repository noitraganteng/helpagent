"""Shared fixtures. Qt runs offscreen so tests work without a display."""

from __future__ import annotations

import logging
import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROVIDER_ENV_VARS = (
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
    "GROQ_API_KEY",
    "GEMINI_API_KEY",
    "DEEPSEEK_API_KEY",
    "MISTRAL_API_KEY",
    "HELPAGENT_API_KEY",
    "QUIZAI_API_KEY",
)


class FakeSecrets:
    """In-memory stand-in for the OS credential store, one entry per provider."""

    def __init__(self, values: dict[str, str] | None = None) -> None:
        self._values = dict(values or {})
        self.available = True
        self.unavailable_reason = ""

    def get(self, profile: str = "openai") -> str:
        return self._values.get(profile, "")

    def set(self, value: str, profile: str = "openai") -> None:
        if value.strip():
            self._values[profile] = value.strip()
        else:
            self._values.pop(profile, None)

    def clear(self, profile: str = "openai") -> None:
        self._values.pop(profile, None)

    def masked(self, profile: str = "openai") -> str:
        value = self.get(profile)
        return f"{value[:5]}…{value[-4:]}" if value else ""

    def stored(self, profile: str = "openai") -> bool:
        return bool(self.get(profile))


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    return app


@pytest.fixture()
def db(tmp_path):
    from app.database.db import Database

    database = Database(tmp_path / "quizai-test.db")
    database.create_schema()
    return database


@pytest.fixture()
def ctx(db, monkeypatch):
    from app.chat.repository import ChatRepository
    from app.core.context import AppContext
    from app.core.settings import SettingsService
    from app.database.repository import AttemptRepository, QuizRepository

    for variable in PROVIDER_ENV_VARS:
        monkeypatch.delenv(variable, raising=False)

    context = AppContext(
        db=db,
        quizzes=QuizRepository(db),
        attempts=AttemptRepository(db),
        settings=SettingsService(db),
        secrets=FakeSecrets(),
        logger=logging.getLogger("quizai-test"),
        chat=ChatRepository(db),
    )
    return context
