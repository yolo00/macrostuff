# Loomian Macro

Macro eksternal untuk Loomian Legacy (Roblox). Hanya mensimulasikan mouse dari
luar game. Windows 10/11, Python 3.9+, tanpa library tambahan.

## Menjalankan

```
cd loomian_macro
python main.py        # atau double-click run.bat
```

## Cara pakai

1. Buka Roblox (jendela berjudul "Roblox", layar 1366x768, Roblox memenuhi layar).
2. Pilih script di daftar.
3. Tekan **Start** atau **Ctrl+Shift+Alt+P** (tombol yang sama untuk stop).
4. Saat mulai: Roblox difokuskan, kursor langsung ke tengah layar, script jalan.
   Script berhenti otomatis saat selesai, atau kapan saja lewat Stop / hotkey.

Macro berhenti sendiri kalau Roblox kehilangan fokus di tengah jalan.

## Script

| Nama | Isi |
|------|-----|
| Heal Loomian | Klik meja heal, tunggu 1.5 dtk, klik Yes. Tanpa image recognition. |

Koordinat ada di `scripts/heal.py` (acuan 1366x768, otomatis diskalakan kalau
resolusi lain). Kalau klik meleset, ubah `TABLE_HITBOX`, `TABLE_CLICK_REL`,
`YES_HITBOX`, atau `DIALOG_DELAY` di file itu.

## Struktur

- `main.py` - UI (tkinter) dan hotkey.
- `runner.py` - Context (gerak mouse bertahap, klik, wait yang bisa di-stop) dan Runner.
- `winio.py` - semua pemanggilan Windows API (ctypes).
- `scripts/` - tiap script punya `NAME`, `DESCRIPTION`, `run(ctx)`.
