"""Runner + Context: tempat semua script macro menjalankan aksinya.

Context tidak tahu apa-apa soal Windows; ia hanya memanggil backend `io`
(WinIO di aplikasi nyata, backend palsu di test).
"""

import random
import threading
import time

# Resolusi acuan tempat koordinat di scripts/ diukur.
REF_W, REF_H = 1366, 768

# Kode tombol virtual untuk press_combo.
VK_SHIFT = 0x10
VK_Q = 0x51
VK_W = 0x57
VK_S = 0x53


class Stopped(Exception):
    """Dilempar ketika user menekan Stop."""


class MacroError(Exception):
    """Kesalahan yang perlu ditampilkan ke user (mis. Roblox tidak ketemu)."""


class Context:
    # Parameter gerakan mouse. Dibuat bertahap supaya Roblox sempat membaca
    # hover sebelum klik (kursor yang "teleport" sering membuat tombol UI cuek).
    MOVE_DURATION = 0.30   # detik per perpindahan
    MOVE_STEP = 0.012      # jeda antar langkah
    HOVER_DWELL = 0.15     # diam sebentar di atas target sebelum klik
    CLICK_HOLD = 0.07      # lama tombol ditahan

    def __init__(self, io, stop_event, log=lambda msg: None, hwnd=None):
        self.io = io
        self.stop_event = stop_event
        self.log = log
        self.hwnd = hwnd
        self.screen_w, self.screen_h = io.screen_size()

    # -- util ----------------------------------------------------------------
    def check(self):
        if self.stop_event.is_set():
            raise Stopped()

    def wait(self, seconds):
        """Tidur yang bisa langsung diputus oleh Stop."""
        if self.stop_event.wait(seconds):
            raise Stopped()

    def scale(self, x, y):
        """Koordinat acuan 1366x768 -> piksel layar sebenarnya."""
        return (
            int(round(x * self.screen_w / REF_W)),
            int(round(y * self.screen_h / REF_H)),
        )

    def _ensure_roblox_foreground(self):
        if self.hwnd is not None and self.io.foreground() != self.hwnd:
            raise MacroError("Roblox tidak lagi di depan, macro dihentikan.")

    # -- mouse ---------------------------------------------------------------
    def jump_to_center(self):
        self.io.move_abs(self.screen_w // 2, self.screen_h // 2)

    def move_to(self, x, y):
        sx, sy = self.io.cursor_pos()
        steps = max(8, int(self.MOVE_DURATION / self.MOVE_STEP))
        for i in range(1, steps + 1):
            self.check()
            t = i / steps
            e = t * t * (3 - 2 * t)  # smoothstep: pelan di awal & akhir
            self.io.move_abs(
                int(round(sx + (x - sx) * e)), int(round(sy + (y - sy) * e))
            )
            time.sleep(self.MOVE_DURATION / steps)

    def click_at(self, ref_x, ref_y):
        """Klik di koordinat acuan 1366x768."""
        x, y = self.scale(ref_x, ref_y)
        self._ensure_roblox_foreground()
        self.move_to(x, y)
        self.wait(self.HOVER_DWELL)
        self._ensure_roblox_foreground()
        self.io.mouse_down()
        try:
            time.sleep(self.CLICK_HOLD)
        finally:
            self.io.mouse_up()

    # -- keyboard ------------------------------------------------------------
    def press_combo(self, modifiers, key, hold=0.08):
        """Tekan kombinasi, mis. press_combo([VK_SHIFT], VK_Q). Semua tombol
        pasti dilepas lagi walau di-stop di tengah."""
        self._ensure_roblox_foreground()
        pressed = []
        try:
            for vk in modifiers:
                self.io.key_down(vk)
                pressed.append(vk)
            time.sleep(0.05)
            self.io.key_down(key)
            pressed.append(key)
            time.sleep(hold)
        finally:
            for vk in reversed(pressed):
                self.io.key_up(vk)

    def hold_key(self, key, seconds):
        """Tahan satu tombol selama `seconds` detik (mis. W untuk jalan maju).
        Stop memutus penantian dan tombol tetap dilepas lagi."""
        if seconds <= 0:
            return
        self._ensure_roblox_foreground()
        self.io.key_down(key)
        try:
            self.wait(seconds)
        finally:
            self.io.key_up(key)

    def click_box(self, box, rel=(0.5, 0.5)):
        """Klik di dalam kotak (x1, y1, x2, y2); rel = posisi relatif dalam kotak."""
        x1, y1, x2, y2 = box
        self.click_at(x1 + (x2 - x1) * rel[0], y1 + (y2 - y1) * rel[1])

    def random_point(self, box, margin=8):
        """Titik acak di dalam kotak, menjauhi tepi sejauh `margin` piksel."""
        x1, y1, x2, y2 = box
        return (
            random.uniform(x1 + margin, x2 - margin),
            random.uniform(y1 + margin, y2 - margin),
        )

    def multi_click(self, ref_x, ref_y, n, interval=0.15, stop_if=None):
        """Klik `n` kali di titik yang sama. Kursor dipindah sekali di awal;
        setiap klik diikuti jeda `interval` detik. Kalau `stop_if()` bernilai
        True sebelum sebuah klik, sisa klik dibatalkan. Return jumlah klik."""
        x, y = self.scale(ref_x, ref_y)
        self._ensure_roblox_foreground()
        cx, cy = self.io.cursor_pos()
        if abs(cx - x) > 1 or abs(cy - y) > 1:
            self.move_to(x, y)
            self.wait(self.HOVER_DWELL)
        done = 0
        for _ in range(n):
            self.check()
            if stop_if is not None and stop_if():
                break
            self._ensure_roblox_foreground()
            self.io.mouse_down()
            try:
                time.sleep(self.CLICK_HOLD)
            finally:
                self.io.mouse_up()
            done += 1
            self.wait(interval)
        return done

    def multi_click_box(self, box, n, interval=0.15, rel=(0.5, 0.5), stop_if=None):
        x1, y1, x2, y2 = box
        return self.multi_click(
            x1 + (x2 - x1) * rel[0], y1 + (y2 - y1) * rel[1], n, interval, stop_if
        )

    def wait_until(self, predicate, timeout, poll=0.1):
        """Panggil predicate() berulang sampai True (return True) atau timeout
        (return False). Bisa diputus oleh Stop."""
        end = time.monotonic() + timeout
        while True:
            self.check()
            if predicate():
                return True
            if time.monotonic() >= end:
                return False
            self.wait(poll)


class Runner:
    """Menjalankan satu script di thread sendiri."""

    def __init__(self, io, on_status, on_done):
        self.io = io
        self.on_status = on_status
        self.on_done = on_done
        self._thread = None
        self._stop = threading.Event()

    @property
    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self, script):
        if self.running:
            return
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, args=(script,), daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()

    def _run(self, script):
        result = "Selesai."
        try:
            hwnd = self.io.find_roblox()
            if hwnd is None:
                raise MacroError("Jendela Roblox tidak ditemukan. Buka Roblox dulu.")
            self.on_status("Fokus ke Roblox...")
            if not self.io.focus(hwnd):
                raise MacroError("Gagal memfokuskan Roblox.")
            ctx = Context(self.io, self._stop, self.on_status, hwnd)
            ctx.jump_to_center()
            ctx.wait(0.3)
            self.on_status(f"Menjalankan: {script.NAME}")
            script.run(ctx)
        except Stopped:
            result = "Dihentikan."
        except MacroError as e:
            result = str(e)
        except Exception as e:  # jangan biarkan thread mati tanpa kabar
            result = f"Error: {e!r}"
        finally:
            self.on_done(result)
