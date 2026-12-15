from __future__ import annotations


class SessionError(Exception):
    """A request that breaks the interview rules. ``status`` is the HTTP status to return."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
