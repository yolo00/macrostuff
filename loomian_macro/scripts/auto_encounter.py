"""Auto Encounter v2.0.0: Shift+Q (auto walk bawaan game), Run di tiap encounter,
berhenti kalau terdengar suara gleam.

Prasyarat: pemain sudah berdiri di area rumput sebelum Start. Audio game harus
keluar lewat speaker/headphone default Windows (macro mendengarkan audio itu).

Siklus (ditentukan dari layar hitam, bukan waktu tunggu tetap):
  1. JALAN: auto walk jalan; tunggu layar hitam penuh = encounter dimulai.
  2. BATTLE: sejak layar hitam, dengarkan suara gleam sambil menunggu tombol
     Run. Suara gleam berbunyi 1-2,5 dtk SEBELUM tombol Run tampil, jadi
     dicek lagi tepat sebelum klik. Kalau gleam terdengar: berhenti, bunyi
     bip, JANGAN klik Run. Kalau tidak: klik Run.
  3. KELUAR: setelah klik Run tunggu layar hitam muncul lalu hilang = kembali
     ke overworld, ulang dari 1.
Tanpa pengenalan Loomian lain (roam/corrupt untuk versi berikutnya).
"""

import time

import audio
import detect
import vision
from runner import VK_Q, VK_SHIFT, MacroError

NAME = "Auto Encounter v2.0.0"
DESCRIPTION = (
    "Shift+Q, klik Run tiap encounter, berhenti kalau terdengar suara gleam. "
    "Butuh audio game lewat output default."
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
NO_BLACK_LOOKBACK = 8.0      # Run ketemu tanpa melihat layar hitam: dengarkan gleam
                             # sejak sekian detik ke belakang

_START_WALK_SETTLE = 0.3


def _alert():
    """Bip 3x (Windows). Gagal diam-diam di OS lain."""
    try:
        import winsound

        for _ in range(3):
            winsound.Beep(1200, 200)
    except Exception:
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


def run(ctx):
    template = vision.load_template(TEMPLATE)
    listener = audio.LoopbackListener(ctx.log)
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
    t_enc = 0.0          # waktu encounter dimulai (monotonic); gleam dihitung sejak ini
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
            if listener.gleam_since(t_enc):
                _gleam_found(ctx, encounters, "terdengar sebelum Run tampil")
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
            # Tombol Run tampil. Pastikan audio hidup (kalau mati, gleam tak
            # akan terdengar: lebih aman berhenti daripada kabur dari gleam).
            if not listener.healthy():
                raise MacroError(
                    "Penangkap audio mati"
                    + (f" ({listener.error})" if listener.error else "")
                    + ". Macro dihentikan supaya gleam tidak terlewat."
                )
            ctx.wait(GLEAM_GRACE)
            if listener.gleam_since(t_enc):
                _gleam_found(ctx, encounters, "terdengar tepat sebelum klik Run")
                return
            ctx.log(f"Encounter #{encounters}: bukan gleam, klik Run")
            ctx.click_at(*pos)
            phase = "exit"

        else:  # exit
            _wait_exit(ctx)
            ctx.log(f"Encounter #{encounters} selesai, mencari lagi...")
            phase = "walk"
            deadline = time.monotonic() + NO_ENCOUNTER_TIMEOUT


def _gleam_found(ctx, encounters, how):
    ctx.log(f"GLEAM! Encounter #{encounters}: suara gleam {how}. Run tidak diklik.")
    ctx.log("Macro berhenti. Auto walk di game: tekan Shift+Q sendiri kalau perlu.")
    _alert()
