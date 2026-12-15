"""Auto Raid v1.0.0: ulangi Den Raid (1 Loomian yang bisa carry) tanpa henti.

Prasyarat: menu Raid Lobbies sudah terbuka (tombol "+ Host" tampil) dan avatar
menghadap gerbang / gua.

Satu putaran:
  1. Klik "+ Host".
  2. Klik raid pilihan (RAID_SLOT, baris 1-6 di "Host a Raid").
  3. Klik Start.
  4. Loop battle: menu Fight tampil -> Fight -> move serang (ATTACK_SLOT) ->
     tunggu menu hilang -> ulang. Tombol "OK" (Raid Rewards) tampil = raid
     selesai. Tidak ada satu pun dari keduanya selama BATTLE_TIMEOUT = berhenti.
  5. Klik OK, tunggu EXIT_WAIT detik (keluar dari raid).
  6. Tahan S (mundur) BACKWARD_DURATION detik, lalu W (maju) FORWARD_DURATION
     detik supaya menu raid terbuka lagi, ulang dari langkah 1.

Koordinat (acuan 1366x768) diukur dari host1.png, select-raid1.png,
start-raid1.png, raidend1.png dan 1hp2.png. Menu Fight dikenali dari teks
"Fight" (assets/raid_fight_text.b64, dipotong dari 1hp2.png, BUKAN dari
pertarungan raid sungguhan), tombol OK dan "+ Host" juga lewat template.

Mode (MODE):
  Solo                  langkah 1-3 di atas.
  Duo : Host / Player 1 + Host, pilih raid, klik tombol "Invite Only" supaya
                        lobby Open, tunggu player 2 masuk (tombol berubah dari
                        Start jadi Ready), klik Ready.
  Duo : Player 2        tunggu lobby kuning (open / undangan) di sebelah
                        "+ Host", klik lobby itu, klik Ready.
  Battle dan akhir battle sama di semua mode. Player 2 harus sudah membuka
  menu raid dan menghadap gerbang, sama seperti host.

Konfigurasi (CONFIG_OPTIONS, diubah lewat UI, lihat Panduan_Konfigurasi_Script.txt):
MODE, RAID_SLOT, ATTACK_SLOT, BATTLE_TIMEOUT, EXIT_WAIT, BACKWARD_DURATION,
FORWARD_DURATION, MAX_RAIDS, LOBBY_WAIT_TIMEOUT.
"""

import base64
import os
import time

import detect
import vision
from runner import VK_S, VK_W, MacroError
from script_common import (
    MOVE_BOXES, MOVE_CHOICES, move_slot, to_float, to_int,
)

NAME = "Auto Raid v1.1.0"
DESCRIPTION = (
    "Den Raid satu Loomian carry (Solo, Duo Host, Duo Player 2). Loop: lobby, "
    "serang sampai tombol OK, keluar raid, mundur-maju."
)

# --- kotak klik (x1, y1, x2, y2), koordinat acuan 1366x768 ------------------
HOST_BOX = (402, 229, 567, 342)        # tombol "+ Host" (host1.png)
# Baris pilihan di "Host a Raid" (select-raid1.png). Urutan dari atas:
# 1 Normal, 2 Nightmare, 3 Normal, 4 Nightmare, 5 Normal, 6 Nightmare.
RAID_BOXES = {
    1: (466, 203, 897, 259),
    2: (466, 269, 897, 325),
    3: (466, 335, 897, 391),
    4: (466, 401, 897, 457),
    5: (466, 466, 897, 522),
    6: (466, 532, 897, 588),
}
RAID_CHOICES = [
    "1 - Baris 1 (Normal)", "2 - Baris 2 (Nightmare)",
    "3 - Baris 3 (Normal)", "4 - Baris 4 (Nightmare)",
    "5 - Baris 5 (Normal)", "6 - Baris 6 (Nightmare)",
]
START_BOX = (662, 578, 772, 615)       # tombol Start (start-raid1.png)
FIGHT_BOX = (783, 539, 988, 599)       # tombol Fight (sama dengan battle biasa)
# Duo (hosted1.png, hosted2.png, lobbies2.png). START_BOX berubah jadi "Ready"
# kalau player 2 sudah masuk; posisinya sama.
TOGGLE_BOX = (697, 184, 777, 210)      # tombol "Invite Only" / "Open" di judul lobby
TOGGLE_ROI = (698, 186, 776, 208)      # area warna tombol itu
INVITE_ONLY_COLOR = (108, 64, 64)      # merah gelap = Invite Only (porsi 0.76)
OPEN_COLOR = (245, 236, 103)           # kuning = Open (porsi 0.66)
TOGGLE_MIN = 0.30
LOBBY_AREA = (385, 222, 980, 606)      # daftar lobby di menu Raid Lobbies
LOBBY_YELLOW_COLOR = (245, 236, 103)   # lobby terbuka / "You're invited!"
LOBBY_YELLOW_MIN = 0.02                # porsi kuning di LOBBY_AREA (ada 0.07, tidak ada 0.0)
LOBBY_COLOR_TOL = 14
READY_ROI = (640, 565, 800, 630)       # tombol Start / Ready (template Ready)

_DEFAULT_RAID_SLOT = 1
_DEFAULT_ATTACK_SLOT = 1
RAID_SLOT = _DEFAULT_RAID_SLOT         # baris raid (1-6); konfigurasi
RAID_BOX = RAID_BOXES[RAID_SLOT]
ATTACK_SLOT = _DEFAULT_ATTACK_SLOT     # move serang (1-4); konfigurasi
ATTACK_BOX = MOVE_BOXES[ATTACK_SLOT]

MODE_SOLO, MODE_HOST, MODE_GUEST = "solo", "host", "guest"
MODE_CHOICES = ["Solo", "Duo : Host / Player 1", "Duo : Player 2"]
_MODE_VALUES = [MODE_SOLO, MODE_HOST, MODE_GUEST]
MODE = MODE_SOLO                       # konfigurasi

# --- area pencarian template (lebih besar dari template) --------------------
HOST_ROI = (380, 215, 620, 360)        # "+ Host" -> menu Raid Lobbies terbuka
FIGHT_ROI = (800, 535, 1010, 610)      # teks "Fight" -> menu battle tampil
MOVES_ROI = (740, 600, 1030, 710)      # teks "Cancel" -> menu pilih move tampil
OK_ROI = (540, 480, 830, 700)          # tombol OK (posisinya ikut tinggi panel hadiah)

HOST_TEMPLATE = "raid_host_button.b64"
FIGHT_TEMPLATE = "raid_fight_text.b64"
OK_TEMPLATE = "raid_ok_button.b64"
READY_TEMPLATE = "raid_ready_button.b64"
MOVES_TEMPLATE = "cancel_text.png"


def _keep_clear():
    """Area layar yang harus bebas dari jendela app (dipakai pengaman Always on
    top). Dihitung ulang oleh apply_config karena RAID_BOX dan ATTACK_BOX
    bergantung pada pilihan."""
    return [
        HOST_BOX, RAID_BOX, START_BOX, FIGHT_BOX, ATTACK_BOX,
        TOGGLE_BOX, LOBBY_AREA, READY_ROI, HOST_ROI, FIGHT_ROI, MOVES_ROI, OK_ROI,
    ]


KEEP_CLEAR = _keep_clear()

# --- waktu (detik) -----------------------------------------------------------
BATTLE_TIMEOUT = 80.0       # tanpa menu Fight maupun OK selama ini = berhenti (konfigurasi)
EXIT_WAIT = 6.0             # setelah OK sampai keluar raid (konfigurasi)
BACKWARD_DURATION = 1.0     # tahan S (konfigurasi)
FORWARD_DURATION = 1.2      # tahan W (konfigurasi)
MAX_RAIDS = 0               # 0 = tak terbatas (konfigurasi)
LOBBY_WAIT_TIMEOUT = 180.0  # tunggu player 2 / undangan host, mode Duo (konfigurasi)

HOST_TIMEOUT = 10.0         # tunggu "+ Host" tampil setelah mundur-maju
MOVES_TIMEOUT = 2.5         # tunggu menu pilih move setelah klik Fight
MENU_GONE_TIMEOUT = 5.0     # tunggu menu Fight hilang setelah memilih move
POLL = 0.2                  # interval cek layar di loop battle
MAX_STUCK = 3               # serangan gagal berturut-turut sebelum berhenti
LOBBY_UI_TIMEOUT = 5.0      # tunggu isi lobby tampil setelah klik (Invite Only / Ready)
JOIN_CONFIRM_TIMEOUT = 4.0  # player 2: tunggu lobby host terbuka setelah klik tile
TOGGLE_TRIES = 3            # klik Invite Only paling banyak segini kali


# --- konfigurasi -------------------------------------------------------------
# Dibaca UI (main.py) lewat CONFIG_OPTIONS; nilainya diterapkan ke konstanta di
# atas oleh apply_config() tepat sebelum script mulai.
CONFIG_OPTIONS = [
    {"key": "MODE", "type": "dropdown", "label": "Mode raid",
     "choices": MODE_CHOICES, "default": MODE_CHOICES[0]},
    {"key": "RAID_SLOT", "type": "dropdown", "label": "Raid yang di-host",
     "choices": RAID_CHOICES, "default": RAID_CHOICES[_DEFAULT_RAID_SLOT - 1]},
    {"key": "ATTACK_SLOT", "type": "dropdown", "label": "Move Serang",
     "choices": MOVE_CHOICES, "default": MOVE_CHOICES[_DEFAULT_ATTACK_SLOT - 1]},
    {"key": "BATTLE_TIMEOUT", "type": "number",
     "label": "BATTLE_TIMEOUT (detik tanpa menu Fight / OK sebelum berhenti)",
     "default": BATTLE_TIMEOUT, "min": 10, "max": 600, "step": 5},
    {"key": "EXIT_WAIT", "type": "number",
     "label": "EXIT_WAIT (tunggu keluar raid setelah OK, detik)",
     "default": EXIT_WAIT, "min": 0, "max": 60, "step": 0.5},
    {"key": "BACKWARD_DURATION", "type": "number",
     "label": "BACKWARD_DURATION (tahan S mundur, detik)",
     "default": BACKWARD_DURATION, "min": 0, "max": 10, "step": 0.1},
    {"key": "FORWARD_DURATION", "type": "number",
     "label": "FORWARD_DURATION (tahan W maju, detik)",
     "default": FORWARD_DURATION, "min": 0, "max": 10, "step": 0.1},
    {"key": "MAX_RAIDS", "type": "number",
     "label": "MAX_RAIDS (jumlah raid sebelum berhenti, 0 = tak terbatas)",
     "default": MAX_RAIDS, "min": 0, "max": 9999, "step": 1, "integer": True},
    {"key": "LOBBY_WAIT_TIMEOUT", "type": "number",
     "label": "LOBBY_WAIT_TIMEOUT (mode Duo: detik menunggu player 2 / undangan host)",
     "default": LOBBY_WAIT_TIMEOUT, "min": 10, "max": 1800, "step": 10},
]

_DEFAULT = {item["key"]: item["default"] for item in CONFIG_OPTIONS}


def _slot_from_choice(value, default, valid):
    """Nomor dari '3 - Baris 3 (Normal)', '3', atau 3; di luar `valid` = default."""
    try:
        slot = int(str(value).split()[0])
    except (ValueError, IndexError):
        return default
    return slot if slot in valid else default


def _mode_from_choice(value):
    """MODE dari teks pilihan; selain tiga pilihan = Solo."""
    text = str(value).strip()
    return _MODE_VALUES[MODE_CHOICES.index(text)] if text in MODE_CHOICES else MODE_SOLO


def apply_config(values):
    global RAID_SLOT, RAID_BOX, ATTACK_SLOT, ATTACK_BOX, KEEP_CLEAR
    global BATTLE_TIMEOUT, EXIT_WAIT, BACKWARD_DURATION, FORWARD_DURATION, MAX_RAIDS
    global MODE, LOBBY_WAIT_TIMEOUT

    MODE = _mode_from_choice(values.get("MODE"))

    RAID_SLOT = _slot_from_choice(
        values.get("RAID_SLOT"), _DEFAULT_RAID_SLOT, RAID_BOXES)
    RAID_BOX = RAID_BOXES[RAID_SLOT]
    ATTACK_SLOT = move_slot(values.get("ATTACK_SLOT"), _DEFAULT_ATTACK_SLOT)
    ATTACK_BOX = MOVE_BOXES[ATTACK_SLOT]
    KEEP_CLEAR = _keep_clear()   # RAID_BOX / ATTACK_BOX berubah
    BATTLE_TIMEOUT = to_float(
        values.get("BATTLE_TIMEOUT"), _DEFAULT["BATTLE_TIMEOUT"], 10.0, 600.0)
    EXIT_WAIT = to_float(values.get("EXIT_WAIT"), _DEFAULT["EXIT_WAIT"], 0.0, 60.0)
    BACKWARD_DURATION = to_float(
        values.get("BACKWARD_DURATION"), _DEFAULT["BACKWARD_DURATION"], 0.0, 10.0)
    FORWARD_DURATION = to_float(
        values.get("FORWARD_DURATION"), _DEFAULT["FORWARD_DURATION"], 0.0, 10.0)
    MAX_RAIDS = to_int(values.get("MAX_RAIDS"), _DEFAULT["MAX_RAIDS"], 0, 9999)
    LOBBY_WAIT_TIMEOUT = to_float(
        values.get("LOBBY_WAIT_TIMEOUT"), _DEFAULT["LOBBY_WAIT_TIMEOUT"], 10.0, 1800.0)


def _load_b64(name):
    """Template dari assets/<name> (PNG dalam base64, supaya patch tetap teks
    murni)."""
    cv2, np = vision._cv()
    path = os.path.join(vision.ASSETS, name)
    try:
        with open(path, "r", encoding="ascii") as f:
            raw = base64.b64decode("".join(f.read().split()))
    except OSError:
        raise MacroError(f"Template tidak ditemukan: assets/{name}")
    img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise MacroError(f"Template rusak: assets/{name}")
    return img


class _Templates:
    def __init__(self):
        self.host = _load_b64(HOST_TEMPLATE)
        self.fight = _load_b64(FIGHT_TEMPLATE)
        self.ok = _load_b64(OK_TEMPLATE)
        self.ready = _load_b64(READY_TEMPLATE)
        self.moves = vision.load_template(MOVES_TEMPLATE)


def run(ctx):
    t = _Templates()
    limit = f"{MAX_RAIDS}" if MAX_RAIDS else "tak terbatas"
    ctx.log(
        f"Mode {MODE_CHOICES[_MODE_VALUES.index(MODE)]} | "
        f"Raid {RAID_SLOT} | Move serang {ATTACK_SLOT} | BATTLE_TIMEOUT {BATTLE_TIMEOUT:g} | "
        f"EXIT_WAIT {EXIT_WAIT:g} | S {BACKWARD_DURATION:g} dtk, W {FORWARD_DURATION:g} dtk | "
        f"MAX_RAIDS {limit} | LOBBY_WAIT_TIMEOUT {LOBBY_WAIT_TIMEOUT:g}"
    )
    raid = 0
    while True:
        raid += 1
        ctx.log(f"Raid #{raid}: mulai")
        first_wait = _start_raid(ctx, t)
        attacks = _battle(ctx, t, first_wait)
        ctx.log(f"Raid #{raid}: selesai ({attacks} serangan)")
        ctx.wait(EXIT_WAIT)
        if MAX_RAIDS and raid >= MAX_RAIDS:
            ctx.log(f"MAX_RAIDS {MAX_RAIDS} tercapai, berhenti.")
            return
        _walk_back_and_forth(ctx)


# --- langkah 1-3: host raid --------------------------------------------------
def _visible(ctx, template, roi):
    return detect.template_visible(ctx, template, roi)


def _wait_raid_menu(ctx, t):
    # Tidak ada jeda tetap: hanya menunggu kalau menu raid belum tampil
    # (mis. setelah mundur-maju), supaya tidak mengklik overworld.
    if not ctx.wait_until(lambda: _visible(ctx, t.host, HOST_ROI), HOST_TIMEOUT):
        raise MacroError(
            "Tombol '+ Host' tidak ditemukan. Buka menu raid dan hadap gerbang "
            "dulu, atau perpanjang FORWARD_DURATION."
        )


def _start_raid(ctx, t):
    """Masuk lobby sampai battle dimulai. Mengembalikan detik tunggu pertama
    di battle (mode Duo menunggu teman yang mungkin masih bersiap)."""
    _wait_raid_menu(ctx, t)
    if MODE == MODE_HOST:
        _start_duo_host(ctx, t)
        return LOBBY_WAIT_TIMEOUT
    if MODE == MODE_GUEST:
        _start_duo_guest(ctx, t)
        return LOBBY_WAIT_TIMEOUT
    ctx.click_box(HOST_BOX)
    ctx.click_box(RAID_BOX)
    ctx.click_box(START_BOX)
    return 0.0


def _toggle_state(ctx):
    """'invite' = Invite Only, 'open' = Open, None = tidak terlihat."""
    if vision.color_fraction(
            ctx, TOGGLE_ROI, [OPEN_COLOR], LOBBY_COLOR_TOL) >= TOGGLE_MIN:
        return "open"
    if vision.color_fraction(
            ctx, TOGGLE_ROI, [INVITE_ONLY_COLOR], LOBBY_COLOR_TOL) >= TOGGLE_MIN:
        return "invite"
    return None


def _start_duo_host(ctx, t):
    """Host / Player 1: + Host, pilih raid, buka lobby (Invite Only -> Open),
    tunggu player 2 (Start berubah jadi Ready), klik Ready."""
    ctx.click_box(HOST_BOX)
    ctx.click_box(RAID_BOX)
    if not ctx.wait_until(lambda: _toggle_state(ctx) is not None, LOBBY_UI_TIMEOUT):
        raise MacroError(
            "Lobby tidak tampil setelah memilih raid (tombol Invite Only tidak ada)."
        )
    for _ in range(TOGGLE_TRIES):
        if _toggle_state(ctx) == "open":
            break                      # sudah Open: jangan diklik lagi (toggle)
        ctx.click_box(TOGGLE_BOX)
        if ctx.wait_until(lambda: _toggle_state(ctx) == "open", LOBBY_UI_TIMEOUT):
            break
    else:
        raise MacroError("Lobby tidak berubah jadi Open setelah klik Invite Only.")
    ctx.log("Lobby Open, menunggu player 2")
    if not ctx.wait_until(
            lambda: _visible(ctx, t.ready, READY_ROI), LOBBY_WAIT_TIMEOUT):
        raise MacroError(
            f"Player 2 tidak masuk dalam {LOBBY_WAIT_TIMEOUT:.0f} dtk "
            "(tombol Ready tidak muncul)."
        )
    ctx.log("Player 2 masuk, klik Ready")
    ctx.click_box(START_BOX)


def _open_lobby_point(ctx):
    """Titik tengah gumpalan kuning (lobby open / undangan) di daftar lobby,
    koordinat acuan; None kalau tidak ada. Lobby terkunci berwarna merah."""
    _, np = vision._cv()
    rgb = vision.grab_ref(ctx, LOBBY_AREA).astype(int)[..., ::-1]
    mask = np.abs(rgb - np.array(LOBBY_YELLOW_COLOR)).max(axis=2) <= LOBBY_COLOR_TOL
    if mask.mean() < LOBBY_YELLOW_MIN:
        return None
    ys, xs = np.nonzero(mask)
    return (LOBBY_AREA[0] + float(xs.mean()), LOBBY_AREA[1] + float(ys.mean()))


def _start_duo_guest(ctx, t):
    """Player 2: tunggu lobby kuning di sebelah + Host, klik, lalu Ready."""
    ctx.log("Menunggu lobby open / undangan dari host")
    deadline = time.monotonic() + LOBBY_WAIT_TIMEOUT
    while True:
        point = None
        if not ctx.wait_until(
                lambda: _lobby_found(ctx), max(0.0, deadline - time.monotonic())):
            raise MacroError(
                f"Lobby host tidak muncul dalam {LOBBY_WAIT_TIMEOUT:.0f} dtk "
                "(tidak ada lobby kuning)."
            )
        point = _open_lobby_point(ctx)
        if point is None:
            continue
        ctx.click_at(*point)
        if ctx.wait_until(
                lambda: _visible(ctx, t.ready, READY_ROI), JOIN_CONFIRM_TIMEOUT):
            break                      # sudah di dalam lobby
        ctx.log("Lobby belum terbuka, coba lagi")
    ctx.log("Masuk lobby host, klik Ready")
    ctx.click_box(START_BOX)


def _lobby_found(ctx):
    return _open_lobby_point(ctx) is not None


# --- langkah 4-6: battle sampai OK ------------------------------------------
def _battle(ctx, t, first_wait=0.0):
    """Serang selama menu Fight tampil sampai tombol OK muncul dan diklik.
    Mengembalikan jumlah serangan."""
    # first_wait: mode Duo, teman bisa baru klik Ready beberapa saat setelah kita.
    last_seen = time.monotonic() + max(0.0, first_wait - BATTLE_TIMEOUT)
    attacks = 0
    stuck = 0
    while True:
        ctx.check()
        now = time.monotonic()
        score, ok_x, ok_y = vision.find(ctx, t.ok, OK_ROI, detect.TEMPLATE_THRESHOLD)
        if score >= detect.TEMPLATE_THRESHOLD:
            ctx.log("Tombol OK terdeteksi, klik OK")
            ctx.click_at(ok_x, ok_y)
            return attacks
        if _visible(ctx, t.fight, FIGHT_ROI):
            last_seen = now
            if _attack(ctx, t):
                attacks += 1
                stuck = 0
                ctx.log(f"Serangan #{attacks}")
            else:
                stuck += 1
                if stuck >= MAX_STUCK:
                    raise MacroError(
                        f"Serangan gagal {MAX_STUCK}x berturut-turut (menu pilih "
                        "move tidak muncul atau menu Fight tidak hilang). Cek "
                        "layar battle raid."
                    )
            continue
        if now - last_seen > BATTLE_TIMEOUT:
            raise MacroError(
                f"Menu Fight maupun tombol OK tidak terlihat selama "
                f"{BATTLE_TIMEOUT:.0f} dtk. Cek layar."
            )
        ctx.wait(POLL)


def _attack(ctx, t):
    """Fight -> move serang -> tunggu menu Fight hilang. True kalau berhasil."""
    ctx.click_box(FIGHT_BOX)
    if not ctx.wait_until(lambda: _visible(ctx, t.moves, MOVES_ROI), MOVES_TIMEOUT):
        return False
    ctx.click_box(ATTACK_BOX)
    return ctx.wait_until(
        lambda: not _visible(ctx, t.fight, FIGHT_ROI), MENU_GONE_TIMEOUT
    )


# --- langkah 7: mundur-maju --------------------------------------------------
def _walk_back_and_forth(ctx):
    ctx.log(f"Mundur (S) {BACKWARD_DURATION:g} dtk, maju (W) {FORWARD_DURATION:g} dtk")
    ctx.hold_key(VK_S, BACKWARD_DURATION)
    ctx.hold_key(VK_W, FORWARD_DURATION)
