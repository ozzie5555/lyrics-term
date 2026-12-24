"""Core domain models. No UI, no network, no I/O side effects."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class AppState(str, Enum):
    """Lifecycle of the player. One state at a time."""

    IDLE = "idle"
    SEARCHING = "searching"
    PICKING = "picking"
    RESOLVING_AUDIO = "resolving_audio"
    PLAYING = "playing"
    PAUSED = "paused"
    ENDED = "ended"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class LyricLine:
    """A single synced lyric line. `time` is seconds from track start."""

    time: float
    text: str = ""

    @property
    def is_blank(self) -> bool:
        return not self.text.strip()


@dataclass(frozen=True, slots=True)
class Track:
    """Identity of what we are playing. `duration` is seconds or None."""

    title: str
    artist: str = ""
    duration: float | None = None

    def __str__(self) -> str:
        return f"{self.title} — {self.artist}" if self.artist else self.title


@dataclass(frozen=True, slots=True)
class Lyrics:
    """Parsed lyrics plus provenance, so the UI can be honest about the source."""

    lines: tuple[LyricLine, ...] = ()
    synced: bool = False
    source: str = ""
    track: Track | None = None
    plain_text: str = field(default="", compare=False)

    def __bool__(self) -> bool:
        return bool(self.lines)

    @property
    def last_time(self) -> float:
        return self.lines[-1].time if self.lines else 0.0


@dataclass(slots=True)
class PlaybackState:
    """Snapshot published by the audio backend. Single source of truth."""

    position: float = 0.0
    duration: float | None = None
    paused: bool = True
    volume: int = 100
    ended: bool = False

    @property
    def progress(self) -> float:
        if not self.duration:
            return 0.0
        return max(0.0, min(1.0, self.position / self.duration))
