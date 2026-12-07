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

# Layar evolusi: latar ungu/biru jenuh di kiri-kanan dan elips cyan di bawah.
# Diukur: evolusi G<=57 & B>=199 (kiri/kanan), elips G>=168 & B>=238;
# layar lain jauh dari itu.
EVO_LEFT_ROI = (20, 300, 160, 640)
EVO_RIGHT_ROI = (1200, 300, 1340, 640)
EVO_ELLIPSE_ROI = (420, 570, 900, 640)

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


def _is_evo_bg(rgb):
    r, g, b = rgb
    return b >= 180 and g <= 90 and r <= 190


def evolution_visible(ctx):
    """Layar animasi evolusi sedang tampil."""
    if not _is_evo_bg(vision.mean_rgb(ctx, EVO_LEFT_ROI)):
        return False
    if not _is_evo_bg(vision.mean_rgb(ctx, EVO_RIGHT_ROI)):
        return False
    r, g, b = vision.mean_rgb(ctx, EVO_ELLIPSE_ROI)
    return g >= 140 and b >= 200 and r <= 90
