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
