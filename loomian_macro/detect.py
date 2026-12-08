"""Detektor kondisi layar Loomian Legacy (dipakai bersama oleh banyak script).

Semua angka diukur dari screenshot 1366x768 dengan Roblox memenuhi layar.
Ambang dipilih di tengah antara skor "ada" dan "tidak ada" yang terukur.
"""

import vision

# Kotak dialog putih di atas layar. Diukur: ada = 0.87-0.95, tidak ada <= 0.06.
DIALOG_ROI = (180, 104, 1040, 232)
DIALOG_MIN_WHITE = 0.60

# Tombol X merah di pojok profil pemain. Diukur: ada = 0.72, tidak ada = 0.
PROFILE_X_ROI = (1017, 159, 1066, 209)
PROFILE_X_CENTER = (1041, 184)
PROFILE_X_MIN_RED = 0.35

# Kotak kanan atas: tidak pernah tertutup leaderboard saat battle. Dipakai untuk
# mengenali kilatan putih layar penuh (animasi evolusi), bukan kotak dialog.
FLASH_ROI = (1236, 117, 1351, 354)
FLASH_MIN_WHITE = 0.50

# Layar hitam penuh di tengah fade (battle -> evolusi, antar evolusi, evolusi ->
# overworld). Kotak kanan bawah dipilih supaya tidak tertutup jendela app di
# tengah-kiri layar. Diukur: hitam penuh = 1.00 (kanal maks <= 2), layar lain
# <= 0.35 pada ambang kanal maks <= 24 (adegan malam tergelap).
BLACK_ROI = (800, 400, 1150, 700)
BLACK_MAX_CHANNEL = 16
BLACK_MIN_FRACTION = 0.97

# Menu atas overworld; tombol paling kiri (biru, ikon play) muncul duluan.
# Diukur: ada = 0.87, tidak ada (battle, learn, evolusi) <= 0.003.
# Tombol memakai warna datar (92,185,231) dan ikon (76,153,192).
MENU_BUTTON_ROI = (391, 31, 451, 66)
MENU_BUTTON_COLORS = ((92, 185, 231), (76, 153, 192))
MENU_BUTTON_TOL = 14
MENU_BUTTON_MIN = 0.60

TEMPLATE_THRESHOLD = 0.85


def template_visible(ctx, template, roi, threshold=TEMPLATE_THRESHOLD):
    score, _x, _y = vision.find(ctx, template, roi, threshold)
    return score >= threshold


def dialog_visible(ctx):
    """Kotak dialog putih di atas layar sedang tampil."""
    return vision.white_fraction(ctx, DIALOG_ROI) >= DIALOG_MIN_WHITE


def profile_open(ctx):
    """Profil pemain terbuka (tombol X merah tampil)."""
    return vision.red_fraction(ctx, PROFILE_X_ROI) >= PROFILE_X_MIN_RED


def flash_visible(ctx):
    """Layar hampir putih penuh (kilatan animasi), bukan kotak dialog."""
    return vision.white_fraction(ctx, FLASH_ROI) >= FLASH_MIN_WHITE


def black_visible(ctx):
    """Layar hitam penuh (puncak fade antar adegan)."""
    return (
        vision.dark_fraction(ctx, BLACK_ROI, BLACK_MAX_CHANNEL) >= BLACK_MIN_FRACTION
    )


def menu_visible(ctx):
    """Menu atas overworld tampil (battle dan semua dialog akhir sudah selesai)."""
    return (
        vision.color_fraction(
            ctx, MENU_BUTTON_ROI, MENU_BUTTON_COLORS, MENU_BUTTON_TOL
        )
        >= MENU_BUTTON_MIN
    )
