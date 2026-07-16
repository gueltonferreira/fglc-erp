"""Business invariant exceptions — platform-level, mapped to HTTP by callers."""

from __future__ import annotations

from typing import Any


class BusinessInvariantError(Exception):
    """Raised when an operation would create an impossible business state.

    ``conflict=True`` → HTTP 409; otherwise HTTP 422.
    """

    def __init__(
        self,
        message: str,
        *,
        code: str,
        conflict: bool = False,
        context: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.conflict = conflict
        self.context = context or {}

    def __str__(self) -> str:
        return self.message
