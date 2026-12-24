"""Command line entry point: resolve a track and launch the TUI."""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .errors import LirikError, LyricsNotFound, NetworkError
from .lrc import parse
from .lyrics import cache, lrclib
from .models import Lyrics, Track


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="lirik",
        description="Terminal synced-lyrics player.",
    )
    parser.add_argument("track", nargs="?", help="song title, or path to a .lrc file")
    parser.add_argument("artist", nargs="?", default="", help="artist name")
    parser.add_argument("--audio", "-a", help="local audio file to play")
    parser.add_argument(
        "--offset", type=float, default=0.0, help="shift lyric timing (seconds)"
    )
    parser.add_argument("--no-cache", action="store_true", help="ignore cached lyrics")
    parser.add_argument(
        "--clear-cache", action="store_true", help="delete cached lyrics and exit"
    )
    parser.add_argument(
        "--list", action="store_true", help="only print search results and exit"
    )
    parser.add_argument(
        "--pick",
        action="store_true",
        help="choose the version manually when several matches exist",
    )
    parser.add_argument("--version", action="version", version=f"lirik {__version__}")
    return parser


def _from_lrc_file(path: str, track: Track) -> Lyrics:
    with open(path, encoding="utf-8", errors="replace") as handle:
        return parse(handle.read(), track=track, source=os.path.basename(path))


def resolve_lyrics(
    track: Track, *, use_cache: bool = True, pick: bool = False
) -> Lyrics:
    """Cache first, then LRCLIB. Raises LirikError subclasses."""
    if use_cache:
        cached = cache.load(track)
        if cached:
            return cached

    if pick:
        candidates = [r for r in lrclib.search(track) if r.get("syncedLyrics")]
        if not candidates:
            raise LyricsNotFound(
                f"Lirik sinkron untuk '{track}' tidak tersedia.",
                hint="coba judul/artis lain",
            )
        if len(candidates) > 1:
            from .tui.picker import pick as run_picker

            chosen = run_picker(candidates)
            if chosen is None:
                raise LyricsNotFound("Dibatalkan.", hint="jalankan ulang tanpa --pick")
            item = chosen
        else:
            item = candidates[0]
        synced = str(item["syncedLyrics"])
    else:
        item, synced = lrclib.fetch_synced(track)

    resolved = lrclib.track_from_item(item)
    lyrics = parse(synced, track=resolved, source="lrclib")
    if use_cache:
        cache.save(resolved, lyrics)
    return lyrics


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.clear_cache:
        print(f"Menghapus {cache.clear()} lirik dari cache.")
        return 0

    if not args.track:
        from .tui.app import LirikApp
        LirikApp().run()
        return 0

    # Case: a local .lrc file was given directly.
    if args.track.lower().endswith(".lrc"):
        if not os.path.exists(args.track):
            print(f"File tidak ada: {args.track}", file=sys.stderr)
            return 1
        track = Track(
            title=args.artist or os.path.basename(args.track),
            duration=None,
        )
        try:
            lyrics = _from_lrc_file(args.track, track)
        except LirikError as exc:
            print(f"Gagal baca lirik: {exc}", file=sys.stderr)
            return 1
    else:
        track = Track(title=args.track, artist=args.artist)
        if args.list:
            try:
                results = lrclib.search(track)
            except LirikError as exc:
                print(f"Gagal mencari: {exc}", file=sys.stderr)
                return 1
            if not results:
                print("Tidak ada hasil.")
                return 0
            for item in results:
                mark = "✓" if item.get("syncedLyrics") else " "
                print(
                    f"{mark} {item.get('trackName')} — {item.get('artistName')} "
                    f"({item.get('duration')}s)"
                )
            return 0
        try:
            lyrics = resolve_lyrics(
                track, use_cache=not args.no_cache, pick=args.pick
            )
        except LyricsNotFound as exc:
            print(f"{exc}", file=sys.stderr)
            return 1
        except NetworkError as exc:
            print(f"{exc}", file=sys.stderr)
            return 1

    if args.audio and not os.path.exists(args.audio):
        print(f"⚠️  Audio tidak ada: {args.audio}", file=sys.stderr)
        args.audio = None

    if lyrics.track:
        track = lyrics.track

    from .tui.app import LirikApp

    app = LirikApp(track=track, lyrics=lyrics, audio=args.audio)
    if args.offset:
        app.offset = args.offset
    app.run()
    return 0
