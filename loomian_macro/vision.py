"""Deteksi layar: template matching (OpenCV) pada area kecil layar.

cv2/numpy di-import saat dipakai, jadi aplikasi tetap bisa jalan (dan script
non-vision tetap bisa dipakai) walau library-nya belum diinstall.
"""

import os

from runner import REF_H, REF_W, MacroError

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")


def _cv():
    try:
        import cv2
        import numpy as np
    except ImportError:
        raise MacroError(
            "Library belum terinstall. Jalankan: pip install -r requirements.txt"
        )
    return cv2, np


def load_template(name):
    """Muat gambar dari folder assets/ (BGR). Aman untuk path berisi spasi/unicode."""
    cv2, np = _cv()
    path = os.path.join(ASSETS, name)
    if not os.path.exists(path):
        raise MacroError(f"Template tidak ditemukan: assets/{name}")
    img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise MacroError(f"Template rusak: assets/{name}")
    return img


def grab_ref(ctx, roi):
    """Screenshot area roi = (x1, y1, x2, y2) koordinat acuan 1366x768, hasilnya
    array BGR berukuran (y2-y1, x2-x1) -- diskalakan kalau layar bukan 1366x768
    supaya template dan ambang warna (diukur di 1366x768) tetap berlaku."""
    cv2, _ = _cv()
    x1, y1, x2, y2 = roi
    sx1, sy1 = ctx.scale(x1, y1)
    sx2, sy2 = ctx.scale(x2, y2)
    frame = ctx.io.grab(sx1, sy1, sx2 - sx1, sy2 - sy1)
    if (ctx.screen_w, ctx.screen_h) != (REF_W, REF_H):
        frame = cv2.resize(frame, (x2 - x1, y2 - y1), interpolation=cv2.INTER_AREA)
    return frame


def white_fraction(ctx, roi, threshold=225):
    """Porsi piksel 'putih' (semua kanal >= threshold) di dalam roi, 0..1."""
    _, np = _cv()
    frame = grab_ref(ctx, roi)
    return float((frame.min(axis=2) >= threshold).mean())


def red_fraction(ctx, roi):
    """Porsi piksel merah terang (R>150, G<90, B<90) di dalam roi, 0..1."""
    _, np = _cv()
    f = grab_ref(ctx, roi).astype(int)
    b, g, r = f[..., 0], f[..., 1], f[..., 2]
    return float(((r > 150) & (g < 90) & (b < 90)).mean())


def blue_purple_fraction(ctx, roi):
    """Porsi piksel biru/ungu jenuh (B>=180, G<=110) di dalam roi, 0..1."""
    _, np = _cv()
    f = grab_ref(ctx, roi).astype(int)
    b, g = f[..., 0], f[..., 1]
    return float(((b >= 180) & (g <= 110)).mean())


def color_fraction(ctx, roi, colors, tol):
    """Porsi piksel yang dekat salah satu warna RGB di `colors` (selisih
    maksimum per kanal <= tol) di dalam roi, 0..1."""
    _, np = _cv()
    rgb = grab_ref(ctx, roi).astype(int)[..., ::-1]
    near = np.zeros(rgb.shape[:2], dtype=bool)
    for c in colors:
        near |= np.abs(rgb - np.array(c)).max(axis=2) <= tol
    return float(near.mean())


def mean_rgb(ctx, roi):
    """Warna rata-rata (R, G, B) di dalam roi."""
    frame = grab_ref(ctx, roi)
    b, g, r = frame.reshape(-1, 3).mean(axis=0)
    return float(r), float(g), float(b)


def find(ctx, template, roi, threshold):
    """Cari template di dalam roi = (x1, y1, x2, y2) koordinat acuan 1366x768.

    Return (skor, cx, cy) -- cx, cy = pusat kecocokan terbaik dalam koordinat
    acuan, siap dipakai ctx.click_at. Skor di bawah threshold = tidak ketemu,
    jadi pemanggil cukup cek `skor >= threshold`.
    """
    cv2, _ = _cv()
    x1, y1, x2, y2 = roi
    frame = grab_ref(ctx, roi)

    th, tw = template.shape[:2]
    if frame.shape[0] < th or frame.shape[1] < tw:
        raise MacroError("Area pencarian lebih kecil dari template.")
    res = cv2.matchTemplate(frame, template, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(res)
    return float(score), x1 + loc[0] + tw / 2, y1 + loc[1] + th / 2
