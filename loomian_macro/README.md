# Loomian Macro

Macro eksternal untuk Loomian Legacy (Roblox). Hanya mensimulasikan mouse dan
keyboard dari luar game, membaca layar, dan (Auto Encounter) mendengarkan audio
keluaran Windows. Windows 10/11, Python 3.9+.

## Menjalankan

```
cd loomian_macro
pip install -r requirements.txt   # sekali saja (mss, numpy, opencv, audio)
python main.py                    # atau double-click run.bat
```

Script Heal Loomian tidak butuh library tambahan; Auto Encounter butuh (termasuk
PyAudioWPatch untuk mendengarkan audio game).

## Cara pakai

1. Buka Roblox (jendela berjudul "Roblox", layar 1366x768, Roblox memenuhi layar).
2. Pilih script di daftar.
3. Tekan **Start** atau **Ctrl+Shift+Alt+P** (tombol yang sama untuk stop).
4. Saat mulai: Roblox difokuskan, kursor langsung ke tengah layar, script jalan.
   Script berhenti otomatis saat selesai, atau kapan saja lewat Stop / hotkey.

Macro berhenti sendiri kalau Roblox kehilangan fokus di tengah jalan.

## Jendela app

- Kiri: daftar script dan deskripsinya. Kanan: log berstempel waktu (500 baris
  terakhir, bisa di-scroll). Di atas: Start, Stop, dan opsi **Always on top**.
- Always on top menaruh jendela app di atas Roblox. Pengaman: kalau jendela
  menutupi area klik atau deteksi script saat Start, opsi dimatikan otomatis
  dan log memberi tahu. Area itu didaftar di `KEEP_CLEAR` tiap script. Untuk
  Auto Battle Ray, area kosong ada di tengah-kiri layar (sekitar x 180-780,
  y 240-560 pada 1366x768); jendela default (560x250) muat di sana.

## Script

| Nama | Isi |
|------|-----|
| Heal Loomian | Klik meja heal, tunggu 1.5 dtk, klik Yes. Tanpa image recognition. |
| Auto Encounter v2.0.0 | Berdiri di rumput dulu. Shift+Q (auto walk), lalu loop: layar hitam = encounter mulai, tunggu tombol Run sambil mendengarkan suara gleam, klik Run, tunggu layar hitam selesai. **Berhenti + bip kalau terdengar gleam.** Berhenti juga kalau 180 dtk tanpa encounter. |
| Auto Battle Ray v1 | Dekati Ray (menutupi sisi kanan layar). Loop: klik Ray, skip dialog, Yes, 3x (Fight, move kanan atas, bersihkan dialog learn, No pada switch), klik semua dialog akhir (kalah Ray, evolusi) sampai menu atas tampil, ulang. |

## Auto Encounter v2

Alur ditentukan dari layar hitam penuh (`detect.black_visible`), bukan waktu
tunggu tetap:

1. **Jalan**: auto walk; layar hitam penuh = encounter dimulai.
2. **Battle**: sejak layar hitam, macro mendengarkan suara gleam sambil menunggu
   tombol Run (template `assets/run_button.png`). Dari rekaman, suara gleam
   berbunyi 1-2,5 dtk **sebelum** Run tampil. Gleam terdengar -> berhenti, bip
   3x, Run tidak diklik. Dicek lagi tepat sebelum klik (`GLEAM_GRACE`).
3. **Keluar**: setelah klik Run, tunggu layar hitam muncul lalu hilang, ulang.

Kalau layar hitam tidak terlihat tapi Run tampil, encounter tetap dianggap
berjalan. Kalau layar hitam tidak muncul setelah Run, ada peringatan di log dan
macro lanjut setelah `EXIT_BLACK_TIMEOUT` (6 dtk). Macro berhenti dengan pesan
kalau: Run tidak tampil 60 dtk setelah encounter dimulai, penangkap audio mati
(lebih aman berhenti daripada kabur dari gleam), atau 180 dtk tanpa encounter.

Deteksi gleam (`audio.py`): audio keluaran default Windows ditangkap lewat WASAPI
loopback (bukan mikrofon), lalu dicari dua nada murni yang berbunyi bersamaan,
~2087 Hz dan ~8383 Hz. Yang dihitung rasio puncak terhadap sekitarnya (ambang
18 dB), jadi volume game tidak berpengaruh. Syarat pakai:

- Audio Roblox harus keluar lewat speaker/headphone **default** Windows. Kalau
  ganti output di tengah jalan, Stop lalu Start lagi.
- Matikan suara aplikasi lain (YouTube, musik) saat macro jalan.
- Saat benar-benar hening Windows tidak mengirim data audio; itu normal.

Parameter ada di `scripts/auto_encounter.py` (`THRESHOLD`, `POLL_INTERVAL`,
`GLEAM_GRACE`, `*_TIMEOUT`) dan `audio.py` (`GLEAM_FREQS`, `RATIO_DB`,
`HITS_NEEDED`). Untuk mengecek sampel audio baru tanpa game:

```
ffmpeg -i sampel.mp4 -vn -ac 1 sampel.wav
python gleam_check.py sampel.wav
```

Menekan Stop tidak mematikan auto walk di game; tekan Shift+Q sendiri.

Heal Loomian: koordinat ada di `scripts/heal.py` (acuan 1366x768, otomatis diskalakan kalau
resolusi lain). Kalau klik meleset, ubah `TABLE_HITBOX`, `TABLE_CLICK_REL`,
`YES_HITBOX`, atau `DIALOG_DELAY` di file itu.

## Struktur

- `main.py` - UI (tkinter) dan hotkey.
- `runner.py` - Context (gerak mouse bertahap, klik, wait yang bisa di-stop) dan Runner.
- `winio.py` - semua pemanggilan Windows API (ctypes): mouse, keyboard, screenshot.
- `vision.py` - template matching.
- `audio.py` - tangkap audio game (loopback) dan deteksi suara gleam.
- `gleam_check.py` - uji detektor gleam pada file WAV.
- `assets/` - gambar template.
- `scripts/` - tiap script punya `NAME`, `DESCRIPTION`, `run(ctx)`.

## Auto Battle Ray v1

Semua koordinat dan waktu ada di blok konstanta `scripts/auto_battle_ray.py`
(acuan 1366x768). Deteksi layar ada di `detect.py` (dialog putih, tombol X
profil, layar evolusi) dan template di `assets/`.

- Klik berulang memakai jeda 0,15 detik setelah tiap klik (`CLICK_INTERVAL`).
- Ronde 1-2 diakhiri pertanyaan switch (klik No); ronde ke-3 (`ROUNDS`)
  langsung ke akhir battle.
- Dialog learn tidak lagi memakai jumlah klik tetap: macro mengklik satu kali
  (di tombol No) selama kotak dialog putih atau pilihan Yes/No masih tampil.
  Ronde 1-2 berhenti begitu pertanyaan switch muncul (dicek sebelum tiap klik).
- Akhir battle (setelah Loomian ke-3) memakai satu loop: klik dialog yang
  muncul (learn, kalah Ray, "is evolving", hasil evolusi, Yes/No dijawab No)
  sampai tombol biru paling kiri menu atas tampil stabil `MENU_STABLE` (1 dtk).
  Menu atas hanya tampil setelah semuanya selesai, jadi itu penanda selesai.
  Fade hitam dan animasi evolusi (~20 dtk, tanpa dialog) hanya ditunggu; kilatan
  putih layar penuh tidak diklik. Berapa pun jumlah evolusi tertangani.
  Jumlah evolusi di log dihitung dari momen layar hitam penuh (`detect.BLACK_ROI`):
  battle -> evolusi 1, antar evolusi, evolusi terakhir -> overworld, jadi
  evolusi = hitam - 1 (tanpa evolusi hanya 1 hitam). Log menampilkan "Battle
  selesai" lalu "Evolusi #n selesai" pada tiap layar hitam. Batas `FINISH_TIMEOUT` (360 dtk).
- Kalau saat menantang Ray masih ada dialog sisa, dibersihkan dulu supaya
  tidak menekan Yes pada pilihan "Reassign moves".
- Kalau sesuatu tidak muncul sesuai harapan (menu battle, pilihan Yes/No,
  pertanyaan switch), macro berhenti dengan pesan, bukan klik buta.
