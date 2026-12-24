"""Smoke tests for the CLI surface and the LRCLIB client (network mocked)."""

from __future__ import annotations

import json

import pytest

from lirik import cli
from lirik.errors import LyricsNotFound, NetworkError
from lirik.lyrics import cache, lrclib
from lirik.models import Track


def test_cli_imports_and_parses_args():
    parser = cli.build_parser()
    args = parser.parse_args(["Song", "Artist", "--audio", "a.mp3", "--pick"])
    assert args.track == "Song"
    assert args.artist == "Artist"
    assert args.audio == "a.mp3"
    assert args.pick is True


def test_clear_cache_returns_zero_exit(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    code = cli.main(["--clear-cache"])
    assert code == 0
    assert "Menghapus" in capsys.readouterr().out


def test_no_track_opens_tui_search(monkeypatch):
    import lirik.tui.app as app_mod
    ran = []
    monkeypatch.setattr(app_mod.LirikApp, 'run', lambda self: ran.append(True))
    from lirik.cli import main
    assert main([]) == 0
    assert ran == [True]


def test_lrc_file_is_parsed_directly(tmp_path, monkeypatch, capsys):
    path = tmp_path / "song.lrc"
    path.write_text("[00:01.00]halo\n[00:05.50]dunia", encoding="utf-8")
    monkeypatch.setattr("lirik.tui.app.LirikApp.run", lambda self: None)
    code = cli.main([str(path)])
    assert code == 0


def test_missing_lrc_file_errors(tmp_path, capsys):
    code = cli.main([str(tmp_path / "nope.lrc")])
    assert code == 1
    assert "tidak ada" in capsys.readouterr().err.lower()


ITEM = {
    "trackName": "Song",
    "artistName": "Artist",
    "duration": 100.0,
    "syncedLyrics": "[00:01.00]a\n[00:02.00]b",
}


def test_search_ranks_by_duration(monkeypatch):
    payload = [
        {"trackName": "Song", "artistName": "Artist", "duration": 300.0},
        {"trackName": "Song", "artistName": "Artist", "duration": 101.0},
    ]
    monkeypatch.setattr(lrclib, "_get", lambda path, params=None: payload)
    results = lrclib.search(Track("Song", "Artist", 100.0))
    assert results[0]["duration"] == 101.0


def test_fetch_synced_returns_lyrics(monkeypatch):
    monkeypatch.setattr(lrclib, "_get", lambda path, params=None: [ITEM])
    item, synced = lrclib.fetch_synced(Track("Song", "Artist"))
    assert item["trackName"] == "Song"
    assert "[00:01.00]a" in synced


def test_fetch_synced_without_synced_raises(monkeypatch):
    monkeypatch.setattr(lrclib, "_get", lambda path, params=None: [{"trackName": "x"}])
    with pytest.raises(LyricsNotFound):
        lrclib.fetch_synced(Track("Song"))


def test_network_error_is_typed(monkeypatch):
    import urllib.error

    def boom(path, params=None):
        raise urllib.error.URLError("no route")

    monkeypatch.setattr(lrclib, "time", type("T", (), {"sleep": staticmethod(lambda s: None)}))
    monkeypatch.setattr(lrclib, "_get", boom)
    with pytest.raises(urllib.error.URLError):
        lrclib.search(Track("Song"))


def test_cache_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    from lirik.lrc import parse

    track = Track("Song", "Artist", 100.0)
    lyrics = parse("[00:01.00]halo\n[00:02.00]dunia", track=track, source="lrclib")
    cache.save(track, lyrics)
    loaded = cache.load(track)
    assert loaded is not None
    assert [l.text for l in loaded.lines] == ["halo", "dunia"]
    assert loaded.synced is True


def test_cache_miss_returns_none(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    assert cache.load(Track("Nothing")) is None


def test_cache_ignores_corrupt_file(tmp_path, monkeypatch):
    monkeypatch.setattr(cache, "CACHE_DIR", tmp_path)
    track = Track("Song")
    path = cache._path(track)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json", encoding="utf-8")
    assert cache.load(track) is None
