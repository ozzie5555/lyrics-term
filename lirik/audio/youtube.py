"""Download audio from YouTube to a one-song cache (streaming hits 403)."""
from __future__ import annotations
import glob, os, shutil, subprocess
from ..errors import AudioError
from ..models import Track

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
    query = f"ytsearch1:{track.title} {track.artist} official audio"
    r = subprocess.run([ytdlp, "-f", "bestaudio/best", "-o", out, query],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
    files = sorted(glob.glob(os.path.join(cache, "song.*")), key=os.path.getmtime, reverse=True)
    if r.returncode != 0 or not files:
        raise AudioError("Download audio dari YouTube gagal.")
    return files[0]
