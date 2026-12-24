"""Local music library: find audio files and read their tags.

Tag reading uses mutagen when available and falls back to the filename, so the
app still works on a bare Python install.
"""

from __future__ import annotations

import os
from pathlib import Path

AUDIO_EXT = {
    ".mp3", ".flac", ".m4a", ".aac", ".ogg", ".opus",
    ".wav", ".wma", ".aiff", ".alac",
}


def is_audio(path: str | os.PathLike[str]) -> bool:
    return Path(path).suffix.lower() in AUDIO_EXT


def scan(folder: str | os.PathLike[str], *, recursive: bool = True) -> list[Path]:
    """Every audio file under `folder`, sorted by name."""
    root = Path(folder)
    if not root.is_dir():
        return []
    walker = root.rglob("*") if recursive else root.glob("*")
    return sorted(
        (p for p in walker if p.is_file() and is_audio(p)),
        key=lambda p: p.name.lower(),
    )


def _tags(path: Path) -> tuple[str, str, float | None]:
    """Best-effort (artist, title, duration) from mutagen tags."""
    try:
        import mutagen  # noqa: F401
    except ImportError:
        return "", "", None

    from mutagen import File as MutagenFile

    try:
        audio = MutagenFile(str(path), easy=True)
    except Exception:
        return "", "", None
    if audio is None:
        return "", "", None

    def first(key: str) -> str:
        values = audio.tags.get(key) if audio.tags else None
        if not values:
            return ""
        return str(values[0]).strip()

    artist = first("artist") or first("albumartist")
    title = first("title")
    duration = None
    info = getattr(audio, "info", None)
    if info is not None and getattr(info, "length", None):
        duration = float(info.length)
    return artist, title, duration


def _from_filename(path: Path) -> tuple[str, str]:
    """'Artist - Title.mp3' -> ('Artist', 'Title')."""
    stem = path.stem.strip()
    for sep in (" - ", " – ", " — "):
        if sep in stem:
            artist, title = stem.split(sep, 1)
            return artist.strip(), title.strip()
    return "", stem


def describe(path: str | os.PathLike[str]) -> tuple[str, str, float | None]:
    """(artist, title, duration) for a file, trusting tags over the filename."""
    p = Path(path)
    artist, title, duration = _tags(p)
    if not title or not artist:
        f_artist, f_title = _from_filename(p)
        artist = artist or f_artist
        title = title or f_title
    return artist, title or p.stem, duration
