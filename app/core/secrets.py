"""API-key storage backed by the operating system credential store.

Each provider keeps its own key, stored under ``api_key:<provider id>``. The
original single-key entry (``openai_api_key``) is still read as a fallback so
existing installs keep working.
"""

from __future__ import annotations

import contextlib
import logging

logger = logging.getLogger("quizai.secrets")

SERVICE_NAME = "QuizAI"
LEGACY_KEY_NAME = "openai_api_key"
ACCOUNT_PREFIX = "api_key:"


class SecretStore:
    """Reads and writes provider keys through ``keyring``."""

    def __init__(self) -> None:
        self._keyring = None
        self.unavailable_reason = ""
        try:
            import keyring
            from keyring.errors import KeyringError  # noqa: F401  (import check)

            self._keyring = keyring
        except Exception as exc:  # pragma: no cover - depends on host
            self.unavailable_reason = str(exc) or "keyring is not installed"
            logger.warning("Credential store unavailable: %s", self.unavailable_reason)

    @property
    def available(self) -> bool:
        return self._keyring is not None

    @staticmethod
    def _account(profile: str) -> str:
        return f"{ACCOUNT_PREFIX}{profile}"

    def get(self, profile: str = "openai") -> str:
        if not self._keyring:
            return ""
        try:
            value = self._keyring.get_password(SERVICE_NAME, self._account(profile))
            if not value and profile == "openai":
                value = self._keyring.get_password(SERVICE_NAME, LEGACY_KEY_NAME)
            return (value or "").strip()
        except Exception as exc:
            logger.warning("Could not read the stored key for %s: %s", profile, exc)
            return ""

    def set(self, value: str, profile: str = "openai") -> None:
        value = value.strip()
        if not self._keyring:
            raise RuntimeError(
                "Secure credential storage is unavailable on this system. "
                "Set the provider's API-key environment variable instead."
            )
        if not value:
            self.clear(profile)
            return
        self._keyring.set_password(SERVICE_NAME, self._account(profile), value)

    def clear(self, profile: str = "openai") -> None:
        if not self._keyring:
            return
        with contextlib.suppress(Exception):
            self._keyring.delete_password(SERVICE_NAME, self._account(profile))
        if profile == "openai":
            with contextlib.suppress(Exception):
                self._keyring.delete_password(SERVICE_NAME, LEGACY_KEY_NAME)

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
