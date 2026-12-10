"""Auto Battle Ray v1.1.0: ulangi battle trainer Ray (3 Loomian) tanpa henti.

Prasyarat: pemain berdiri dekat Ray, Ray menutupi bagian kanan layar.

Satu putaran:
  1. Klik titik acak di badan Ray. Kalau yang terbuka malah profil pemain
     (tombol X merah), tutup lalu ulangi.
  2. Skip dialog (klik cepat), lalu klik Yes.
  3. Untuk tiap Loomian lawan: Fight -> move serang (MOVE_SLOT) -> tunggu animasi ->
     bersihkan dialog learn/level-up (kotak putih, lalu Yes/No "Reassign",
     diklik selama masih ada, berapa pun jumlahnya) -> (kalau bukan Loomian
     terakhir) jawab "No" pada pertanyaan switch.
  4. Setelah Loomian terakhir: klik semua dialog yang muncul (learn, kalah Ray,
     evolusi, Yes/No "Reassign" dijawab No) sampai menu atas overworld
     (tombol biru paling kiri) tampil stabil. Fade hitam dan animasi evolusi
     (tanpa dialog) ditunggu tanpa klik, berapa kali pun evolusi terjadi.
  5. Tunggu sebentar, ulang dari awal.

Semua koordinat (acuan 1366x768) dan waktu diukur dari screenshot dan catatan
pengguna; ubah di blok konstanta di bawah kalau ada yang meleset.

Konfigurasi (CONFIG_OPTIONS, diubah lewat UI, lihat Panduan_Konfigurasi_Script.txt):
move serang, CLICK_INTERVAL, ROUNDS, TRAINER_CLICK_ATTEMPTS, MAX_EXTRA_SKIPS,
DIALOG_SKIP_CLICKS, ATTACK_WAIT. Default = perilaku v1.0.4.
"""

import time

import detect
import vision
from runner import MacroError
from script_common import (
    MOVE_BOXES, MOVE_CHOICES, move_slot, to_float, to_int,
)

NAME = "Auto Battle Ray v1.1.0"
DESCRIPTION = (
    "Dekati Ray (menutupi sisi kanan layar). Loop: tantang Ray, 3x Fight, "
    "skip dialog, cek evolusi."
)

# --- kotak klik (x1, y1, x2, y2), koordinat acuan 1366x768 ------------------
TRAINER_BOX = (794, 202, 970, 588)     # badan Ray (trainer-click1.png)
YES_BOX = (980, 278, 1115, 350)        # "Yes" saat Ray menantang (trainer-dialog1.png)
FIGHT_BOX = (783, 539, 988, 599)       # tombol Fight (fight-button1.png)
# Empat posisi move di menu pilih move (move-positition1.png): lihat
# script_common.MOVE_BOXES. Nomor mengikuti urutan membaca: 1 kiri atas,
# 2 kanan atas, 3 kiri bawah, 4 kanan bawah.
_DEFAULT_MOVE_SLOT = 2                 # kanan atas
MOVE_SLOT = _DEFAULT_MOVE_SLOT         # move serang yang dipakai (1-4); konfigurasi
MOVE_BOX = MOVE_BOXES[MOVE_SLOT]
LEARN_BOX = (983, 367, 1131, 428)      # area klik dialog learn (learn-interupt2.png)
LEARN_CLICK_REL = (0.5, 0.3)           # klik di bagian atas LEARN_BOX (tombol "No")
SWITCH_NO_BOX = (1001, 477, 1124, 532)  # "No" pada switch (switch-1.png)
SKIP_POINT = (680, 170)                # tengah kotak dialog: "klik di mana pun"

# --- area pencarian template (lebih besar dari template) --------------------
MENU_ROI = (480, 570, 740, 660)        # teks "Items" -> menu utama battle tampil
MOVES_ROI = (740, 600, 1030, 710)      # teks "Cancel" -> menu pilih move tampil
CHOICE_ROI = (940, 320, 1160, 460)     # label "No" -> pilihan Yes/No tampil
SWITCH_ROI = (950, 360, 1180, 480)     # "Yes" biru -> pertanyaan switch tampil

def _keep_clear():
    """Area layar yang harus bebas dari jendela app (dipakai pengaman Always on
    top): semua titik klik dan area deteksi. Area kosong terbesar: tengah-kiri
    layar (sekitar x 180-780, y 240-560 pada 1366x768). Dihitung ulang oleh
    apply_config karena MOVE_BOX bergantung pada pilihan move."""
    return [
        TRAINER_BOX, YES_BOX, FIGHT_BOX, MOVE_BOX, LEARN_BOX, SWITCH_NO_BOX,
        MENU_ROI, MOVES_ROI, CHOICE_ROI, SWITCH_ROI,
        detect.DIALOG_ROI, detect.PROFILE_X_ROI,
        detect.FLASH_ROI, detect.BLACK_ROI, detect.MENU_BUTTON_ROI,
    ]


KEEP_CLEAR = _keep_clear()

# --- jumlah klik -------------------------------------------------------------
CLICK_INTERVAL = 0.15       # jeda setelah tiap klik pada klik berulang (konfigurasi)
DIALOG_SKIP_CLICKS = 6      # skip dialog Ray sebelum Yes (konfigurasi)
ROUNDS = 3                  # jumlah Loomian Ray (konfigurasi); pertanyaan switch muncul
                            # setelah semua kecuali yang terakhir

# --- waktu (detik) -----------------------------------------------------------
MENU_DELAY = 8.7            # setelah Yes sampai menu Fight muncul
ATTACK_WAIT = 8.6          # animasi serangan sampai faint (konfigurasi)
AFTER_SWITCH_DELAY = 4.4    # setelah "No" sampai menu Fight muncul lagi
LEARN_QUIET = 3.5           # pembersihan dialog sisa: selesai kalau tidak ada
                            # dialog baru selama ini
MENU_STABLE = 1.0           # menu atas harus tampil terus selama ini = selesai
BLACK_NEW_GAP = 0.6         # layar hitam baru dihitung kalau sebelumnya tidak
                            # hitam selama ini (anti hitung dobel di puncak fade)
LEARN_POLL = 0.1            # interval cek layar saat membersihkan dialog
LOOP_END_WAIT = 0.1         # sebelum mengulang dari awal

# --- batas aman: lewat ini macro berhenti dengan pesan, bukan klik buta -----
TRAINER_CLICK_ATTEMPTS = 8  # percobaan klik Ray sampai dialog muncul (konfigurasi)
RESPONSE_TIMEOUT = 3.0      # tunggu reaksi (dialog / profil) setelah klik Ray
MAX_EXTRA_SKIPS = 6         # klik skip tambahan kalau Yes/No belum muncul (konfigurasi)
MENU_TIMEOUT = 15.0         # tunggu menu battle setelah waktu tetap lewat
MOVES_TIMEOUT = 2.5
SWITCH_TIMEOUT = 15.0       # tunggu pertanyaan switch muncul
LEARN_TIMEOUT = 60.0        # batas total membersihkan dialog learn
FINISH_TIMEOUT = 360.0      # batas total akhir battle (dialog + semua evolusi)


# --- konfigurasi -------------------------------------------------------------
# Dibaca UI (main.py) lewat CONFIG_OPTIONS; nilainya diterapkan ke konstanta di
# atas oleh apply_config() tepat sebelum script mulai. Default = perilaku v1.0.4.
CONFIG_OPTIONS = [
    {"key": "MOVE_SLOT", "type": "dropdown", "label": "Move Serang",
     "choices": MOVE_CHOICES, "default": MOVE_CHOICES[_DEFAULT_MOVE_SLOT - 1]},
    {"key": "CLICK_INTERVAL", "type": "number",
     "label": "CLICK_INTERVAL (jeda antar klik berulang, detik)",
     "default": CLICK_INTERVAL, "min": 0.05, "max": 2, "step": 0.05},
    {"key": "ROUNDS", "type": "number", "label": "ROUNDS (jumlah Loomian Ray yang dilawan)",
     "default": ROUNDS, "min": 1, "max": 6, "step": 1, "integer": True},
    {"key": "TRAINER_CLICK_ATTEMPTS", "type": "number",
     "label": "TRAINER_CLICK_ATTEMPTS (percobaan klik Ray)",
     "default": TRAINER_CLICK_ATTEMPTS, "min": 1, "max": 30, "step": 1, "integer": True},
    {"key": "MAX_EXTRA_SKIPS", "type": "number",
     "label": "MAX_EXTRA_SKIPS (klik skip tambahan sebelum Yes)",
     "default": MAX_EXTRA_SKIPS, "min": 0, "max": 30, "step": 1, "integer": True},
    {"key": "DIALOG_SKIP_CLICKS", "type": "number",
     "label": "DIALOG_SKIP_CLICKS (klik skip dialog Ray)",
     "default": DIALOG_SKIP_CLICKS, "min": 1, "max": 30, "step": 1, "integer": True},
    {"key": "ATTACK_WAIT", "type": "number",
     "label": "ATTACK_WAIT (tunggu animasi serangan, detik)",
     "default": ATTACK_WAIT, "min": 1, "max": 30, "step": 0.1},
]

_DEFAULT = {item["key"]: item["default"] for item in CONFIG_OPTIONS}


def apply_config(values):
    global MOVE_SLOT, MOVE_BOX, KEEP_CLEAR
    global CLICK_INTERVAL, ROUNDS, TRAINER_CLICK_ATTEMPTS, MAX_EXTRA_SKIPS
    global DIALOG_SKIP_CLICKS, ATTACK_WAIT

    MOVE_SLOT = move_slot(values.get("MOVE_SLOT"), _DEFAULT_MOVE_SLOT)
    MOVE_BOX = MOVE_BOXES[MOVE_SLOT]
    KEEP_CLEAR = _keep_clear()   # MOVE_BOX berubah: pengaman Always on top ikut
    CLICK_INTERVAL = to_float(
        values.get("CLICK_INTERVAL"), _DEFAULT["CLICK_INTERVAL"], 0.05, 2.0)
    ROUNDS = to_int(values.get("ROUNDS"), _DEFAULT["ROUNDS"], 1, 6)
    TRAINER_CLICK_ATTEMPTS = to_int(
        values.get("TRAINER_CLICK_ATTEMPTS"), _DEFAULT["TRAINER_CLICK_ATTEMPTS"], 1, 30)
    MAX_EXTRA_SKIPS = to_int(
        values.get("MAX_EXTRA_SKIPS"), _DEFAULT["MAX_EXTRA_SKIPS"], 0, 30)
    DIALOG_SKIP_CLICKS = to_int(
        values.get("DIALOG_SKIP_CLICKS"), _DEFAULT["DIALOG_SKIP_CLICKS"], 1, 30)
    ATTACK_WAIT = to_float(values.get("ATTACK_WAIT"), _DEFAULT["ATTACK_WAIT"], 1.0, 30.0)


class _Templates:
    def __init__(self):
        self.menu = vision.load_template("items_text.png")
        self.moves = vision.load_template("cancel_text.png")
        self.choice = vision.load_template("choice_no.png")
        self.switch = vision.load_template("switch_yes.png")


def run(ctx):
    t = _Templates()
    ctx.log(
        f"Move serang: Move {MOVE_SLOT} | ROUNDS {ROUNDS} | CLICK_INTERVAL {CLICK_INTERVAL:g} | "
        f"TRAINER_CLICK_ATTEMPTS {TRAINER_CLICK_ATTEMPTS} | MAX_EXTRA_SKIPS {MAX_EXTRA_SKIPS} | "
        f"DIALOG_SKIP_CLICKS {DIALOG_SKIP_CLICKS} | ATTACK_WAIT {ATTACK_WAIT:g}"
    )
    battle = 0
    while True:
        battle += 1
        ctx.log(f"Battle #{battle}: mulai")
        _challenge(ctx, t)
        ctx.wait(MENU_DELAY)
        _wait_menu(ctx, t)
        for rnd in range(1, ROUNDS + 1):
            ctx.log(f"Battle #{battle}: Loomian {rnd}/{ROUNDS}")
            _attack(ctx, t)
            if rnd < ROUNDS:
                _clear_dialogs(ctx, t, expect_switch=True)
                _answer_switch(ctx, t)
        evos = _finish_battle(ctx, t)
        ctx.log(f"Battle #{battle}: selesai ({evos} evolusi)")
        ctx.wait(LOOP_END_WAIT)


# --- langkah 1-3: tantang Ray ------------------------------------------------
def _challenge(ctx, t):
    if detect.dialog_visible(ctx):
        # Sisa dialog jangan sampai tertekan sebagai "Yes" pada pilihan.
        ctx.log("Dialog sisa terdeteksi, dibersihkan dulu")
        if detect.menu_visible(ctx):
            _clear_dialogs(ctx, t, expect_switch=False)
        else:
            _finish_battle(ctx, t)   # sisa akhir battle / evolusi
    for attempt in range(1, TRAINER_CLICK_ATTEMPTS + 1):
        ctx.log(f"Klik Ray (percobaan {attempt})")
        x, y = ctx.random_point(TRAINER_BOX)
        ctx.click_at(x, y)
        reacted = ctx.wait_until(
            lambda: detect.dialog_visible(ctx) or detect.profile_open(ctx),
            RESPONSE_TIMEOUT,
        )
        if reacted and detect.dialog_visible(ctx):
            break
        if reacted:
            ctx.log("Profil terbuka, menutup...")
            ctx.click_at(*detect.PROFILE_X_CENTER)
            ctx.wait(0.5)
    else:
        raise MacroError(
            f"Dialog Ray tidak muncul setelah {TRAINER_CLICK_ATTEMPTS} klik. "
            "Cek posisi pemain."
        )

    ctx.multi_click(*SKIP_POINT, DIALOG_SKIP_CLICKS, CLICK_INTERVAL)
    extra = 0
    while not ctx.wait_until(
        lambda: detect.template_visible(ctx, t.choice, CHOICE_ROI), 0.6
    ):
        if extra >= MAX_EXTRA_SKIPS:
            raise MacroError("Pilihan Yes/No tidak muncul setelah skip dialog.")
        ctx.multi_click(*SKIP_POINT, 1, CLICK_INTERVAL)
        extra += 1
    ctx.click_box(YES_BOX)


# --- langkah 4-9: satu Loomian lawan ----------------------------------------
def _menu_visible(ctx, t):
    return detect.template_visible(ctx, t.menu, MENU_ROI)


def _switch_visible(ctx, t):
    return detect.template_visible(ctx, t.switch, SWITCH_ROI)


def _wait_menu(ctx, t):
    if not ctx.wait_until(lambda: _menu_visible(ctx, t), MENU_TIMEOUT):
        raise MacroError("Menu battle (Fight/Items/Run) tidak muncul.")


def _attack(ctx, t):
    for _ in range(3):
        ctx.click_box(FIGHT_BOX)
        if ctx.wait_until(
            lambda: detect.template_visible(ctx, t.moves, MOVES_ROI), MOVES_TIMEOUT
        ):
            break
    else:
        raise MacroError("Menu pilih move tidak muncul setelah klik Fight.")
    ctx.click_box(MOVE_BOX)
    ctx.wait(ATTACK_WAIT)


def _clear_dialogs(ctx, t, expect_switch):
    """Klik dialog (kotak putih / pilihan Yes-No learn) selama masih tampil.

    Satu klik tiap putaran, titik klik di "No" LEARN_BOX: kotak putih maju satu
    dialog, pilihan Yes/No "Reassign" dijawab No. Berhenti kalau:
      - expect_switch: pertanyaan switch muncul (dicek SEBELUM tiap klik, supaya
        tidak menekan "Yes");
      - sebaliknya: tidak ada dialog baru selama LEARN_QUIET detik.
    """
    started = last_dialog = time.monotonic()
    clicks = 0
    while True:
        ctx.check()
        now = time.monotonic()
        if now - started > LEARN_TIMEOUT:
            raise MacroError(
                "Dialog learn tidak selesai dalam "
                f"{LEARN_TIMEOUT:.0f} dtk ({clicks} klik)."
            )
        if expect_switch:
            if _switch_visible(ctx, t):
                break
        if detect.dialog_visible(ctx) or detect.template_visible(
            ctx, t.choice, CHOICE_ROI
        ):
            ctx.multi_click_box(LEARN_BOX, 1, CLICK_INTERVAL, rel=LEARN_CLICK_REL)
            clicks += 1
            last_dialog = time.monotonic()
            continue
        if not expect_switch and now - last_dialog >= LEARN_QUIET:
            break
        ctx.wait(LEARN_POLL)
    if clicks:
        ctx.log(f"Dialog learn/akhir: {clicks} klik")


def _answer_switch(ctx, t):
    if not ctx.wait_until(lambda: _switch_visible(ctx, t), SWITCH_TIMEOUT):
        raise MacroError("Pertanyaan switch Loomian tidak muncul.")
    ctx.click_box(SWITCH_NO_BOX)
    ctx.wait(AFTER_SWITCH_DELAY)
    _wait_menu(ctx, t)


# --- langkah 10-11: akhir battle dan evolusi --------------------------------
def _finish_battle(ctx, t):
    """Klik dialog yang muncul sampai menu atas overworld tampil stabil.

    Menu atas hanya tampil setelah battle dan semua dialog akhir (learn, kalah
    Ray, evolusi) selesai, jadi itu penanda selesai. Antar dialog ada fade
    hitam dan animasi evolusi tanpa dialog: di situ macro hanya menunggu.

    Jumlah evolusi dihitung dari momen layar hitam penuh: battle -> evolusi 1,
    antar evolusi, dan evolusi terakhir -> overworld, jadi evolusi = hitam - 1
    (tanpa evolusi hanya ada 1 hitam: battle -> overworld). Mengembalikan jumlah
    evolusi.
    """
    started = time.monotonic()
    menu_since = None
    last_black = None
    blacks = 0
    clicks = 0
    while True:
        ctx.check()
        now = time.monotonic()
        if now - started > FINISH_TIMEOUT:
            raise MacroError(
                f"Menu atas tidak muncul {FINISH_TIMEOUT:.0f} dtk setelah battle "
                f"({clicks} klik). Cek layar."
            )
        if detect.black_visible(ctx):
            if last_black is None or now - last_black > BLACK_NEW_GAP:
                blacks += 1
                if blacks == 1:
                    ctx.log(f"Battle selesai ({now - started:.0f} dtk)")
                else:
                    ctx.log(f"Evolusi #{blacks - 1} selesai ({now - started:.0f} dtk)")
            last_black = now
        if detect.menu_visible(ctx):
            if menu_since is None:
                menu_since = now
            if now - menu_since >= MENU_STABLE:
                break
        else:
            menu_since = None
        # Kilatan putih layar penuh (animasi) bukan dialog: jangan diklik.
        if not detect.flash_visible(ctx) and (
            detect.dialog_visible(ctx)
            or detect.template_visible(ctx, t.choice, CHOICE_ROI)
        ):
            ctx.multi_click_box(LEARN_BOX, 1, CLICK_INTERVAL, rel=LEARN_CLICK_REL)
            clicks += 1
            continue
        ctx.wait(LEARN_POLL)
    ctx.log(f"Akhir battle: {clicks} klik, menu tampil")
    return max(0, blacks - 1)
