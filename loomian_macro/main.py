"""Loomian Macro - UI utama.

Jalankan: python main.py   (Windows, Python 3.9+)
"""

import queue
import time
import tkinter as tk
from tkinter import ttk

import overlay
import winio
from runner import Runner
from scripts import ALL_SCRIPTS

HOTKEY_TEXT = "Ctrl+Shift+Alt+P"
VK_P = 0x50
MAX_LOG_LINES = 500


def _description(script):
    d = getattr(script, "DESCRIPTION", "")
    return d if isinstance(d, str) else ""


class App:
    def __init__(self, root):
        self.root = root
        root.title("Loomian Macro")
        root.geometry("560x250")
        root.minsize(520, 230)

        self.events = queue.Queue()  # dari thread lain -> thread UI
        self.io = winio.WinIO()
        self.runner = Runner(
            self.io,
            on_status=lambda m: self.events.put(("status", m)),
            on_done=lambda m: self.events.put(("done", m)),
        )

        # Baris atas: Start / Stop / Always on top
        top = ttk.Frame(root, padding=(8, 8, 8, 0))
        top.pack(fill="x")
        self.start_btn = ttk.Button(top, text="Start", width=10, command=self.start)
        self.start_btn.pack(side="left")
        self.stop_btn = ttk.Button(top, text="Stop", width=10, command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=(6, 0))
        self.topmost = tk.BooleanVar(value=False)
        self.topmost_chk = ttk.Checkbutton(
            top, text="Always on top", variable=self.topmost, command=self._apply_topmost
        )
        self.topmost_chk.pack(side="left", padx=(14, 0))
        ttk.Label(top, text=f"Hotkey: {HOTKEY_TEXT}", foreground="#666").pack(side="right")

        # Badan: kiri = daftar script + deskripsi, kanan = log
        body = ttk.Frame(root, padding=8)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        body.rowconfigure(0, weight=1)

        left = ttk.Frame(body)
        left.grid(row=0, column=0, sticky="ns", padx=(0, 8))
        ttk.Label(left, text="Pilih script lalu Start:").pack(anchor="w")
        self.listbox = tk.Listbox(left, width=24, height=4, exportselection=False, activestyle="none")
        self.listbox.pack(fill="x", pady=(2, 4))
        for s in ALL_SCRIPTS:
            self.listbox.insert("end", s.NAME)
        self.listbox.selection_set(0)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)
        self.desc = ttk.Label(
            left, text=_description(ALL_SCRIPTS[0]), wraplength=190, foreground="#444"
        )
        self.desc.pack(fill="x", anchor="n")

        right = ttk.Frame(body)
        right.grid(row=0, column=1, sticky="nsew")
        ttk.Label(right, text="Log").pack(anchor="w")
        log_frame = ttk.Frame(right)
        log_frame.pack(fill="both", expand=True, pady=(2, 0))
        self.log_text = tk.Text(
            log_frame, height=6, width=30, wrap="word", state="disabled",
            font=("Consolas", 9), background="#fafafa", relief="solid", borderwidth=1,
        )
        scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.config(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log_text.pack(side="left", fill="both", expand=True)

        self.log("Siap.")

        # Hotkey global
        self.hotkey = winio.HotkeyListener(
            VK_P,
            winio.MOD_CONTROL | winio.MOD_SHIFT | winio.MOD_ALT,
            lambda: self.events.put(("hotkey", None)),
        )
        if not self.hotkey.start():
            self.log(self.hotkey.error or "Hotkey gagal didaftarkan.")

        root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(50, self._poll)

    # -- log -------------------------------------------------------------------
    def log(self, message):
        stamp = time.strftime("%H:%M:%S")
        t = self.log_text
        t.config(state="normal")
        t.insert("end", f"[{stamp}] {message}\n")
        lines = int(t.index("end-1c").split(".")[0])
        if lines > MAX_LOG_LINES:
            t.delete("1.0", f"{lines - MAX_LOG_LINES + 1}.0")
        t.see("end")
        t.config(state="disabled")

    # -- event dari thread lain ---------------------------------------------
    def _poll(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "status":
                    self.log(payload)
                elif kind == "done":
                    self.log(payload)
                    self._set_running(False)
                elif kind == "hotkey":
                    self.toggle()
        except queue.Empty:
            pass
        self.root.after(50, self._poll)

    # -- aksi ----------------------------------------------------------------
    def _on_select(self, _event=None):
        sel = self.listbox.curselection()
        if sel:
            self.desc.config(text=_description(ALL_SCRIPTS[sel[0]]))

    def _apply_topmost(self):
        try:
            self.root.attributes("-topmost", bool(self.topmost.get()))
        except tk.TclError:
            self.topmost.set(False)
            self.log("Always on top tidak didukung di sistem ini.")

    def _window_covers_script(self, script):
        """True kalau jendela app menutupi area yang dipakai script."""
        areas = getattr(script, "KEEP_CLEAR", ())
        if not areas or self.root.state() == "iconic":
            return False
        self.root.update_idletasks()
        rect = overlay.window_rect(
            self.root.winfo_rootx(), self.root.winfo_rooty(),
            self.root.winfo_width(), self.root.winfo_height(),
        )
        return bool(overlay.covered_areas(rect, areas, self.io.screen_size()))

    def _set_running(self, running):
        self.start_btn.config(state="disabled" if running else "normal")
        self.stop_btn.config(state="normal" if running else "disabled")
        self.listbox.config(state="disabled" if running else "normal")
        self.topmost_chk.config(state="disabled" if running else "normal")

    def start(self):
        if self.runner.running:
            return
        sel = self.listbox.curselection()
        if not sel:
            self.log("Pilih script dulu.")
            return
        script = ALL_SCRIPTS[sel[0]]
        # Jendela di atas game tidak boleh menutupi area klik/deteksi script.
        if self.topmost.get() and self._window_covers_script(script):
            self.topmost.set(False)
            self._apply_topmost()
            self.log(
                "Always on top dimatikan: jendela menutupi area yang dipakai "
                "script. Geser jendela ke area kosong lalu aktifkan lagi."
            )
        self._set_running(True)
        self.log(f"Start: {script.NAME}")
        self.runner.start(script)

    def stop(self):
        self.runner.stop()
        self.log("Menghentikan...")

    def toggle(self):
        if self.runner.running:
            self.stop()
        else:
            self.start()

    def close(self):
        self.runner.stop()
        self.hotkey.stop()
        self.root.destroy()


def main():
    winio.make_dpi_aware()  # harus sebelum Tk() dibuat
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
