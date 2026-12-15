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
| Auto Encounter v2.4.1 | Berdiri di rumput dulu. Shift+Q (auto walk), lalu loop: layar hitam = encounter mulai, tunggu tombol Run sambil mendengarkan suara gleam dan musik encounter, klik Run, tunggu layar hitam selesai. **Bip + catat log kalau terdengar gleam, musik roam, atau musik corrupt** (boleh bersamaan). Gleam/roam: auto Spare lalu tangkap (lihat di bawah); corrupt: auto kalahkan dengan Move Serang; musik tak dikenal: berhenti. Berhenti juga kalau 180 dtk tanpa encounter. Move Spare, yang dicek (Roam / Gleam / Corrupt), batas lemparan/Spare dan lainnya bisa diatur di konfigurasi script. |
| Auto Battle Ray v1 | Dekati Ray (menutupi sisi kanan layar). Loop: klik Ray, skip dialog, Yes, 3x (Fight, move pilihan, bersihkan dialog learn, No pada switch), klik semua dialog akhir (kalah Ray, evolusi) sampai menu atas tampil, ulang. Move serang, jumlah ronde, jeda klik, dan batas percobaan bisa diatur di konfigurasi script. |
| Auto Raid v1.1 | Menu raid sudah terbuka dan avatar menghadap gerbang. Loop: klik + Host, pilih raid (1-6), Start, lalu serang (Fight + move pilihan) selama menu Fight tampil sampai tombol OK (Raid Rewards) muncul, klik OK, tunggu keluar raid, tahan S lalu W agar menu raid terbuka lagi. Untuk 1 Loomian carry. Berhenti kalau 80 dtk tanpa menu Fight / OK. Mode Solo, Duo : Host / Player 1 (buka lobby Open, tunggu player 2, Ready), atau Duo : Player 2 (klik lobby kuning, Ready). Raid, move serang, timeout, durasi S/W, MAX_RAIDS, dan LOBBY_WAIT_TIMEOUT bisa diatur di konfigurasi script. |

## Konfigurasi script

Klik ikon disc di kartu script (tab Battle) untuk membuka konfigurasinya;
pilihan tersimpan di `database/config/script_settings.json` dan diterapkan saat
Start. Daftar opsi tiap script, aturan validasi (mis. Move Spare tidak boleh
sama dengan Move Serang), dan cara menambah opsi ke script lain ada di
`Panduan_Konfigurasi_Script.txt`.

## Kalahkan corrupt (v2.4.0, belum diuji di game asli)

Kalau musik corrupt terdengar (boleh bersama gleam) dan `AUTO_KILL_CORRUPT`
aktif: tunggu menu battle (teks Items), lalu Fight -> Move Serang diulang selama
menu battle tampil (maks `MAX_ATTACKS`); dialog putih dan pilihan Yes/No learn
diklik (sama dengan Auto Battle Ray); selesai kalau menu atas overworld tampil
stabil 1 dtk setelah minimal satu serangan. Lalu dicatat di log dan
`hunt_log.txt` dan macro lanjut berburu. Tanpa kemajuan 90 dtk (mis. Loomian
sendiri kalah) macro berhenti dengan pesan.

## Auto Encounter v2

Alur ditentukan dari layar hitam penuh (`detect.black_visible`), bukan waktu
tunggu tetap:

1. **Jalan**: auto walk; layar hitam penuh = encounter dimulai.
2. **Battle**: sejak layar hitam, macro mendengarkan gleam dan musik encounter
   sambil menunggu tombol Run (template `assets/run_button.png`). Gleam dan
   musik terdengar sebelum Run tampil. Kalau gleam, roam, atau corrupt
   terdengar (boleh bersamaan): bip 3x, catat, Run tidak diklik. Gleam/roam saja
   lanjut ke capture; corrupt / musik tak dikenal berhenti.
   Dicek lagi tepat sebelum klik (`GLEAM_GRACE`).
3. **Keluar**: setelah klik Run, tunggu layar hitam muncul lalu hilang, lalu menu atas
   overworld tampil stabil (`EXIT_MENU_TIMEOUT`, 10 dtk), ulang.

Kalau layar hitam tidak terlihat tapi Run tampil, encounter tetap dianggap
berjalan. Kalau layar hitam tidak muncul setelah Run, ada peringatan di log dan
macro lanjut setelah `EXIT_BLACK_TIMEOUT` (6 dtk). Macro berhenti dengan pesan
kalau: Run tidak tampil 60 dtk setelah encounter dimulai, penangkap audio mati
(lebih aman berhenti daripada kabur dari encounter langka), atau 180 dtk tanpa
encounter.

**Capture (v2.2.1; v2.2.0 sudah diuji pengguna dengan gleam sendiri).** Syarat: Loomian pertama punya
Spare di move yang dipilih di konfigurasi (default move 3, kiri bawah) dan disc pertama di menu Items adalah disc yang
dipakai. Alur: Fight, move Spare, tunggu menu battle, cek bar HP foe (`HP_STRIP`,
isi bar <5% = rendah); ulang sampai rendah (maks `MAX_SPARES`, 0 = tak terbatas). Lalu Items,
tunggu menu kuning selesai fade, klik disc pertama, klik Use; ulang sampai
prompt nickname (`assets/nickname_no.png`) muncul (maks `MAX_THROWS`, 0 = tak terbatas), klik No,
bersihkan dialog akhir sampai menu atas overworld tampil. Akhir encounter di tengah
capture dikenali dari menu atas (bukan layar hitam: area gelap seperti Uhnne Fair
membuat layar hampir hitam di tengah battle). Kalau menu atas tampil di tengah
Spare/lempar (foe kabur atau kalah) encounter dianggap selesai: dicatat di log dan
`hunt_log.txt`, bip, lalu menunggu encounter berikutnya. Dialog putih (exp, learn)
setelah foe kalah diklik. Menu atas dikenali dari warna tombol pertama atau dari
deretan 8 tombol berwarna (`detect.menu_row_visible`, tahan area gelap). Setelah tangkapan macro juga lanjut berburu
(`CONTINUE_AFTER_CAPTURE`, default menyala; auto walk tidak ditekan ulang, kalau jalannya
berhenti macro berhenti setelah `NO_ENCOUNTER_TIMEOUT`, default 180 dtk tanpa encounter).
Berhenti dengan pesan kalau menu tidak kembali dalam 45 dtk (dialog yang butuh
klik, Loomian kalah). Semua koordinat/ambang ada di konstanta atas
`scripts/auto_encounter.py`; AUTO_CAPTURE mati (konfigurasi) mengembalikan perilaku v2.1.0.

**Catatan temuan.** Saat berhenti, log di jendela app dan file `hunt_log.txt`
(folder loomian_macro, tidak masuk git) berisi jenis temuan (GLEAM, ROAM,
CORRUPT, bisa lebih dari satu) beserta skor musik. Setelah pemicu pertama macro
masih mendengarkan sampai Run tampil supaya gleam yang menumpuk dengan
roam/corrupt ikut tercatat. Tiap encounter biasa juga mencatat skor musiknya di
log, berguna untuk menyetel ambang.

**Lagu wild tambahan.** `assets/music_ref.json` berisi wild, roam, corrupt, dan
wild2 (Uhnne Fair, dari mp3). Nama selain roam/corrupt dianggap encounter biasa.
Tambah lagu lain: `python build_music_ref.py --add wild3=lagu.mp3` (butuh ffmpeg
untuk non-WAV; rata-rata global dan lagu lain tidak berubah).

**Deteksi gleam** (`audio.py`): audio keluaran default Windows ditangkap lewat
WASAPI loopback (bukan mikrofon), lalu dicari dua nada murni yang berbunyi
bersamaan, ~2087 Hz dan ~8383 Hz. Yang dihitung rasio puncak terhadap
sekitarnya (ambang 12 dB, spektrum dirata-ratakan 3 frame, 4 dari 8 frame),
jadi volume game tidak berpengaruh.

**Deteksi musik** (`audio.py`, `assets/music_ref.json`): tiap encounter memutar
lagu dari awal (fade-in, mulai ~1 dtk sebelum layar hitam penuh). Mulai 0,8 dtk
setelah layar hitam (melewati fade-in, jadi chord pertama yang tak terdengar
tidak masalah), bentuk spektrum 48 pita dicocokkan dengan 20 dtk pertama lagu
referensi wild/roam/corrupt pada offset yang masuk akal. Perlu minimal 2,5 dtk
audio; keputusan biasanya jatuh sebelum Run tampil. Lagu dikenali kalau skor
>= 0,50 dan selisih dengan lagu kedua >= 0,25. Kalau tidak dikenali macro tetap
berhenti (`STOP_ON_UNKNOWN`; matikan di konfigurasi kalau musik tidak dikenali
ingin diperlakukan seperti wild). Pengenalan musik mati otomatis kalau Roam dan
Corrupt sama-sama tidak dicek di konfigurasi (gleam tetap jalan kalau dicek).
Yang tidak dicek tidak menghentikan macro; kalau terdengar, log mencatat
"terdengar tapi tidak dicek".

Syarat pakai:

- Audio Roblox harus keluar lewat speaker/headphone **default** Windows, dan
  musik game menyala. Kalau ganti output di tengah jalan, Stop lalu Start lagi.
- Matikan suara aplikasi lain (YouTube, musik) saat macro jalan.
- Saat benar-benar hening Windows tidak mengirim data audio; itu normal.

Parameter lain ada di `scripts/auto_encounter.py` (`THRESHOLD`, `POLL_INTERVAL`,
`GLEAM_GRACE`, `*_TIMEOUT`) dan `audio.py`
(`GLEAM_FREQS`, `RATIO_DB`, `HITS_NEEDED`, `MUSIC_*`). Cek sampel tanpa game:

```
ffmpeg -i sampel.mp4 -vn -ac 1 sampel.wav
python gleam_check.py sampel.wav            # suara gleam
python music_check.py sampel.wav 1.0        # musik; 1.0 = detik layar hitam di rekaman
```

Referensi musik dibuat ulang (mis. kalau musik game berubah) dari WAV lagu:

```
python build_music_ref.py wild=wild.wav roam=roam.wav corrupt=corrupt.wav
```

Cukup 20 detik pertama yang dipakai; tiap file bisa berupa lagu penuh.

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
- `gleam_check.py`, `music_check.py` - uji detektor gleam / pengenal musik pada file WAV.
- `build_music_ref.py` - buat `assets/music_ref.json` dari WAV lagu.
- `assets/` - gambar template.
- `scripts/` - tiap script punya `NAME`, `DESCRIPTION`, `run(ctx)`.

## Auto Battle Ray v1

Semua koordinat dan waktu ada di blok konstanta `scripts/auto_battle_ray.py`
(acuan 1366x768). Deteksi layar ada di `detect.py` (dialog putih, tombol X
profil, layar evolusi) dan template di `assets/`.

- Move serang dipilih di konfigurasi script (`MOVE_SLOT`: 1 kiri atas, 2 kanan
  atas, 3 kiri bawah, 4 kanan bawah; default 2). Posisi tiap move ada di
  `MOVE_BOXES` di `script_common.py` (klik di tengah kotak).
- Klik berulang memakai jeda 0,15 detik setelah tiap klik (`CLICK_INTERVAL`,
  konfigurasi).
- Ronde 1-2 diakhiri pertanyaan switch (klik No); ronde terakhir (`ROUNDS`,
  konfigurasi, default 3) langsung ke akhir battle.
- Opsi konfigurasi lain: `TRAINER_CLICK_ATTEMPTS`, `MAX_EXTRA_SKIPS`,
  `DIALOG_SKIP_CLICKS`, `ATTACK_WAIT`.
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
