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

# Layar evolusi: latar ungu/biru jenuh di kotak kanan layar (area yang tidak
# pernah tertutup leaderboard saat battle). Diukur: evolusi (dialog "is
# evolving", animasi, setelah evolusi dengan partikel) = 0.91-1.00, layar
# lain <= 0.30.
EVO_ROI = (1236, 117, 1351, 354)
EVO_MIN_FRACTION = 0.70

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


def evolution_visible(ctx):
    """Layar evolusi (latar ungu/biru) sedang tampil."""
    return vision.blue_purple_fraction(ctx, EVO_ROI) >= EVO_MIN_FRACTION


def flash_visible(ctx):
    """Layar hampir putih penuh (kilatan animasi), bukan kotak dialog."""
    return vision.white_fraction(ctx, EVO_ROI) >= 0.5


def menu_visible(ctx):
    """Menu atas overworld tampil (battle dan semua dialog akhir sudah selesai)."""
    return (
        vision.color_fraction(
            ctx, MENU_BUTTON_ROI, MENU_BUTTON_COLORS, MENU_BUTTON_TOL
        )
        >= MENU_BUTTON_MIN
    )
