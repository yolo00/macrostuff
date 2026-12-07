import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
import threading
import time
import random
import math
import pyautogui
import keyboard
import sys
import os

pyautogui.FAILSAFE = False

# ─────────────────────────────────────────────
#  Constants
# ─────────────────────────────────────────────
CIRCLE_R     = 28
CIRCLE_COLOR = "#FFFFFF"
ACTIVE_COLOR = "#4ADE80"
CONFIG_BG    = "#1E1E2E"
CONFIG_FG    = "#CDD6F4"
MENU_BG      = "#1E1E2E"
MENU_FG      = "#CDD6F4"
BTN_BG       = "#313244"
BTN_HOVER    = "#45475A"
BTN_ACCENT   = "#89B4FA"
BTN_RED      = "#F38BA8"
FONT_MAIN    = ("Segoe UI", 9)
FONT_BOLD    = ("Segoe UI", 9, "bold")
FONT_NUM     = ("Segoe UI", 12, "bold")

# Mouse movement modes
MOVE_SMOOTH   = "smooth"
MOVE_TELEPORT = "teleport"

# Smooth move speed options (pixels/second)
SMOOTH_SPEEDS = {"Lambat": 400, "Normal": 900, "Cepat": 2000}


# ─────────────────────────────────────────────
#  ClickCircle
# ─────────────────────────────────────────────
class ClickCircle:
    def __init__(self, app, number: int, x: int, y: int,
                 duration_ms=50, interval_ms=500, radius=0,
                 duration_unit="ms", interval_unit="ms"):
        self.app           = app
        self.number        = number
        self.cx            = x
        self.cy            = y
        self.duration_ms   = duration_ms
        self.interval_ms   = interval_ms
        self.radius        = radius
        self.duration_unit = duration_unit
        self.interval_unit = interval_unit
        self.config_open   = False
        self.config_win    = None
        self._drag_sx = self._drag_sy = 0
        self._moved = False

        size = CIRCLE_R * 2 + 4
        self.win = tk.Toplevel()
        self.win.overrideredirect(True)
        self.win.attributes("-topmost", True)
        self.win.attributes("-transparentcolor", "black")
        self.win.configure(bg="black")
        self.win.geometry(f"{size}x{size}+{x - CIRCLE_R - 2}+{y - CIRCLE_R - 2}")

        self.canvas = tk.Canvas(self.win, width=size, height=size,
                                bg="black", highlightthickness=0)
        self.canvas.pack()
        self._draw(CIRCLE_COLOR)

        self.canvas.bind("<ButtonPress-1>",   self._on_press)
        self.canvas.bind("<B1-Motion>",       self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)

    # ── drawing ──────────────────────────────
    def _draw(self, fill):
        self.canvas.delete("all")
        size = CIRCLE_R * 2 + 4
        cx = cy = CIRCLE_R + 2
        self.canvas.create_oval(2, 2, size - 2, size - 2,
                                fill=fill, outline="#888888", width=2)
        self.canvas.create_text(cx, cy, text=str(self.number),
                                font=FONT_NUM,
                                fill="#111111" if fill == CIRCLE_COLOR else "#FFFFFF")

    def set_playing(self, active: bool):
        self._draw(ACTIVE_COLOR if active else CIRCLE_COLOR)

    # ── drag ─────────────────────────────────
    def _on_press(self, e):
        self._drag_sx = e.x_root - self.cx
        self._drag_sy = e.y_root - self.cy
        self._moved = False

    def _on_drag(self, e):
        self._moved = True
        self.cx = e.x_root - self._drag_sx
        self.cy = e.y_root - self._drag_sy
        self.win.geometry(f"+{self.cx - CIRCLE_R - 2}+{self.cy - CIRCLE_R - 2}")

    def _on_release(self, e):
        if not self._moved:
            self._open_config()

    # ── config window ────────────────────────
    def _open_config(self):
        if self.app.playing or self.app.hidden:
            return
        if self.config_open and self.config_win and self.config_win.winfo_exists():
            self.config_win.lift()
            return
        self.config_open = True
        self._draw(ACTIVE_COLOR)

        w = tk.Toplevel()
        self.config_win = w
        w.title(f"Click #{self.number} Config")
        w.configure(bg=CONFIG_BG)
        w.attributes("-topmost", True)
        w.resizable(False, False)
        w.protocol("WM_DELETE_WINDOW", self._close_config)

        def lbl(parent, text):
            return tk.Label(parent, text=text, bg=CONFIG_BG, fg=CONFIG_FG, font=FONT_MAIN)

        def row_frame():
            f = tk.Frame(w, bg=CONFIG_BG)
            f.pack(fill="x", padx=12, pady=4)
            return f

        # ── Order / Urutan ──────────────────
        frm_ord = row_frame()
        lbl(frm_ord, "Urutan (1–{}):".format(len(self.app.circles))).pack(side="left")
        self.ord_var = tk.StringVar(value=str(self.number))
        tk.Entry(frm_ord, textvariable=self.ord_var, width=5,
                 bg=BTN_BG, fg=CONFIG_FG, insertbackground=CONFIG_FG,
                 relief="flat").pack(side="left", padx=6)
        lbl(frm_ord, "  (ubah urutan click ini)").pack(side="left")

        # ── Duration ────────────────────────
        frm_dur = row_frame()
        lbl(frm_dur, "Durasi click:").pack(side="left")
        dur_display = self.duration_ms / 1000 if self.duration_unit == "s" else self.duration_ms
        self.dur_var  = tk.StringVar(value=str(dur_display))
        self.dur_unit = tk.StringVar(value=self.duration_unit)
        tk.Entry(frm_dur, textvariable=self.dur_var, width=8,
                 bg=BTN_BG, fg=CONFIG_FG, insertbackground=CONFIG_FG,
                 relief="flat").pack(side="left", padx=4)
        ttk.Combobox(frm_dur, textvariable=self.dur_unit,
                     values=["ms", "s"], width=4, state="readonly").pack(side="left")

        # ── Interval ────────────────────────
        frm_int = row_frame()
        lbl(frm_int, "Interval ke berikutnya:").pack(side="left")
        int_display = self.interval_ms / 1000 if self.interval_unit == "s" else self.interval_ms
        self.int_var  = tk.StringVar(value=str(int_display))
        self.int_unit = tk.StringVar(value=self.interval_unit)
        tk.Entry(frm_int, textvariable=self.int_var, width=8,
                 bg=BTN_BG, fg=CONFIG_FG, insertbackground=CONFIG_FG,
                 relief="flat").pack(side="left", padx=4)
        ttk.Combobox(frm_int, textvariable=self.int_unit,
                     values=["ms", "s"], width=4, state="readonly").pack(side="left")

        # ── Area radius ─────────────────────
        frm_rad = row_frame()
        lbl(frm_rad, "Area radius (px):").pack(side="left")
        self.rad_var = tk.StringVar(value=str(self.radius))
        tk.Entry(frm_rad, textvariable=self.rad_var, width=8,
                 bg=BTN_BG, fg=CONFIG_FG, insertbackground=CONFIG_FG,
                 relief="flat").pack(side="left", padx=4)
        lbl(frm_rad, "  (0 = tepat sasaran)").pack(side="left")

        # ── Buttons ─────────────────────────
        frm_btn = tk.Frame(w, bg=CONFIG_BG)
        frm_btn.pack(fill="x", padx=12, pady=10)

        def save_cfg():
            try:
                dur_v = float(self.dur_var.get())
                int_v = float(self.int_var.get())
                rad_v = int(self.rad_var.get())
                new_order = int(self.ord_var.get())
            except ValueError:
                messagebox.showerror("Error", "Nilai tidak valid!", parent=w)
                return

            total = len(self.app.circles)
            if not (1 <= new_order <= total):
                messagebox.showerror("Error",
                    f"Urutan harus antara 1 dan {total}!", parent=w)
                return

            self.duration_unit = self.dur_unit.get()
            self.interval_unit = self.int_unit.get()
            self.duration_ms = int(dur_v * 1000) if self.duration_unit == "s" else int(dur_v)
            self.interval_ms = int(int_v * 1000) if self.interval_unit == "s" else int(int_v)
            self.radius = max(0, rad_v)
            self._close_config()

            # Reorder if changed
            if new_order != self.number:
                self.app.reorder_circle(self, new_order)

        def delete_this():
            self._close_config()
            self.app.delete_circle(self)

        tk.Button(frm_btn, text="Simpan", command=save_cfg,
                  bg=BTN_ACCENT, fg="#1E1E2E", font=FONT_BOLD,
                  relief="flat", padx=12, pady=4).pack(side="left", padx=4)
        tk.Button(frm_btn, text="Batal", command=self._close_config,
                  bg=BTN_BG, fg=CONFIG_FG, font=FONT_MAIN,
                  relief="flat", padx=12, pady=4).pack(side="left", padx=4)
        tk.Button(frm_btn, text="Hapus Click Ini", command=delete_this,
                  bg=BTN_RED, fg="#1E1E2E", font=FONT_BOLD,
                  relief="flat", padx=12, pady=4).pack(side="right", padx=4)

    def _close_config(self):
        self.config_open = False
        self._draw(CIRCLE_COLOR)
        if self.config_win and self.config_win.winfo_exists():
            self.config_win.destroy()

    # ── public ───────────────────────────────
    def set_number(self, n: int):
        self.number = n
        self._draw(CIRCLE_COLOR)

    def destroy(self):
        self._close_config()
        self.win.destroy()

    def to_dict(self):
        return dict(number=self.number, cx=self.cx, cy=self.cy,
                    duration_ms=self.duration_ms, interval_ms=self.interval_ms,
                    radius=self.radius, duration_unit=self.duration_unit,
                    interval_unit=self.interval_unit)


# ─────────────────────────────────────────────
#  OptionWindow
# ─────────────────────────────────────────────
class OptionWindow:
    def __init__(self, app):
        self.app = app
        w = tk.Toplevel()
        self.win = w
        w.title("Options")
        w.configure(bg=CONFIG_BG)
        w.attributes("-topmost", True)
        w.resizable(False, False)

        pad = dict(padx=12, pady=5)

        def lbl(parent, text):
            return tk.Label(parent, text=text, bg=CONFIG_BG, fg=CONFIG_FG, font=FONT_MAIN)

        def sep():
            tk.Frame(w, bg="#313244", height=1).pack(fill="x", padx=8, pady=4)

        # ── Loop mode ───────────────────────
        frm_loop = tk.Frame(w, bg=CONFIG_BG)
        frm_loop.pack(fill="x", **pad)
        lbl(frm_loop, "Loop:").pack(side="left")
        self.loop_mode = tk.StringVar(value=app.loop_mode)
        for val, txt in [("once", "Sekali"), ("infinite", "Infinite"), ("n", "N kali")]:
            tk.Radiobutton(frm_loop, text=txt, variable=self.loop_mode, value=val,
                           bg=CONFIG_BG, fg=CONFIG_FG, selectcolor=BTN_BG,
                           activebackground=CONFIG_BG, font=FONT_MAIN,
                           command=self._update_n_state).pack(side="left", padx=4)

        frm_n = tk.Frame(w, bg=CONFIG_BG)
        frm_n.pack(fill="x", padx=12, pady=2)
        lbl(frm_n, "Jumlah loop:").pack(side="left")
        self.loop_n_var = tk.StringVar(value=str(app.loop_n))
        self.n_entry = tk.Entry(frm_n, textvariable=self.loop_n_var, width=6,
                                bg=BTN_BG, fg=CONFIG_FG, insertbackground=CONFIG_FG,
                                relief="flat")
        self.n_entry.pack(side="left", padx=4)

        # ── Loop interval ───────────────────
        frm_li = tk.Frame(w, bg=CONFIG_BG)
        frm_li.pack(fill="x", **pad)
        lbl(frm_li, "Loop interval (ms):").pack(side="left")
        self.li_var = tk.StringVar(value=str(app.loop_interval_ms))
        tk.Entry(frm_li, textvariable=self.li_var, width=8,
                 bg=BTN_BG, fg=CONFIG_FG, insertbackground=CONFIG_FG,
                 relief="flat").pack(side="left", padx=4)

        sep()

        # ── Mouse movement mode ──────────────
        frm_mv = tk.Frame(w, bg=CONFIG_BG)
        frm_mv.pack(fill="x", **pad)
        lbl(frm_mv, "Pergerakan mouse:").pack(side="left")
        self.move_mode = tk.StringVar(value=app.move_mode)
        tk.Radiobutton(frm_mv, text="Smooth (garis lurus)",
                       variable=self.move_mode, value=MOVE_SMOOTH,
                       bg=CONFIG_BG, fg=CONFIG_FG, selectcolor=BTN_BG,
                       activebackground=CONFIG_BG, font=FONT_MAIN,
                       command=self._update_speed_state).pack(side="left", padx=4)
        tk.Radiobutton(frm_mv, text="Teleport + tunggu",
                       variable=self.move_mode, value=MOVE_TELEPORT,
                       bg=CONFIG_BG, fg=CONFIG_FG, selectcolor=BTN_BG,
                       activebackground=CONFIG_BG, font=FONT_MAIN,
                       command=self._update_speed_state).pack(side="left", padx=4)

        # Speed option (only for smooth)
        frm_sp = tk.Frame(w, bg=CONFIG_BG)
        frm_sp.pack(fill="x", padx=12, pady=2)
        lbl(frm_sp, "Kecepatan smooth:").pack(side="left")
        self.speed_var = tk.StringVar(value=app.smooth_speed_label)
        self.speed_cb = ttk.Combobox(frm_sp, textvariable=self.speed_var,
                                     values=list(SMOOTH_SPEEDS.keys()),
                                     width=10, state="readonly")
        self.speed_cb.pack(side="left", padx=4)

        sep()

        # ── Hotkey ──────────────────────────
        frm_hk = tk.Frame(w, bg=CONFIG_BG)
        frm_hk.pack(fill="x", **pad)
        lbl(frm_hk, "Hotkey Play/Stop:").pack(side="left")
        self.hotkey_var = tk.StringVar(value=app.hotkey)
        ttk.Combobox(frm_hk, textvariable=self.hotkey_var,
                     values=["f8", "delete", "ctrl+shift+alt+p"],
                     width=18, state="readonly").pack(side="left", padx=4)

        # ── Buttons ─────────────────────────
        frm_btn = tk.Frame(w, bg=CONFIG_BG)
        frm_btn.pack(fill="x", padx=12, pady=10)
        tk.Button(frm_btn, text="Simpan", command=self._save,
                  bg=BTN_ACCENT, fg="#1E1E2E", font=FONT_BOLD,
                  relief="flat", padx=12, pady=4).pack(side="left", padx=4)
        tk.Button(frm_btn, text="Batal", command=w.destroy,
                  bg=BTN_BG, fg=CONFIG_FG, font=FONT_MAIN,
                  relief="flat", padx=12, pady=4).pack(side="left")

        self._update_n_state()
        self._update_speed_state()

    def _update_n_state(self):
        state = "normal" if self.loop_mode.get() == "n" else "disabled"
        self.n_entry.configure(state=state)

    def _update_speed_state(self):
        state = "readonly" if self.move_mode.get() == MOVE_SMOOTH else "disabled"
        self.speed_cb.configure(state=state)

    def _save(self):
        try:
            li = int(self.li_var.get())
            if li < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Error", "Loop interval tidak boleh minus!", parent=self.win)
            return
        try:
            n = int(self.loop_n_var.get())
            if n < 1:
                raise ValueError
        except ValueError:
            n = 1

        self.app.loop_mode         = self.loop_mode.get()
        self.app.loop_n            = n
        self.app.loop_interval_ms  = li
        self.app.move_mode         = self.move_mode.get()
        self.app.smooth_speed_label = self.speed_var.get()
        self.app.smooth_speed_px   = SMOOTH_SPEEDS[self.speed_var.get()]
        self.app.set_hotkey(self.hotkey_var.get())
        self.win.destroy()


# ─────────────────────────────────────────────
#  MacroApp
# ─────────────────────────────────────────────
class MacroApp:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Macro Clicker")
        self.root.configure(bg=MENU_BG)
        self.root.attributes("-topmost", True)
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self.circles: list[ClickCircle] = []
        self.playing  = False
        self.hidden   = False
        self._play_thread = None
        self._stop_event  = threading.Event()

        # options
        self.loop_mode         = "once"
        self.loop_n            = 1
        self.loop_interval_ms  = 0
        self.hotkey            = "f8"
        self.move_mode         = MOVE_TELEPORT
        self.smooth_speed_label = "Normal"
        self.smooth_speed_px   = SMOOTH_SPEEDS["Normal"]
        self._hotkey_registered = False

        self._build_toolbar()
        self.set_hotkey(self.hotkey)

        self.root.bind("<ButtonPress-1>", self._toolbar_press)
        self.root.bind("<B1-Motion>",     self._toolbar_drag)
        self.root.mainloop()

    # ── toolbar ──────────────────────────────
    def _build_toolbar(self):
        frm = tk.Frame(self.root, bg=MENU_BG, padx=6, pady=6)
        frm.pack()

        title = tk.Label(frm, text="● Macro Clicker", bg=MENU_BG,
                         fg=BTN_ACCENT, font=FONT_BOLD, cursor="fleur")
        title.grid(row=0, column=0, columnspan=4, pady=(0, 6), sticky="w")
        title.bind("<ButtonPress-1>", self._toolbar_press)
        title.bind("<B1-Motion>",     self._toolbar_drag)

        def btn(text, cmd, col, row=1, accent=False, red=False):
            bg = BTN_RED if red else (BTN_ACCENT if accent else BTN_BG)
            fg = "#1E1E2E" if (accent or red) else MENU_FG
            b = tk.Button(frm, text=text, command=cmd,
                          bg=bg, fg=fg, font=FONT_MAIN,
                          relief="flat", padx=8, pady=4,
                          activebackground=BTN_HOVER, cursor="hand2")
            b.grid(row=row, column=col, padx=3, pady=2, sticky="ew")
            return b

        self.btn_add  = btn("➕ Tambah", self.add_circle,   0)
        self.btn_del  = btn("➖ Hapus",  self.remove_last,  1)
        self.btn_play = btn("▶ Play",   self.toggle_play,  2, accent=True)
        self.btn_hide = btn("👁 Hide",   self.toggle_hide,  3)
        btn("⚙ Option", self.open_option, 0, row=2)
        btn("💾 Save",   self.save_setup,  1, row=2)
        btn("📂 Load",   self.load_setup,  2, row=2)

        self.hk_label = tk.Label(frm, text=f"Hotkey: {self.hotkey.upper()}",
                                  bg=MENU_BG, fg="#6C7086", font=("Segoe UI", 8))
        self.hk_label.grid(row=3, column=0, columnspan=4, pady=(4, 0))

    # ── toolbar drag ─────────────────────────
    def _toolbar_press(self, e):
        self._tdx = e.x_root - self.root.winfo_x()
        self._tdy = e.y_root - self.root.winfo_y()

    def _toolbar_drag(self, e):
        self.root.geometry(f"+{e.x_root - self._tdx}+{e.y_root - self._tdy}")

    # ── circle management ────────────────────
    def add_circle(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        cx = sw // 2 + random.randint(-20, 20)
        cy = sh // 2 + random.randint(-20, 20)
        n  = len(self.circles) + 1
        c  = ClickCircle(self, n, cx, cy)
        self.circles.append(c)

    def remove_last(self):
        if not self.circles:
            return
        c = self.circles.pop()
        c.destroy()

    def delete_circle(self, circle: ClickCircle):
        if circle in self.circles:
            self.circles.remove(circle)
            circle.destroy()
            self._renumber()

    def reorder_circle(self, circle: ClickCircle, new_pos: int):
        """Move `circle` to position `new_pos` (1-based), shift others."""
        if circle not in self.circles:
            return
        old_idx = self.circles.index(circle)
        new_idx = new_pos - 1
        self.circles.pop(old_idx)
        self.circles.insert(new_idx, circle)
        self._renumber()

    def _renumber(self):
        for i, c in enumerate(self.circles):
            c.set_number(i + 1)

    # ── hide / show ──────────────────────────
    def toggle_hide(self):
        self.hidden = not self.hidden
        for c in self.circles:
            if self.hidden:
                c.win.withdraw()
            else:
                c.win.deiconify()
        self.btn_hide.configure(text="👁 Show" if self.hidden else "👁 Hide")

    # ── play / stop ──────────────────────────
    def toggle_play(self):
        if self.playing:
            self._stop_play()
        else:
            self._start_play()

    def _start_play(self):
        if not self.circles:
            messagebox.showinfo("Info", "Tidak ada click yang ditambahkan!")
            return
        self.playing = True
        self._stop_event.clear()
        self.btn_play.configure(text="⏹ Stop", bg=BTN_RED, fg="#1E1E2E")
        self._play_thread = threading.Thread(target=self._play_loop, daemon=True)
        self._play_thread.start()

    def _stop_play(self):
        self._stop_event.set()
        self.playing = False
        self.btn_play.configure(text="▶ Play", bg=BTN_ACCENT, fg="#1E1E2E")
        for c in self.circles:
            c.set_playing(False)

    # ── smooth move helper ───────────────────
    def _move_to(self, tx: int, ty: int):
        """Move mouse to (tx, ty). Respects move_mode setting."""
        if self.move_mode == MOVE_TELEPORT:
            pyautogui.moveTo(tx, ty)
        else:
            # Smooth linear move
            cx, cy = pyautogui.position()
            dist = math.hypot(tx - cx, ty - cy)
            if dist < 1:
                return
            duration_s = dist / self.smooth_speed_px
            # Step every ~8ms for smooth appearance
            steps = max(2, int(duration_s / 0.008))
            step_t = duration_s / steps
            for i in range(1, steps + 1):
                if self._stop_event.is_set():
                    return
                t = i / steps
                mx = int(cx + (tx - cx) * t)
                my = int(cy + (ty - cy) * t)
                pyautogui.moveTo(mx, my)
                time.sleep(step_t)

    # ── play loop ────────────────────────────
    def _play_loop(self):
        loop_count = 0
        while not self._stop_event.is_set():
            for c in self.circles:
                if self._stop_event.is_set():
                    break

                self.root.after(0, c.set_playing, True)

                # Compute target with optional radius randomisation
                if c.radius > 0:
                    angle = random.uniform(0, math.pi * 2)
                    r     = random.uniform(0, c.radius)
                    tx = int(c.cx + r * math.cos(angle))
                    ty = int(c.cy + r * math.sin(angle))
                else:
                    tx, ty = c.cx, c.cy

                # Move then click
                self._move_to(tx, ty)
                if self._stop_event.is_set():
                    break

                pyautogui.mouseDown(tx, ty, button="left")
                time.sleep(c.duration_ms / 1000)
                pyautogui.mouseUp(tx, ty, button="left")

                self.root.after(0, c.set_playing, False)

                # Interval before next click
                deadline = time.time() + c.interval_ms / 1000
                while time.time() < deadline:
                    if self._stop_event.is_set():
                        break
                    time.sleep(0.01)

            if self._stop_event.is_set():
                break

            loop_count += 1

            if self.loop_mode == "once":
                break
            elif self.loop_mode == "n" and loop_count >= self.loop_n:
                break

            # Loop interval
            if self.loop_interval_ms > 0:
                deadline = time.time() + self.loop_interval_ms / 1000
                while time.time() < deadline:
                    if self._stop_event.is_set():
                        break
                    time.sleep(0.01)

        self.root.after(0, self._stop_play)

    # ── hotkey ───────────────────────────────
    def set_hotkey(self, hk: str):
        if self._hotkey_registered:
            try:
                keyboard.remove_hotkey(self.hotkey)
            except Exception:
                pass
        self.hotkey = hk
        keyboard.add_hotkey(hk, self._hotkey_fired)
        self._hotkey_registered = True
        if hasattr(self, "hk_label"):
            self.hk_label.configure(text=f"Hotkey: {hk.upper()}")

    def _hotkey_fired(self):
        self.root.after(0, self.toggle_play)

    # ── option ───────────────────────────────
    def open_option(self):
        OptionWindow(self)

    # ── save / load ──────────────────────────
    def save_setup(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON", "*.json"), ("All", "*.*")],
            title="Simpan Setup")
        if not path:
            return
        data = {
            "options": {
                "loop_mode":          self.loop_mode,
                "loop_n":             self.loop_n,
                "loop_interval_ms":   self.loop_interval_ms,
                "hotkey":             self.hotkey,
                "move_mode":          self.move_mode,
                "smooth_speed_label": self.smooth_speed_label,
            },
            "circles": [c.to_dict() for c in self.circles]
        }
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
        messagebox.showinfo("Saved", f"Setup disimpan ke:\n{path}")

    def load_setup(self):
        path = filedialog.askopenfilename(
            filetypes=[("JSON", "*.json"), ("All", "*.*")],
            title="Load Setup")
        if not path:
            return
        try:
            with open(path) as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror("Error", f"Gagal load file:\n{e}")
            return

        for c in self.circles:
            c.destroy()
        self.circles.clear()

        opts = data.get("options", {})
        self.loop_mode         = opts.get("loop_mode",          "once")
        self.loop_n            = opts.get("loop_n",             1)
        self.loop_interval_ms  = opts.get("loop_interval_ms",   0)
        self.move_mode         = opts.get("move_mode",          MOVE_TELEPORT)
        self.smooth_speed_label = opts.get("smooth_speed_label", "Normal")
        self.smooth_speed_px   = SMOOTH_SPEEDS.get(self.smooth_speed_label, 900)
        self.set_hotkey(opts.get("hotkey", "f8"))

        for cd in data.get("circles", []):
            c = ClickCircle(
                self,
                number        = cd["number"],
                x             = cd["cx"],
                y             = cd["cy"],
                duration_ms   = cd.get("duration_ms",   50),
                interval_ms   = cd.get("interval_ms",   500),
                radius        = cd.get("radius",        0),
                duration_unit = cd.get("duration_unit", "ms"),
                interval_unit = cd.get("interval_unit", "ms"),
            )
            self.circles.append(c)

        messagebox.showinfo("Loaded", "Setup berhasil diload!")

    # ── close ────────────────────────────────
    def _on_close(self):
        self._stop_event.set()
        try:
            keyboard.remove_hotkey(self.hotkey)
        except Exception:
            pass
        self.root.destroy()


# ─────────────────────────────────────────────
if __name__ == "__main__":
    MacroApp()
