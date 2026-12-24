"""Download audio from YouTube to a one-song cache (streaming hits 403).

Two lessons baked in:
- Without browser cookies YouTube often answers 403 on the media file.
- The audio version must match the lyric version's duration, otherwise
  lyrics drift (music-video cut vs album cut can differ by 10+ seconds).
"""
from __future__ import annotations
import glob, os, shutil, subprocess
from ..errors import AudioError
from ..models import Track

def _try(ytdlp: str, out: str, query: str, duration: float | None) -> bool:
    cmd = [ytdlp, "-f", "bestaudio/best", "--ignore-errors", "--no-playlist",
           "--max-downloads", "1", "--cookies-from-browser", "chrome",
           "-o", out]
    if duration:
        lo, hi = int(duration - 8), int(duration + 8)
        cmd += ["--match-filter", f"duration>={lo} & duration<={hi}"]
    cmd.append(query)
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=120)
    except subprocess.TimeoutExpired:
        return False
    files = [f for f in glob.glob(os.path.join(os.path.dirname(out), "song.*"))
             if not f.endswith(".part") and os.path.getsize(f) > 100_000]
    return bool(files)

def download(track: Track) -> str:
    cache = os.path.expanduser("~/.cache/lirik/audio")
    os.makedirs(cache, exist_ok=True)
    for old in glob.glob(os.path.join(cache, "*")):
        try: os.remove(old)
        except OSError: pass
    ytdlp = os.path.expanduser("~/bin/yt-dlp")
    if not os.path.exists(ytdlp):
        ytdlp = shutil.which("yt-dlp") or ""
    if not ytdlp:
        raise AudioError("yt-dlp tidak ditemukan.", hint="pip install -U yt-dlp")
    out = os.path.join(cache, "song.%(ext)s")
    queries = [
        f"ytsearch10:{track.title} {track.artist} official audio",
        f"ytsearch10:{track.title} {track.artist} audio",
        f"ytsearch10:{track.artist} {track.title}",
    ]
    # First pass: duration-matched. Second pass: anything that downloads.
    for duration in (track.duration, None):
        for query in queries:
            if _try(ytdlp, out, query, duration):
                files = glob.glob(os.path.join(cache, "song.*"))
                return sorted(files, key=os.path.getmtime, reverse=True)[0]
            for old in glob.glob(os.path.join(cache, "*")):
                try: os.remove(old)
                except OSError: pass
    raise AudioError("Audio lagu ini nggak bisa didownload, coba versi lain di hasil pencarian.")
