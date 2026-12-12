"""Auto Encounter v2.4.1: Shift+Q (auto walk bawaan game), Run di tiap encounter.
Kalau gleam dan/atau roam terdeteksi: otomatis Spare (move pilihan, default
move 3 kiri bawah) sampai HP foe <5%, lalu lempar disc pertama sampai
tertangkap. Corrupt: otomatis kalahkan dengan move Serang (diulang sampai
battle selesai), lalu lanjut berburu. Musik tidak dikenali tetap berhenti tanpa
menyentuh apa pun.

Konfigurasi (CONFIG_OPTIONS, diubah lewat UI, lihat Panduan_Konfigurasi_Script.txt):
move Spare / serang, jenis temuan yang dicek (Roam / Gleam / Corrupt), batas
lemparan, Spare, dan serangan, auto capture, auto kalahkan corrupt, lanjut berburu, berhenti kalau musik tidak
dikenali, batas waktu tanpa encounter.

Prasyarat: pemain sudah berdiri di area rumput sebelum Start. Audio game harus
keluar lewat speaker/headphone default Windows (macro mendengarkan audio itu)
dan musik game harus menyala.

Siklus (ditentukan dari layar hitam, bukan waktu tunggu tetap):
  1. JALAN: auto walk jalan; tunggu layar hitam penuh = encounter dimulai.
  2. BATTLE: sejak layar hitam, dengarkan (a) suara gleam dan (b) musik
     encounter (wild / roam / corrupt) sambil menunggu tombol Run. Keduanya
     berbunyi SEBELUM Run tampil, jadi dicek lagi tepat sebelum klik. Kalau
     gleam, roam, atau corrupt terdengar (boleh bersamaan): bunyi bip, catat
     di log, JANGAN klik Run. Kalau hanya gleam/roam: lanjut ke CAPTURE (di
     bawah). Kalau corrupt (boleh dengan gleam): lanjut ke KALAHKAN. Kalau
     tidak dikenali: berhenti. Kalau tidak: klik Run.
  3. KELUAR: setelah klik Run tunggu layar hitam muncul lalu hilang = kembali
     ke overworld, ulang dari 1.
  4. CAPTURE (gleam/roam): Fight -> move Spare diulang sampai bar HP foe
     <5%; lalu Items -> disc pertama -> Use diulang sampai muncul prompt
     nickname, klik No, bersihkan dialog akhir sampai menu atas overworld tampil.
     Kalau menu atas overworld tampil di tengah capture (foe kabur / kalah), encounter
     dianggap selesai. Setelah tangkapan atau encounter selesai macro lanjut
     berburu (CONTINUE_AFTER_CAPTURE = True): tunggu layar hitam berikutnya.
  5. KALAHKAN (corrupt): Fight -> move Serang diulang selama menu battle
     tampil; dialog (exp, learn, evolusi) diklik; selesai kalau menu atas
     overworld tampil stabil. Lalu lanjut berburu (tunggu layar hitam berikutnya).
"""

import os
import time

import audio
import detect
import vision
from runner import VK_Q, VK_SHIFT, MacroError
from script_common import (
    MOVE_BOXES, MOVE_CHOICES, move_label, move_slot, to_int,
)

NAME = "Auto Encounter v2.4.1"
DESCRIPTION = (
    "Shift+Q, klik Run tiap encounter. Gleam/roam: auto Spare lalu tangkap "
    "dengan disc pertama. Corrupt: kalahkan dengan move Serang. Musik tak dikenal: "
    "berhenti. Butuh audio game lewat output default."
)

TEMPLATE = "run_button.png"

# Area pencarian (koordinat acuan 1366x768): sekitar tombol Run, dengan
# margin supaya tetap ketemu kalau posisinya bergeser sedikit.
SEARCH_ROI = (700, 600, 1080, 720)

# Area layar yang harus bebas dari jendela app (dipakai pengaman Always on top):
# tombol Run dan area deteksi layar hitam (kanan bawah).
KEEP_CLEAR = [SEARCH_ROI, detect.BLACK_ROI]

# Skor kecocokan minimum (0-1). Pengukuran: menu battle = 1.0, overworld
# = 0.09, intro "A wild ... appeared!" = 0.23.
THRESHOLD = 0.85

POLL_INTERVAL = 0.10     # jeda antar cek layar (layar hitam penuh hanya ~0,7 dtk)
SETTLE = 0.20            # tunggu sebentar setelah Run ketemu, lalu cek ulang
GLEAM_GRACE = 0.30       # tunda sebelum klik Run, lalu cek gleam sekali lagi

NO_ENCOUNTER_TIMEOUT = 180   # detik tanpa encounter -> berhenti (konfigurasi)
BATTLE_TIMEOUT = 60          # detik dari layar hitam sampai Run tampil (terukur ~5-8)
EXIT_BLACK_TIMEOUT = 6       # setelah klik Run: tunggu layar hitam sampai segini
EXIT_CLEAR_TIMEOUT = 4       # lalu tunggu layar hitam hilang sampai segini
EXIT_SETTLE = 0.3            # jeda setelah layar hitam hilang
NO_BLACK_LOOKBACK = 5.0      # Run ketemu tanpa melihat layar hitam: anggap encounter
                             # mulai sekian detik lalu (Run tampil ~4-5 dtk setelah hitam)

# Yang dicek tiap encounter (diatur lewat konfigurasi "Cek gleam / roam / corrupt").
CHECK_GLEAM = True           # dengarkan suara gleam
# Pengenalan musik (roam / corrupt). Referensi: assets/music_ref.json.
CHECK_MUSIC = True           # otomatis False kalau Roam dan Corrupt sama-sama tidak dicek
STOP_ON_UNKNOWN = True       # musik tidak dikenali (bukan wild/roam/corrupt) = berhenti,
                             # lebih aman daripada kabur dari encounter langka.
                             # False = tidak dikenali diperlakukan seperti wild (tetap dicatat).
STOP_LABELS = ("roam", "corrupt")   # nama lagu referensi yang menghentikan macro
                                    # (hanya yang dicek di konfigurasi)
MUSIC_WAIT = 3.0             # setelah Run tampil, tunggu sampai segini agar audio cukup
REPORT_SETTLE = 6.0          # setelah pemicu pertama, tetap dengarkan sampai Run tampil
                             # (maks segini) supaya gleam yang menumpuk ikut tercatat

# ---- Capture (gleam / roam) -------------------------------------------------
# Belum diuji di game asli. Koordinat acuan 1366x768, dari screenshot.
AUTO_CAPTURE = True              # False = gleam/roam hanya berhenti seperti v2.1.0
CAPTURE_FINDINGS = ("GLEAM", "ROAM")   # hanya temuan ini yang boleh ditangkap otomatis
CONTINUE_AFTER_CAPTURE = True    # True = setelah tangkapan lanjut menunggu encounter berikutnya
                                 # (auto walk tidak ditekan ulang; False = berhenti)

FIGHT_BOX = (783, 539, 988, 599)       # tombol Fight
ITEMS_BOX = (540, 595, 690, 635)       # tombol Items
# Posisi move (1 kiri atas, 2 kanan atas, 3 kiri bawah, 4 kanan bawah): lihat
# script_common.MOVE_BOXES. Dipilih lewat konfigurasi.
_DEFAULT_SPARE_SLOT = 3                # kiri bawah
_DEFAULT_ATTACK_SLOT = 1               # kiri atas
SPARE_SLOT = _DEFAULT_SPARE_SLOT       # move Spare
SPARE_BOX = MOVE_BOXES[SPARE_SLOT]
ATTACK_SLOT = _DEFAULT_ATTACK_SLOT     # move serang (kalahkan corrupt)
ATTACK_BOX = MOVE_BOXES[ATTACK_SLOT]
MOVES_ROI = (740, 600, 1030, 710)      # teks "Cancel" = menu move tampil
MOVES_TEMPLATE = "cancel_text.png"
FIRST_DISC = (494, 237)                # kotak kecil disc pertama di menu Items
USE_BOX = (548, 520, 695, 552)         # tombol Use
USE_ROI = (560, 525, 680, 548)         # tombol Use berwarna abu-abu = dialog tampil
USE_GREY = (102, 102, 102)
ITEMS_LOADED_ROI = (800, 548, 918, 647)   # area kuning kosong di menu Items
ITEMS_YELLOW = (195, 173, 66)             # kuning final (sebelum itu kuning gelap)
NICK_TEMPLATE = "nickname_no.b64"      # panel Yes/No "Give a nickname" (PNG base64, teks)
NICK_ROI = (940, 340, 1190, 560)
NICK_NO = (1066, 505)                  # tombol No

# Bar HP foe: isi hijau/kuning/merah di atas jalur abu-abu. Ukur pada garis
# y=226..230; mulai x=1104 supaya ikon status di kiri bar tidak ikut terhitung.
HP_STRIP = (1104, 226, 1328, 231)
HP_LOW_FRAC = 0.01               # porsi piksel terisi di strip <= ini = HP <5%
HP_SAMPLE_GAP = 0.4              # bar beranimasi: HP dianggap stabil kalau 2 sampel sama

MAX_SPARES = 6                   # batas putaran Spare (0 = tak terbatas)
MAX_THROWS = 20                  # batas lemparan disc (0 = tak terbatas). Kalau disc habis
                                 # lemparan tidak jalan dan MENU_TIMEOUT tetap menghentikan macro
MENU_TIMEOUT = 45                # tunggu menu battle kembali setelah aksi
MENU_GONE_TIMEOUT = 5            # tunggu menu hilang setelah aksi (animasi mulai)
ITEMS_LOAD_TIMEOUT = 8           # tunggu menu Items selesai fade
DIALOG_TIMEOUT = 5               # tunggu dialog Use tampil

# ---- Kalahkan corrupt ---------------------------------------------------------
# Belum diuji di game asli. Koordinat dan template dipakai ulang dari Auto Battle Ray.
AUTO_KILL_CORRUPT = True         # False = corrupt hanya berhenti seperti sebelumnya
KILL_FINDINGS = ("CORRUPT", "GLEAM")   # temuan yang boleh menyertai corrupt untuk dikalahkan
MAX_ATTACKS = 40                 # batas serangan (0 = tak terbatas)
KILL_MENU_TEMPLATE = "items_text.png"  # teks "Items" = menu utama battle tampil
KILL_MENU_ROI = (480, 570, 740, 660)
CHOICE_TEMPLATE = "choice_no.png"      # pilihan Yes/No learn: "No"
CHOICE_ROI = (940, 320, 1160, 460)
LEARN_BOX = (983, 367, 1131, 428)      # area klik dialog (bagian atas = "No" / skip)
LEARN_CLICK_REL = (0.5, 0.3)
CLICK_INTERVAL = 0.15            # jeda setelah tiap klik dialog
KILL_MENU_WAIT = 15              # tunggu menu battle muncul saat mulai
KILL_QUIET_TIMEOUT = 90          # tanpa kemajuan (serangan / dialog / layar hitam) selama ini = error
KILL_MENU_STABLE = 1.0           # menu atas overworld tampil stabil selama ini = battle selesai
KILL_POLL = 0.1
ENDED_CONFIRM = 0.4              # menu atas harus tampil lagi setelah jeda ini = encounter selesai
EXIT_MENU_TIMEOUT = 10           # setelah Run: tunggu menu atas tampil

HUNT_LOG = "hunt_log.txt"    # catatan permanen (di folder loomian_macro)

_START_WALK_SETTLE = 0.3

# ---- Konfigurasi -------------------------------------------------------------
# Dibaca UI (main.py) lewat CONFIG_OPTIONS; nilainya diterapkan ke konstanta di
# atas oleh apply_config() tepat sebelum script mulai. Default = perilaku v2.2.1.
CHECK_TARGET_CHOICES = ["Roam", "Gleam", "Corrupt"]

CONFIG_OPTIONS = [
    {"key": "SPARE_SLOT", "type": "dropdown", "label": "Move Spare",
     "choices": MOVE_CHOICES, "default": MOVE_CHOICES[_DEFAULT_SPARE_SLOT - 1]},
    {"key": "ATTACK_SLOT", "type": "dropdown",
     "label": "Move Serang (tidak boleh sama dengan Move Spare)",
     "choices": MOVE_CHOICES, "default": MOVE_CHOICES[_DEFAULT_ATTACK_SLOT - 1]},
    {"key": "CHECK_TARGETS", "type": "multiselect", "label": "Cek gleam / roam / corrupt",
     "choices": CHECK_TARGET_CHOICES, "default": list(CHECK_TARGET_CHOICES)},
    {"key": "MAX_THROWS", "type": "number",
     "label": "MAX_THROWS (batas lemparan disc, 0 = tak terbatas)",
     "default": MAX_THROWS, "min": 0, "max": 999, "step": 1, "integer": True},
    {"key": "MAX_ATTACKS", "type": "number",
     "label": "MAX_ATTACKS (batas serangan ke corrupt, 0 = tak terbatas)",
     "default": MAX_ATTACKS, "min": 0, "max": 999, "step": 1, "integer": True},
    {"key": "MAX_SPARES", "type": "number",
     "label": "MAX_SPARES (batas putaran Spare, 0 = tak terbatas)",
     "default": MAX_SPARES, "min": 0, "max": 999, "step": 1, "integer": True},
    {"key": "AUTO_CAPTURE", "type": "checkbox", "label": "Auto capture",
     "text": "Tangkap gleam/roam otomatis (mati = hanya berhenti)",
     "default": AUTO_CAPTURE},
    {"key": "AUTO_KILL_CORRUPT", "type": "checkbox", "label": "Auto kalahkan corrupt",
     "text": "Serang corrupt dengan Move Serang (mati = hanya berhenti)",
     "default": AUTO_KILL_CORRUPT},
    {"key": "CONTINUE_AFTER_CAPTURE", "type": "checkbox", "label": "Setelah tangkapan",
     "text": "Lanjut berburu (mati = berhenti)",
     "default": CONTINUE_AFTER_CAPTURE},
    {"key": "STOP_ON_UNKNOWN", "type": "checkbox", "label": "Musik tidak dikenali",
     "text": "Berhenti (mati = dianggap encounter biasa)",
     "default": STOP_ON_UNKNOWN},
    {"key": "NO_ENCOUNTER_TIMEOUT", "type": "number",
     "label": "NO_ENCOUNTER_TIMEOUT (detik tanpa encounter)",
     "default": NO_ENCOUNTER_TIMEOUT, "min": 30, "max": 3600, "step": 10, "integer": True},
]

_DEFAULT = {item["key"]: item["default"] for item in CONFIG_OPTIONS}


def validate_config(values):
    """Pesan kesalahan (str) kalau kombinasi pilihan tidak boleh, selain itu None.
    Dipanggil UI setiap pilihan berubah dan sebelum Start."""
    spare = move_slot(values.get("SPARE_SLOT"), _DEFAULT_SPARE_SLOT)
    attack = move_slot(values.get("ATTACK_SLOT"), _DEFAULT_ATTACK_SLOT)
    if spare == attack:
        return (f"Move Spare dan Move Serang tidak boleh sama (keduanya Move {spare}). "
                "Ubah salah satunya.")
    return None


def apply_config(values):
    global SPARE_SLOT, SPARE_BOX, ATTACK_SLOT, ATTACK_BOX
    global CHECK_GLEAM, CHECK_MUSIC, STOP_LABELS, STOP_ON_UNKNOWN
    global MAX_THROWS, MAX_SPARES, AUTO_CAPTURE, CONTINUE_AFTER_CAPTURE
    global AUTO_KILL_CORRUPT, MAX_ATTACKS
    global NO_ENCOUNTER_TIMEOUT

    spare = move_slot(values.get("SPARE_SLOT"), _DEFAULT_SPARE_SLOT)
    attack = move_slot(values.get("ATTACK_SLOT"), _DEFAULT_ATTACK_SLOT)
    if attack == spare:
        # UI sudah menolak ini (validate_config); jaga-jaga kalau JSON diedit tangan.
        attack = next(slot for slot in MOVE_BOXES if slot != spare)
    SPARE_SLOT, SPARE_BOX = spare, MOVE_BOXES[spare]
    ATTACK_SLOT, ATTACK_BOX = attack, MOVE_BOXES[attack]

    targets = values.get("CHECK_TARGETS")
    if not isinstance(targets, (list, tuple)):
        targets = CHECK_TARGET_CHOICES
    CHECK_GLEAM = "Gleam" in targets
    STOP_LABELS = tuple(name.lower() for name in ("Roam", "Corrupt") if name in targets)
    CHECK_MUSIC = bool(STOP_LABELS)

    STOP_ON_UNKNOWN = bool(values.get("STOP_ON_UNKNOWN", _DEFAULT["STOP_ON_UNKNOWN"]))
    AUTO_CAPTURE = bool(values.get("AUTO_CAPTURE", _DEFAULT["AUTO_CAPTURE"]))
    CONTINUE_AFTER_CAPTURE = bool(
        values.get("CONTINUE_AFTER_CAPTURE", _DEFAULT["CONTINUE_AFTER_CAPTURE"]))
    AUTO_KILL_CORRUPT = bool(
        values.get("AUTO_KILL_CORRUPT", _DEFAULT["AUTO_KILL_CORRUPT"]))
    MAX_ATTACKS = to_int(values.get("MAX_ATTACKS"), _DEFAULT["MAX_ATTACKS"], 0, 999)
    MAX_THROWS = to_int(values.get("MAX_THROWS"), _DEFAULT["MAX_THROWS"], 0, 999)
    MAX_SPARES = to_int(values.get("MAX_SPARES"), _DEFAULT["MAX_SPARES"], 0, 999)
    NO_ENCOUNTER_TIMEOUT = to_int(
        values.get("NO_ENCOUNTER_TIMEOUT"), _DEFAULT["NO_ENCOUNTER_TIMEOUT"], 30, 3600)


def _limit_text(value):
    return "tak terbatas" if value == 0 else str(value)


def _log_config(ctx):
    checks = [name for name, on in (
        ("Roam", "roam" in STOP_LABELS), ("Gleam", CHECK_GLEAM),
        ("Corrupt", "corrupt" in STOP_LABELS)) if on]
    ctx.log("Cek: " + (", ".join(checks) if checks else "tidak ada"))
    ctx.log(
        f"Spare: {move_label(SPARE_SLOT)} | maks Spare {_limit_text(MAX_SPARES)}, "
        f"maks lemparan {_limit_text(MAX_THROWS)} | Serang: {move_label(ATTACK_SLOT)}, "
        f"maks serangan {_limit_text(MAX_ATTACKS)}, auto kalahkan corrupt "
        f"{'ya' if AUTO_KILL_CORRUPT else 'tidak'} | auto capture "
        f"{'ya' if AUTO_CAPTURE else 'tidak'}, lanjut setelah tangkapan "
        f"{'ya' if CONTINUE_AFTER_CAPTURE else 'tidak'} | batas tanpa encounter "
        f"{NO_ENCOUNTER_TIMEOUT} dtk"
    )
    if not checks:
        ctx.log(
            "PERINGATAN: Gleam, Roam, dan Corrupt sama-sama tidak dicek. Macro hanya "
            "klik Run di tiap encounter, termasuk yang langka."
        )


class _NoListener:
    """Pengganti LoopbackListener kalau tidak ada yang perlu didengarkan
    (Gleam, Roam, dan Corrupt sama-sama tidak dicek): tidak membuka audio."""

    error = None

    def start(self):
        pass

    def stop(self):
        pass

    def healthy(self):
        return True

    def gleam_since(self, t):
        return False

    def classify_music(self, t_enc):
        return None


def _gleam_heard(listener, t_enc):
    """Gleam terdengar sejak t_enc dan Gleam dicek di konfigurasi."""
    return CHECK_GLEAM and listener.gleam_since(t_enc)


def _alert():
    """Bip 3x (Windows). Gagal diam-diam di OS lain."""
    try:
        import winsound

        for _ in range(3):
            winsound.Beep(1200, 200)
    except Exception:
        pass


def _write_hunt_log(line):
    """Tambahkan satu baris berstempel waktu ke hunt_log.txt (gagal = diam)."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), HUNT_LOG)
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " | " + line + "\n")
    except OSError:
        pass


def _find_run(ctx, template):
    """Return (cx, cy) tombol Run kalau tampil, selain itu None. Cek ulang
    setelah SETTLE karena menu bisa masih fade-in (pakai posisi final)."""
    score, cx, cy = vision.find(ctx, template, SEARCH_ROI, THRESHOLD)
    if score < THRESHOLD:
        return None
    ctx.wait(SETTLE)
    score, cx, cy = vision.find(ctx, template, SEARCH_ROI, THRESHOLD)
    return (cx, cy) if score >= THRESHOLD else None


def _wait_exit(ctx):
    """Setelah klik Run: tunggu layar hitam muncul lalu hilang, lalu menu atas
    tampil (penanda akhir yang tahan area gelap)."""
    if not ctx.wait_until(lambda: detect.black_visible(ctx), EXIT_BLACK_TIMEOUT, 0.05):
        ctx.log(
            f"Peringatan: layar hitam tidak muncul dalam {EXIT_BLACK_TIMEOUT} dtk "
            "setelah Run, lanjut."
        )
    elif not ctx.wait_until(
        lambda: not detect.black_visible(ctx), EXIT_CLEAR_TIMEOUT, 0.05
    ):
        ctx.log(f"Peringatan: layar hitam tidak hilang dalam {EXIT_CLEAR_TIMEOUT} dtk.")
    else:
        ctx.wait(EXIT_SETTLE)
    if not _wait_menu_top(ctx, EXIT_MENU_TIMEOUT):
        ctx.log(f"Peringatan: menu atas tidak tampil dalam {EXIT_MENU_TIMEOUT} dtk setelah Run, lanjut.")


def _wait_menu_top(ctx, timeout):
    """Menu atas overworld tampil stabil (dua cek berjarak ENDED_CONFIRM)."""
    def stable():
        if not detect.menu_visible(ctx):
            return False
        ctx.wait(ENDED_CONFIRM)
        return detect.menu_visible(ctx)
    return ctx.wait_until(stable, timeout, 0.1)


def _load_nick():
    """Template panel Yes/No dari assets/nickname_no.b64 (PNG dalam base64,
    supaya patch tetap teks murni)."""
    import base64

    cv2, np = vision._cv()
    path = os.path.join(vision.ASSETS, NICK_TEMPLATE)
    try:
        with open(path, "r", encoding="ascii") as f:
            raw = base64.b64decode("".join(f.read().split()))
    except OSError:
        raise MacroError(f"Template tidak ditemukan: assets/{NICK_TEMPLATE}")
    img = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise MacroError(f"Template rusak: assets/{NICK_TEMPLATE}")
    return img


def _menu_ready(ctx, template):
    """Menu utama battle (tombol Run) tampil."""
    score, _, _ = vision.find(ctx, template, SEARCH_ROI, THRESHOLD)
    return score >= THRESHOLD


def _foe_hp(ctx):
    """Perkiraan porsi HP foe (0..1) dari bar, atau None kalau bar tidak
    terbaca (panel foe tidak tampil)."""
    _, np = vision._cv()
    rgb = vision.grab_ref(ctx, HP_STRIP).astype(int)[..., ::-1]
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    green = (g > 180) & (r < 130) & (b < 190)
    yellow = (r > 200) & (g > 180) & (b < 150)
    red = (r > 180) & (g < 130) & (b < 130)
    grey = (abs(r - g) < 22) & (abs(g - b) < 40) & (r < 130) & (r > 50)
    fill = green | yellow | red
    if float((fill | grey).mean()) < 0.85:
        return None
    return float(fill.mean())


def _foe_hp_stable(ctx):
    """HP foe setelah bar berhenti bergerak; None kalau tidak terbaca."""
    last = _foe_hp(ctx)
    for _ in range(10):
        ctx.wait(HP_SAMPLE_GAP)
        cur = _foe_hp(ctx)
        if cur is not None and last is not None and abs(cur - last) < 0.005:
            return cur
        last = cur
    return last


class EncounterOver(Exception):
    """Layar hitam muncul di tengah capture: foe kabur / kalah, encounter selesai."""


def _check_black(ctx):
    """Akhir encounter di tengah capture (foe kabur / kalah): menu atas overworld
    tampil stabil. Layar hitam TIDAK dipakai: area gelap (mis. Uhnne Fair) dan
    adegan tangkap membuat layar hampir hitam di tengah battle. Nama fungsi
    dipertahankan; raise EncounterOver."""
    if not detect.menu_visible(ctx):
        return
    ctx.wait(ENDED_CONFIRM)
    if detect.menu_visible(ctx):
        raise EncounterOver()


def _wait_menu_cycle(ctx, template, what):
    """Setelah sebuah aksi: tunggu menu utama hilang (animasi mulai), lalu
    tampil lagi. Return 'menu' atau 'nick' (prompt nickname = tertangkap)."""
    ctx.wait_until(lambda: not _menu_ready(ctx, template), MENU_GONE_TIMEOUT, 0.1)
    state = []
    last_click = [0.0]

    def done():
        if detect.template_visible(ctx, state[0], NICK_ROI):
            state.append("nick")
            return True
        _check_black(ctx)
        if _menu_ready(ctx, template):
            state.append("menu")
            return True
        # Dialog putih (mis. exp / learn setelah foe kalah): menu atas baru tampil
        # setelah dialog diklik habis, jadi klik pelan-pelan (kilatan putih dilewati).
        now = time.monotonic()
        if now - last_click[0] >= 0.5 and not detect.flash_visible(ctx) and (
            detect.dialog_visible(ctx)
        ):
            ctx.multi_click_box(LEARN_BOX, 1, CLICK_INTERVAL, rel=LEARN_CLICK_REL)
            last_click[0] = now
        return False

    state.append(_load_nick())
    if not ctx.wait_until(done, MENU_TIMEOUT, 0.1):
        raise MacroError(
            f"Setelah {what}, menu battle tidak kembali dalam {MENU_TIMEOUT} dtk "
            "(dialog yang butuh klik? Loomian kalah?). Macro dihentikan."
        )
    return state[-1]


def _spare_until_low(ctx, template):
    """Fight -> move Spare diulang sampai HP foe <5%. MAX_SPARES = 0: tanpa batas
    (berhenti hanya kalau HP rendah, nickname muncul, menu atas tampil, atau Stop)."""
    moves = vision.load_template(MOVES_TEMPLATE)
    i = 0
    while MAX_SPARES == 0 or i < MAX_SPARES:
        i += 1
        _check_black(ctx)
        hp = _foe_hp_stable(ctx)
        _check_black(ctx)
        if hp is not None and hp <= HP_LOW_FRAC:
            ctx.log(f"HP foe <5% (isi bar {hp:.2f}), lanjut tangkap")
            return
        ctx.log(f"Spare #{i} (HP foe " + ("tidak terbaca" if hp is None else f"~{hp:.0%}") + ")")
        ctx.click_box(FIGHT_BOX)
        if not ctx.wait_until(lambda: detect.template_visible(ctx, moves, MOVES_ROI), 5, 0.1):
            _check_black(ctx)
            raise MacroError("Menu move tidak muncul setelah klik Fight. Macro dihentikan.")
        ctx.wait(0.3)
        ctx.click_box(SPARE_BOX)
        if _wait_menu_cycle(ctx, template, "Spare") == "nick":
            return
    raise MacroError(
        f"HP foe masih >5% setelah {MAX_SPARES} kali Spare. Pastikan Spare "
        f"ada di Move {SPARE_SLOT} Loomian pertama. Macro dihentikan."
    )


def _throw_disc(ctx, template):
    """Items -> disc pertama -> Use. Return 'menu' atau 'nick'."""
    ctx.click_box(ITEMS_BOX)
    if not ctx.wait_until(
        lambda: vision.color_fraction(ctx, ITEMS_LOADED_ROI, [ITEMS_YELLOW], 25) > 0.9,
        ITEMS_LOAD_TIMEOUT, 0.1,
    ):
        _check_black(ctx)
        raise MacroError("Menu Items tidak selesai termuat. Macro dihentikan.")
    ctx.click_at(*FIRST_DISC)
    if not ctx.wait_until(
        lambda: vision.color_fraction(ctx, USE_ROI, [USE_GREY], 12) > 0.5,
        DIALOG_TIMEOUT, 0.05,
    ):
        _check_black(ctx)
        raise MacroError("Dialog Use tidak muncul setelah klik disc. Macro dihentikan.")
    ctx.click_box(USE_BOX)
    return _wait_menu_cycle(ctx, template, "lempar disc")


def _capture(ctx, template):
    """Spare sampai HP <5%, lempar disc pertama sampai prompt nickname, klik No,
    bersihkan dialog akhir sampai menu atas tampil. Raise EncounterOver kalau
    menu atas tampil lebih dulu (foe kabur / kalah)."""
    nick = _load_nick()
    state = "menu"
    if not detect.template_visible(ctx, nick, NICK_ROI):
        _spare_until_low(ctx, template)
    throws = 0
    while MAX_THROWS == 0 or throws < MAX_THROWS:   # MAX_THROWS = 0: tanpa batas
        _check_black(ctx)
        if detect.template_visible(ctx, nick, NICK_ROI):
            break
        throws += 1
        ctx.log(f"Lempar disc #{throws}")
        state = _throw_disc(ctx, template)
        if state == "nick":
            break
    else:
        raise MacroError(f"Belum tertangkap setelah {MAX_THROWS} lemparan (disc habis?). Macro dihentikan.")
    ctx.log("Tertangkap! Prompt nickname muncul, klik No")
    ctx.wait(0.3)
    ctx.click_at(*NICK_NO)
    _finish_to_overworld(ctx)


def _finish_to_overworld(ctx):
    """Setelah No pada nickname: klik dialog akhir (exp, learn, evolusi) sampai
    menu atas overworld tampil stabil. Tanpa kemajuan KILL_QUIET_TIMEOUT detik:
    peringatan lalu lanjut (tangkapan sudah berhasil)."""
    choice_t = vision.load_template(CHOICE_TEMPLATE)
    progress = time.monotonic()
    clicks = 0
    while True:
        ctx.check()
        now = time.monotonic()
        if now - progress > KILL_QUIET_TIMEOUT:
            ctx.log(f"Peringatan: menu atas tidak tampil dalam {KILL_QUIET_TIMEOUT} dtk setelah tangkapan, lanjut.")
            return
        if detect.menu_visible(ctx):
            ctx.wait(ENDED_CONFIRM)
            if detect.menu_visible(ctx):
                if clicks:
                    ctx.log(f"Akhir tangkapan: {clicks} klik dialog")
                return
        if not detect.flash_visible(ctx) and (
            detect.dialog_visible(ctx) or detect.template_visible(ctx, choice_t, CHOICE_ROI)
        ):
            ctx.multi_click_box(LEARN_BOX, 1, CLICK_INTERVAL, rel=LEARN_CLICK_REL)
            clicks += 1
            progress = time.monotonic()
            continue
        if detect.black_visible(ctx):
            progress = now
        ctx.wait(KILL_POLL)


def _battle_menu_visible(ctx, menu_t):
    return detect.template_visible(ctx, menu_t, KILL_MENU_ROI)


def _attack_once(ctx, menu_t, moves_t):
    """Fight -> move Serang, lalu tunggu menu battle hilang (animasi mulai)."""
    for _ in range(3):
        ctx.click_box(FIGHT_BOX)
        if ctx.wait_until(lambda: detect.template_visible(ctx, moves_t, MOVES_ROI), 2.5, 0.1):
            break
    else:
        raise MacroError("Menu pilih move tidak muncul setelah klik Fight. Macro dihentikan.")
    ctx.click_box(ATTACK_BOX)
    ctx.wait_until(lambda: not _battle_menu_visible(ctx, menu_t), MENU_GONE_TIMEOUT, 0.1)


def _kill_corrupt(ctx):
    """Serang sampai battle selesai. Return (jumlah serangan, jumlah klik dialog).

    Satu putaran: menu battle (teks "Items") tampil -> serang; dialog putih /
    pilihan Yes/No learn -> klik (kilatan putih layar penuh tidak diklik);
    selesai kalau menu atas overworld tampil stabil SETELAH minimal satu
    serangan (menu atas juga tampil di dialog pra-battle, jadi tidak dipakai
    sebelum itu). Tanpa kemajuan KILL_QUIET_TIMEOUT detik = error.
    """
    menu_t = vision.load_template(KILL_MENU_TEMPLATE)
    moves_t = vision.load_template(MOVES_TEMPLATE)
    choice_t = vision.load_template(CHOICE_TEMPLATE)
    if not ctx.wait_until(lambda: _battle_menu_visible(ctx, menu_t), KILL_MENU_WAIT, 0.1):
        raise MacroError(
            f"Menu battle (Items) tidak muncul dalam {KILL_MENU_WAIT} dtk. "
            "Macro dihentikan."
        )
    attacks = clicks = 0
    menu_since = None
    progress = time.monotonic()
    while True:
        ctx.check()
        now = time.monotonic()
        if now - progress > KILL_QUIET_TIMEOUT:
            raise MacroError(
                f"Tidak ada kemajuan {KILL_QUIET_TIMEOUT} dtk saat mengalahkan corrupt "
                f"({attacks} serangan, {clicks} klik). Cek layar (Loomian kalah? "
                "dialog yang tidak dikenal?). Macro dihentikan."
            )
        if attacks and detect.menu_visible(ctx):
            if menu_since is None:
                menu_since = now
            if now - menu_since >= KILL_MENU_STABLE:
                return attacks, clicks
        else:
            menu_since = None
        if _battle_menu_visible(ctx, menu_t):
            if MAX_ATTACKS and attacks >= MAX_ATTACKS:
                raise MacroError(
                    f"Corrupt belum kalah setelah {MAX_ATTACKS} serangan. "
                    "Macro dihentikan."
                )
            attacks += 1
            ctx.log(f"Serang #{attacks}")
            _attack_once(ctx, menu_t, moves_t)
            progress = time.monotonic()
            continue
        if not detect.flash_visible(ctx) and (
            detect.dialog_visible(ctx) or detect.template_visible(ctx, choice_t, CHOICE_ROI)
        ):
            ctx.multi_click_box(LEARN_BOX, 1, CLICK_INTERVAL, rel=LEARN_CLICK_REL)
            clicks += 1
            progress = time.monotonic()
            continue
        if detect.black_visible(ctx):
            progress = now
        ctx.wait(KILL_POLL)


def _music(listener, t_enc):
    """MusicResult atau None (pengenal mati / audio belum cukup)."""
    return listener.classify_music(t_enc) if CHECK_MUSIC else None


def _music_stops(result, unknown=True):
    """True kalau hasil musik ini harus menghentikan macro. unknown=False:
    hanya roam/corrupt yang pasti (dipakai pengecekan dini, supaya potongan
    audio pendek yang terganggu SFX tidak menghentikan macro; keputusan
    "tidak dikenali" baru diambil saat Run tampil)."""
    if result is None:
        return False
    if result.label in STOP_LABELS:
        return True
    return unknown and result.label == "unknown" and STOP_ON_UNKNOWN


def run(ctx):
    template = vision.load_template(TEMPLATE)
    _log_config(ctx)
    if CHECK_GLEAM or CHECK_MUSIC:
        listener = audio.LoopbackListener(ctx.log, music=CHECK_MUSIC)
    else:
        listener = _NoListener()
    listener.start()
    try:
        _loop(ctx, template, listener)
    finally:
        listener.stop()


def _loop(ctx, template, listener):
    ctx.log("Shift+Q (auto walk)...")
    ctx.press_combo([VK_SHIFT], VK_Q)
    ctx.wait(_START_WALK_SETTLE)

    encounters = 0
    phase = "walk"
    t_enc = 0.0          # waktu encounter dimulai (monotonic); audio dihitung sejak ini
    deadline = time.monotonic() + NO_ENCOUNTER_TIMEOUT

    while True:
        ctx.check()
        now = time.monotonic()

        if phase == "walk":
            if detect.black_visible(ctx):
                encounters += 1
                t_enc = now
                phase = "battle"
                ctx.log(f"Encounter #{encounters}: layar hitam, battle dimulai")
                continue
            # Layar hitam terlewat (mis. macro baru jalan di tengah encounter):
            # kalau Run sudah tampil, anggap encounter sedang berjalan.
            if _find_run(ctx, template) is not None:
                encounters += 1
                t_enc = now - NO_BLACK_LOOKBACK
                phase = "battle"
                ctx.log(f"Encounter #{encounters}: Run tampil (layar hitam tidak terlihat)")
                continue
            if now > deadline:
                raise MacroError(
                    f"Tidak ada encounter selama {NO_ENCOUNTER_TIMEOUT} detik. "
                    f"Macro dihentikan ({encounters} encounter)."
                )
            ctx.wait(POLL_INTERVAL)

        elif phase == "battle":
            # Pemicu awal (sebelum Run tampil): gleam atau musik roam/corrupt.
            if _gleam_heard(listener, t_enc) or _music_stops(
                _music(listener, t_enc), unknown=False
            ):
                if _report_and_stop(ctx, template, listener, encounters, t_enc):
                    phase = "walk"
                    deadline = time.monotonic() + NO_ENCOUNTER_TIMEOUT
                    continue
                return
            if now - t_enc > BATTLE_TIMEOUT:
                raise MacroError(
                    f"Tombol Run tidak muncul {BATTLE_TIMEOUT} detik setelah encounter "
                    f"#{encounters} dimulai. Macro dihentikan."
                )
            pos = _find_run(ctx, template)
            if pos is None:
                ctx.wait(POLL_INTERVAL)
                continue
            # Tombol Run tampil. Pastikan audio hidup (kalau mati, gleam/roam/
            # corrupt tak akan terdengar: lebih aman berhenti daripada kabur).
            if not listener.healthy():
                raise MacroError(
                    "Penangkap audio mati"
                    + (f" ({listener.error})" if listener.error else "")
                    + ". Macro dihentikan supaya encounter langka tidak terlewat."
                )
            # Tunggu sampai audio cukup untuk mengenali musik.
            music = _music(listener, t_enc)
            if CHECK_MUSIC and music is None:
                end = time.monotonic() + MUSIC_WAIT
                while music is None and time.monotonic() < end:
                    ctx.wait(POLL_INTERVAL)
                    if _gleam_heard(listener, t_enc):
                        break
                    music = _music(listener, t_enc)
            ctx.wait(GLEAM_GRACE)
            music = _music(listener, t_enc) or music
            if CHECK_MUSIC and music is None:
                ctx.log(f"Encounter #{encounters}: audio terlalu sedikit untuk mengenali musik")
                if STOP_ON_UNKNOWN:
                    _report_and_stop(ctx, template, listener, encounters, t_enc)
                    return
            if _gleam_heard(listener, t_enc) or _music_stops(music):
                if _report_and_stop(ctx, template, listener, encounters, t_enc):
                    phase = "walk"
                    deadline = time.monotonic() + NO_ENCOUNTER_TIMEOUT
                    continue
                return
            detail = f" ({music.label}: {music.describe()})" if music else ""
            # Yang terdengar tapi tidak dicek di konfigurasi: jangan diam-diam
            # dianggap biasa, supaya jelas di log kalau macro kabur dari temuan.
            skipped = []
            if not CHECK_GLEAM and listener.gleam_since(t_enc):
                skipped.append("gleam")
            if music is not None and music.label in ("roam", "corrupt"):
                if music.label not in STOP_LABELS:
                    skipped.append(music.label)
            kind = "biasa"
            if skipped:
                kind = f"{' + '.join(skipped)} terdengar tapi tidak dicek (konfigurasi)"
            ctx.log(f"Encounter #{encounters}: {kind}{detail}, klik Run")
            ctx.click_at(*pos)
            phase = "exit"

        else:  # exit
            _wait_exit(ctx)
            ctx.log(f"Encounter #{encounters} selesai, mencari lagi...")
            phase = "walk"
            deadline = time.monotonic() + NO_ENCOUNTER_TIMEOUT


def _report_and_stop(ctx, template, listener, encounters, t_enc):
    """Pemicu pertama sudah terjadi. Tetap dengarkan sampai Run tampil (maks
    REPORT_SETTLE) supaya gleam yang menumpuk dengan roam/corrupt ikut
    tercatat, lalu catat semua temuan dan berhenti. Run tidak diklik."""
    end = time.monotonic() + REPORT_SETTLE
    while time.monotonic() < end:
        ctx.check()
        if _find_run(ctx, template) is not None:
            ctx.wait(GLEAM_GRACE)
            break
        ctx.wait(POLL_INTERVAL)
    gleam = _gleam_heard(listener, t_enc)
    music = _music(listener, t_enc)

    found = []
    if gleam:
        found.append("GLEAM")
    if music is not None:
        if music.label in STOP_LABELS:
            found.append(music.label.upper())
        elif music.label == "unknown" and STOP_ON_UNKNOWN:
            found.append("MUSIK TIDAK DIKENALI")
    elif CHECK_MUSIC and STOP_ON_UNKNOWN:
        found.append("MUSIK TIDAK TERDENGAR")
    if music:
        musik_txt = f"musik {music.label} [{music.describe()}]"
    else:
        musik_txt = "musik tidak terdeteksi" if CHECK_MUSIC else "musik tidak dicek"
    line = f"Encounter #{encounters}: {' + '.join(found) or 'pemicu hilang'} | {musik_txt}"
    ctx.log(("TEMUAN! " if found else "") + line + ". Run tidak diklik.")
    _write_hunt_log(line)
    _alert()
    if AUTO_KILL_CORRUPT and "CORRUPT" in found and all(f in KILL_FINDINGS for f in found):
        ctx.log("Corrupt: mulai auto kalahkan" + (" (gleam ikut terdengar)" if gleam else ""))
        attacks, clicks = _kill_corrupt(ctx)
        msg = f"Encounter #{encounters}: corrupt dikalahkan ({attacks} serangan, {clicks} klik dialog)"
        ctx.log(msg + ". Lanjut mencari encounter.")
        _write_hunt_log(msg)
        _alert()
        return True
    if AUTO_CAPTURE and found and all(f in CAPTURE_FINDINGS for f in found):
        if _menu_ready(ctx, template):
            ctx.log("Gleam/roam: mulai auto capture")
            try:
                _capture(ctx, template)
            except EncounterOver:
                msg = f"Encounter #{encounters}: menu atas tampil saat capture = foe kabur / kalah, tidak tertangkap"
                ctx.log(msg + ". Lanjut mencari encounter.")
                _write_hunt_log(msg)
                _alert()
                return True
            ctx.log(f"Encounter #{encounters}: tangkapan selesai.")
            _write_hunt_log(f"Encounter #{encounters}: tangkapan selesai (nickname No)")
            _alert()
            if CONTINUE_AFTER_CAPTURE:
                ctx.log("Lanjut mencari encounter berikutnya.")
                return True
            ctx.log("Macro berhenti (CONTINUE_AFTER_CAPTURE = False).")
            return False
        ctx.log("Menu battle tidak tampil, auto capture dilewati.")
    ctx.log("Macro berhenti. Auto walk di game: tekan Shift+Q sendiri kalau perlu.")
    return False
