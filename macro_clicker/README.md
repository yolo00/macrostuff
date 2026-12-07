# MacroClicker

Aplikasi macro click ringan untuk Windows 10/11.

---

## Cara Pakai (Pertama Kali)

### Syarat
- Windows 10 / 11
- Python 3.9+ sudah terinstall  
  → Download: https://python.org/downloads  
  → **Wajib centang "Add Python to PATH"** saat install

### Langkah
1. Ekstrak semua file ke satu folder
2. Double-click **BUILD.bat**
3. Tunggu proses selesai (1-3 menit)
4. File **`dist\MacroClicker.exe`** siap dipakai!

> Setelah `.exe` jadi, Python tidak perlu lagi diinstall di komputer lain yang mau pakai.

---

## Cara Pakai Aplikasi

### Main Toolbar
| Tombol | Fungsi |
|--------|--------|
| ➕ Tambah | Buat click point baru di tengah layar |
| ➖ Hapus | Hapus click point terakhir |
| ▶ Play | Mulai eksekusi semua click secara berurutan |
| ⏹ Stop | Hentikan eksekusi |
| 👁 Hide/Show | Sembunyikan/tampilkan semua click point |
| ⚙ Option | Pengaturan global (loop, hotkey) |
| 💾 Save | Simpan setup ke file .json |
| 📂 Load | Load setup dari file .json |

### Click Point (Lingkaran)
- **Drag** → pindahkan ke posisi yang diinginkan
- **Klik** → buka konfigurasi titik tersebut

### Konfigurasi Tiap Click
| Setting | Keterangan |
|---------|------------|
| Urutan | Ubah posisi urutan click ini (otomatis geser yang lain) |
| Durasi click | Berapa lama tombol mouse ditahan (ms/s) |
| Interval | Jeda sebelum lanjut ke click berikutnya |
| Area radius | Randomize posisi dalam radius X pixel (0 = tepat) |
| Hapus Click Ini | Hapus titik ini & re-nomor otomatis |

### Options Global
| Setting | Keterangan |
|---------|------------|
| Loop | Sekali / Infinite / N kali |
| Loop interval | Jeda antar loop (ms) |
| Pergerakan mouse | **Smooth** (gerak garis lurus) atau **Teleport + tunggu** (pindah diam-diam, lalu tunggu interval) |
| Kecepatan smooth | Lambat / Normal / Cepat (hanya aktif di mode Smooth) |
| Hotkey Play/Stop | F8 / Delete / Ctrl+Shift+Alt+P |

---

## Tips
- Toolbar bisa di-drag dari bagian judul
- Saat **Play**, klik point tidak bisa dikonfigurasi/dipindah
- Saat **Hide**, klik point juga tidak bisa dikonfigurasi
- Setup tersimpan sebagai file `.json` — bisa backup dan share

---

## Troubleshooting

**Aplikasi tidak mau jalan / Windows Defender blokir**  
→ Klik "More info" → "Run anyway" (normal untuk .exe buatan sendiri)

**Klik tidak akurat**  
→ Pastikan display scaling di Windows diset ke 100%, atau coba drag ulang posisi click point

**Hotkey tidak bekerja**  
→ Coba jalankan `MacroClicker.exe` sebagai Administrator (klik kanan → Run as administrator)
