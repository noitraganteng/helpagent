"""API-key storage backed by the OS credential store with in-memory caching.

Each provider keeps its own key, stored under ``api_key:<provider id>``. Legacy
``QuizAI`` service and single-key ``openai_api_key`` entries are still read as
fallbacks so existing installs keep working seamlessly.
"""

from __future__ import annotations

import contextlib
import logging

logger = logging.getLogger("quizai.secrets")

SERVICE_NAME = "HelpAgent"
LEGACY_SERVICE_NAME = "QuizAI"
LEGACY_KEY_NAME = "openai_api_key"
ACCOUNT_PREFIX = "api_key:"


class SecretStore:
    """Reads and writes provider keys through ``keyring`` with fast caching."""

    def __init__(self) -> None:
        self._keyring = None
        self._keyring_loaded = False
        self.unavailable_reason = ""
        self._cache: dict[str, str] = {}
        self._cache_backend_id: int | None = None

    def _backend(self):
        if self._keyring is not None:
            return self._keyring
        if self._keyring_loaded:
            return None
        self._keyring_loaded = True
        try:
            import keyring
            from keyring.errors import KeyringError  # noqa: F401 (import check)

            self._keyring = keyring
        except Exception as exc:  # pragma: no cover - depends on host
            self.unavailable_reason = str(exc) or "keyring is not installed"
            logger.warning("Credential store unavailable: %s", self.unavailable_reason)
        return self._keyring

    def _sync_cache_backend(self, backend) -> None:
        backend_id = id(backend) if backend is not None else None
        if backend_id != self._cache_backend_id:
            self._cache.clear()
            self._cache_backend_id = backend_id

    @property
    def available(self) -> bool:
        return self._backend() is not None

    @staticmethod
    def _account(profile: str) -> str:
        return f"{ACCOUNT_PREFIX}{profile}"

    def invalidate(self, profile: str | None = None) -> None:
        if profile is None:
            self._cache.clear()
        else:
            self._cache.pop(profile, None)

    def get(self, profile: str = "openai") -> str:
        backend = self._backend()
        if not backend:
            return ""
        self._sync_cache_backend(backend)
        if profile in self._cache:
            return self._cache[profile]
        try:
            account = self._account(profile)
            value = backend.get_password(SERVICE_NAME, account)
            if not value:
                value = backend.get_password(LEGACY_SERVICE_NAME, account)
            if not value and profile == "openai":
                value = backend.get_password(SERVICE_NAME, LEGACY_KEY_NAME)
            if not value and profile == "openai":
                value = backend.get_password(LEGACY_SERVICE_NAME, LEGACY_KEY_NAME)
            cleaned = (value or "").strip()
            self._cache[profile] = cleaned
            return cleaned
        except Exception as exc:
            logger.warning("Could not read the stored key for %s: %s", profile, exc)
            return ""

    def set(self, value: str, profile: str = "openai") -> None:
        value = value.strip()
        backend = self._backend()
        if not backend:
            raise RuntimeError(
                "Secure credential storage is unavailable on this system. "
                "Set the provider's API-key environment variable instead."
            )
        self._sync_cache_backend(backend)
        if not value:
            self.clear(profile)
            return
        backend.set_password(SERVICE_NAME, self._account(profile), value)
        self._cache[profile] = value

    def clear(self, profile: str = "openai") -> None:
        backend = self._backend()
        if not backend:
            return
        self._sync_cache_backend(backend)
        account = self._account(profile)
        for service in (SERVICE_NAME, LEGACY_SERVICE_NAME):
            with contextlib.suppress(Exception):
                backend.delete_password(service, account)
            if profile == "openai":
                with contextlib.suppress(Exception):
                    backend.delete_password(service, LEGACY_KEY_NAME)
        self._cache[profile] = ""

    def masked(self, profile: str = "openai") -> str:
        value = self.get(profile)
        if not value:
            return ""
        if len(value) <= 10:
            return "••••••"
        return f"{value[:5]}…{value[-4:]}"

    def stored(self, profile: str = "openai") -> bool:
        """True when a key exists in the credential store (ignores env vars)."""
        return bool(self.get(profile))
