"""Auto Encounter v2.2.1: Shift+Q (auto walk bawaan game), Run di tiap encounter.
Kalau gleam dan/atau roam terdeteksi: otomatis Spare (move 3, kiri bawah) sampai
HP foe <5%, lalu lempar disc pertama sampai tertangkap. Corrupt / musik tidak
dikenali tetap berhenti tanpa menyentuh apa pun.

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
     bawah). Kalau ada corrupt / tidak dikenali: berhenti. Kalau tidak: klik Run.
  3. KELUAR: setelah klik Run tunggu layar hitam muncul lalu hilang = kembali
     ke overworld, ulang dari 1.
  4. CAPTURE (gleam/roam): Fight -> move 3 (Spare) diulang sampai bar HP foe
     <5%; lalu Items -> disc pertama -> Use diulang sampai muncul prompt
     nickname, klik No, tunggu layar hitam. Selama battle tidak ada layar hitam.
     Kalau layar hitam muncul di tengah capture (foe kabur / kalah), encounter
     dianggap selesai. Setelah tangkapan atau encounter selesai macro lanjut
     berburu (CONTINUE_AFTER_CAPTURE = True): tunggu layar hitam berikutnya.
"""

import os
import time

import audio
import detect
import vision
from runner import VK_Q, VK_SHIFT, MacroError

NAME = "Auto Encounter v2.2.1"
DESCRIPTION = (
    "Shift+Q, klik Run tiap encounter. Gleam/roam: auto Spare (move 3) lalu "
    "tangkap dengan disc pertama. Corrupt/tak dikenal: berhenti. Butuh audio game "
    "lewat output default."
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

NO_ENCOUNTER_TIMEOUT = 180   # detik tanpa encounter -> berhenti
BATTLE_TIMEOUT = 60          # detik dari layar hitam sampai Run tampil (terukur ~5-8)
EXIT_BLACK_TIMEOUT = 6       # setelah klik Run: tunggu layar hitam sampai segini
EXIT_CLEAR_TIMEOUT = 4       # lalu tunggu layar hitam hilang sampai segini
EXIT_SETTLE = 0.3            # jeda setelah layar hitam hilang
NO_BLACK_LOOKBACK = 5.0      # Run ketemu tanpa melihat layar hitam: anggap encounter
                             # mulai sekian detik lalu (Run tampil ~4-5 dtk setelah hitam)

# Pengenalan musik (roam / corrupt). Referensi: assets/music_ref.json.
CHECK_MUSIC = True
STOP_ON_UNKNOWN = True       # musik tidak dikenali (bukan wild/roam/corrupt) = berhenti,
                             # lebih aman daripada kabur dari encounter langka.
                             # False = tidak dikenali diperlakukan seperti wild (tetap dicatat).
STOP_LABELS = ("roam", "corrupt")   # nama lagu referensi yang menghentikan macro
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
SPARE_BOX = (505, 584, 718, 643)       # move 3 (kiri bawah) = Spare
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

MAX_SPARES = 6                   # batas putaran Spare
MAX_THROWS = 20                  # batas lemparan disc (cegah loop kalau disc habis)
MENU_TIMEOUT = 45                # tunggu menu battle kembali setelah aksi
MENU_GONE_TIMEOUT = 5            # tunggu menu hilang setelah aksi (animasi mulai)
ITEMS_LOAD_TIMEOUT = 8           # tunggu menu Items selesai fade
DIALOG_TIMEOUT = 5               # tunggu dialog Use tampil
CAPTURE_END_TIMEOUT = 10         # setelah klik No: tunggu layar hitam

HUNT_LOG = "hunt_log.txt"    # catatan permanen (di folder loomian_macro)

_START_WALK_SETTLE = 0.3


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
    """Setelah klik Run: tunggu layar hitam muncul lalu hilang."""
    if not ctx.wait_until(lambda: detect.black_visible(ctx), EXIT_BLACK_TIMEOUT, 0.05):
        ctx.log(
            f"Peringatan: layar hitam tidak muncul dalam {EXIT_BLACK_TIMEOUT} dtk "
            "setelah Run, lanjut."
        )
        return
    if not ctx.wait_until(
        lambda: not detect.black_visible(ctx), EXIT_CLEAR_TIMEOUT, 0.05
    ):
        ctx.log(f"Peringatan: layar hitam tidak hilang dalam {EXIT_CLEAR_TIMEOUT} dtk.")
        return
    ctx.wait(EXIT_SETTLE)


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
    """Kalau layar hitam tampil: tunggu hilang lalu EncounterOver. Selama
    battle (spare, lempar, gagal, sukses) tidak ada layar hitam."""
    if not detect.black_visible(ctx):
        return
    ctx.wait_until(lambda: not detect.black_visible(ctx), EXIT_CLEAR_TIMEOUT, 0.05)
    ctx.wait(EXIT_SETTLE)
    raise EncounterOver()


def _wait_menu_cycle(ctx, template, what):
    """Setelah sebuah aksi: tunggu menu utama hilang (animasi mulai), lalu
    tampil lagi. Return 'menu' atau 'nick' (prompt nickname = tertangkap)."""
    ctx.wait_until(lambda: not _menu_ready(ctx, template), MENU_GONE_TIMEOUT, 0.1)
    state = []

    def done():
        if detect.template_visible(ctx, state[0], NICK_ROI):
            state.append("nick")
            return True
        _check_black(ctx)
        if _menu_ready(ctx, template):
            state.append("menu")
            return True
        return False

    state.append(_load_nick())
    if not ctx.wait_until(done, MENU_TIMEOUT, 0.1):
        raise MacroError(
            f"Setelah {what}, menu battle tidak kembali dalam {MENU_TIMEOUT} dtk "
            "(dialog yang butuh klik? Loomian kalah?). Macro dihentikan."
        )
    return state[-1]


def _spare_until_low(ctx, template):
    """Fight -> move 3 (Spare) diulang sampai HP foe <5%."""
    moves = vision.load_template(MOVES_TEMPLATE)
    for i in range(1, MAX_SPARES + 1):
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
        "ada di move ke-3 Loomian pertama. Macro dihentikan."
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
    tunggu layar hitam (akhir encounter). Raise EncounterOver kalau layar hitam
    muncul lebih dulu (foe kabur / kalah)."""
    nick = _load_nick()
    state = "menu"
    if not detect.template_visible(ctx, nick, NICK_ROI):
        _spare_until_low(ctx, template)
    for i in range(1, MAX_THROWS + 1):
        _check_black(ctx)
        if detect.template_visible(ctx, nick, NICK_ROI):
            break
        ctx.log(f"Lempar disc #{i}")
        state = _throw_disc(ctx, template)
        if state == "nick":
            break
    else:
        raise MacroError(f"Belum tertangkap setelah {MAX_THROWS} lemparan (disc habis?). Macro dihentikan.")
    ctx.log("Tertangkap! Prompt nickname muncul, klik No")
    ctx.wait(0.3)
    ctx.click_at(*NICK_NO)
    if ctx.wait_until(lambda: detect.black_visible(ctx), CAPTURE_END_TIMEOUT, 0.05):
        ctx.wait_until(lambda: not detect.black_visible(ctx), EXIT_CLEAR_TIMEOUT + 4, 0.05)
        ctx.wait(EXIT_SETTLE)
    else:
        ctx.log(f"Peringatan: layar hitam tidak muncul dalam {CAPTURE_END_TIMEOUT} dtk setelah No.")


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
    listener = audio.LoopbackListener(ctx.log, music=CHECK_MUSIC)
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
            if listener.gleam_since(t_enc) or _music_stops(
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
                    if listener.gleam_since(t_enc):
                        break
                    music = _music(listener, t_enc)
            ctx.wait(GLEAM_GRACE)
            music = _music(listener, t_enc) or music
            if CHECK_MUSIC and music is None:
                ctx.log(f"Encounter #{encounters}: audio terlalu sedikit untuk mengenali musik")
                if STOP_ON_UNKNOWN:
                    _report_and_stop(ctx, template, listener, encounters, t_enc)
                    return
            if listener.gleam_since(t_enc) or _music_stops(music):
                if _report_and_stop(ctx, template, listener, encounters, t_enc):
                    phase = "walk"
                    deadline = time.monotonic() + NO_ENCOUNTER_TIMEOUT
                    continue
                return
            detail = f" ({music.label}: {music.describe()})" if music else ""
            ctx.log(f"Encounter #{encounters}: biasa{detail}, klik Run")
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
    gleam = listener.gleam_since(t_enc)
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
    musik_txt = f"musik {music.label} [{music.describe()}]" if music else "musik tidak terdeteksi"
    line = f"Encounter #{encounters}: {' + '.join(found) or 'pemicu hilang'} | {musik_txt}"
    ctx.log(("TEMUAN! " if found else "") + line + ". Run tidak diklik.")
    _write_hunt_log(line)
    _alert()
    if AUTO_CAPTURE and found and all(f in CAPTURE_FINDINGS for f in found):
        if _menu_ready(ctx, template):
            ctx.log("Gleam/roam: mulai auto capture")
            try:
                _capture(ctx, template)
            except EncounterOver:
                msg = f"Encounter #{encounters}: layar hitam saat capture = foe kabur / kalah, tidak tertangkap"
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
