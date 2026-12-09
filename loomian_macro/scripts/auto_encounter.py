"""Auto Encounter v2.1.0: Shift+Q (auto walk bawaan game), Run di tiap encounter,
berhenti kalau terdengar gleam, musik roam, atau musik corrupt.

Prasyarat: pemain sudah berdiri di area rumput sebelum Start. Audio game harus
keluar lewat speaker/headphone default Windows (macro mendengarkan audio itu)
dan musik game harus menyala.

Siklus (ditentukan dari layar hitam, bukan waktu tunggu tetap):
  1. JALAN: auto walk jalan; tunggu layar hitam penuh = encounter dimulai.
  2. BATTLE: sejak layar hitam, dengarkan (a) suara gleam dan (b) musik
     encounter (wild / roam / corrupt) sambil menunggu tombol Run. Keduanya
     berbunyi SEBELUM Run tampil, jadi dicek lagi tepat sebelum klik. Kalau
     gleam, roam, atau corrupt terdengar (boleh bersamaan): berhenti, bunyi
     bip, catat di log, JANGAN klik Run. Kalau tidak: klik Run.
  3. KELUAR: setelah klik Run tunggu layar hitam muncul lalu hilang = kembali
     ke overworld, ulang dari 1.
"""

import os
import time

import audio
import detect
import vision
from runner import VK_Q, VK_SHIFT, MacroError

NAME = "Auto Encounter v2.1.0"
DESCRIPTION = (
    "Shift+Q, klik Run tiap encounter, berhenti kalau terdengar gleam, musik "
    "roam, atau musik corrupt (dicatat di log). Butuh audio game lewat output default."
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
                _report_and_stop(ctx, template, listener, encounters, t_enc)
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
                _report_and_stop(ctx, template, listener, encounters, t_enc)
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
    ctx.log("Macro berhenti. Auto walk di game: tekan Shift+Q sendiri kalau perlu.")
    _write_hunt_log(line)
    _alert()
