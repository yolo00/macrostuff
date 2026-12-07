"""Pengaman jendela app: jendela always-on-top tidak boleh menutupi area yang
dipakai script (klik akan mengenai jendela app, screenshot akan menangkap
jendela app, bukan game).

Murni hitungan persegi panjang, tanpa tkinter, supaya mudah diuji.
"""

from runner import REF_H, REF_W

# Ruang tambahan di sekeliling area client jendela Tk: title bar di atas,
# bingkai tipis di sisi lain.
PAD_TOP = 32
PAD_SIDE = 6


def window_rect(rootx, rooty, width, height):
    """Persegi panjang jendela termasuk title bar dan bingkai (piksel layar)."""
    return (
        rootx - PAD_SIDE,
        rooty - PAD_TOP,
        rootx + width + PAD_SIDE,
        rooty + height + PAD_SIDE,
    )


def covered_areas(rect, areas, screen_size):
    """Daftar area (koordinat acuan 1366x768) yang bersinggungan dengan `rect`
    (piksel layar sebenarnya). Kosong = jendela tidak menutupi apa pun."""
    sw, sh = screen_size
    fx, fy = sw / REF_W, sh / REF_H
    x1, y1, x2, y2 = rect
    hit = []
    for ax1, ay1, ax2, ay2 in areas:
        bx1, by1, bx2, by2 = ax1 * fx, ay1 * fy, ax2 * fx, ay2 * fy
        if x1 < bx2 and bx1 < x2 and y1 < by2 and by1 < y2:
            hit.append((ax1, ay1, ax2, ay2))
    return hit
