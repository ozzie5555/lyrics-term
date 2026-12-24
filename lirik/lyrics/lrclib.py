"""LRCLIB client: search, fetch synced lyrics, with retries and typed errors."""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from ..errors import LyricsNotFound, NetworkError
from ..models import Track

BASE = "https://lrclib.net/api"
USER_AGENT = "lirik-tui/0.1 (https://github.com/lrclib/lrclib)"
TIMEOUT = 12.0
RETRIES = 2


def _get(path: str, params: dict[str, Any] | None = None) -> Any:
    url = f"{BASE}/{path}"
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )

    last: Exception | None = None
    for attempt in range(RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
                return json.load(response)
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise LyricsNotFound("Lagu tidak ada di LRCLIB.") from exc
            if 400 <= exc.code < 500:
                raise NetworkError(
                    f"LRCLIB menolak permintaan (HTTP {exc.code})."
                ) from exc
            last = exc
        except (urllib.error.URLError, socket.timeout, TimeoutError) as exc:
            last = exc
        except json.JSONDecodeError as exc:
            raise NetworkError("Balasan LRCLIB bukan JSON yang valid.") from exc

        if attempt < RETRIES:
            time.sleep(0.6 * (attempt + 1))

    raise NetworkError(
        "Tidak bisa menghubungi LRCLIB.", hint="cek koneksi internet"
    ) from last


def search(track: Track, *, limit: int = 10) -> list[dict[str, Any]]:
    """Raw search results, best-effort. Sorted by closeness to requested duration."""
    params: dict[str, Any] = {"track_name": track.title}
    if track.artist:
        params["artist_name"] = track.artist
    data = _get("search", params)
    if not isinstance(data, list):
        return []

    results = [r for r in data if isinstance(r, dict)]

    def rank(item: dict[str, Any]) -> float:
        if not track.duration:
            return 0.0
        return abs(float(item.get("duration") or 0) - track.duration)

    if track.duration:
        results.sort(key=rank)
    return results[:limit]


def pick_synced(results: list[dict[str, Any]]) -> dict[str, Any] | None:
    """First result that actually has synced lyrics."""
    for item in results:
        if item.get("syncedLyrics"):
            return item
    return None


def fetch_synced(track: Track) -> tuple[dict[str, Any], str]:
    """Return (item, synced_lrc). Raises LyricsNotFound / NetworkError."""
    item = pick_synced(search(track))
    if not item:
        raise LyricsNotFound(
            f"Lirik sinkron untuk '{track}' tidak tersedia.",
            hint="coba judul/artis lain",
        )
    return item, str(item["syncedLyrics"])


def track_from_item(item: dict[str, Any]) -> Track:
    return Track(
        title=str(item.get("trackName") or ""),
        artist=str(item.get("artistName") or ""),
        duration=float(item["duration"]) if item.get("duration") else None,
    )


def search_query(query: str, *, limit: int = 20) -> list[dict[str, Any]]:
    """Free-text search for the TUI search screen."""
    data = _get("search", {"q": query})
    if not isinstance(data, list):
        return []
    return [r for r in data if isinstance(r, dict)][:limit]
