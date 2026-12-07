"""Loomian Macro - UI utama.

Jalankan: python main.py   (Windows, Python 3.9+, tanpa library tambahan)
"""

import queue
import tkinter as tk
from tkinter import ttk

import winio
from runner import Runner
from scripts import ALL_SCRIPTS

HOTKEY_TEXT = "Ctrl+Shift+Alt+P"
VK_P = 0x50


class App:
    def __init__(self, root):
        self.root = root
        root.title("Loomian Macro")
        root.geometry("340x300")
        root.minsize(300, 240)

        self.events = queue.Queue()  # dari thread lain -> thread UI
        self.io = winio.WinIO()
        self.runner = Runner(
            self.io,
            on_status=lambda m: self.events.put(("status", m)),
            on_done=lambda m: self.events.put(("done", m)),
        )

        # Baris atas: Start / Stop
        top = ttk.Frame(root, padding=8)
        top.pack(fill="x")
        self.start_btn = ttk.Button(top, text="Start", command=self.start)
        self.start_btn.pack(side="left", expand=True, fill="x", padx=(0, 4))
        self.stop_btn = ttk.Button(top, text="Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", expand=True, fill="x", padx=(4, 0))
        ttk.Label(root, text=f"Hotkey start/stop: {HOTKEY_TEXT}", foreground="#666").pack()

        # Daftar script
        ttk.Label(root, text="Pilih script lalu Start:").pack(anchor="w", padx=8, pady=(8, 0))
        self.listbox = tk.Listbox(root, exportselection=False, activestyle="none")
        self.listbox.pack(fill="both", expand=True, padx=8, pady=4)
        for s in ALL_SCRIPTS:
            self.listbox.insert("end", s.NAME)
        self.listbox.selection_set(0)
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        self.desc = ttk.Label(root, text=ALL_SCRIPTS[0].DESCRIPTION, wraplength=320, foreground="#444")
        self.desc.pack(fill="x", padx=8)

        self.status = ttk.Label(root, text="Siap.", anchor="w", relief="sunken")
        self.status.pack(fill="x", side="bottom")

        # Hotkey global
        self.hotkey = winio.HotkeyListener(
            VK_P,
            winio.MOD_CONTROL | winio.MOD_SHIFT | winio.MOD_ALT,
            lambda: self.events.put(("hotkey", None)),
        )
        if not self.hotkey.start():
            self.status.config(text=self.hotkey.error or "Hotkey gagal didaftarkan.")

        root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(50, self._poll)

    # -- event dari thread lain ---------------------------------------------
    def _poll(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind == "status":
                    self.status.config(text=payload)
                elif kind == "done":
                    self.status.config(text=payload)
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
            self.desc.config(text=ALL_SCRIPTS[sel[0]].DESCRIPTION)

    def _set_running(self, running):
        self.start_btn.config(state="disabled" if running else "normal")
        self.stop_btn.config(state="normal" if running else "disabled")
        self.listbox.config(state="disabled" if running else "normal")

    def start(self):
        if self.runner.running:
            return
        sel = self.listbox.curselection()
        if not sel:
            self.status.config(text="Pilih script dulu.")
            return
        self._set_running(True)
        self.runner.start(ALL_SCRIPTS[sel[0]])

    def stop(self):
        self.runner.stop()
        self.status.config(text="Menghentikan...")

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
