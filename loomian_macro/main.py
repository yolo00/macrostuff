"""Loomian Macro - themed UI."""
import os
import queue
import time
import tkinter as tk
import ctypes
import json
from tkinter import ttk

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = ImageTk = None

import overlay
import winio
from runner import Runner
from scripts import ALL_SCRIPTS

HOTKEY_TEXT = "Ctrl + Shift + Alt + P"
VK_P = 0x50
MAX_LOG_LINES = 500
BG = "#1e1e1e"
PANEL = "#252525"
PANEL_ALT = "#333333"
TEXT = "#e8f1fa"
MUTED = "#a6a6a6"
BLUE = "#0782ff"
BLUE_DARK = "#07539c"
FONT = ("Atkinson Hyperlegible Next", 8)
FONT_BOLD = ("Atkinson Hyperlegible Next", 8, "bold")


def _description(script):
    d = getattr(script, "DESCRIPTION", "")
    return d if isinstance(d, str) else ""


class App:
    def __init__(self, root):
        self.root = root
        root.title("Loomian Macro")
        root.geometry("450x350")
        root.resizable(False, False)
        root.configure(bg=BG)
        self.events = queue.Queue()
        self.io = winio.WinIO()
        self.runner = Runner(self.io,
            on_status=lambda m: self.events.put(("status", m)),
            on_done=lambda m: self.events.put(("done", m)))
        self.topmost = tk.BooleanVar(value=False)
        self.normal_geometry = root.geometry()
        self.compact_mode = False
        self.config_path = os.path.join(os.path.dirname(__file__), "database", "config", "script_settings.json")
        self.script_configs = self._load_script_configs()
        self.current_tab = "Battle"
        self._images = {}
        self._build_style()
        self._load_images()
        if "logo" in self._images:
            root.iconphoto(True, self._images["logo"])

        nav = tk.Frame(root, bg="#292929", height=29)
        nav.pack(fill="x")
        nav.pack_propagate(False)
        self.nav_buttons = {}
        for name, icon in (("Battle", "Proto_Disc"), ("Rally", "Minink_Base"),
                           ("Log", "Plain_Disc"), ("Settings", "Hyper_Disc")):
            btn = tk.Button(nav, text=" " + name, image=self._images.get(icon),
                compound="left", font=FONT, bd=0, relief="flat", padx=5, pady=4,
                bg="#292929", fg=TEXT, activebackground=BLUE_DARK,
                activeforeground=TEXT, command=lambda n=name: self.show_tab(n))
            btn.pack(side="left", fill="y", expand=True, padx=(0, 1))
            self.nav_buttons[name] = btn
        self.start_btn = ttk.Button(nav, text="Start", style="Small.TButton", command=self.start)
        self.start_btn.pack(side="left", fill="y")

        self.content = tk.Frame(root, bg=BG)
        self.content.pack(fill="both", expand=True, padx=7, pady=7)
        self._build_battle()
        self._build_log()
        self._build_settings()
        self._build_rally()
        self._build_script_config_page()
        self.show_tab("Battle")
        self.log("Siap.")

        self.hotkey = winio.HotkeyListener(
            VK_P, winio.MOD_CONTROL | winio.MOD_SHIFT | winio.MOD_ALT,
            lambda: self.events.put(("hotkey", None)))
        if not self.hotkey.start():
            self.log(self.hotkey.error or "Hotkey gagal didaftarkan.")
        root.protocol("WM_DELETE_WINDOW", self.close)
        root.after_idle(self._apply_dark_titlebar)
        self.root.after(50, self._poll)

    def _build_style(self):
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Small.TButton", font=FONT, padding=(8, 3),
                        background="#292929", foreground=TEXT)
        style.map("Small.TButton", background=[("active", BLUE_DARK), ("disabled", PANEL_ALT)])

    def _load_images(self):
        path = os.path.join(os.path.dirname(__file__), "database", "design", "img")
        for name, file in (("logo", "logo.png"), ("Proto_Disc", "Proto_Disc.webp"),
                           ("Minink_Base", "Minink_Base.png"),
                           ("Plain_Disc", "Plain_Disc.webp"), ("Hyper_Disc", "Hyper_Disc.webp"),
                           ("Capture_Disc", "Capture_Disc.webp"),
                           ("Gift_Disc_B", "Gift_Disc_B.webp")):
            try:
                full_path = os.path.join(path, file)
                if name == "logo":
                    img = tk.PhotoImage(file=full_path)
                elif file.lower().endswith(".webp") and Image is not None:
                    source = Image.open(full_path).convert("RGBA")
                    source.thumbnail((18, 18))
                    img = ImageTk.PhotoImage(source)
                else:
                    img = tk.PhotoImage(file=full_path)
                    if img.width() > 20 or img.height() > 20:
                        img = img.subsample(max(1, img.width() // 18), max(1, img.height() // 18))
                self._images[name] = img
            except (tk.TclError, OSError):
                continue

    def _apply_dark_titlebar(self):
        if os.name != "nt":
            return
        try:
            hwnd = self.root.winfo_id()
            value = ctypes.c_int(1)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
        except (AttributeError, OSError, tk.TclError):
            pass

    def _page(self):
        return tk.Frame(self.content, bg=BG)

    def _build_battle(self):
        self.pages = {}
        page = self.pages["Battle"] = self._page()
        page.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.battle_canvas = tk.Canvas(page, bg=BG, bd=0, highlightthickness=0)
        self.battle_scroll = ttk.Scrollbar(page, orient="vertical", command=self.battle_canvas.yview)
        self.battle_canvas.configure(yscrollcommand=self.battle_scroll.set)
        self.battle_scroll.pack(side="right", fill="y")
        self.battle_canvas.pack(side="left", fill="both", expand=True)
        self.cards = tk.Frame(self.battle_canvas, bg=BG)
        self.cards_id = self.battle_canvas.create_window((0, 0), window=self.cards, anchor="nw")
        self.cards.bind("<Configure>", lambda e: self.battle_canvas.configure(
            scrollregion=self.battle_canvas.bbox("all")))
        self.battle_canvas.bind("<Configure>", lambda e: self.battle_canvas.itemconfigure(
            self.cards_id, width=e.width))
        self.battle_canvas.bind("<MouseWheel>", self._scroll_battle)
        self.cards.bind("<MouseWheel>", self._scroll_battle)
        self.script_widgets = []
        for index, script in enumerate(ALL_SCRIPTS):
            card = tk.Frame(self.cards, bg=PANEL, padx=8, pady=7, cursor="hand2")
            card.pack(fill="x", pady=(0, 5))
            icon = self._images.get("Gift_Disc_B")
            if icon:
                icon_label = tk.Label(card, image=icon, bg=PANEL)
                icon_label.grid(row=0, column=0, rowspan=2, sticky="nw", padx=(0, 7))
                icon_label.bind("<MouseWheel>", self._scroll_battle)
                icon_label.bind("<Button-1>", lambda e, i=index: self.open_script_config(i))
            title = tk.Label(card, text=script.NAME, bg=PANEL, fg=TEXT, font=FONT_BOLD, anchor="w")
            title.grid(row=0, column=1, sticky="ew")
            desc = tk.Label(card, text=_description(script), bg=PANEL, fg=MUTED,
                            font=FONT, justify="left", anchor="nw", wraplength=190)
            desc.grid(row=1, column=1, sticky="ew", pady=(3, 0))
            card.columnconfigure(1, weight=1)
            self.script_widgets.append((card, title, desc))
            for widget in (card, title, desc):
                widget.bind("<Button-1>", lambda e, i=index: self.select_script(i))
                widget.bind("<MouseWheel>", self._scroll_battle)
            card.bind("<Double-Button-1>", lambda e, i=index: self.open_script_config(i))
        if ALL_SCRIPTS:
            self.select_script(0)

    def _build_log(self):
        page = self.pages["Log"] = self._page()
        page.place(relx=0, rely=0, relwidth=1, relheight=1)
        frame = tk.Frame(page, bg=PANEL, padx=8, pady=7)
        frame.pack(fill="both", expand=True)
        self.log_text = tk.Text(frame, wrap="word", state="disabled", font=("Consolas", 9),
            bg="#222222", fg=TEXT, insertbackground=TEXT, relief="flat", bd=0,
            padx=0, pady=0, highlightthickness=0)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        self.log_text.pack(side="left", fill="both", expand=True)

    def _build_settings(self):
        page = self.pages["Settings"] = self._page()
        page.place(relx=0, rely=0, relwidth=1, relheight=1)
        box = tk.Frame(page, bg=PANEL, padx=14, pady=9)
        box.pack(fill="x")
        tk.Checkbutton(box, text="Always On Top", variable=self.topmost, command=self._apply_topmost,
            bg=PANEL, fg=TEXT, selectcolor=PANEL_ALT, activebackground=PANEL,
            activeforeground=TEXT, font=FONT, bd=0).pack(anchor="w")
        row = tk.Frame(box, bg=PANEL)
        row.pack(fill="x", pady=(4, 0))
        tk.Label(row, text="Hotkeys", bg=PANEL, fg=TEXT, font=FONT).pack(side="left")
        tk.Label(row, text=HOTKEY_TEXT.lower(), bg=PANEL, fg=MUTED, font=FONT).pack(side="right")

    def _build_rally(self):
        page = self.pages["Rally"] = self._page()
        page.place(relx=0, rely=0, relwidth=1, relheight=1)
        tk.Label(page, image=self._images.get("Minink_Base"), bg=BG).pack(pady=(24, 8))
        tk.Label(page, text="Rally", bg=BG, fg=TEXT, font=FONT_BOLD).pack()
        tk.Label(page, text="Belum tersedia", bg=BG, fg=MUTED, font=FONT).pack(pady=3)

    def _load_script_configs(self):
        try:
            with open(self.config_path, "r", encoding="utf-8") as file:
                value = json.load(file)
            return value if isinstance(value, dict) else {}
        except (OSError, ValueError):
            return {}

    def _build_script_config_page(self):
        page = self.pages["ScriptConfig"] = self._page()
        page.place(relx=0, rely=0, relwidth=1, relheight=1)
        header = tk.Frame(page, bg=BG)
        header.pack(fill="x", pady=(0, 6))
        ttk.Button(header, text="‹ Kembali", style="Small.TButton",
                   command=lambda: self.show_tab("Battle")).pack(side="left")
        self.config_title = tk.Label(header, text="", bg=BG, fg=TEXT, font=FONT_BOLD)
        self.config_title.pack(side="left", padx=8)
        self.config_body = tk.Frame(page, bg=PANEL, padx=10, pady=8)
        self.config_body.pack(fill="both", expand=True)

    def open_script_config(self, index):
        script = ALL_SCRIPTS[index]
        self.config_script = script
        self.current_tab = "Battle"
        for key, button in self.nav_buttons.items():
            button.configure(bg=BLUE_DARK if key == "Battle" else "#292929")
        self.config_title.configure(text=script.NAME)
        for child in self.config_body.winfo_children():
            child.destroy()
        options = getattr(script, "CONFIG_OPTIONS", ())
        if not options:
            tk.Label(self.config_body, text="Belum ada konfigurasi.",
                     bg=PANEL, fg=MUTED, font=FONT).pack(anchor="w")
        else:
            stored = self._script_config(script)
            for spec in options:
                self._add_config_control(script, spec, stored)
        self.pages["ScriptConfig"].tkraise()

    def _script_key(self, script):
        return script.__name__.rsplit(".", 1)[-1]

    def _script_config(self, script):
        values = {item["key"]: item.get("default") for item in getattr(script, "CONFIG_OPTIONS", ())}
        values.update(self.script_configs.get(self._script_key(script), {}))
        return values

    def _save_script_config(self, script, values):
        self.script_configs[self._script_key(script)] = values
        try:
            os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
            with open(self.config_path, "w", encoding="utf-8") as file:
                json.dump(self.script_configs, file, ensure_ascii=False, indent=2)
        except OSError as exc:
            self.log(f"Gagal menyimpan konfigurasi: {exc}")

    def _add_config_control(self, script, spec, values):
        key, kind = spec["key"], spec["type"]
        row = tk.Frame(self.config_body, bg=PANEL)
        row.pack(fill="x", pady=3)
        label = tk.Label(row, text=spec["label"], bg=PANEL, fg=TEXT, font=FONT, anchor="w")
        label.pack(fill="x")
        value = values.get(key, spec.get("default"))
        if kind == "checkbox":
            variable = tk.BooleanVar(value=bool(value))
            control = tk.Checkbutton(row, text=spec.get("text", spec["label"]),
                variable=variable, bg=PANEL, fg=TEXT, selectcolor=PANEL_ALT,
                activebackground=PANEL, activeforeground=TEXT, font=FONT, bd=0,
                command=lambda: self._store_config_value(script, key, variable.get()))
            control.pack(anchor="w")
        elif kind == "dropdown":
            variable = tk.StringVar(value=value or "")
            control = ttk.Combobox(row, textvariable=variable, values=spec.get("choices", ()),
                                   state="readonly", font=FONT)
            control.pack(fill="x", pady=(2, 0))
            control.bind("<<ComboboxSelected>>", lambda e: self._store_config_value(script, key, variable.get()))
        elif kind == "multiselect":
            control = tk.Listbox(row, selectmode="multiple", exportselection=False, height=min(4, len(spec.get("choices", ()))),
                bg=PANEL_ALT, fg=TEXT, selectbackground=BLUE_DARK, relief="flat", font=FONT)
            for item in spec.get("choices", ()):
                control.insert("end", item)
            for pos, item in enumerate(spec.get("choices", ())):
                if item in (value or []):
                    control.selection_set(pos)
            control.pack(fill="x", pady=(2, 0))
            control.bind("<<ListboxSelect>>", lambda e, w=control: self._store_config_value(
                script, key, [w.get(i) for i in w.curselection()]))
        elif kind == "number":
            variable = tk.StringVar(value=str(value if value is not None else spec.get("default", 0)))
            control = tk.Spinbox(row, from_=spec.get("min", 0), to=spec.get("max", 60),
                increment=spec.get("step", 0.1), textvariable=variable, bg=PANEL_ALT,
                fg=TEXT, insertbackground=TEXT, relief="flat", font=FONT)
            control.pack(fill="x", pady=(2, 0))
            save_number = lambda e=None: self._store_config_number(script, key, variable.get())
            control.bind("<FocusOut>", save_number)
            control.bind("<Return>", save_number)

    def _store_config_value(self, script, key, value):
        values = self._script_config(script)
        values[key] = value
        self._save_script_config(script, values)

    def _store_config_number(self, script, key, value):
        try:
            number = float(value)
        except (TypeError, ValueError):
            return
        self._store_config_value(script, key, number)

    def show_tab(self, name):
        self.current_tab = name
        self.pages["Battle" if name == "ScriptConfig" else name].tkraise()
        for key, button in self.nav_buttons.items():
            button.configure(bg=BLUE_DARK if key == name else "#292929")

    def _scroll_battle(self, event):
        if self.current_tab == "Battle":
            self.battle_canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")
            return "break"

    def select_script(self, index):
        if self.runner.running:
            return
        self.selected_script = index
        for i, (card, title, desc) in enumerate(self.script_widgets):
            selected = i == index
            color = BLUE if selected else PANEL
            card.configure(bg=color)
            title.configure(bg=color, fg=TEXT)
            desc.configure(bg=color, fg=TEXT if selected else MUTED)
            for child in card.winfo_children():
                if isinstance(child, tk.Label):
                    child.configure(bg=color)

    def log(self, message):
        stamp = time.strftime("%H:%M:%S")
        t = self.log_text
        t.config(state="normal")
        t.insert("end", f"[{stamp}]  {message}\n")
        lines = int(t.index("end-1c").split(".")[0])
        if lines > MAX_LOG_LINES:
            t.delete("1.0", f"{lines - MAX_LOG_LINES + 1}.0")
        t.see("end")
        t.config(state="disabled")

    def _poll(self):
        try:
            while True:
                kind, payload = self.events.get_nowait()
                if kind in ("status", "done"):
                    self.log(payload)
                    if kind == "done":
                        self._set_running(False)
                elif kind == "hotkey":
                    self.toggle()
        except queue.Empty:
            pass
        self.root.after(50, self._poll)

    def _apply_topmost(self):
        try:
            self.root.attributes("-topmost", bool(self.topmost.get()))
        except tk.TclError:
            self.topmost.set(False)
            self.log("Always on top tidak didukung di sistem ini.")

    def _window_covers_script(self, script):
        areas = getattr(script, "KEEP_CLEAR", ())
        if not areas or self.root.state() == "iconic":
            return False
        self.root.update_idletasks()
        rect = overlay.window_rect(self.root.winfo_rootx(), self.root.winfo_rooty(),
            self.root.winfo_width(), self.root.winfo_height())
        return bool(overlay.covered_areas(rect, areas, self.io.screen_size()))

    def _set_running(self, running):
        self.start_btn.config(text="Stop" if running else "Start",
                              command=self.stop if running else self.start)
        for card, title, desc in self.script_widgets:
            card.configure(cursor="arrow" if running else "hand2")
        if running and self.topmost.get():
            self._compact_window()
        elif not running:
            self._restore_window()

    def _compact_window(self):
        if self.compact_mode:
            return
        self.normal_geometry = self.root.geometry()
        try:
            work_bottom = self.root.winfo_screenheight()
            if os.name == "nt":
                class RECT(ctypes.Structure):
                    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
                rect = RECT()
                if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):
                    work_bottom = rect.bottom
            self.root.geometry(f"450x220+0+{max(0, work_bottom - 220)}")
            self.compact_mode = True
        except (AttributeError, OSError, tk.TclError):
            pass

    def _restore_window(self):
        if self.compact_mode:
            try:
                self.root.geometry(self.normal_geometry)
            except tk.TclError:
                pass
            self.compact_mode = False

    def start(self):
        if self.runner.running:
            return
        if not ALL_SCRIPTS:
            self.log("Belum ada script.")
            return
        script = ALL_SCRIPTS[self.selected_script]
        self.show_tab("Log")
        if hasattr(script, "apply_config"):
            script.apply_config(self._script_config(script))
        if self.topmost.get():
            self._compact_window()
        if self.topmost.get() and self._window_covers_script(script):
            self.topmost.set(False)
            self._apply_topmost()
            self._restore_window()
            self.log("Always on top dimatikan: jendela menutupi area yang dipakai script.")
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
    winio.make_dpi_aware()
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
