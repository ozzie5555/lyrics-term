# Cara nyalain lyrics-term

```bash
cd ~/workspacegembel
.venv-lirik/bin/python -m lirik
```

Langsung kebuka layar **Cari lagu**: ketik judul/artis, Enter, pilih pakai
panah atas/bawah, Enter lagi. Lirik + musik jalan bareng, tanpa iklan.

## Tombol

| Tombol | Fungsi |
|---|---|
| `s` | cari lagu lain |
| `a` | tambah lagu ke antrian |
| `n` | lagu berikutnya (skip) |
| `a` | tambah ke antrian (otomatis lanjut pas lagu habis) |
| `n` | lagu berikutnya |
| `space` | pause / lanjut |
| `←` / `→` | mundur / maju 5 detik |
| `+` / `-` | volume |
| `[` / `]` | geser lirik -/+ 0,25 detik |
| `r` | reset geseran lirik |
| `q` | keluar |

Catatan: audio lagu terakhir kesimpan di `~/.cache/lirik/audio/` (satu lagu
saja, otomatis keganti pas milih lagu baru).

---

# lyrics-term

Pemutar lirik tersinkron di terminal. Posisi lirik mengikuti jam audio asli (mpv),
bukan timer — jadi tidak ada lagi lirik yang makin melenceng.

## Instalasi

Butuh `mpv` dan Python 3.11+.

```bash
sudo apt install mpv ffmpeg

python3 -m venv .venv
.venv/bin/pip install textual pytest pytest-asyncio
```

## Cara pakai

```bash
# masuk TUI, cari lagu, Enter, lirik + audio jalan
.venv-lirik/bin/python -m lirik
# di dalam TUI tekan s buat cari lagu lain

# lirik + audio lokal
.venv/bin/python -m lirik "Mistletoe" "Justin Bieber" --audio mistletoe.mp3

# lirik saja (tanpa audio), mundur manual
.venv/bin/python -m lirik "Mistletoe" "Justin Bieber"

# pakai file .lrc sendiri
.venv/bin/python -m lirik lagu.lrc --audio lagu.mp3

# lihat versi yang tersedia di LRCLIB, lalu pilih manual
.venv/bin/python -m lirik "Mistletoe" "Justin Bieber" --list
.venv/bin/python -m lirik "Mistletoe" "Justin Bieber" --pick --audio mistletoe.mp3

# geser semua lirik 0.5 detik (misal versi audio beda dari lyric video)
.venv/bin/python -m lirik "Mistletoe" "Justin Bieber" --offset 0.5 --audio mistletoe.mp3
```

## Keybind

| Tombol | Fungsi |
|---|---|
| `a` | tambah ke antrian (otomatis lanjut pas lagu habis) |
| `n` | lagu berikutnya |
| `space` | pause / lanjut |
| `←` / `→` | mundur / maju 5 detik |
| `+` / `-` | volume |
| `[` / `]` | geser lirik −/+ 0.25 detik |
| `r` | reset offset lirik |
| `q` | keluar |

## Perintah berguna

```bash
.venv/bin/python -m lirik --clear-cache      # hapus cache lirik
.venv/bin/python -m lirik --no-cache ...     # abaikan cache sekali ini
.venv/bin/python -m pytest -q                # jalankan test
```

## Struktur

```
lirik/
  cli.py            entry point, argparse
  lrc.py            parser LRC + index_at (mesin sync)
  models.py         Track, LyricLine, Lyrics, PlaybackState
  errors.py         error bertipe
  lyrics/lrclib.py  client LRCLIB
  lyrics/cache.py   cache JSON di ~/.cache/lirik
  audio/mpv.py      controller mpv via IPC socket
  tui/app.py        layar Now Playing
  tui/picker.py     pemilih versi lagu
  tests/            39 test
```

Prinsipnya: `lrc.py` dan `lyrics/` tidak boleh import Textual. Logika bisa
dites tanpa membuka terminal.
