"""Auto Encounter v1: Shift+Q (auto walk/circle bawaan game), lalu loop cari
tombol Run dan klik. Tanpa pengenalan Loomian (itu untuk versi berikutnya).

Prasyarat: pemain sudah berdiri di area rumput sebelum Start.
Berhenti: tombol Stop / hotkey, atau otomatis kalau tidak ada encounter
selama NO_ENCOUNTER_TIMEOUT detik.
"""

import time

import vision
from runner import VK_Q, VK_SHIFT, MacroError

NAME = "Auto Encounter v1"
DESCRIPTION = ()

TEMPLATE = "run_button.png"

# Area pencarian (koordinat acuan 1366x768): sekitar tombol Run, dengan
# margin supaya tetap ketemu kalau posisinya bergeser sedikit.
SEARCH_ROI = (700, 600, 1080, 720)

# Area layar yang harus bebas dari jendela app (dipakai pengaman Always on top).
KEEP_CLEAR = [SEARCH_ROI]

# Skor kecocokan minimum (0-1). Pengukuran: menu battle = 1.0, overworld
# = 0.09, intro "A wild ... appeared!" = 0.23.
THRESHOLD = 0.85

POLL_INTERVAL = 0.25     # jeda antar pencarian
SETTLE = 0.20            # tunggu sebentar setelah ketemu, lalu cek ulang
EXIT_DELAY = 3.5         # klik Run sampai kembali ke overworld (terukur ~3 dtk)
NO_ENCOUNTER_TIMEOUT = 180  # detik tanpa encounter -> berhenti


def run(ctx):
    template = vision.load_template(TEMPLATE)

    ctx.log("Shift+Q (auto walk)...")
    ctx.press_combo([VK_SHIFT], VK_Q)

    encounters = 0
    deadline = time.monotonic() + NO_ENCOUNTER_TIMEOUT
    while True:
        ctx.check()
        score, cx, cy = vision.find(ctx, template, SEARCH_ROI, THRESHOLD)
        if score >= THRESHOLD:
            # Menu bisa masih fade-in: cek ulang sebentar lagi, pakai posisi final.
            ctx.wait(SETTLE)
            score, cx, cy = vision.find(ctx, template, SEARCH_ROI, THRESHOLD)
        if score >= THRESHOLD:
            encounters += 1
            ctx.log(f"Encounter #{encounters}: klik Run")
            ctx.click_at(cx, cy)
            ctx.wait(EXIT_DELAY)
            deadline = time.monotonic() + NO_ENCOUNTER_TIMEOUT
            ctx.log(f"Encounter #{encounters} selesai, mencari lagi...")
            continue

        if time.monotonic() > deadline:
            raise MacroError(
                f"Tidak ada encounter selama {NO_ENCOUNTER_TIMEOUT} detik. "
                f"Macro dihentikan ({encounters} encounter)."
            )
        ctx.wait(POLL_INTERVAL)
