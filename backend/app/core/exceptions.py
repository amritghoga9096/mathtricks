"""Application-level exception with a safe, enveloped presentation."""

from typing import Any


class AppError(Exception):
    """Business error that maps to the standard error envelope.

    Services raise this; the global handler renders it. Never carries
    internal details that must not reach clients.
    """

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers
