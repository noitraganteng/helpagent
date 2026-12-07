"""Application wiring: one place that owns database access and services."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from app.ai.providers import DEFAULT_PROVIDER, Provider, get_provider
from app.chat.repository import ChatRepository
from app.core import config
from app.core.errors import AIConfigError
from app.core.logging import setup_logging
from app.core.secrets import SecretStore
from app.core.settings import SettingsService
from app.database.db import Database
from app.database.repository import AttemptRepository, QuizRepository

if TYPE_CHECKING:
    from app.ai.client import AIConfig, OpenAIClient
    from app.ai.generator import QuizGenerator


@dataclass
class AppContext:
    db: Database
    quizzes: QuizRepository
    attempts: AttemptRepository
    settings: SettingsService
    secrets: SecretStore
    logger: logging.Logger
    chat: ChatRepository

    @classmethod
    def create(cls, db_path: Path | None = None) -> AppContext:
        logger = setup_logging(config.LOG_PATH)
        database = Database(db_path or config.DB_PATH)
        database.create_schema()
        settings = SettingsService(database)
        settings.migrate_legacy_ai_settings()
        return cls(
            db=database,
            quizzes=QuizRepository(database),
            attempts=AttemptRepository(database),
            settings=settings,
            secrets=SecretStore(),
            logger=logger,
            chat=ChatRepository(database),
        )

    # --------------------------------------------------------------- provider

    def provider(self) -> Provider:
        return get_provider(self.settings.get("provider", DEFAULT_PROVIDER))

    def api_key(self, provider: Provider | None = None) -> str:
        """Environment variables win over a stored key, per provider."""
        provider = provider or self.provider()
        if provider.env_var:
            env_value = os.environ.get(provider.env_var, "").strip()
            if env_value:
                return env_value
            if provider.id == "custom":
                legacy = os.environ.get("QUIZAI_API_KEY", "").strip()
                if legacy:
                    return legacy
        return self.secrets.get(provider.id)

    def api_key_source(self, provider: Provider | None = None) -> str:
        provider = provider or self.provider()
        if provider.env_var and os.environ.get(provider.env_var, "").strip():
            return "environment"
        if provider.id == "custom" and os.environ.get("QUIZAI_API_KEY", "").strip():
            return "environment"
        if self.secrets.get(provider.id):
            return "credential store"
        return "none"

    @property
    def has_api_key(self) -> bool:
        provider = self.provider()
        return provider.key_optional or bool(self.api_key(provider))

    # ------------------------------------------------------------------- AI

    def ai_config(self, require_model: bool = True) -> AIConfig:
        from app.ai.client import AIConfig

        provider = self.provider()
        api_key = self.api_key(provider)
        model = self.settings.ai_model(provider.id, provider.default_model).strip()
        base_url = self.settings.ai_base_url(provider.id, provider.base_url).strip()

        if not provider.key_optional and not api_key:
            raise AIConfigError(
                f"No {provider.label} API key configured. Add one in Settings."
            )
        if require_model and not model:
            raise AIConfigError("No model configured. Choose a model in Settings.")
        if not base_url:
            raise AIConfigError(
                "Enter the API base URL for the custom endpoint in Settings."
            )
        return AIConfig(
            api_key=api_key,
            model=model,
            base_url=base_url,
            provider_name=provider.label,
            allow_empty_key=provider.key_optional,
            supports_json_mode=provider.id != "ollama",
        )

    def make_client(self, cancel_check=None, require_model: bool = True) -> OpenAIClient:
        from app.ai.client import OpenAIClient

        return OpenAIClient(
            self.ai_config(require_model=require_model), cancel_check=cancel_check
        )

    def make_generator(self, cancel_check=None) -> QuizGenerator:
        from app.ai.generator import QuizGenerator

        return QuizGenerator(self.make_client(cancel_check=cancel_check))
