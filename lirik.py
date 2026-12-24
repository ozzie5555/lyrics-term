#!/usr/bin/env python3
"""Lirik jalan di terminal per baris ngikutin timing (LRCLIB)."""
import json, os, re, shutil, subprocess, sys, time, urllib.parse, urllib.request

def fetch(track, artist):
    q = urllib.parse.urlencode({"track_name": track, "artist_name": artist})
    req = urllib.request.Request(f"https://lrclib.net/api/search?{q}",
                                 headers={"User-Agent": "OzzieLyrics/0.1"})
    with urllib.request.urlopen(req, timeout=15) as r:
        results = json.load(r)
    for item in results:
        if item.get("syncedLyrics"):
            return item
    return None

def parse(synced):
    lines = []
    for raw in synced.splitlines():
        m = re.match(r"\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)", raw)
        if m:
            t = int(m.group(1)) * 60 + float(m.group(2))
            lines.append((t, m.group(3).strip()))
    return sorted(lines)

def main():
    track = sys.argv[1] if len(sys.argv) > 1 else "Mistletoe"
    artist = sys.argv[2] if len(sys.argv) > 2 else "Justin Bieber"
    item = fetch(track, artist)
    if not item:
        print("Lirik sinkron nggak ketemu."); return
    lines = parse(item["syncedLyrics"])
    audio = None
    if "--audio" in sys.argv:
        audio = sys.argv[sys.argv.index("--audio") + 1]
    if "--youtube" in sys.argv:
        # Download dulu (stream langsung sering kena 403), baru putar file-nya
        cache = os.path.expanduser("~/.cache/lyrics-terminal")
        os.makedirs(cache, exist_ok=True)
        out = os.path.join(cache, f"{track} - {artist}.%(ext)s")
        # Bersihkan cache lama biar nggak numpuk
        import glob as _g
        for old in _g.glob(os.path.join(cache, "*")):
            try: os.remove(old)
            except OSError: pass
        print("Download audio dari YouTube...")
        r = subprocess.run([os.path.expanduser("~/bin/yt-dlp"), "-f", "bestaudio/best",
                            "-o", out, f"ytsearch1:{track} {artist} official audio"])
        import glob
        files = sorted(glob.glob(os.path.join(cache, f"{track} - {artist}.*")),
                       key=os.path.getmtime, reverse=True)
        audio = files[0] if files else None
        if not audio:
            print("Download gagal, lirik jalan tanpa musik.")
    player = None
    if audio and not audio.startswith("ytdl://") and not os.path.exists(audio):
        print(f"⚠️ File audio '{audio}' nggak ketemu di folder ini, lirik jalan tanpa musik.")
        audio = None
    if audio:
        for cmd in (["mpv", "--no-video", "--really-quiet", "--no-terminal", "--script-opts=ytdl_hook-ytdl_path=" + os.path.expanduser("~/bin/yt-dlp"), "--ytdl-format=bestaudio/best", audio],
                    ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", audio]):
            if shutil.which(cmd[0]):
                player = subprocess.Popen(cmd)
                break
        if not player:
            print("mpv/ffplay nggak ketemu, install dulu: sudo apt install mpv")
    print(f"\n🎵 {item['trackName']} — {item['artistName']}")
    print("Putar lagunya sekarang, lirik jalan ngikutin timing. Ctrl+C buat berhenti.\n")
    start = time.monotonic()
    try:
        for t, text in lines:
            wait = t - (time.monotonic() - start)
            if wait > 0:
                time.sleep(wait)
            if text:
                colors = ["\033[96m", "\033[95m", "\033[93m", "\033[92m", "\033[94m"]
                color = colors[int(t) % len(colors)]
                stamp = f"\033[90m[{int(t//60):02d}:{int(t%60):02d}]\033[0m "
                sys.stdout.write(stamp + color)
                for ch in text:
                    sys.stdout.write(ch); sys.stdout.flush()
                    time.sleep(0.03)
                sys.stdout.write("\033[0m\n")
    except KeyboardInterrupt:
        print("\nBerhenti.")
    finally:
        if player:
            player.terminate()

if __name__ == "__main__":
    main()

# --- Mode musik: putar audio barengan lirik ---
# Pakai: python3 lyrics.py "Mistletoe" "Justin Bieber" --audio mistletoe.mp3
# Butuh mpv atau ffplay di laptop (sudo apt install mpv).
