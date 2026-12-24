"""Typed errors so the UI can show a human sentence instead of a traceback."""

from __future__ import annotations


class LirikError(Exception):
    """Base for every error this app expects and knows how to present."""

    def __init__(self, message: str, *, hint: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.hint = hint

    def __str__(self) -> str:
        return f"{self.message} ({self.hint})" if self.hint else self.message


class LyricsNotFound(LirikError):
    """LRCLIB has no synced lyrics for this track."""


class NetworkError(LirikError):
    """Could not reach LRCLIB."""


class AudioError(LirikError):
    """The audio backend is missing or died."""


class ParseError(LirikError):
    """Input could not be parsed."""
