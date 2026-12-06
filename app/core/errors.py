"""Error types that carry a message suitable for showing to the user."""

from __future__ import annotations


class QuizAIError(Exception):
    """Base class for expected failures with a human-readable message."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class ValidationError(QuizAIError):
    """Content failed validation. ``issues`` lists every problem found."""

    def __init__(self, message: str, issues: list[str] | None = None):
        super().__init__(message)
        self.issues = issues or []

    def detail(self) -> str:
        if not self.issues:
            return self.message
        return self.message + "\n\n" + "\n".join(f"• {issue}" for issue in self.issues)


class NotFoundError(QuizAIError):
    pass


class Cancelled(QuizAIError):
    """The user cancelled a background operation."""


class AIError(QuizAIError):
    """Base class for AI provider failures."""

    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


class AIAuthError(AIError):
    pass


class AIRateLimitError(AIError):
    pass


class AITimeoutError(AIError):
    pass


class AINetworkError(AIError):
    pass


class AIResponseError(AIError):
    """The provider replied, but the payload was unusable."""


class AIInvalidJSONError(AIResponseError):
    """The provider's content was not parseable JSON (retryable once)."""


class AIConfigError(AIError):
    """The client could not be constructed (missing key, bad URL)."""
