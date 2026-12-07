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
| Auto Battle Ray v1 | Dekati Ray (menutupi sisi kanan layar). Loop: klik Ray, skip dialog, Yes, 3x (Fight, move kanan atas, skip learn, No pada switch), skip dialog akhir, cek dan tangani evolusi, ulang. |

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

## Auto Battle Ray v1

Semua koordinat dan waktu ada di blok konstanta `scripts/auto_battle_ray.py`
(acuan 1366x768). Deteksi layar ada di `detect.py` (dialog putih, tombol X
profil, layar evolusi) dan template di `assets/`.

- Klik berulang memakai jeda 0,15 detik setelah tiap klik (`CLICK_INTERVAL`).
- Ronde 1-2 diakhiri pertanyaan switch (klik No); ronde ke-3 (`ROUNDS`)
  langsung ke dialog akhir battle.
- Klik skip learn (19x) berhenti lebih awal kalau pertanyaan switch sudah
  muncul, supaya tidak menekan Yes.
- Waktu evolusi muncul belum terukur: macro menunggu sampai `EVO_CHECK_TIMEOUT`
  (8 dtk) setelah dialog akhir. Status bar menampilkan "Evolusi #n muncul X dtk
  setelah mulai cek" untuk kalibrasi.
- Kalau sesuatu tidak muncul sesuai harapan (menu battle, pilihan Yes/No,
  pertanyaan switch), macro berhenti dengan pesan, bukan klik buta.
