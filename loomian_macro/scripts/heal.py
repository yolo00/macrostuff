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


def run(ctx):
    ctx.log("Klik meja heal...")
    ctx.click_box(TABLE_HITBOX, TABLE_CLICK_REL)

    ctx.log("Menunggu dialog...")
    ctx.wait(DIALOG_DELAY)

    ctx.log("Klik Yes...")
    ctx.click_box(YES_HITBOX)
    ctx.wait(0.3)
