"""Non-secret application preferences stored alongside the data."""

from __future__ import annotations

from sqlalchemy import select

from app.core.config import (
    DEFAULT_BASE_URL,
    DEFAULT_DIFFICULTY,
    DEFAULT_MODEL,
    DEFAULT_QUESTION_COUNT,
)
from app.database.db import Database
from app.database.models import Setting

DEFAULTS: dict[str, str] = {
    "provider": "openai",
    "model": DEFAULT_MODEL,
    "base_url": DEFAULT_BASE_URL,
    "default_question_count": str(DEFAULT_QUESTION_COUNT),
    "default_difficulty": DEFAULT_DIFFICULTY,
    "capture_mode": "fullscreen",
    "capture_engine": "ocr",
    "overlay_invisible": "true",
    "overlay_opacity": "96",
    "overlay_start_pill": "false",
    "hotkey_capture": "Ctrl+Shift+Space",
    "hotkey_region": "Ctrl+Shift+S",
    "hotkey_toggle": "Ctrl+Shift+H",
    "minimize_to_tray": "true",
    "hide_on_minimize": "false",
    "active_prompt_id": "solve",
    "standing_instructions": "",
    "show_scan_beam": "true",
    "animations_enabled": "true",
}


class SettingsService:
    def __init__(self, db: Database) -> None:
        self._db = db
        self._cache: dict[str, str] = {}
        self._loaded = False

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._db.session() as session:
            rows = session.scalars(select(Setting)).all()
        self._cache = {row.key: row.value for row in rows}
        self._loaded = True

    def contains(self, key: str) -> bool:
        """True when the value is stored (defaults do not count)."""
        self._ensure_loaded()
        return key in self._cache

    def get(self, key: str, default: str | None = None) -> str:
        self._ensure_loaded()
        if key in self._cache:
            return self._cache[key]
        return DEFAULTS.get(key, default if default is not None else "")

    def get_int(self, key: str, default: int = 0) -> int:
        try:
            return int(self.get(key, str(default)))
        except (TypeError, ValueError):
            return default

    def get_bool(self, key: str, default: bool = False) -> bool:
        raw = self.get(key, "true" if default else "false").strip().lower()
        if raw in {"1", "true", "yes", "on"}:
            return True
        if raw in {"0", "false", "no", "off"}:
            return False
        return default

    def set_bool(self, key: str, value: bool) -> None:
        self.set(key, "true" if value else "false")

    def set(self, key: str, value: str) -> None:
        self._ensure_loaded()
        value = "" if value is None else str(value)
        with self._db.session() as session:
            setting = session.get(Setting, key)
            if setting is None:
                session.add(Setting(key=key, value=value))
            else:
                setting.value = value
        self._cache[key] = value

    # ------------------------------------------------------- provider values

    def ai_model(self, provider_id: str, fallback: str = "") -> str:
        return self.get(f"provider.{provider_id}.model", fallback)

    def ai_base_url(self, provider_id: str, fallback: str = "") -> str:
        return self.get(f"provider.{provider_id}.base_url", fallback)

    def set_ai_model(self, provider_id: str, model: str) -> None:
        self.set(f"provider.{provider_id}.model", model)

    def set_ai_base_url(self, provider_id: str, base_url: str) -> None:
        self.set(f"provider.{provider_id}.base_url", base_url)

    def migrate_legacy_ai_settings(self) -> None:
        """Move the pre-multi-provider model/URL settings under the OpenAI profile."""
        if self.contains("provider"):
            return
        self.set("provider", "openai")
        if self.contains("model"):
            self.set_ai_model("openai", self.get("model"))
        if self.contains("base_url"):
            self.set_ai_base_url("openai", self.get("base_url"))
