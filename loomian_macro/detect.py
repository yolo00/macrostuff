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


# Deretan 8 tombol menu atas: pusat tiap tombol (y=47, jarak 75 px dari x=420).
# Di area gelap (mis. Uhnne Fair) tombol transparan bercampur latar sehingga
# warna tombol pertama saja tidak cocok; deretan dikenali dari saturasi + variasi
# hue. Terukur di overworld gelap: 7-8 tombol berwarna, 6 hue bin berbeda;
# battle dan layar tangkap: 0 tombol.
MENU_ROW_CENTERS = tuple(420 + 75 * i for i in range(8))
MENU_ROW_Y = (38, 58)
MENU_ROW_HALF = 10
MENU_ROW_MIN_SAT = 70       # saturasi HSV (0-255) minimal tombol berwarna
MENU_ROW_MIN_VAL = 110
MENU_ROW_MIN_BUTTONS = 6    # dari 8
MENU_ROW_MIN_HUES = 4       # jumlah hue bin (lebar 10) berbeda minimal


def menu_row_visible(ctx):
    """Deretan tombol menu atas tampil (juga di area gelap)."""
    cv2, np = vision._cv()
    y0, y1 = MENU_ROW_Y
    x0 = MENU_ROW_CENTERS[0] - MENU_ROW_HALF
    x1 = MENU_ROW_CENTERS[-1] + MENU_ROW_HALF
    img = vision.grab_ref(ctx, (x0, y0, x1, y1))
    hsv = cv2.cvtColor(np.ascontiguousarray(img), cv2.COLOR_BGR2HSV)
    hues = set()
    count = 0
    for cx in MENU_ROW_CENTERS:
        lo = cx - MENU_ROW_HALF - x0
        h, sat, val = hsv[:, lo:lo + 2 * MENU_ROW_HALF].reshape(-1, 3).mean(0)
        if sat >= MENU_ROW_MIN_SAT and val >= MENU_ROW_MIN_VAL:
            count += 1
            hues.add(int(h) // 10)
    return count >= MENU_ROW_MIN_BUTTONS and len(hues) >= MENU_ROW_MIN_HUES


def menu_visible(ctx):
    """Menu atas overworld tampil (battle dan semua dialog akhir sudah selesai)."""
    return (
        vision.color_fraction(
            ctx, MENU_BUTTON_ROI, MENU_BUTTON_COLORS, MENU_BUTTON_TOL
        )
        >= MENU_BUTTON_MIN
        or menu_row_visible(ctx)
    )
