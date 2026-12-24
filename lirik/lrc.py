"""LRC parsing: plain, synced, multi-timestamp, [offset:] and enhanced <mm:ss.xx>.

This module is pure. No I/O, no network, no UI. It must stay unit-testable.
"""

from __future__ import annotations

import bisect
import re
from collections.abc import Sequence

from .errors import ParseError
from .models import LyricLine, Lyrics

# [mm:ss], [mm:ss.xx], [mm:ss.xxx], [mm:ss:xx] and [hh:mm:ss.xx]
_TIMESTAMP = re.compile(r"\[(\d{1,3}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_META = re.compile(r"^\[([a-zA-Z#]+):(.*)\]$")
# Enhanced LRC word timing: <mm:ss.xx>syllable
_ENHANCED = re.compile(r"<\d{1,3}:\d{1,2}(?:[.:]\d{1,3})?>")

# Tags that describe the file, not a lyric line.
_META_TAGS = {
    "ar", "ti", "al", "au", "by", "re", "ve", "length",
    "offset", "tool", "encoding",
}


def _fraction(raw: str | None) -> float:
    """'.5' -> 0.5, '.05' -> 0.05, '.500' -> 0.5 (all treated as fraction)."""
    if not raw:
        return 0.0
    return float("0." + raw)


def _stamp_to_seconds(match: re.Match[str]) -> float:
    minutes = int(match.group(1))
    seconds = int(match.group(2))
    return minutes * 60 + seconds + _fraction(match.group(3))


def parse(text: str, *, track=None, source: str = "") -> Lyrics:
    """Parse LRC (synced or plain) into Lyrics. Never raises on garbage lines."""
    if not text or not text.strip():
        raise ParseError("File lirik kosong.")

    offset_ms = 0.0
    lines: list[LyricLine] = []
    synced = False

    for raw in text.splitlines():
        stripped = raw.strip()
        if not stripped:
            continue

        meta = _META.match(stripped)
        if meta and not _TIMESTAMP.match(stripped):
            tag, value = meta.group(1).lower(), meta.group(2).strip()
            if tag == "offset":
                try:
                    offset_ms = float(value)
                except ValueError:
                    pass
            if tag in _META_TAGS:
                continue

        stamps = list(_TIMESTAMP.finditer(stripped))
        if not stamps:
            # Plain lyric line with no timing at all.
            lines.append(LyricLine(0.0, _ENHANCED.sub("", stripped).strip()))
            continue

        synced = True
        # Everything after the last timestamp is the text.
        body = stripped[stamps[-1].end():]
        body = _ENHANCED.sub("", body).strip()
        for stamp in stamps:
            lines.append(LyricLine(_stamp_to_seconds(stamp), body))

    if offset_ms:
        shift = offset_ms / 1000.0
        lines = [LyricLine(l.time - shift, l.text) for l in lines]

    lines.sort(key=lambda l: l.time)
    if not synced:
        for i, l in enumerate(lines):
            lines[i] = LyricLine(float(i), l.text)

    deduped: list[LyricLine] = []
    for line in lines:
        if deduped and deduped[-1].time == line.time and deduped[-1].text == line.text:
            continue
        deduped.append(line)

    return Lyrics(
        lines=tuple(deduped),
        synced=synced,
        source=source,
        track=track,
        plain_text="\n".join(l.text for l in deduped),
    )


def index_at(lines: Sequence[LyricLine], position: float) -> int:
    """Index of the line active at `position`. -1 before the first line.

    This is the whole sync engine: playback position in, line index out.
    Binary search keeps it O(log n) at 60fps with no drift.
    """
    if not lines or position < lines[0].time:
        return -1
    times = [line.time for line in lines]
    return bisect.bisect_right(times, position) - 1


def to_lrc(lyrics: Lyrics) -> str:
    """Serialize back to LRC. Useful for cache and hand-editing."""
    out = []
    if lyrics.track and lyrics.track.artist:
        out.append(f"[ar:{lyrics.track.artist}]")
    if lyrics.track and lyrics.track.title:
        out.append(f"[ti:{lyrics.track.title}]")
    for line in lyrics.lines:
        minutes, seconds = divmod(max(0.0, line.time), 60)
        out.append(f"[{int(minutes):02d}:{seconds:05.2f}]{line.text}")
    return "\n".join(out)
