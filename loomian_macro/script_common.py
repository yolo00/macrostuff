"""Bagian yang dipakai bersama oleh konfigurasi beberapa script: daftar pilihan
move, posisi tiap move di layar, dan pembaca nilai konfigurasi yang aman.

Nilai konfigurasi bisa saja rusak (JSON diedit tangan, pilihan lama yang sudah
dihapus), jadi script membacanya lewat fungsi di sini: nilai tak terbaca
diganti default, angka dipotong ke rentang yang diizinkan.
"""

import math

# Label pilihan move di UI konfigurasi. Nomor mengikuti urutan membaca layar:
# 1 kiri atas, 2 kanan atas, 3 kiri bawah, 4 kanan bawah.
MOVE_CHOICES = ["1 - Kiri atas", "2 - Kanan atas", "3 - Kiri bawah", "4 - Kanan bawah"]

# Kotak klik tiap move di menu pilih move (x1, y1, x2, y2), acuan 1366x768
# (move-positition1.png).
MOVE_BOXES = {
    1: (503, 494, 723, 549),
    2: (1064, 487, 1267, 560),
    3: (505, 584, 718, 643),
    4: (1066, 580, 1268, 641),
}


def move_slot(value, default):
    """Nomor move 1-4 dari '3 - Kiri bawah', '3', atau 3. Tak terbaca atau di
    luar 1-4: default."""
    try:
        slot = int(str(value).split()[0])
    except (ValueError, IndexError):
        return default
    return slot if slot in MOVE_BOXES else default


def move_label(slot):
    """Label UI untuk nomor move (dipakai di log)."""
    return MOVE_CHOICES[slot - 1]


def to_float(value, default, lo=None, hi=None):
    """Angka desimal dari value, dipotong ke [lo, hi]. Tak terbaca: default."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(number):
        return default
    if lo is not None:
        number = max(lo, number)
    if hi is not None:
        number = min(hi, number)
    return number


def to_int(value, default, lo=None, hi=None):
    """Bilangan bulat dari value (dibulatkan), dipotong ke [lo, hi]. Tak
    terbaca: default."""
    number = to_float(value, None, lo, hi)
    if number is None or math.isinf(number):
        return default
    return int(round(number))
