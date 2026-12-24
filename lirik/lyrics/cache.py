"""On-disk cache for lyrics and track metadata.

Layout: ~/.cache/lirik/lyrics/<sha1>.json
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path

from ..models import Lyrics, LyricLine, Track

CACHE_DIR = Path(
    os.environ.get("LIRIK_CACHE_DIR")
    or Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "lirik"
)

_SCHEMA = 2


def _key(track: Track) -> str:
    raw = f"{track.title.strip().lower()}|{track.artist.strip().lower()}"
    if track.duration:
        raw += f"|{int(track.duration)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _path(track: Track) -> Path:
    return CACHE_DIR / "lyrics" / f"{_key(track)}.json"


def load(track: Track) -> Lyrics | None:
    path = _path(track)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if data.get("schema") != _SCHEMA:
        return None
    try:
        lines = tuple(LyricLine(float(t), str(x)) for t, x in data["lines"])
    except (KeyError, TypeError, ValueError):
        return None
    return Lyrics(
        lines=lines,
        synced=bool(data.get("synced")),
        source=str(data.get("source", "cache")),
        track=track,
        plain_text="\n".join(l.text for l in lines),
    )


def save(track: Track, lyrics: Lyrics) -> None:
    """Atomic write: never leave a half-written cache file behind."""
    path = _path(track)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": _SCHEMA,
        "track": asdict(track),
        "synced": lyrics.synced,
        "source": lyrics.source,
        "lines": [[line.time, line.text] for line in lyrics.lines],
    }
    fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False)
        os.replace(tmp, path)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def clear() -> int:
    """Delete every cached lyric. Returns count removed."""
    removed = 0
    folder = CACHE_DIR / "lyrics"
    if not folder.is_dir():
        return 0
    for entry in folder.glob("*.json"):
        try:
            entry.unlink()
            removed += 1
        except OSError:
            pass
    return removed
