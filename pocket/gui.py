"""Pocket Link desktop client. The UI only talks to devices on explicit action."""

import queue
import sys
import threading
import tkinter as tk
from contextlib import nullcontext
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from tkinter import filedialog as fd
from tkinter import messagebox as mb
from tkinter import simpledialog, ttk

from serial.tools import list_ports

from sharp_link import romstream

from . import __version__, audio, cassette
from . import core as c
from .config import config_path, load_settings, save_settings

NAV = "#10283c"
TEXT = "#17314a"
DIM = "#526a7c"
LINE = "#d8e2e8"
BG = "#f2f6f9"
TEAL = "#00766c"
WHITE = "#ffffff"
PALE = "#e3f3f0"
UI = {"darwin": "Helvetica Neue", "win32": "Segoe UI"}.get(sys.platform, "DejaVu Sans")
MONO = {"darwin": "Menlo", "win32": "Consolas"}.get(sys.platform, "DejaVu Sans Mono")


def font(size=14, b=False, face=UI):
    return (face, -size, "bold" if b else "normal")


def frame(p, bg=None, **kw):
    return tk.Frame(p, bg=bg or p.cget("bg"), **kw)


def label(p, s, size=14, b=False, fg=TEXT, **kw):
    return tk.Label(
        p,
        text=s,
        bg=p.cget("bg"),
        fg=fg,
        font=font(size, b),
        anchor="w",
        justify="left",
        bd=0,
        **kw,
    )


def box(p, **kw):
    return frame(p, WHITE, highlightbackground=LINE, highlightthickness=1, **kw)


class App(tk.Tk):
    def __init__(self, path=None):
        super().__init__()
        self.title("Pocket Link   •   Rev. B")
        self.geometry(
            f"{max(990, min(1140, self.winfo_screenwidth() - 60))}x{max(680, min(814, self.winfo_screenheight() - 85))}"
        )
        self.minsize(990, 680)
        self.configure(bg=BG)
        self.option_add("*Font", font())
        self.option_add("*TCombobox*Listbox.font", font(14))
        sty = ttk.Style(self)
        sty.theme_use("clam")
        sty.configure(
            "TCombobox",
            fieldbackground=WHITE,
            bordercolor=LINE,
            lightcolor=WHITE,
            darkcolor=WHITE,
            arrowcolor=DIM,
            arrowsize=14,
            padding=6,
        )
        sty.map(
            "TCombobox",
            # Clam normally paints a focused readonly field with white text.
            foreground=[("disabled", DIM), ("readonly", TEXT)],
            fieldbackground=[("readonly", WHITE)],
            selectbackground=[("readonly", PALE)],
            selectforeground=[("readonly", TEXT)],
        )
        sty.configure(
            "Horizontal.TProgressbar",
            background=TEAL,
            troughcolor="#dee9ee",
            borderwidth=0,
            lightcolor=TEAL,
            darkcolor=TEAL,
            thickness=6,
        )
        self.path = path or config_path()
        self.conf = load_settings(self.path)
        self.saved = deepcopy(self.conf) if self.path.is_file() else None
        self.lang = self.conf["language"]
        self.key = self.conf["mode"] if self.conf["mode"] in c.ROUTES else "J3"
        self.tab = "basic"
        self.device = self.conf["port"]
        self.handle = None
        self.ports = {}
        self.scanned = False
        self.events = queue.Queue()
        self.busy = False
        self.controls = []
        self.logs = []
        self.drafts = {}
        self.rx = b""
        self.rx_pending = False
        self.rx_complete = False
        self.rx_origin = ""
        self.wav = self.tape = None
        last = self.conf.get("profiles", {}).get("J4", {})
        self.tape_model = last.get("tape") if isinstance(last, dict) else None
        if self.tape_model not in cassette.MODELS:
            self.tape_model = "PC-E500"
        prefs = self.conf["profiles"].get("audio", {})
        if not isinstance(prefs, dict):
            prefs = {}
        self.auto_decode = tk.BooleanVar(self, prefs.get("decode") is not False)
        self.auto_gain = tk.BooleanVar(self, prefs.get("gain") is not False)
        self.ko_gain = tk.BooleanVar(self, prefs.get("ko") is True)
        self.gain_note = ""
        self.tape_expanded = tk.BooleanVar(self, False)
        self.status = tk.StringVar()
        self.validation = None
        self.reset_target()
        self.draw()
        if self.saved is None:
            self.save_conf()
        self.protocol("WM_DELETE_WINDOW", self.close)
        modifier = "Command" if self.tk.call("tk", "windowingsystem") == "aqua" else "Control"
        self.bind(f"<{modifier}-o>", lambda e: self.shortcut(False))
        self.bind(f"<{modifier}-s>", lambda e: self.shortcut(True))
        self.poll_id = self.after(65, self.poll)

    def t(self, fr, en):
        return en if self.lang == "en" else fr

    def reset_target(self, model=None):
        self.route = c.ROUTES[self.key]
        saved = self.conf["profiles"].get(self.key, {})
        if not isinstance(saved, dict):
            saved = {}
        if not model:
            model = saved.get("model")
        self.model = model if model in self.route.models else self.route.models[0]
        self.params = c.defaults(self.key, self.model)
        if saved.get("model") == self.model:
            for k in ("baud", "frame", "gap", "char"):
                if isinstance(saved.get(k), str):
                    self.params[k] = saved[k]
            try:
                c.serial_settings(self.key, "COM1", **self.params)
            except ValueError:
                self.params = c.defaults(self.key, self.model)
        self.asm = None
        self.load = "BD000" if self.key == "J2" else "0100"
        self.entry = ""
        self.expanded = False
        self.session = None
        self.agent = False
        self.banks = (
            romstream.profile(self.model)["default_banks"] if self.model in c.g.MODELS else 0
        )
        self.tab = "audio" if self.key == "J4" else "basic"

    def save_conf(self):
        self.conf.update(language=self.lang, mode=self.key)
        if self.device:
            self.conf["port"] = self.device
        self.conf["profiles"][self.key] = (
            {"tape": self.tape_model} if self.key == "J4" else self.params.copy()
        )
        self.conf["profiles"]["audio"] = {
            "decode": self.auto_decode.get(),
            "gain": self.auto_gain.get(),
            "ko": self.ko_gain.get(),
        }
        if self.conf == self.saved:
            return
        try:
            save_settings(self.path, self.conf)
            self.saved = deepcopy(self.conf)
        except OSError as err:
            self.log(str(err))

    def remember(self):
        if self.validation:
            self.after_cancel(self.validation)
            self.validation = None
        if not hasattr(self, "editor"):
            return
        if self.tab == "basic":
            d = self.draft()
            d["text"] = self.editor.get("1.0", "end-1c")
        elif self.tab == "machine":
            self.load = self.av.get()
            self.entry = self.ev.get()

    def draft(self):
        return self.drafts.setdefault(self.model, dict(text="", name="", original="", plain=False))

    def choose(self, key=None, model=None, tab=None, lang=None):
        if self.busy:
            return
        switch = bool(key and key != self.key)
        target = switch or bool(model and model != self.model)
        translate = bool(lang and lang != self.lang)
        if not (target or translate or (tab and tab != self.tab)):
            return
        self.remember()
        if target:
            self.disconnect()
            if key:
                self.key = key
            self.reset_target(model)
        if lang:
            self.lang = lang
        if tab:
            self.tab = tab
        if translate:
            self.draw()
        elif target:
            self.draw_target()
        else:
            self.show_panel()
        if translate or target:
            self.save_conf()

    def set_state(self, widget, state):
        widget.configure(state=state)
        for i, (w, _) in enumerate(self.controls):
            if w is widget:
                self.controls[i] = (widget, state)
                break

    def track(self, w):
        self.controls.append((w, str(w.cget("state"))))
        return w

    def btn(self, p, title, cmd, primary=False, side="left", **kw):
        base = TEAL if primary else "#e8eff3"
        w = tk.Button(
            p,
            text=title,
            bg=base,
            fg=WHITE if primary else TEXT,
            relief="flat",
            activebackground="#095e57" if primary else "#d7e5eb",
            activeforeground=WHITE if primary else TEXT,
            bd=0,
            highlightthickness=0,
            padx=12,
            pady=7,
            cursor="hand2",
            font=font(13, True),
            command=cmd,
        )
        w.pack(side=side, **kw)
        return self.track(w)

    def combo(self, p, items, current, fn, width=14):
        w = ttk.Combobox(p, values=items, state="readonly", width=width, font=font(14))
        w.set(current)
        w.bind("<<ComboboxSelected>>", lambda ev: (w.selection_clear(), fn(w.get())))
        w.bind("<MouseWheel>", lambda e: "break")
        return self.track(w)

    def draw(self):
        if self.validation:
            self.after_cancel(self.validation)
        self.validation = None
        self.controls = []
        if hasattr(self, "body"):
            self.body.destroy()
        self.body = frame(self)
        self.body.pack(fill="both", expand=True)
        nav = frame(self.body, NAV, width=213)
        nav.pack(side="left", fill="y")
        nav.pack_propagate(False)
        brand = frame(nav)
        brand.pack(fill="x", padx=17, pady=(23, 26))
        logo = tk.Canvas(brand, width=34, height=34, bg=NAV, highlightthickness=0)
        logo.pack(side="left")
        for a, b in [(11, 22), (22, 11)]:
            logo.create_line(a - 6, b + 6, a + 6, b - 6, fill="#58e0cb", width=9, capstyle="round")
            logo.create_line(a - 6, b + 6, a + 6, b - 6, fill=NAV, width=4, capstyle="round")
        logo.create_line(12, 21, 21, 12, width=3, fill="#58e0cb", capstyle="round")
        label(brand, "Pocket Link", 22, True, WHITE).pack(side="left", padx=8)
        label(nav, self.t("CONNECTEUR", "CONNECTOR"), 11, True, "#97b3c5").pack(
            anchor="w", padx=20, pady=(3, 11)
        )
        self.navrows = {}
        for k, r in c.ROUTES.items():
            active = k == self.key
            row = frame(nav, "#21455e" if active else NAV)
            row.pack(fill="x", pady=2)
            frame(row, r.color if active else row.cget("bg"), width=4).pack(side="left", fill="y")
            names = {
                "J3": "PC-G  /  E200 · E220",
                "J2": "PC-E500 · E550 · E650",
                "J5": "BASIC  /  30 pin",
                "J6": "BASIC  /  Jack 2,5 mm",
                "J4": "CTIA  /  Jack 3,5 mm",
            }
            led = label(row, str(r.switch), 15, True, r.color, width=2)
            led.pack(side="left", padx=(14, 3))
            details = frame(row)
            details.pack(side="left", fill="x", pady=10)
            label(details, r.title, 14, True, WHITE if active else "#d8e5ee").pack(anchor="w")
            label(details, names[k], 12, False, "#b7cfdc").pack(anchor="w", pady=(2, 0))
            self.navrows[k] = (row, details)
            for w in [row, *row.winfo_children(), *details.winfo_children()]:
                w.configure(cursor="hand2")
                w.bind("<Button-1>", lambda ev, key=k: self.choose(key=key))
        foot = frame(nav)
        foot.pack(side="bottom", fill="x", padx=18, pady=18)
        label(foot, "REV. B     /     v" + __version__, 12, True, "#95b3c8").pack(
            anchor="w", pady=(0, 12)
        )
        for k in ("fr", "en"):
            w = tk.Button(
                foot,
                text=k.upper(),
                command=lambda x=k: self.choose(lang=x),
                font=font(13, True),
                relief="flat",
                bd=0,
                bg="#315772" if self.lang == k else NAV,
                fg=WHITE,
                padx=11,
                pady=5,
                cursor="hand2",
            )
            self.track(w).pack(side="left")
        label(
            nav,
            self.t(
                "Un seul appareil à la fois.\nRégler le curseur à la main.",
                "One device at a time.\nSet the switch by hand.",
            ),
            13,
            False,
            "#b6cddd",
        ).pack(side="bottom", anchor="w", padx=18, pady=(0, 10))
        main = frame(self.body)
        main.pack(fill="both", expand=True, padx=23, pady=(17, 13))
        bottom = frame(main)
        bottom.pack(side="bottom", fill="x", pady=(10, 0))
        self.cancel_btn = tk.Button(
            bottom,
            text=self.t("Arrêter", "Stop"),
            command=self.stop,
            state="disabled",
            font=font(13, True),
            relief="flat",
            bg="#e2eaf0",
            fg=TEXT,
            bd=0,
            padx=14,
            pady=6,
        )
        self.cancel_btn.pack(side="right", padx=(14, 0))
        self.bar = ttk.Progressbar(bottom, maximum=100, length=140)
        self.bar.pack(side="right", padx=(10, 0))
        self.status_label = label(
            bottom, "", 13, True, TEAL, textvariable=self.status, wraplength=493
        )
        self.status_label.pack(side="left", fill="x", expand=True)
        self.main = main
        self.shell_count = len(self.controls)
        self.target_area = None
        self.draw_target()

    def draw_target(self):
        for key, (row, details) in self.navrows.items():
            active = key == self.key
            bg = "#21455e" if active else NAV
            bar, led, _ = row.winfo_children()
            bar.config(bg=c.ROUTES[key].color if active else bg)
            for w in (row, led, details, *details.winfo_children()):
                w.config(bg=bg)
            details.winfo_children()[0].config(fg=WHITE if active else "#d8e5ee")
        if self.target_area is not None:
            self.target_area.destroy()
        del self.controls[self.shell_count :]
        self.target_area = main = frame(self.main)
        main.pack(fill="both", expand=True)
        self.panel = None
        top = frame(main)
        top.pack(fill="x")
        label(
            top,
            ("Casio" if self.key in c.CASIO else "Sharp") if self.key != "J4" else "Cassette",
            24,
            True,
        ).pack(side="left", padx=(0, 12))
        if self.key != "J4":
            self.combo(top, self.route.models, self.model, lambda m: self.choose(model=m), 13).pack(
                side="left"
            )
            self.conn_btn = self.btn(
                top,
                self.t("Fermer", "Close") if self.handle else self.t("Connecter", "Connect"),
                self.connect,
                not self.handle,
                side="right",
                padx=(7, 0),
            )
            self.rescan_btn = self.btn(top, "↻", self.refresh, side="right", padx=(7, 0))
            self.com = self.combo(top, (), "", self.set_device, 27)
            self.com.pack(side="right", fill="x", expand=True)
            label(top, "USB", 12, True, DIM).pack(side="right", padx=(22, 8))
            if not self.scanned:
                self.refresh()
            else:
                self.fill_ports()
            self.update_connection()
        else:
            self.combo(top, cassette.MODELS, self.tape_model, self.select_tape_model, 13).pack(
                side="left"
            )
            if self.tape_model in c.g.SMALL_RAM_MODELS:
                self.track(
                    tk.Checkbutton(top, text="32 KiB", variable=self.tape_expanded, bg=BG)
                ).pack(side="left", padx=6)
            label(top, "PCM WAV", 14, False, DIM).pack(side="right")
        cfg = box(main)
        cfg.pack(fill="x", pady=(13, 11))
        row = frame(cfg)
        row.pack(fill="x", padx=12, pady=(9, 4))
        label(
            row,
            f"●   {self.key}   /   {self.route.switch}  {self.route.title}",
            14,
            True,
            {"J2": "#a5368a", "J3": "#255ca3", "J5": "#006c81", "J6": "#006c81", "J4": TEXT}[
                self.key
            ],
        ).pack(side="left")
        if self.key != "J4":
            self.btn(row, self.t("Réglages", "Settings"), self.settings, side="right")
            flow = "XON/XOFF" if self.key in c.CASIO else "RTS/CTS"
            label(
                row,
                f"{self.params['baud']} bps    ·    {self.params['frame']}    ·    {flow}",
                13,
                True,
                DIM,
            ).pack(side="right", padx=12)
        else:
            self.gain_option(row, self.auto_gain)
        label(cfg, self.setup_hint(), 13, False, DIM, wraplength=711).pack(
            anchor="w", padx=12, pady=(1, 10)
        )
        tabs = frame(main)
        tabs.pack(fill="x")
        items = {"audio": self.t("Cassette", "Tape")} if self.key == "J4" else {"basic": "BASIC"}
        if self.model == "PC-E500":
            items["sound"] = self.t("Son KO", "KO audio")
        if self.key == "J3" or self.model in ("PC-E500", "PC-E500S"):
            items["machine"] = self.t("Assembleur", "Machine code")
        if self.key != "J4":
            items["receive"] = self.t("Réception", "Receive") + ("  •" if self.rx_pending else "")
        if self.model in c.g.MODELS:
            items["rom"] = self.t("Sauvegarde ROM", "ROM backup")
        items["journal"] = self.t("Journal", "Activity")
        self.tabs = {}
        for k, title in items.items():
            sel = k == self.tab
            col = frame(tabs)
            col.pack(side="left", padx=(0, 8))
            b = tk.Button(
                col,
                text=title,
                font=font(14, True),
                relief="flat",
                bg=BG,
                fg=TEAL if sel else DIM,
                cursor="hand2",
                bd=0,
                padx=8,
                pady=7,
                command=lambda x=k: self.choose(tab=x),
            )
            self.track(b).pack()
            stripe = frame(col, TEAL if sel else BG, height=3)
            stripe.pack(fill="x")
            self.tabs[k] = (b, stripe)
        self.header_count = len(self.controls)
        self.show_panel()

    def update_tabs(self):
        for tab, (button, line) in self.tabs.items():
            button.configure(fg=TEAL if tab == self.tab else DIM)
            line.configure(bg=TEAL if tab == self.tab else BG)
            if tab == "receive":
                button.configure(
                    text=self.t("Réception", "Receive") + ("  •" if self.rx_pending else "")
                )

    def show_panel(self):
        if self.validation:
            self.after_cancel(self.validation)
            self.validation = None
        self.update_tabs()
        self.bar["value"] = 0
        if self.panel is not None:
            self.panel.destroy()
        del self.controls[self.header_count :]
        self.panel = box(self.target_area)
        self.panel.pack(fill="both", expand=True)
        self.actions = frame(self.panel)
        self.actions.pack(side="bottom", fill="x", padx=14, pady=(9, 12))
        self.tools = frame(self.panel)
        self.tools.pack(fill="x", padx=14, pady=(12, 9))
        self.status.set(
            self.t("Prêt", "Ready")
            if self.device or self.key == "J4"
            else self.t("Sélectionner un port USB.", "Select a USB port.")
        )
        if self.handle:
            self.status.set(self.device + self.t("  ·  connecté", "  ·  connected"))
        getattr(self, "view_" + self.tab)()

    def setup_hint(self):
        p = self.params
        if self.key in c.CASIO:
            if self.model == "ASCII 8E1":
                return self.t(
                    "Profil générique. Vérifier le brochage et la compatibilité série du Casio avant branchement.\nBASIC ASCII numéroté    •    Busy ON    •    CR LF    •    EOF 1A    •    CTS / DSR / CD OFF",
                    "Generic profile. Check the Casio pinout and serial compatibility before connecting.\nNumbered ASCII BASIC    •    Busy ON    •    CR LF    •    EOF 1A    •    CTS / DSR / CD OFF",
                )
            if self.model in c.COM0:
                return self.t(
                    "Profil théorique · 30 broches. Vérifier le sens et choisir une zone BASIC libre.\nLe code de vitesse de COM0 suit le débit choisi dans Réglages.",
                    "Provisional profile · 30-pin. Check orientation and select an empty BASIC slot.\nThe COM0 speed code follows the baud rate in Settings.",
                )
            return (
                (
                    ""
                    if self.model == "VX-4"
                    else self.t("Profil théorique · ", "Provisional profile · ")
                )
                + "F.COM → RS232C → Switch    •    CTS / DSR / CD / SI/SO OFF    •    Busy / End ON\n"
                + (
                    self.t(
                        "Jack TRS droit à 3 contacts. Laisser le 30 broches libre.",
                        "Straight 3-pole TRS cable. Leave the 30-pin port free.",
                    )
                    if self.key == "J6"
                    else self.t(
                        "Vérifier le sens de la barrette avant insertion. Débrancher le jack série.",
                        "Check the header orientation before insertion. Disconnect the serial jack.",
                    )
                )
            )
        if self.key == "J4":
            return self.t(
                "Sharp 11 broches + câble TRRS droit 3,5 mm vers la prise casque-micro CTIA du PC.\nLe son passe par les périphériques audio par défaut. Aucun port COM à sélectionner.",
                "Sharp 11-pin + straight 3.5 mm TRRS cable to the PC’s CTIA headset jack.\nAudio goes through the default sound devices. No COM port needed.",
            )
        if self.key == "J2":
            b, par, s = p["frame"]
            return f'BASIC RUN     OPEN "COM:{p["baud"]},{par},{b},{s},A,L,&H1A,N,N"    →    ENTER    →    CLOSE    →    ENTER'
        return "TEXT   →   Sio   →   Format     •     RS/CS    ·    CR LF    ·    EOF 1A    ·    Line number = Yes (BASIC)    →   ENTER"

    def connect(self):
        try:
            if self.handle:
                self.disconnect()
            else:
                s = self.get_port()
                self.handle = c.driver(s)(s)
                self.log(self.device + "   " + self.model + "   " + s.frame)
            self.update_connection()
        except Exception as err:
            self.problem(err)

    def update_connection(self):
        self.conn_btn.configure(
            text=self.t("Fermer", "Close") if self.handle else self.t("Connecter", "Connect"),
            bg="#e8eff3" if self.handle else TEAL,
            fg=TEXT if self.handle else WHITE,
            activebackground="#d7e5eb" if self.handle else "#095e57",
            activeforeground=TEXT if self.handle else WHITE,
        )
        self.set_state(self.com, "disabled" if self.handle else "readonly")
        self.set_state(self.rescan_btn, "disabled" if self.handle else "normal")
        self.status.set(
            self.device + self.t("  ·  connecté", "  ·  connected")
            if self.handle
            else self.device or self.t("Sélectionner un port USB.", "Select a USB port.")
        )

    def disconnect(self):
        if self.handle:
            handle, self.handle = self.handle, None
            try:
                handle.close()
            except OSError as err:
                self.log(str(err))

    def factory(self, s):
        return nullcontext(self.handle) if self.handle else c.driver(s)(s)

    def refresh(self):
        try:
            ports = sorted(list_ports.comports(), key=lambda p: (p.vid != 0x0403, p.device))
        except OSError as e:
            ports = []
            self.log(str(e))
        self.ports = {f"{p.device}   ·   {p.description}": p.device for p in ports}
        self.scanned = True
        self.fill_ports()

    def fill_ports(self):
        ports = self.ports
        self.com.configure(values=tuple(ports))
        preferred = self.device or self.conf["port"]
        found = next((k for k, v in ports.items() if v == preferred), "")
        if not found and len(ports) == 1 and not preferred:
            found = next(iter(self.ports))
        self.device = self.ports.get(found, "")
        self.com.set(
            found
            or (
                self.t("Choisir un port", "Select port")
                if ports
                else self.t("Aucun port détecté", "No port detected")
            )
        )
        if hasattr(self, "status_label") and self.status_label.winfo_exists():
            self.status.set(self.com.get())

    def set_device(self, value):
        self.agent = False
        self.device = self.ports.get(value, "")
        self.status.set(value)
        self.save_conf()

    def settings(self):
        top = tk.Toplevel(self, bg=BG)
        top.title(self.t("Réglages série", "Serial settings"))
        top.transient(self)
        top.resizable(False, False)
        top.geometry(f"+{self.winfo_rootx() + 250}+{self.winfo_rooty() + 100}")
        t = self.t
        label(top, self.model + "    /    " + self.key, 19, True).pack(anchor="w", padx=20, pady=16)
        vals = {}
        casio = self.key in c.CASIO
        for key, title, choices in [
            (
                "baud",
                t("Débit", "Baud rate"),
                c.rates(self.model),
            ),
            ("frame", t("Format", "Frame"), ("8E1",) if casio else c.FRAMES),
            ("gap", t("Pause entre lignes (ms)", "Line delay (ms)"), None),
            ("char", t("Pause entre octets (ms)", "Byte delay (ms)"), None),
        ]:
            row = frame(top)
            row.pack(fill="x", padx=20, pady=5)
            label(row, title, width=24).pack(side="left")
            var = vals[key] = tk.StringVar(top, value=self.params[key])
            (
                ttk.Combobox(row, textvariable=var, values=choices, state="readonly", width=10)
                if choices
                else ttk.Entry(row, textvariable=var, width=12)
            ).pack(side="right")
        ext = tk.BooleanVar(value=self.expanded)
        if self.model in c.g.SMALL_RAM_MODELS:
            tk.Checkbutton(
                top,
                text=t("Extension 32 Kio installée", "32 KiB expansion installed"),
                variable=ext,
                bg=BG,
            ).pack(pady=5)

        def apply():
            p = dict(model=self.model, **{k: v.get() for k, v in vals.items()})
            try:
                c.serial_settings(self.key, "COM1", **p)
            except ValueError as err:
                return mb.showerror("Pocket Link", self.explain(err), parent=top)
            if p == self.params and ext.get() == self.expanded:
                top.destroy()
                return
            self.remember()
            self.disconnect()
            self.agent = False
            self.params = p
            self.expanded = ext.get()
            top.destroy()
            self.draw_target()
            self.save_conf()

        def restore():
            p = c.defaults(self.key, self.model)
            for k, v in vals.items():
                v.set(p[k])

        row = frame(top)
        row.pack(fill="x", padx=20, pady=15)
        for title, fn in [(t("Conseillés", "Defaults"), restore), (t("Appliquer", "Apply"), apply)]:
            ttk.Button(row, text=title, command=fn).pack(side="left", padx=5, expand=True, fill="x")
        top.grab_set()

    def hint(self, s):
        inner = frame(self.panel, PALE)
        inner.pack(fill="x", padx=14, pady=(0, 8))
        w = label(inner, s, 14, False, "#155650", wraplength=682)
        w.pack(anchor="w", padx=11, pady=8)
        inner.bind("<Configure>", lambda ev: w.config(wraplength=max(200, ev.width - 24)))
        return w

    def area(self, text="", editable=False):
        f = frame(self.panel, "#f8fafc", highlightthickness=1, highlightbackground=LINE)
        f.pack(fill="both", expand=True, padx=14, pady=1)
        w = tk.Text(
            f,
            relief="flat",
            font=font(15, False, MONO),
            bg="#f8fafc",
            fg=TEXT,
            insertbackground=TEAL,
            selectbackground="#a4e1d7",
            selectforeground=TEXT,
            padx=10,
            pady=8,
            wrap="none",
            height=3,
            width=30,
            undo=editable,
        )
        y = ttk.Scrollbar(f, command=w.yview)
        x = ttk.Scrollbar(f, orient="horizontal", command=w.xview)
        w.config(yscrollcommand=y.set, xscrollcommand=x.set)
        y.pack(side="right", fill="y")
        x.pack(side="bottom", fill="x")
        w.pack(fill="both", expand=True)
        self.editor = w
        self.replace(text, editable)
        if editable:
            self.track(w)
        return w

    def replace(self, text, edit=False):
        w = self.editor
        w.configure(state="normal")
        w.delete("1.0", "end")
        w.insert("1.0", text)
        w.edit_reset()
        w.edit_modified(False)
        if not edit:
            w.configure(state="disabled")

    def info(self):
        self.counter = label(self.actions, "", 13, False, DIM)
        self.counter.pack(side="left", fill="x", expand=True)

    def send_button(self):
        self.btn(self.actions, self.t("Envoyer  →", "Send  →"), self.transmit, True, side="right")
        self.info()

    def view_basic(self):
        t = self.t
        d = self.draft()
        self.btn(self.tools, t("Ouvrir…", "Open…"), self.open_file, padx=(0, 6))
        self.btn(self.tools, t("Exemple", "Example"), lambda: self.open_file(True))
        self.btn(self.tools, t("Enregistrer…", "Save as…"), self.save_file, side="right")
        if self.model in c.g.MODELS:
            self.plain = tk.BooleanVar(value=d["plain"])
            self.track(
                tk.Checkbutton(
                    self.tools, text="TEXT", variable=self.plain, bg=WHITE, command=self.toggle_text
                )
            ).pack(side="right", padx=8)
        self.filename = label(
            self.tools, d["name"] or t("Nouveau listing", "New listing"), 13, True
        )
        self.filename.pack(side="left", padx=10, fill="x", expand=True)
        if self.key == "J3":
            hint = t(
                "Sur le Sharp, choisir TEXT → Sio → Load, puis envoyer. Pour le BASIC, convertir avec Basic ← Text et lancer avec RUN.",
                "On the Sharp select TEXT → Sio → Load, then send. For BASIC use Basic ← Text, then RUN.",
            )
        elif self.key == "J2":
            hint = t(
                'Sauvegarder le programme actuel. Taper LOAD "COM:" puis envoyer. Une fois le listing vérifié, lancer RUN.',
                'Back up the current program. Enter LOAD "COM:" then send. Check the listing before RUN.',
            )
        elif self.model in c.COM0:
            hint = (
                t("Sur le Casio, saisir ", "On the Casio enter ")
                + c.casio_action(self.model, self.params["baud"])
                + t(" puis EXE. Cliquer sur Envoyer.", " then EXE. Click Send.")
            )
        elif self.model in c.FCOM and self.model != "VX-4":
            hint = t(
                "Dans F.COM, sélectionner une zone BASIC libre puis Load. Cliquer sur Envoyer quand le Casio attend.",
                "In F.COM select an empty BASIC slot, then Load. Click Send when the Casio is ready.",
            )
        elif self.model == "ASCII 8E1":
            hint = t(
                "Sauvegarder le programme actuel. Ouvrir la réception série sur le Casio selon son manuel, puis envoyer le listing.",
                "Back up the current program. Enable serial reception as described in the Casio manual, then send the listing.",
            )
        else:
            hint = t(
                "SHIFT → CASL (F.COM). Choisir une zone P0 à P9 libre, puis L (Load) et EXE si demandé. Envoyer lorsque le VX-4 attend. Pour lancer, MODE 1 → SHIFT + n° de zone → RUN.",
                "SHIFT → CASL (F.COM). Select a free P0–P9 slot, then L (Load) and EXE if prompted. Send when ready. Run via MODE 1 → SHIFT + slot number → RUN.",
            )
        self.hint(hint)
        self.area(d["text"], True).bind("<<Modified>>", self.modified)
        self.send_button()
        self.validate()

    def toggle_text(self):
        self.draft()["plain"] = self.plain.get()
        self.validate()

    def modified(self, event):
        if event.widget != self.editor or not self.editor.edit_modified():
            return
        self.editor.edit_modified(False)
        self.defer()

    def defer(self, *_):
        if self.validation:
            self.after_cancel(self.validation)
        self.validation = self.after(200, self.validate)

    def view_machine(self):
        t = self.t
        self.btn(self.tools, t("Ouvrir…", "Open…"), self.open_file)
        self.btn(self.tools, t("Exporter…", "Export…"), self.save_file, side="right")
        self.av = tk.StringVar(value=self.load)
        self.ev = tk.StringVar(value=self.entry)
        for title, var in [
            (t("Adresse BIN", "BIN address"), self.av),
            (t("Entrée", "Entry"), self.ev),
        ]:
            label(self.tools, title, 13, True, DIM).pack(side="left", padx=(14, 5))
            w = ttk.Entry(self.tools, textvariable=var, width=8, font=font(15, False, MONO))
            self.track(w).pack(side="left")
            if var == self.av:
                self.address_entry = w
            if var == self.av and self.asm and self.asm[0].suffix.lower() != ".bin":
                w.configure(state="readonly")
                self.controls[-1] = (w, "readonly")
            var.trace_add("write", self.defer)
        label(self.tools, t("hex · vide = auto", "hex · blank = auto"), 12, False, DIM).pack(
            side="left", padx=7
        )
        self.asm_help = self.hint("")
        self.area()
        self.send_button()
        self.validate()

    def prepared(self):
        if self.tab == "basic":
            d = self.draft()
            return c.basic(
                self.model,
                self.editor.get("1.0", "end-1c"),
                d["name"] or "program.bas",
                self.lang,
                d["plain"],
                self.expanded,
            )
        if not self.asm:
            raise ValueError(self.t("Choisir un fichier.", "Select a file."))
        program, hint = c.machine(
            self.model, *self.asm, self.av.get(), self.ev.get(), self.expanded, self.lang
        )
        self.asm_help.configure(
            text=hint.replace("Envoyer ASM", "Envoyer").replace("Send ASM", "Send")
        )
        return program

    def validate(self):
        if self.validation:
            self.after_cancel(self.validation)
        self.validation = None
        if self.tab == "machine":
            self.asm_help.configure(
                text=self.t("Sauvegarder les données du Sharp. ", "Back up the Sharp first. ")
                + (
                    "BIN / IMG  →  BASIC   •   PC-E500 / E500S"
                    if self.key == "J2"
                    else "IHX / HEX / BIN  →  Intel HEX"
                )
            )
            self.replace("")
            if not self.asm:
                self.counter.config(text=self.t("Aucun fichier", "No file"))
                return
        elif self.tab == "basic":
            if not self.editor.get("1.0", "end-1c").strip():
                self.counter.config(
                    text=self.t(
                        "Ouvrir un fichier ou saisir un programme ici.",
                        "Open a file or type a program here.",
                    ),
                    fg=DIM,
                )
                return
        else:
            return
        try:
            p = self.prepared()
            head = p.name[:26] + "    " if self.tab == "machine" else ""
            if self.tab == "machine":
                self.replace(p.preview)
            self.counter.config(
                text=f"{head}{len(p.lines)} "
                + self.t("lignes", "lines")
                + f"    ·    {p.size:,} "
                + self.t("octets", "bytes"),
                fg=DIM,
            )
        except Exception as err:
            self.counter.config(text=self.explain(err)[:85], fg="#a33328")

    def shortcut(self, save):
        if self.busy:
            return
        if save and self.tab == "audio" and self.tape:
            self.extract_tape()
        if save and self.tab in ("basic", "receive", "machine"):
            self.save_file()
        if not save and self.tab in ("basic", "machine", "audio"):
            self.open_file()

    def open_file(self, example=False):
        t = self.t
        try:
            if self.tab == "audio":
                path = fd.askopenfilename(filetypes=[("PCM WAV", "*.wav")])
                if path:
                    audio.duration(Path(path))
                    self.set_audio(Path(path))
                return
            if self.tab == "machine":
                pat = "*.bin *.img" if self.key == "J2" else "*.ihx *.hex *.bin"
                name = fd.askopenfilename(filetypes=[("ASM", pat)])
                if not name:
                    return
                path = Path(name)
                if path.stat().st_size > c.g.MAX_FILE_BYTES:
                    raise c.g.FormatError("file_large")
                self.remember()
                self.asm = path, path.read_bytes()
                self.entry = ""
                self.ev.set("")
                self.set_state(
                    self.address_entry, "normal" if path.suffix.lower() == ".bin" else "readonly"
                )
                self.validate()
                return
            d = self.draft()
            if example:
                path = (
                    Path(__file__).resolve().parents[1]
                    / "examples"
                    / ("VX4-TEST.bas" if self.model == "VX-4" else "hello.bas")
                )
            else:
                name = fd.askopenfilename(
                    filetypes=[("BASIC / ASCII", "*.bas *.txt *.asc"), ("*", "*.*")]
                )
                if not name:
                    return
                path = Path(name)
            text = (
                c.g.read_source(path)
                .replace("\r\n", "\n")
                .replace("\r", "\n")
                .rstrip("\n")
                .removesuffix("\x1a")
                .rstrip("\n")
            )
            self.remember()
            if d["text"] != d["original"] and not mb.askyesno(
                "Pocket Link",
                t("Remplacer les modifications non enregistrées ?", "Replace unsaved edits?"),
            ):
                return
            d.update(
                name=path.name,
                text=text,
                original=text,
                plain=path.suffix.lower() == ".txt" and self.model in c.g.MODELS,
            )
            self.filename.config(text=path.name)
            if self.model in c.g.MODELS:
                self.plain.set(d["plain"])
            self.replace(text, True)
            self.editor.mark_set("insert", "1.0")
            self.editor.see("1.0")
            self.validate()
        except Exception as err:
            self.problem(err)

    def save_file(self):
        try:
            if self.tab == "basic":
                self.remember()
                d = self.draft()
                data = d["text"].replace("\n", "\r\n").encode("utf-8")
                name = d["name"] or "program.bas"
            elif self.tab == "machine":
                p = self.prepared()
                data = b"".join(p.lines)
                name = Path(p.name).stem + (".bas" if self.key == "J2" else ".ihx")
            else:
                if not self.rx:
                    return
                data = self.rx
                name = self.rx_origin + (
                    "-partial.bin"
                    if not self.rx_complete
                    else ".ihx"
                    if data.startswith(b":")
                    else ".bas"
                )
            file = fd.asksaveasfilename(initialfile=name, defaultextension=Path(name).suffix)
            if not file:
                return
            Path(file).write_bytes(data)
            if self.tab == "basic":
                d.update(name=Path(file).name, original=d["text"])
                self.filename.config(text=d["name"])
            if self.tab == "receive":
                self.rx_pending = False
                self.update_tabs()
            self.message(self.t("Enregistré", "Saved") + "   ·   " + file)
        except Exception as err:
            self.problem(err)

    def view_receive(self):
        t = self.t
        self.btn(self.tools, t("Enregistrer…", "Save as…"), self.save_file)
        label(
            self.tools,
            t(
                "Les octets reçus sont conservés sans conversion.",
                "Received bytes are saved without conversion.",
            ),
            13,
            False,
            DIM,
        ).pack(side="left", padx=14)
        cmd = {"J3": "TEXT → Sio → Save", "J2": 'BASIC RUN → SAVE "COM:"'}.get(
            self.key, c.casio_action(self.model, self.params["baud"], True)
        )
        if self.model == "ASCII 8E1":
            cmd = t(
                "la sauvegarde série BASIC indiquée dans son manuel.",
                "the serial BASIC save command in its manual.",
            )
        self.hint(
            t(
                "Cliquer sur Recevoir, attendre le début de l’écoute, puis sur l’appareil effectuer ",
                "Click Receive, wait for the listening status, then use ",
            )
            + cmd
        )
        self.area()
        self.btn(self.actions, t("Recevoir", "Receive"), self.listen, True, side="right")
        self.info()
        self.preview_rx()

    def preview_rx(self):
        self.update_tabs()
        self.replace(
            self.rx[-65536:]
            .decode("ascii", "backslashreplace")
            .replace("\r\n", "\n")
            .replace("\r", "\n")
        )
        self.editor.see("end")
        self.counter.config(
            text=f"{self.rx_origin}    {len(self.rx)} "
            + self.t("octets", "bytes")
            + (
                "    ·    " + ("EOF 1A" if self.rx_complete else self.t("Partiel", "Partial"))
                if self.rx
                else ""
            )
        )

    def view_journal(self):
        label(self.tools, self.t("Historique de cette ouverture", "This session"), 16, True).pack(
            side="left"
        )
        self.area("\n".join(self.logs))
        self.editor.see("end")
        if self.key not in (*c.CASIO, "J4"):
            self.btn(self.actions, self.t("Tester CTS", "Check CTS"), self.test_cts, side="right")
            self.info()
            self.counter.config(
                text=self.t(
                    "Observe le signal CTS pendant 60 s sans envoyer de données.",
                    "Observes CTS for 60 s without sending data.",
                )
            )

    def view_rom(self):
        t = self.t
        label(self.tools, t("Banques", "Banks"), 14, True).pack(side="left", padx=(0, 8))
        r = romstream.profile(self.model)
        self.combo(
            self.tools, tuple(range(1, r["maximum_banks"] + 1)), self.banks, self.set_banks, 5
        ).pack(side="left")
        label(
            self.tools,
            t("Deux lectures par bloc  ·  CRC", "Two reads per block  ·  CRC"),
            13,
            False,
            DIM,
        ).pack(side="left", padx=12)
        self.btn(self.tools, t("Reprendre…", "Resume…"), self.resume_rom, side="right")
        mon = "CALL #5,&HC000" if self.model == "PC-G820" else "MON"
        self.hint(
            t(
                "Sauvegarder le contenu de la RAM. Sur le Sharp, régler 4800 / 8N1 puis ",
                "Back up RAM. On the Sharp set 4800 / 8N1 and enter ",
            )
            + mon
            + "  →  USER0AFF  →  R.\n"
            + t(
                "Envoyer le dumper. Lancer ensuite la réception ici et attendre l’invitation à taper G100.",
                "Send the dumper. Then start receiving here and wait for the G100 prompt.",
            )
        )
        self.area(
            (
                str(self.session.path)
                if self.session
                else t("Choisir le dossier lors de l’envoi.", "Choose a destination when sending.")
            )
            + "\n"
            + t(
                "Profil matériel vérifié sur PC-G805. Vérifier le nombre de banques pour les autres modèles.",
                "Hardware profile verified on PC-G805. Check the bank count on other models.",
            )
        )
        self.btn(self.actions, t("1   Envoyer le dumper", "1   Send dumper"), self.upload_rom, True)
        self.btn(self.actions, t("2   Recevoir la ROM", "2   Receive ROM"), self.get_rom, padx=10)

    def set_banks(self, n):
        if self.banks != int(n):
            self.banks = int(n)
            self.agent = False
            self.session = None
            self.show_panel()

    def resume_rom(self):
        name = fd.askopenfilename(filetypes=[("Pocket Link", "session.json")])
        if not name:
            return
        try:
            session = romstream.StreamSession(Path(name).parent)
            if session.model != self.model or session.pending() is None:
                raise ValueError(
                    self.t(
                        "Modèle différent ou sauvegarde terminée.",
                        "Model mismatch or backup complete.",
                    )
                )
            self.session = session
            self.banks = session.bank_count
            self.agent = False
            self.show_panel()
        except Exception as err:
            self.problem(err)

    def upload_rom(self):
        try:
            s = self.get_port(rom=True)
            if not self.session or self.session.info["complete"]:
                dest = fd.askdirectory()
                if not dest:
                    return
                self.session = romstream.StreamSession.create(
                    Path(dest) / (self.model + datetime.now().strftime("-%Y%m%d-%H%M%S")),
                    self.model,
                    self.banks,
                )
            path = self.session.write_agent()
            p = c.g.prepare(path.read_text(), path.name, "hex", self.model)
            self.agent = False
            self.replace(str(path.parent))
            self.run_task("agent", lambda: c.send(p, s, self.cancel, self.notify, self.factory))
        except Exception as err:
            self.problem(err)

    def get_rom(self):
        try:
            s = self.get_port(rom=True)
            if not self.agent or not self.session:
                raise ValueError(self.t("Envoyer d’abord le dumper.", "Send the dumper first."))
            self.agent = False
            self.run_task(
                "rom",
                lambda: romstream.receive_stream(
                    s, self.cancel, self.notify, self.session, self.factory
                ),
            )
        except Exception as err:
            self.problem(err)

    def gain_option(self, parent, var):
        self.track(
            tk.Checkbutton(
                parent,
                text=self.t("Amplifier après enregistrement", "Amplify after recording"),
                variable=var,
                command=self.save_conf,
                bg=WHITE,
                font=font(13),
            )
        ).pack(side="right")

    def view_sound(self):
        t = self.t
        self.gain_option(self.tools, self.ko_gain)
        label(
            self.tools, t("Enregistrer la sortie du PC-E500", "Record PC-E500 audio"), 16, True
        ).pack(side="left")
        self.hint(
            t(
                "Garder la position 2 et J2. Relier J4 à l’entrée casque-micro CTIA du PC par un câble TRRS droit. Sélectionner le micro externe par défaut dans le système.",
                "Keep position 2 and J2. Connect J4 to the PC’s CTIA headset jack using a straight TRRS cable. Select the external microphone as the system default.",
            )
        )
        self.area(
            t(
                "Un programme qui commande KO doit être présent sur le Sharp.\n\n1. Démarrer l’enregistrement sur le PC.\n2. Lancer le programme sur le Sharp.\n3. Cliquer sur Terminer et sauver pour obtenir un WAV.\n\nPour les commandes cassette natives, passer en mode TAPE avec J3.",
                "The Sharp needs a program driving KO.\n\n1. Start recording on the PC.\n2. Run the program on the Sharp.\n3. Click Stop and save to keep the WAV.\n\nFor native tape commands use TAPE and J3.",
            )
        )
        self.btn(self.actions, t("Enregistrer le son…", "Record audio…"), self.record, True)
        self.info()

    def select_tape_model(self, model):
        if model == self.tape_model:
            return
        had_expansion = self.tape_model in c.g.SMALL_RAM_MODELS
        self.tape_model = model
        self.save_conf()
        self.tape_expanded.set(False)
        self.tape = None
        if had_expansion != (model in c.g.SMALL_RAM_MODELS):
            self.draw_target()
        elif self.tab == "audio":
            self.update_audio()
        if self.tab == "audio" and self.wav and self.auto_decode.get():
            self.decode_tape()

    def set_audio(self, path, note=""):
        self.wav = path
        self.gain_note = note
        self.tape = None
        self.update_audio()
        self.message(path.name)
        if self.auto_decode.get():
            self.decode_tape()

    def need_tools(self):
        if cassette.NATIVE or cassette.valid_tools():
            return True
        t = self.t
        path = fd.askopenfilename(
            title=t("Choisir Pocket Tools 2.09 c2d (ZIP)", "Select Pocket Tools 2.09 c2d (ZIP)"),
            filetypes=[("Pocket Tools 2.09 c2d", "*.zip")],
        )
        if not path:
            return False
        try:
            cassette.install(path)
            return True
        except Exception as err:
            self.problem(err)
            return False

    def encode_tape(self):
        t = self.t
        model = self.tape_model
        extra = "*.img" if model in c.e.SC else "*.ihx *.hex"
        src = fd.askopenfilename(
            title=t("Programme à convertir", "Convert a program"),
            filetypes=[("Sharp", "*.bas *.asc *.txt *.bin " + extra)],
        )
        if not src or not self.need_tools():
            return
        src = Path(src)
        address = ""
        if src.suffix.lower() == ".bin":
            address = simpledialog.askstring(
                "Pocket Link · BIN",
                t(
                    "Adresse de chargement en hexadécimal indiquée par l’auteur",
                    "Hexadecimal load address supplied by the author",
                )
                + (" (ex. BD000)" if model in c.e.SC else " (ex. 0100)"),
                parent=self,
            )
            if not address:
                return
        out = fd.asksaveasfilename(
            initialdir=src.parent,
            initialfile=src.stem + ".wav",
            defaultextension=".wav",
            filetypes=[("WAV", "*.wav")],
        )
        if not out:
            return
        self.output_wav = Path(out)
        if self.wav and self.wav.resolve() == self.output_wav.resolve():
            self.tape = None
            self.update_audio()
        expanded = self.tape_expanded.get()
        self.run_task(
            "encode",
            lambda: cassette.encode(src, self.output_wav, address, self.cancel, model, expanded),
        )

    def decode_tape(self):
        if not self.wav or not self.need_tools():
            return
        if self.tape:
            self.tape = None
            self.update_audio()
        self.run_task("decode", lambda: cassette.decode(self.wav, self.cancel, self.tape_model))

    def extract_tape(self):
        p = self.tape
        if not p:
            return
        types = [("BASIC", "*.bas")] if p.basic else [("BIN", "*.bin")]
        if not p.basic and self.tape_model in c.e.SC:
            types.insert(0, ("IMG IOCS", "*.img"))
        elif not p.basic and 0x100 <= p.address <= p.address + len(p.data) - 1 < 0x8000:
            types.insert(0, ("Intel HEX", "*.ihx"))
        ext = types[0][1][1:]
        name = p.name + ("" if p.basic else f"-{p.address:04X}")
        path = fd.asksaveasfilename(
            initialdir=self.wav.parent,
            initialfile=name + ext,
            defaultextension=ext,
            filetypes=types,
        )
        if not path:
            return
        try:
            path = Path(path)
            if (
                path.suffix.lower() not in [pattern[1:] for _, pattern in types]
                or path.resolve() == self.wav.resolve()
            ):
                raise ValueError(
                    self.t("Vérifier l’extension du fichier.", "Check the filename extension.")
                )
            suffix = path.suffix.lower()
            payload = p.image() if suffix == ".img" else p.ihex() if suffix == ".ihx" else p.data
            path.write_bytes(payload)
            self.message(self.t("Enregistré · ", "Saved · ") + path.name)
        except Exception as err:
            self.problem(err)

    def view_audio(self):
        t = self.t
        self.btn(self.tools, t("Programme → WAV…", "Program → WAV…"), self.encode_tape, True)
        self.btn(self.tools, t("Ouvrir un WAV…", "Open WAV…"), self.open_file, padx=7)
        self.decode_btn = self.btn(self.tools, t("Décoder", "Decode"), self.decode_tape)
        self.gain_btn = self.btn(self.tools, t("Amplifier", "Amplify"), self.boost, padx=6)
        self.track(
            tk.Checkbutton(
                self.tools,
                text=t("Décodage auto", "Auto decode"),
                variable=self.auto_decode,
                command=self.save_conf,
                bg=WHITE,
                font=font(13),
            )
        ).pack(side="right")
        self.audio_hint = self.hint("")
        self.area()
        self.play_btn = self.btn(self.actions, t("Lire le WAV", "Play WAV"), self.play, True)
        self.btn(self.actions, t("Enregistrer le son…", "Record audio…"), self.record, padx=7)
        self.extract_btn = self.btn(
            self.actions, t("Extraire…", "Extract…"), self.extract_tape, True, side="right"
        )
        self.info()
        self.update_audio()

    def update_audio(self):
        t = self.t
        p = self.tape
        v = self.tape_model in ("PC-G850V", "PC-G850VS")
        save, load = ("BSAVE", "BLOAD") if v else ("CSAVE", "CLOAD")
        hint = t(
            f"Pour récupérer un programme, démarrer l’enregistrement puis lancer {save} sur le Sharp. Terminer après le signal.",
            f"To capture a program, start recording, then use {save} on the Sharp. Stop after the signal ends.",
        )
        preview = t(
            "PC → Sharp     Choisir le modèle puis Programme → WAV.\n               Suivre les instructions et lire le WAV.\n\nSharp → PC     Enregistrer le son ou ouvrir un WAV.\n               Extraire le programme après décodage.\n\nLe WAV original est conservé. Un programme par fichier.",
            "PC → Sharp     Select a model, then Program → WAV.\n               Follow the instructions and play the WAV.\n\nSharp → PC     Record audio or open a WAV.\n               Extract the program after decoding.\n\nThe original WAV is kept. One program per file.",
        )
        if self.wav:
            preview = (
                self.wav.name
                + "\n\n"
                + t(
                    "Son brut · Vérifier le modèle avant de décoder.",
                    "Raw audio · Check the model before decoding.",
                )
            )
        if p:
            preview = (
                f"{self.wav.name}   /   {p.name}    ·    {len(p.data)} "
                + t("octets", "bytes")
                + "\n\n"
            )
            if p.basic:
                hint = t(
                    f"Sauvegarder le programme actuel. Sur le Sharp, saisir {load} puis cliquer sur Lire le WAV.",
                    f"Back up the current program. Enter {load} on the Sharp, then click Play WAV.",
                )
                if self.tape_model in c.e.SC:
                    hint += t(
                        " Après chargement, taper TEXT puis BASIC avant RUN.",
                        " After loading, enter TEXT then BASIC before RUN.",
                    )
                preview += p.data.decode("ascii").replace("\r\n", "\n")
            else:
                hint = (
                    t(
                        "Sauvegarder et réserver la zone RAM avant ",
                        "Back up and reserve RAM before ",
                    )
                    + ("BLOAD M" if v else "CLOADM")
                    + t(
                        ", puis lire le WAV. Vérifier l’entrée avant exécution.",
                        ", then play the WAV. Check the entry point before execution.",
                    )
                )
                preview += f"BIN    {p.address:04X} – {p.address + len(p.data) - 1:04X}"
                if p.entry is not None:
                    preview += "    •    " + t("Entrée", "Entry") + f" {p.entry:04X}"
                preview += "\n\n" + "\n".join(
                    f"{p.address + i:05X}   " + p.data[i : i + 16].hex(" ").upper()
                    for i in range(0, min(512, len(p.data)), 16)
                )
        self.audio_hint.configure(text=hint)
        self.replace(preview)
        for w in (self.play_btn, self.decode_btn, self.gain_btn):
            self.set_state(w, "normal" if self.wav else "disabled")
        self.set_state(self.extract_btn, "normal" if self.tape else "disabled")
        if self.wav:
            try:
                self.counter.config(text=f"{audio.duration(self.wav):.1f} s   {self.gain_note}")
            except Exception:
                self.counter.config(text="WAV ?")

    def boost(self):
        if self.wav:
            src = self.wav
            self.run_task("boost", lambda: audio.amplify(src, self.cancel, self.notify))

    def play(self):
        if self.wav:
            self.run_task("play", lambda: audio.play(self.wav, self.cancel, self.notify))

    def record(self):
        name = fd.asksaveasfilename(
            defaultextension=".wav",
            filetypes=[("WAV", "*.wav")],
            initialfile="Sharp-" + datetime.now().strftime("%Y%m%d-%H%M%S.wav"),
        )
        if not name:
            return
        self.recorded = Path(name)
        self.run_task("record", lambda: audio.record(self.recorded, self.cancel, self.notify))

    def get_port(self, rom=False):
        if not self.device:
            raise c.gt.SettingsError("no_port")
        s = c.serial_settings(self.key, self.device, **self.params)
        if rom and (s.baud != 4800 or s.frame != "8N1"):
            raise ValueError(
                self.t(
                    "Pour la ROM, régler 4800 / 8N1 sur le PC et le Sharp.",
                    "For ROM set 4800 / 8N1 on both devices.",
                )
            )
        return s

    def transmit(self):
        try:
            p = self.prepared()
            s = self.get_port()
            if self.tab == "machine" and not mb.askyesno(
                "Pocket Link",
                self.t(
                    "Vérifier le modèle, la mémoire réservée et l’adresse d’entrée avant envoi.",
                    "Check the model, reserved memory and entry address before sending.",
                )
                + f"\n\n{self.model}    {p.name}\n{p.start:04X} – {p.end:04X}\n\n"
                + self.asm_help.cget("text"),
            ):
                return
            self.agent = False
            self.run_task("send", lambda: c.send(p, s, self.cancel, self.notify, self.factory))
        except Exception as err:
            self.problem(err)

    def listen(self):
        try:
            s = self.get_port()
            if self.rx_pending and not mb.askyesno(
                "Pocket Link",
                self.t(
                    "Remplacer la réception non enregistrée ?", "Replace unsaved received data?"
                ),
            ):
                return
            self.rx = b""
            self.rx_complete = self.rx_pending = False
            self.rx_origin = self.model
            self.preview_rx()
            self.agent = False
            self.run_task("rx", lambda: c.receive(s, self.cancel, self.notify, self.factory))
        except Exception as err:
            self.problem(err)

    def test_cts(self):
        try:
            s = self.get_port()
            self.run_task(
                "cts",
                lambda: c.adapter(self.model).monitor_cts(
                    s, self.cancel, self.notify, self.factory
                ),
            )
        except Exception as err:
            self.problem(err)

    def log(self, line):
        self.logs.append(datetime.now().strftime("%H:%M:%S") + "   " + line)
        self.logs = self.logs[-300:]

    def message(self, s):
        self.log(s)
        self.status.set(s if len(s) < 112 else s[:108] + "…")
        if self.tab == "journal":
            self.replace("\n".join(self.logs))
            self.editor.see("end")

    def explain(self, err):
        if hasattr(err, "render"):
            return err.render(self.lang)
        if isinstance(err, c.serial.SerialException):
            return c.gt.friendly_error(err, self.lang)
        return str(err) or type(err).__name__

    def problem(self, err):
        self.message(self.explain(err))
        mb.showerror("Pocket Link", self.explain(err), parent=self)

    def run_task(self, job, fn):
        if self.busy:
            return
        self.remember()
        self.save_conf()
        self.busy = True
        self.job = job
        self.cancel = threading.Event()
        for w, _ in self.controls:
            w.config(state="disabled")
        self.cancel_btn.config(
            state="normal",
            text=self.t("Terminer et sauver", "Stop and save")
            if job == "record"
            else self.t("Arrêter", "Stop"),
        )
        self.bar["value"] = 0
        self.log(
            f"{self.key} · {self.model}    {job}   "
            + (
                f"{self.device} / {self.params['baud']} {self.params['frame']}"
                if self.key != "J4"
                else "WAV"
            )
        )
        self.message(
            self.t("Ouverture…", "Opening…")
            if job in ("rx", "rom", "record")
            else self.t("En cours…", "Working…")
        )

        def work():
            try:
                self.notify("ok", fn())
            except Exception as err:
                self.notify("err", err)

        threading.Thread(target=work, daemon=True).start()

    def notify(self, k, v):
        self.events.put((k, v))

    def stop(self):
        if self.busy:
            self.cancel.set()
            self.cancel_btn.config(state="disabled")

    def poll(self):
        pending_rx = False
        while not self.events.empty():
            k, v = self.events.get_nowait()
            if k in ("ok", "err"):
                if pending_rx and k == "err":
                    self.preview_rx()
                pending_rx = False
                self.finish(k, v)
            elif k == "status" and getattr(v, "key", "") == "rx_ready" and self.key in c.CASIO:
                self.message(
                    self.t("Écoute active", "Listening")
                    + "   ·   "
                    + c.casio_action(self.model, self.params["baud"], True)
                )
            elif k == "status":
                self.message(v.render(self.lang) if hasattr(v, "render") else str(v))
            elif k == "progress":
                self.bar["value"] = 100 * v[0] / max(1, v[1])
                self.status.set(
                    self.t("Amplification…", "Amplifying…")
                    if self.job.startswith("boost")
                    else f"{v[0] / 1000:.1f} / {v[1] / 1000:.1f} s"
                    if self.job == "play"
                    else f"{v[0]} / {v[1]}   " + self.t("octets", "bytes")
                )
            elif k == "received":
                self.rx = v
                self.rx_pending = bool(v)
                pending_rx = True
            elif k == "armed":
                self.message(
                    self.t(
                        "Écoute active. Taper G100 une fois sur le Sharp.",
                        "Listening. Enter G100 once on the Sharp.",
                    )
                )
            elif k == "block":
                self.bar["value"] = 100 * v["verified_reads"] / v["total_reads"]
                self.status.set(f"ROM   {v['verified_reads']} / {v['total_reads']}")
            elif k == "clock":
                self.status.set(
                    self.t("Enregistrement", "Recording") + f"    {v // 60:02}:{v % 60:02}"
                )
        if pending_rx:
            self.preview_rx()
        self.poll_id = self.after(65, self.poll)

    def finish(self, k, v):
        t = self.t
        self.busy = False
        for w, state in self.controls:
            w.config(state=state)
        self.cancel_btn.config(state="disabled", text=t("Arrêter", "Stop"))
        if k == "err":
            if isinstance(v, (c.gt.Cancelled, c.et.Cancelled)):
                self.message(t("Interrompu", "Stopped"))
            else:
                if self.job == "decode":
                    self.log(self.explain(v))
                    msg = t(
                        "Décodage impossible. Le WAV est conservé. Vérifier le modèle et la qualité du signal.",
                        "Could not decode. WAV kept. Check the model and recording quality.",
                    )
                    self.message(msg)
                    mb.showwarning("Pocket Link", msg, detail=self.explain(v)[:550], parent=self)
                else:
                    self.problem(v)
            return
        self.bar["value"] = 100
        if self.job == "rx":
            self.rx = v
            self.rx_complete = True
            self.rx_pending = bool(v)
            self.preview_rx()
            self.message(
                t("Fin 1A reçue. Enregistrer le fichier.", "EOF 1A received. Save the file.")
                if v
                else t("Réception vide.", "Empty transfer.")
            )
        elif self.job == "agent":
            self.agent = True
            self.message(
                t("Dumper envoyé. Cliquer sur Recevoir la ROM.", "Dumper sent. Click Receive ROM.")
            )
        elif self.job in ("encode", "decode"):
            if self.job == "encode":
                self.wav = self.output_wav
                self.gain_note = ""
            self.tape = v
            self.update_audio()
            self.message(
                t("WAV prêt à lire.", "WAV ready to play.")
                if self.job == "encode"
                else t("Programme décodé. Cliquer sur Extraire.", "Program decoded. Click Extract.")
            )
        elif self.job == "record":
            self.log(str(self.recorded))
            if self.tab == "audio":
                self.wav = self.recorded
                self.tape = None
                self.gain_note = ""
                self.update_audio()
            if (self.auto_gain if self.tab == "audio" else self.ko_gain).get():
                self.run_task(
                    "boost_record", lambda: audio.amplify(self.recorded, self.cancel, self.notify)
                )
            elif self.tab == "audio" and self.auto_decode.get():
                self.decode_tape()
            else:
                self.message(str(self.recorded))
        elif self.job in ("boost", "boost_record"):
            path, db = v
            note = f"+{db:.1f} dB" if db else t("Niveau inchangé", "Level unchanged")
            self.message(note + " · " + path.name)
            if self.tab == "audio":
                self.wav = path
                self.gain_note = note
                self.update_audio()
                if self.job == "boost_record" and self.auto_decode.get():
                    self.decode_tape()
            else:
                self.counter.config(text=note)
        elif self.job == "rom":
            self.message(t("ROM vérifiée  ·  ", "Verified ROM  ·  ") + str(v))
        elif self.job == "send":
            self.message(
                t(
                    "Envoi terminé. Vérifier la réception sur l’appareil.",
                    "Sent. Check reception on the device.",
                )
            )
        else:
            self.message(t("Terminé", "Finished"))

    def destroy(self):
        for callback in (self.poll_id, self.validation):
            if callback:
                self.after_cancel(callback)
        super().destroy()

    def close(self):
        if self.busy:
            self.stop()
            self.message(self.t("Arrêt en cours…", "Stopping…"))
            return
        self.remember()
        if (
            self.rx_pending or any(d["text"] != d["original"] for d in self.drafts.values())
        ) and not mb.askyesno(
            "Pocket Link",
            self.t(
                "Des données ne sont pas enregistrées. Quitter et les perdre ?",
                "Unsaved data will be lost. Quit anyway?",
            ),
        ):
            return
        self.disconnect()
        self.save_conf()
        self.destroy()
