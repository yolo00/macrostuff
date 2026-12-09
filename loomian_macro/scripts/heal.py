"""Heal Loomian: klik mesin heal, lalu klik 'Yes'. Tanpa image/sound recognition.

Koordinat diukur dari screenshot 1366x768 (heal-1.png dan heal-2.png), dengan
jendela Roblox memenuhi layar. Format kotak: (x1, y1, x2, y2).
"""

NAME = "Heal Loomian"
DESCRIPTION = "Klik meja heal, tunggu dialog, klik Yes, lalu berhenti sendiri."

# Kotak merah di heal-1.png.
TABLE_HITBOX = (559, 278, 795, 434)
# Klik di bagian atas-tengah kotak (area pad meja), bukan di tengah persis,
# karena bagian tengah-bawah kotak tertutup karakter pemain.
TABLE_CLICK_REL = (0.5, 0.28)

# Kotak merah di heal-2.png (tulisan "Yes").
YES_HITBOX = (988, 286, 1109, 342)

# Area layar yang harus bebas dari jendela app (dipakai pengaman Always on top).
KEEP_CLEAR = [TABLE_HITBOX, YES_HITBOX]

# Jeda dari klik meja sampai dialog "rest your Loomians?" siap diklik.
DIALOG_DELAY = 1.5
CONFIG = {}

CONFIG_OPTIONS = [
    {"key": "use_table", "type": "checkbox", "label": "Aktifkan klik meja",
     "text": "Klik meja heal", "default": True},
    {"key": "profile", "type": "dropdown", "label": "Profil jeda",
     "choices": ["Normal", "Cepat"], "default": "Normal"},
    {"key": "steps", "type": "multiselect", "label": "Langkah yang dijalankan",
     "choices": ["Klik meja", "Tunggu dialog", "Klik Yes"],
     "default": ["Klik meja", "Tunggu dialog", "Klik Yes"]},
    {"key": "DIALOG_DELAY", "type": "number", "label": "DIALOG_DELAY (detik)",
     "default": DIALOG_DELAY, "min": 0, "max": 60, "step": 0.1},
]


def apply_config(values):
    global CONFIG, DIALOG_DELAY
    CONFIG = dict(values)
    try:
        DIALOG_DELAY = max(0, min(60, float(CONFIG.get("DIALOG_DELAY", 1.5))))
    except (TypeError, ValueError):
        DIALOG_DELAY = 1.5


def run(ctx):
    steps = CONFIG.get("steps", ["Klik meja", "Tunggu dialog", "Klik Yes"])
    if CONFIG.get("use_table", True) and "Klik meja" in steps:
        ctx.log("Klik meja heal...")
        ctx.click_box(TABLE_HITBOX, TABLE_CLICK_REL)

    if "Tunggu dialog" in steps:
        delay = DIALOG_DELAY * (0.5 if CONFIG.get("profile") == "Cepat" else 1)
        ctx.log(f"Menunggu dialog ({delay:g} detik)...")
        ctx.wait(delay)

    if "Klik Yes" in steps:
        ctx.log("Klik Yes...")
        ctx.click_box(YES_HITBOX)
        ctx.wait(0.3)
