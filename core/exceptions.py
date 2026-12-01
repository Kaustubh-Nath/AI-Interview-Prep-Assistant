"""Errors with messages safe to display in the interface."""

class InterviewError(Exception):
    """An expected application failure with a user-facing message."""


class ConfigurationError(InterviewError):
    """Invalid or missing application configuration."""


class ProviderError(InterviewError):
    """Groq could not complete the request."""

    def __init__(self, message: str, code: str | None = None):
        super().__init__(message)
        self.code = code


class ResponseError(InterviewError):
    """The model response was empty, incomplete or invalid."""


class InputError(InterviewError):
    """Candidate-provided material could not be processed safely."""
