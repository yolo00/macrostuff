# Loomian Macro

Macro eksternal untuk Loomian Legacy (Roblox). Hanya mensimulasikan mouse dari
luar game. Windows 10/11, Python 3.9+.

## Menjalankan

```
cd loomian_macro
pip install -r requirements.txt   # sekali saja (mss, numpy, opencv)
python main.py                    # atau double-click run.bat
```

Script Heal Loomian tidak butuh library tambahan; Auto Encounter butuh.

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
| Auto Encounter v1 | Berdiri di rumput dulu. Shift+Q (auto walk), lalu loop: cari tombol Run di layar, klik, tunggu ~3,5 dtk. Berhenti kalau 180 dtk tanpa encounter. |

Auto Encounter mengenali tombol Run dengan template matching
(`assets/run_button.png`, diukur di 1366x768). Parameter ada di
`scripts/auto_encounter.py` (`THRESHOLD`, `EXIT_DELAY`, `NO_ENCOUNTER_TIMEOUT`).
Menekan Stop tidak mematikan auto walk di game; tekan Shift+Q sendiri.

Heal Loomian: koordinat ada di `scripts/heal.py` (acuan 1366x768, otomatis diskalakan kalau
resolusi lain). Kalau klik meleset, ubah `TABLE_HITBOX`, `TABLE_CLICK_REL`,
`YES_HITBOX`, atau `DIALOG_DELAY` di file itu.

## Struktur

- `main.py` - UI (tkinter) dan hotkey.
- `runner.py` - Context (gerak mouse bertahap, klik, wait yang bisa di-stop) dan Runner.
- `winio.py` - semua pemanggilan Windows API (ctypes): mouse, keyboard, screenshot.
- `vision.py` - template matching.
- `assets/` - gambar template.
- `scripts/` - tiap script punya `NAME`, `DESCRIPTION`, `run(ctx)`.
