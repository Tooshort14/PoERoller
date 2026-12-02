"""
PoE Map Chaos Roller - GUI version
Install:  pip install pyautogui pyperclip pynput
Run:      python chaos_map_ui.py   (admin terminal recommended)
"""
import json
import os
import queue
import random
import re
import sys
import threading
import time
import webbrowser
import hashlib
import subprocess
import urllib.request
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

import pyautogui
import pyperclip
from pynput import keyboard

pyautogui.FAILSAFE = True   # mouse into a screen corner aborts
pyautogui.PAUSE = 0

APP_VERSION = "1.0.1"
GITHUB_REPO = "Tooshort14/PoERoller"
RELEASES_PAGE = f"https://github.com/{GITHUB_REPO}/releases/latest"
EXE_ASSET = "MapChaosRoller.exe"


def _data_dir():
    """Where settings and logs live. Packaged as an .exe the program runs from a temporary
    folder that is wiped on exit, so files go in %APPDATA% instead. As a plain script they
    stay next to the script, as before."""
    if getattr(sys, "frozen", False):
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
        folder = os.path.join(base, "MapChaosRoller")
        try:
            os.makedirs(folder, exist_ok=True)
            return folder
        except Exception:
            return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DATA_DIR = _data_dir()
CONFIG_FILE = os.path.join(DATA_DIR, "chaos_map_config.json")
DEBUG_FILE = os.path.join(DATA_DIR, "chaos_map_debug.log")
CRASH_FILE = os.path.join(DATA_DIR, "chaos_map_crash.log")

DEFAULTS = {
    "chaos_x": 200, "chaos_y": 300,
    "map_x": 900, "map_y": 500,
    "regex": '"as d.*(9.|\\d..)%" "m rar.*(9.|\\d..)%" "cy:.*(9.|\\d..)%"',
    "max_rolls": 1000,
    "stall_limit": 4,
    "delay_min": 0.12,
    "delay_max": 0.25,
    "start_delay": 5,
    "on_top": True,
    "mode": "single",
    "inv_x1": 1290, "inv_y1": 620,
    "inv_x2": 1807, "inv_y2": 808,
    "inv_cols": 12, "inv_rows": 5,
    "per_map": 60,
    "debug_log": True,
    "use_selection": True,
    "c_alt_x": 200, "c_alt_y": 300, "c_aug_x": 250, "c_aug_y": 300,
    "c_regal_x": 300, "c_regal_y": 300, "c_annul_x": 350, "c_annul_y": 300,
    "c_scour_x": 400, "c_scour_y": 300, "c_exalt_x": 450, "c_exalt_y": 300,
    "c_item_x": 900, "c_item_y": 500,
    "c_max": 500, "c_max_aug": 50, "c_max_regal": 5, "c_max_scour": 5, "c_max_exalt": 5, "c_max_annul": 50, "c_action": "stop", "c_regex": "", "c_final_regex": "",
}

# ---- colors ----
BG = "#14161a"
CARD = "#1c1f26"
FIELD = "#252932"
BORDER = "#2e333d"
TEXT = "#e6e8ec"
MUTED = "#8b919d"
ACCENT = "#c8a45c"     # gold
GREEN = "#5fbf7a"
RED = "#e0605e"
BLUE = "#6aa5e8"

CELL_COLORS = {
    "pending": "#3d5a80", "paused": "#b48ef0", "rolling": ACCENT, "match": GREEN, "off": "#0e1013",
    "gaveup": RED, "empty": "#1c1f26", "skipped": "#5a606c",
}


def normalize_item_text(text):
    """Drop lines the stash search never sees: advanced headers like { Prefix Modifier ... }
    and parenthesised reminder text."""
    keep = []
    for line in text.splitlines():
        t = line.strip()
        if t.startswith("{") or (t.startswith("(") and t.endswith(")")):
            continue
        keep.append(line)
    return "\n".join(keep)


class Term:
    """One quoted search term. A leading ! means the item must NOT match the rest."""

    def __init__(self, raw):
        self.raw = raw
        self.neg = raw.startswith("!")
        self.rx = re.compile(raw[1:] if self.neg else raw, re.IGNORECASE)

    def search(self, text):
        hit = self.rx.search(normalize_item_text(text))
        return (not hit) if self.neg else hit


def parse_terms(regex_text):
    """Stash-style: every quoted term must match. No quotes = one term."""
    quoted = re.findall(r'"([^"]+)"', regex_text)
    raw = quoted if quoted else ([regex_text.strip()] if regex_text.strip() else [])
    return [Term(t) for t in raw], raw


def slot_spacing(inv1, inv2, cols, rows):
    """Pixels between neighbouring slots implied by the First/Last slot picks.
    Inventory cells are square, so across and down should be about equal."""
    sx = (inv2[0] - inv1[0]) / max(cols - 1, 1)
    sy = (inv2[1] - inv1[1]) / max(rows - 1, 1)
    looks_ok = sx > 0 and sy > 0 and max(sx, sy) / min(sx, sy) <= 1.12
    return sx, sy, looks_ok


def item_name(text):
    """Third line of a rare item's copied text is its name, e.g. 'Dread Instigation'."""
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if len(lines) > 2 and lines[1].startswith("Rarity:"):
        return lines[2]
    return ""


# =====================================================================
#  AUTO UPDATER  (reads the public GitHub releases of this project)
# =====================================================================
def parse_version(v):
    nums = re.findall(r"\d+", str(v))
    return tuple(int(n) for n in nums[:4]) or (0,)


def _http_get(url, timeout=10):
    req = urllib.request.Request(url, headers={"User-Agent": "MapChaosRoller-updater",
                                               "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout)


def fetch_latest_release():
    """Returns {version, exe_url, sha_url, notes} for the newest release, or None."""
    with _http_get(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest") as r:
        data = json.loads(r.read().decode("utf-8"))
    assets = {a["name"]: a["browser_download_url"] for a in data.get("assets", [])}
    if EXE_ASSET not in assets:
        return None
    return {"version": str(data.get("tag_name", "")).lstrip("vV"),
            "exe_url": assets[EXE_ASSET],
            "sha_url": assets.get(EXE_ASSET + ".sha256"),
            "notes": data.get("body") or ""}


def download_update(info, dest, progress=None):
    """Download the new exe to dest and verify its SHA-256 when a checksum is published."""
    expected = None
    if info.get("sha_url"):
        with _http_get(info["sha_url"]) as r:
            expected = r.read().decode("utf-8", "replace").split()[0].strip().lower()
    h = hashlib.sha256()
    with _http_get(info["exe_url"], timeout=30) as r, open(dest, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            h.update(chunk)
            done += len(chunk)
            if progress and total:
                progress(done, total)
    if expected and h.hexdigest().lower() != expected:
        os.remove(dest)
        raise RuntimeError("The download did not match its checksum, so it was discarded.")
    if os.path.getsize(dest) < 1_000_000:
        os.remove(dest)
        raise RuntimeError("The downloaded file is too small to be the program.")


def launch_swap(new_exe, old_exe):
    """Start a helper that waits for this program to exit, replaces the exe, and relaunches."""
    bat = os.path.join(os.path.dirname(new_exe), "MapChaosRoller_update.bat")
    with open(bat, "w", encoding="utf-8") as f:
        f.write(f'''@echo off
set /a n=0
:retry
ping 127.0.0.1 -n 2 >nul
move /Y "{new_exe}" "{old_exe}" >nul 2>&1
if errorlevel 1 (
  set /a n+=1
  if %n% lss 30 goto retry
  exit /b 1
)
start "" "{old_exe}"
del "%~f0"
''')
    env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
    flags = 0x08000000 | 0x00000008   # CREATE_NO_WINDOW | DETACHED_PROCESS
    subprocess.Popen(["cmd", "/c", bat], env=env, creationflags=flags, close_fds=True)


# =====================================================================
#  CRAFTING TAB  (alteration spam, then an optional follow-up orb)
# =====================================================================
CRAFT_ACTIONS = (
    ("stop", "Stop here (leave the item as it is)"),
    ("augment", "Use an Augmentation orb, then check"),
    ("regal", "Use a Regal orb, then stop"),
    ("regal_exalt", "Use a Regal orb, then an Exalted orb, then stop"),
    ("annul", "Use an Annulment orb, then check"),
    ("annul_to", "Annul only to this regex (Annul until the final regex matches)"),
    ("scour", "Use a Scouring orb, then stop"),
)
CRAFT_ORB_LABEL = {"alt": "Alteration", "augment": "Augmentation", "regal": "Regal",
                   "annul": "Annulment", "scour": "Scouring", "exalt": "Exalted"}


class CraftTab(ttk.Frame):
    """Spams Alteration orbs on one magic item until the target regex matches. Then it either
    stops or applies one follow-up orb (Augmentation, Regal or Annulment).

    With Augmentation or Annulment you can add a *final regex*. If the item matches it after
    the follow-up the run succeeds, otherwise it goes back to spamming Alterations. A Regal
    makes the item rare, so it always ends the run."""

    def __init__(self, parent, app):
        super().__init__(parent, style="Card.TFrame")
        self.app = app
        self.vars = app.vars
        self.worker = None
        self.pause_btn_state = False
        self.counts = {"alt": 0, "augment": 0, "regal": 0, "annul": 0, "scour": 0, "exalt": 0}
        self._build()

    # ---------- UI ----------
    def _build(self):
        app = self.app
        self.configure(style="TFrame")
        root = tk.Frame(self, bg=BG)
        root.pack(fill="both", expand=True, padx=18, pady=14)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        left = tk.Frame(root, bg=BG)
        left.grid(row=0, column=0, sticky="ns", padx=(0, 14))
        right = tk.Frame(root, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)

        # positions
        c1, f1 = app._card(left, "SCREEN POSITIONS")
        c1.pack(fill="x", pady=(0, 12))
        ttk.Label(f1, text="Max", style="Muted.TLabel").grid(row=0, column=6, padx=(10, 0), sticky="e")
        rows = (("Alteration orb", "c_alt", "c_max"), ("Augmentation orb", "c_aug", "c_max_aug"),
                ("Regal orb", "c_regal", "c_max_regal"), ("Scouring orb", "c_scour", "c_max_scour"),
                ("Exalted orb", "c_exalt", "c_max_exalt"), ("Annulment orb", "c_annul", "c_max_annul"),
                ("Item", "c_item", None))
        for i, (label, key, mx) in enumerate(rows, start=1):
            self._pos_row(f1, i, label, key + "_x", key + "_y")
            if mx:
                ttk.Spinbox(f1, textvariable=self.vars[mx], from_=1, to=100000, increment=5,
                            width=6).grid(row=i, column=6, padx=(10, 0))
        self.pos_hint = ttk.Label(
            f1, style="Muted.TLabel", wraplength=250, justify="left",
            text="Click Pick, then hover the target in-game. Only the orbs you use need to be set. Max = the most of that orb one run may use.")
        self.pos_hint.grid(row=8, column=0, columnspan=7, sticky="w", pady=(8, 0))

        # settings
        c2, f2 = app._card(left, "SETTINGS")
        c2.pack(fill="x", pady=(0, 12))
        ttk.Label(f2, style="Muted.TLabel", wraplength=250, justify="left",
                  text="Delays, stall limit and countdown are shared with the Map Chaos tab."
                  ).grid(row=1, column=0, columnspan=6, sticky="w", pady=(6, 0))

        # controls
        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        self.start_btn = ttk.Button(ctl, text="▶  Start (F9)", style="Start.TButton", command=self.start)
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.pause_btn = ttk.Button(ctl, text="Pause (F10)", style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.stop_btn = ttk.Button(ctl, text="■  Stop (F8)", style="Stop.TButton",
                                   command=app.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True)
        ttk.Button(left, text="Test read", command=self.test_read).pack(fill="x", pady=(8, 0))

        # target
        c3, f3 = app._card(right, "TARGET  (every quoted term must match)")
        c3.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        f3.columnconfigure(0, weight=1)
        ttk.Label(f3, text="Spam Alterations until the item matches:").grid(
            row=1, column=0, sticky="w")
        ttk.Entry(f3, textvariable=self.vars["c_regex"], font=("Consolas", 10)).grid(
            row=2, column=0, sticky="ew", pady=(4, 8))
        ttk.Label(f3, text="Then:").grid(row=3, column=0, sticky="w")
        for i, (val, text) in enumerate(CRAFT_ACTIONS):
            ttk.Radiobutton(f3, text=text, value=val, variable=self.vars["c_action"],
                            command=self._sync_final).grid(row=4 + i, column=0, sticky="w", pady=1)
        self.final_lbl = ttk.Label(f3, text="Final regex (optional). After the follow-up, the item "
                                   "must match this or the run goes back to Alterations:",
                                   style="Muted.TLabel", wraplength=560, justify="left")
        self.final_lbl.grid(row=8, column=0, sticky="w", pady=(10, 0))
        self.final_entry = ttk.Entry(f3, textvariable=self.vars["c_final_regex"],
                                     font=("Consolas", 10))
        self.final_entry.grid(row=9, column=0, sticky="ew", pady=(4, 0))
        self.regex_status = ttk.Label(f3, text="", style="Muted.TLabel")
        self.regex_status.grid(row=10, column=0, sticky="w", pady=(8, 0))
        for k in ("c_regex", "c_final_regex"):
            self.vars[k].trace_add("write", lambda *a: self._check())
        self._sync_final()
        self._check()

        # status
        c4, f4 = app._card(right, "LIVE STATUS")
        c4.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for i in range(6):
            f4.columnconfigure(i, weight=1)
        self.status_lbl = tk.Label(f4, text="IDLE", bg=CARD, fg=MUTED,
                                   font=("Segoe UI Semibold", 20), anchor="w")
        self.status_lbl.grid(row=1, column=0, columnspan=6, sticky="w")
        self.detail_lbl = ttk.Label(f4, text="Ready.", style="Muted.TLabel", wraplength=560)
        self.detail_lbl.grid(row=2, column=0, columnspan=6, sticky="w", pady=(0, 8))
        self.stat = {}
        for i, (k, label) in enumerate((("alt", "Alterations"), ("augment", "Augments"),
                                        ("regal", "Regals"), ("annul", "Annuls"),
                                        ("scour", "Scours"), ("exalt", "Exalts"))):
            self.stat[k] = app._stat(f4, 3, i, label)

        # item + log
        c5, f5 = app._card(right, "LAST ITEM  /  LOG")
        c5.grid(row=3, column=0, sticky="nsew")
        f5.columnconfigure(0, weight=1)
        f5.columnconfigure(1, weight=1)
        f5.rowconfigure(1, weight=1)
        self.item_box = app._textbox(f5, 1, 0)
        self.log_box = app._textbox(f5, 1, 1)
        for tag, col in (("muted", MUTED), ("green", GREEN), ("red", RED),
                         ("gold", ACCENT), ("blue", BLUE)):
            self.log_box.tag_config(tag, foreground=col)

    def _pos_row(self, parent, row, label, xk, yk):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Label(parent, text="X", style="Muted.TLabel").grid(row=row, column=1, padx=(10, 2))
        ttk.Entry(parent, textvariable=self.vars[xk], width=6).grid(row=row, column=2)
        ttk.Label(parent, text="Y", style="Muted.TLabel").grid(row=row, column=3, padx=(8, 2))
        ttk.Entry(parent, textvariable=self.vars[yk], width=6).grid(row=row, column=4)
        ttk.Button(parent, text="Pick", width=6,
                   command=lambda: self._pick(label, xk, yk)).grid(row=row, column=5, padx=(10, 0))

    def _pick(self, label, xk, yk, n=3):
        if n > 0:
            self.pos_hint.config(text=f"Hover the {label.lower()} in-game... capturing in {n}",
                                 foreground=ACCENT)
            self.after(1000, lambda: self._pick(label, xk, yk, n - 1))
        else:
            x, y = pyautogui.position()
            self.vars[xk].set(x)
            self.vars[yk].set(y)
            self.pos_hint.config(text=f"{label} set to ({x}, {y}).", foreground=GREEN)

    def _sync_final(self):
        state = "normal" if self.vars["c_action"].get() in ("augment", "annul", "annul_to") else "disabled"
        self.final_entry.config(state=state)

    def _check(self):
        try:
            _, raw = parse_terms(self.vars["c_regex"].get())
            if not raw:
                self.regex_status.config(text="No target regex entered", foreground=RED)
                return False
            parse_terms(self.vars["c_final_regex"].get())
            self.regex_status.config(text=f"{len(raw)} target term(s) parsed, valid",
                                     foreground=GREEN)
            return True
        except re.error as e:
            self.regex_status.config(text=f"Invalid regex: {e}", foreground=RED)
            return False

    # ---------- helpers ----------
    def _log(self, msg, color=TEXT):
        tag = {MUTED: "muted", GREEN: "green", RED: "red", ACCENT: "gold", BLUE: "blue"}.get(color)
        self.log_box.config(state="normal")
        self.log_box.insert("end", time.strftime("%H:%M:%S ") + msg + "\n", tag)
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def _set_item(self, text):
        self.item_box.config(state="normal")
        self.item_box.delete("1.0", "end")
        self.item_box.insert("1.0", text)
        self.item_box.config(state="disabled")

    def _set_status(self, label, color, detail=""):
        self.status_lbl.config(text=label, fg=color)
        self.detail_lbl.config(text=detail)

    def _show_counts(self, counts):
        for k, v in counts.items():
            self.stat[k].config(text=str(v))

    def _pos(self, key):
        return (int(self.vars[key + "_x"].get()), int(self.vars[key + "_y"].get()))

    def busy(self):
        return bool(self.worker and self.worker.is_alive())

    # ---------- test ----------
    def test_read(self):
        if not self._check():
            return
        if self.busy():
            return
        terms, raw = parse_terms(self.vars["c_regex"].get())
        item = self._pos("c_item")
        self._log("Test read in 3 seconds. Click into the game window...", BLUE)

        def work():
            for _ in range(3):
                time.sleep(1)
            pyperclip.copy("")
            pyautogui.moveTo(item[0], item[1], duration=0.1)
            time.sleep(0.3)
            pyautogui.hotkey("ctrl", "c")
            time.sleep(0.4)
            self.app.q.put(("craft", "testread", pyperclip.paste(), terms, raw))
        threading.Thread(target=work, daemon=True).start()

    # ---------- run control ----------
    def start(self):
        app = self.app
        if self.busy() or (app.worker and app.worker.is_alive()):
            return
        if not self._check():
            return
        try:
            cfg = {
                "item": self._pos("c_item"),
                "orbs": {"alt": self._pos("c_alt"), "augment": self._pos("c_aug"),
                         "regal": self._pos("c_regal"), "annul": self._pos("c_annul"),
                         "scour": self._pos("c_scour"), "exalt": self._pos("c_exalt")},
                "max_alt": int(self.vars["c_max"].get()),
                "max": {"alt": int(self.vars["c_max"].get()), "augment": int(self.vars["c_max_aug"].get()),
                        "regal": int(self.vars["c_max_regal"].get()),
                        "scour": int(self.vars["c_max_scour"].get()),
                        "exalt": int(self.vars["c_max_exalt"].get()),
                        "annul": int(self.vars["c_max_annul"].get())},
                "action": self.vars["c_action"].get(),
                "stall": int(self.vars["stall_limit"].get()),
                "dmin": float(self.vars["delay_min"].get()),
                "dmax": float(self.vars["delay_max"].get()),
                "countdown": int(self.vars["start_delay"].get()),
            }
        except (tk.TclError, ValueError):
            messagebox.showerror("Settings", "One of the numeric settings is invalid.")
            return
        terms, _ = parse_terms(self.vars["c_regex"].get())
        final, _ = parse_terms(self.vars["c_final_regex"].get())
        if cfg["action"] not in ("augment", "annul", "annul_to"):
            final = []
        if cfg["action"] == "annul_to" and not final:
            messagebox.showinfo("Annul only to this regex",
                                "Enter the final regex the item should end up matching.")
            return
        app.stop_event.clear()
        app.pause_event.clear()
        app.run_active = False
        self.counts = {"alt": 0, "augment": 0, "regal": 0, "annul": 0, "scour": 0, "exalt": 0}
        self._show_counts(self.counts)
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.pause_btn.config(state="normal", text="Pause (F10)")
        self._log(f"Starting: Alterations until the target matches, then "
                  f"{dict(CRAFT_ACTIONS)[cfg['action']].lower()}.", BLUE)
        self.worker = threading.Thread(target=self._run, args=(terms, final, cfg), daemon=True)
        self.worker.start()

    def toggle_pause(self):
        if not self.busy():
            return
        ev = self.app.pause_event
        if ev.is_set():
            ev.clear()
            self.pause_btn.config(text="Pause (F10)")
        else:
            ev.set()
            self.pause_btn.config(text="Resume (F10)")

    def handle(self, msg):
        kind = msg[0]
        if kind == "status":
            self._set_status(msg[1], msg[2], msg[3])
        elif kind == "counts":
            self.counts = msg[1]
            self._show_counts(msg[1])
        elif kind == "item":
            self._set_item(msg[1])
        elif kind == "log":
            self._log(msg[1], msg[2])
        elif kind == "testread":
            _, text, terms, raw = msg
            if not text.strip():
                self._log("Nothing copied. Is the game focused and the item under the Item position?", RED)
                return
            self._set_item(text)
            results = [bool(t.search(text)) for t in terms]
            for r, ok in zip(raw, results):
                self._log(f"  {'PASS' if ok else 'FAIL'}  {r}", GREEN if ok else RED)
            self._log("=> MATCH" if all(results) else "=> no match",
                      ACCENT if all(results) else MUTED)
        elif kind == "done":
            self._set_status(msg[2], msg[3], msg[1])
            self._log(msg[1], msg[3])
            self.start_btn.config(state="normal")
            self.stop_btn.config(state="disabled")
            self.pause_btn.config(state="disabled", text="Pause (F10)")
            self.app.pause_event.clear()

    # ---------- worker ----------
    def _run(self, terms, final, cfg):
        app, q = self.app, self.app.q
        dmin, dmax = cfg["dmin"], cfg["dmax"]
        counts = self.counts
        item = cfg["item"]

        def put(*m):
            q.put(("craft",) + m)

        def wait():
            app._sleep(random.uniform(dmin, dmax))

        def move(pos):
            pyautogui.moveTo(pos[0] + random.randint(-3, 3), pos[1] + random.randint(-3, 3),
                             duration=random.uniform(0.05, 0.12))

        def read():
            pyperclip.copy("")
            move(item)
            app._sleep(max(0.1, random.uniform(dmin, dmax)))
            pyautogui.hotkey("ctrl", "c")
            text = ""
            end = time.time() + 0.6
            while time.time() < end and not app.stop_event.is_set():
                app._sleep(0.03)
                text = pyperclip.paste()
                if text:
                    break
            return text

        class LimitHit(Exception):
            pass

        def use(orb):
            if counts[orb] >= cfg["max"][orb]:
                raise LimitHit(orb)
            move(cfg["orbs"][orb]); wait()
            pyautogui.click(button="right"); wait()
            move(item); wait()
            pyautogui.click(button="left"); wait()
            counts[orb] += 1
            put("counts", dict(counts))

        def paused():
            if not app.pause_event.is_set():
                return
            put("status", "PAUSED", ACCENT, "Paused. Press F10 or Resume to continue.")
            while app.pause_event.is_set() and not app.stop_event.is_set():
                time.sleep(0.05)

        def match_all(ts, text):
            return all(t.search(text) for t in ts)

        def finish(label, color, detail):
            put("done", detail, label, color)

        try:
            for s in range(cfg["countdown"], 0, -1):
                if app.stop_event.is_set():
                    finish("STOPPED", MUTED, "Stopped before start.")
                    return
                put("status", "STARTING", ACCENT, f"Click into the game window... {s}")
                app._sleep(1)
            if app.pause_event.is_set():
                paused()
            last, stalls = None, 0
            while True:
                paused()
                if app.stop_event.is_set():
                    finish("STOPPED", MUTED, "Stopped.")
                    return
                text = read()
                if not text:
                    finish("EMPTY", RED, "Clipboard empty. Is the game focused and the item "
                                         "under the Item position?")
                    return
                put("item", text)
                if "Rarity: Magic" not in text:
                    rarity = next((l.split(":", 1)[1].strip() for l in text.splitlines()
                                   if l.startswith("Rarity:")), "unknown")
                    finish("WRONG ITEM", RED,
                           f"The item is {rarity}, not Magic. Alterations only work on magic items.")
                    return

                if match_all(terms, text):
                    put("log", "Target matched.", GREEN)
                    act = cfg["action"]
                    if act == "stop":
                        finish("MATCH", GREEN, f"Target hit after {counts['alt']} Alterations.")
                        return
                    if act in ("regal", "regal_exalt", "scour"):
                        orb = "scour" if act == "scour" else "regal"
                        put("status", CRAFT_ORB_LABEL[orb].upper(), ACCENT,
                            f"Target hit. Using a {CRAFT_ORB_LABEL[orb]} orb.")
                        use(orb)
                        if act == "regal_exalt":
                            use("exalt")
                        after = read()
                        if after:
                            put("item", after)
                        finish("DONE", GREEN,
                               f"Target hit after {counts['alt']} Alterations. "
                               f"{CRAFT_ORB_LABEL[orb]} orb"
                               f"{' and Exalted orb' if act == 'regal_exalt' else ''} used.")
                        return
                    if act == "annul_to":
                        # Annul until the final regex matches. A magic item has at most two
                        # mods, so two annuls is the most that can ever help.
                        done_ok, lost = False, False
                        for _ in range(2):
                            paused()
                            if app.stop_event.is_set():
                                finish("STOPPED", MUTED, "Stopped.")
                                return
                            put("status", "ANNULLING", ACCENT,
                                "Target hit. Annulling until the final regex matches.")
                            use("annul")
                            after = read()
                            if not after:
                                finish("EMPTY", RED, "Clipboard empty after the Annulment orb.")
                                return
                            put("item", after)
                            if match_all(final, after):
                                done_ok = True
                                break
                            if not match_all(terms, after):
                                lost = True
                                break
                        if done_ok:
                            finish("MATCH", GREEN,
                                   f"Done after {counts['alt']} Alterations and "
                                   f"{counts['annul']} Annulment orbs.")
                            return
                        put("log", "Annulled the wanted mod away. Back to Alterations."
                            if lost else "Final regex still not matched. Back to Alterations.",
                            MUTED)
                        text, last, stalls = after, None, 0
                        if "Rarity: Magic" not in after:
                            finish("ENDED", RED, "The item is no longer magic.")
                            return
                    else:
                        put("status", CRAFT_ORB_LABEL[act].upper(), ACCENT,
                            f"Target hit. Using an {CRAFT_ORB_LABEL[act]} orb.")
                        use(act)
                        after = read()
                        if not after:
                            finish("EMPTY", RED, "Clipboard empty after the follow-up orb.")
                            return
                        put("item", after)
                        if after == text:
                            put("log", f"The {CRAFT_ORB_LABEL[act]} orb changed nothing "
                                       f"(no open affix, or the click missed).", ACCENT)
                        if final and not match_all(final, after):
                            put("log", "Final regex not matched. Back to Alterations.", MUTED)
                            text = after
                            last, stalls = None, 0
                            if "Rarity: Magic" not in after:
                                finish("ENDED", RED, "The item is no longer magic.")
                                return
                            if match_all(terms, after) and act == "augment":
                                # already carries the target and cannot take more: reroll it
                                pass
                            # fall through to the Alteration below
                        else:
                            finish("MATCH", GREEN,
                                   f"Done after {counts['alt']} Alterations and 1 "
                                   f"{CRAFT_ORB_LABEL[act]} orb.")
                            return

                if counts["alt"] >= cfg["max_alt"]:
                    finish("LIMIT", ACCENT, f"Reached the {cfg['max_alt']} Alteration limit.")
                    return
                stalls = stalls + 1 if text == last else 0
                last = text
                if stalls >= cfg["stall"]:
                    finish("STALLED", RED, "Item not changing. Out of Alteration orbs or "
                                           "clicks missing. Check your cursor.")
                    return
                put("status", "ALTERING", GREEN,
                    f"Alterations used {counts['alt']} of {cfg['max_alt']}")
                use("alt")
        except LimitHit as e:
            o = str(e)
            finish("LIMIT", ACCENT, f"Reached the max of {cfg['max'][o]} "
                                    f"{CRAFT_ORB_LABEL[o]} orbs.")
        except pyautogui.FailSafeException:
            finish("ABORTED", RED, "Emergency abort (mouse hit screen corner).")
        except Exception as e:
            finish("ERROR", RED, f"Error: {e}")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"PoE Map Chaos Roller {APP_VERSION}")
        self.configure(bg=BG)
        self.geometry("1000x940")
        self.minsize(940, 860)

        self.q = queue.Queue()
        self.stop_event = threading.Event()
        self.pause_event = threading.Event()   # set = paused
        self.builder = None
        self.run_active = False
        self.pause_started = None
        self.paused_total = 0.0
        self.worker = None
        self.rolls = 0
        self.started_at = None

        self.vars = {}
        self._first_run = not os.path.exists(CONFIG_FILE)
        self._build_style()
        self._load_config()
        self._build_ui()
        self.attributes("-topmost", self.vars["on_top"].get())

        # global F8 stop
        self.hotkeys = keyboard.Listener(on_press=self._on_key)
        self.hotkeys.daemon = True
        self.hotkeys.start()

        self.after(100, self._poll)
        self.after(2500, lambda: threading.Thread(target=self._check_update, daemon=True).start())
        if self._first_run:
            self.after(700, self._show_welcome)
        self.protocol("WM_DELETE_WINDOW", self._close)

    # ---------- style ----------
    def _build_style(self):
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=TEXT, fieldbackground=FIELD,
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                    font=("Segoe UI", 10))
        s.configure("Card.TFrame", background=CARD)
        s.configure("TFrame", background=BG)
        s.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(12, 8, 0, 0))
        s.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(14, 7),
                    font=("Segoe UI Semibold", 10), borderwidth=0)
        s.map("TNotebook.Tab", background=[("selected", FIELD)], foreground=[("selected", ACCENT)])
        s.configure("TLabel", background=CARD, foreground=TEXT)
        s.configure("Muted.TLabel", background=CARD, foreground=MUTED, font=("Segoe UI", 9))
        s.configure("Title.TLabel", background=CARD, foreground=ACCENT,
                    font=("Segoe UI Semibold", 11))
        s.configure("Head.TLabel", background=BG, foreground=TEXT,
                    font=("Segoe UI Semibold", 16))
        s.configure("Sub.TLabel", background=BG, foreground=MUTED)
        s.configure("TEntry", fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT, padding=5)
        s.configure("TSpinbox", fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT,
                    arrowcolor=MUTED, padding=4)
        s.configure("TCheckbutton", background=CARD, foreground=TEXT)
        s.map("TCheckbutton", background=[("active", CARD)])
        s.configure("TRadiobutton", background=CARD, foreground=TEXT)
        s.map("TRadiobutton", background=[("active", CARD)])
        s.configure("TButton", background=FIELD, foreground=TEXT, padding=(10, 6),
                    borderwidth=0, focusthickness=0)
        s.map("TButton", background=[("active", BORDER), ("disabled", CARD)],
              foreground=[("disabled", MUTED)])
        s.configure("Start.TButton", background=GREEN, foreground="#0c1a10",
                    font=("Segoe UI Semibold", 10), padding=(8, 9))
        s.map("Start.TButton", background=[("active", "#78d193"), ("disabled", BORDER)],
              foreground=[("disabled", MUTED)])
        s.configure("Stop.TButton", background=RED, foreground="#240a0a",
                    font=("Segoe UI Semibold", 10), padding=(8, 9))
        s.map("Stop.TButton", background=[("active", "#ea7977"), ("disabled", BORDER)],
              foreground=[("disabled", MUTED)])
        s.configure("Pause.TButton", background=ACCENT, foreground="#221a08",
                    font=("Segoe UI Semibold", 10), padding=(8, 9))
        s.map("Pause.TButton", background=[("active", "#dcbc78"), ("disabled", BORDER)],
              foreground=[("disabled", MUTED)])
        s.configure("TCombobox", fieldbackground=FIELD, background=FIELD, foreground=TEXT,
                    arrowcolor=MUTED, bordercolor=BORDER, padding=5)
        s.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)],
              selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", TEXT)])
        self.option_add("*TCombobox*Listbox.background", FIELD)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", "#14161a")
        s.configure("Treeview", background=FIELD, fieldbackground=FIELD, foreground=TEXT,
                    bordercolor=BORDER, rowheight=24, borderwidth=0)
        s.map("Treeview", background=[("selected", "#3d5a80")], foreground=[("selected", TEXT)])
        s.configure("Treeview.Heading", background=CARD, foreground=ACCENT, relief="flat",
                    font=("Segoe UI Semibold", 10))
        s.map("Treeview.Heading", background=[("active", BORDER)])
        s.configure("Vertical.TScrollbar", background=FIELD, troughcolor=CARD, arrowcolor=MUTED,
                    bordercolor=CARD)
        s.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=FIELD,
                    bordercolor=CARD, lightcolor=ACCENT, darkcolor=ACCENT)

    # ---------- config ----------
    def _load_config(self):
        data = dict(DEFAULTS)
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data.update(json.load(f))
        except Exception:
            pass
        data.pop("selected_slots", None)   # old format, discarded
        self.builder_state = data.pop("builder_state", {})
        self.custom_mods = data.pop("builder_custom_mods", [])
        self.imported_affixes = data.pop("builder_imported", [])
        if not isinstance(self.imported_affixes, list):
            self.imported_affixes = []
        if not isinstance(self.custom_mods, list):
            self.custom_mods = []
        raw_presets = data.pop("regex_presets", None)
        self._preset_sel = data.pop("regex_preset_selected", "") or ""
        try:
            self.presets = [(str(n), str(rx)) for n, rx in (raw_presets or [])]
        except Exception:
            self.presets = []
        if raw_presets is None:
            # first run with presets: keep the regex you already had as the first entry
            self.presets = [("Current regex", str(data.get("regex", DEFAULTS["regex"])))]
            self._preset_sel = "Current regex"
        if self._preset_sel not in [n for n, _ in self.presets]:
            self._preset_sel = ""
        self._sel_init = data.pop("selected_slots_v2", None)
        for k, v in data.items():
            if isinstance(v, bool):
                self.vars[k] = tk.BooleanVar(value=v)
            elif isinstance(v, int):
                self.vars[k] = tk.IntVar(value=v)
            elif isinstance(v, float):
                self.vars[k] = tk.DoubleVar(value=v)
            else:
                self.vars[k] = tk.StringVar(value=v)

    def _save_config(self, quiet=False):
        try:
            data = {k: v.get() for k, v in self.vars.items()}
            data["regex"] = self.regex_text.get("1.0", "end").strip()
            data["selected_slots_v2"] = [list(x) for x in sorted(self.selected)]
            data["regex_presets"] = [[n, rx] for n, rx in self.presets]
            data["builder_state"] = self.builder_state
            data["builder_custom_mods"] = self.custom_mods
            data["builder_imported"] = self.imported_affixes
            data["regex_preset_selected"] = self.preset_var.get()
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            if not quiet:
                self._log("Settings saved.", MUTED)
        except Exception as e:
            self._log(f"Could not save settings: {e}", RED)

    # ---------- UI ----------
    def _card(self, parent, title):
        outer = tk.Frame(parent, bg=BORDER)
        inner = ttk.Frame(outer, style="Card.TFrame", padding=14)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        ttk.Label(inner, text=title, style="Title.TLabel").grid(
            row=0, column=0, columnspan=6, sticky="w", pady=(0, 10))
        return outer, inner

    def _build_ui(self):
        self.tabs = ttk.Notebook(self)
        self.tabs.pack(fill="both", expand=True)
        map_tab = tk.Frame(self.tabs, bg=BG)
        self.tabs.add(map_tab, text="  Map chaos  ")
        self.craft = CraftTab(self.tabs, self)
        self.tabs.add(self.craft, text="  Alteration crafting  ")
        root = tk.Frame(map_tab, bg=BG)
        root.pack(fill="both", expand=True, padx=18, pady=16)
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)

        # header
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        ttk.Label(head, text="Map Chaos Roller", style="Head.TLabel").pack(anchor="w")
        ttk.Label(head, text="Rolls a rare map with chaos orbs until it matches your regex.  "
                             "F9 = start   |   F8 = stop   |   mouse to screen corner = abort",
                  style="Sub.TLabel").pack(anchor="w")

        self.update_bar = tk.Frame(head, bg=CARD, highlightthickness=1, highlightbackground=ACCENT)
        self.update_label = tk.Label(self.update_bar, bg=CARD, fg=TEXT, anchor="w", padx=10, pady=6)
        self.update_label.pack(side="left", fill="x", expand=True)
        self.update_btn = ttk.Button(self.update_bar, text="Update now", command=self._do_update)
        self.update_btn.pack(side="right", padx=(6, 8), pady=4)
        ttk.Button(self.update_bar, text="Later", command=self.update_bar.pack_forget
                   ).pack(side="right", pady=4)
        self.update_info = None

        # left column
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))

        # mode
        c0, f0 = self._card(left, "MODE")
        c0.pack(fill="x", pady=(0, 12))
        ttk.Radiobutton(f0, text="Single map", value="single",
                        variable=self.vars["mode"]).grid(row=1, column=0, sticky="w", padx=(0, 16))
        ttk.Radiobutton(f0, text="Whole inventory", value="inventory",
                        variable=self.vars["mode"]).grid(row=1, column=1, sticky="w")

        # positions
        c1, f1 = self._card(left, "SCREEN POSITIONS")
        c1.pack(fill="x", pady=(0, 12))
        self._pos_row(f1, 1, "Chaos orb", "chaos_x", "chaos_y")
        self._pos_row(f1, 2, "Map (single)", "map_x", "map_y")
        self._pos_row(f1, 3, "First slot", "inv_x1", "inv_y1")
        self._pos_row(f1, 4, "Last slot", "inv_x2", "inv_y2")
        self.pos_hint = ttk.Label(
            f1, style="Muted.TLabel", wraplength=250, justify="left",
            text="Click Pick, then hover the target in-game. First/last slot are the centers "
                 "of the top-left and bottom-right inventory cells.")
        self.pos_hint.grid(row=5, column=0, columnspan=6, sticky="w", pady=(8, 0))

        # settings
        c2, f2 = self._card(left, "SETTINGS")
        c2.pack(fill="x", pady=(0, 12))
        self._spin_row(f2, 1, "Rolls per activation", "max_rolls", 1, 100000, 10)
        presets = ttk.Frame(f2, style="Card.TFrame")
        presets.grid(row=2, column=0, columnspan=5, sticky="e", pady=(2, 6))
        for n in (10, 50, 100, 500, 1000):
            ttk.Button(presets, text=str(n), width=4,
                       command=lambda n=n: self.vars["max_rolls"].set(n)
                       ).pack(side="left", padx=(4, 0))
        self._spin_row(f2, 3, "Stall limit", "stall_limit", 2, 20, 1)
        self._spin_row(f2, 4, "Delay min (s)", "delay_min", 0.03, 2.0, 0.01)
        self._spin_row(f2, 5, "Delay max (s)", "delay_max", 0.05, 3.0, 0.01)
        self._spin_row(f2, 6, "Start countdown (s)", "start_delay", 1, 30, 1)
        self._spin_row(f2, 7, "Max chaos per map", "per_map", 1, 1000, 5)
        ttk.Checkbutton(f2, text="Keep window on top", variable=self.vars["on_top"],
                        command=lambda: self.attributes("-topmost", self.vars["on_top"].get())
                        ).grid(row=8, column=0, columnspan=3, sticky="w", pady=(8, 0))
        ttk.Checkbutton(f2, text="Write debug log file", variable=self.vars["debug_log"]
                        ).grid(row=9, column=0, columnspan=5, sticky="w", pady=(4, 0))

        # controls
        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        self.start_btn = ttk.Button(ctl, text="▶  Start (F9)", style="Start.TButton", command=self.start)
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.pause_btn = ttk.Button(ctl, text="Pause (F10)", style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.stop_btn = ttk.Button(ctl, text="■  Stop (F8)", style="Stop.TButton",
                                   command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True)
        diag = tk.Frame(left, bg=BG)
        diag.pack(fill="x", pady=(8, 0))
        ttk.Button(diag, text="Test positions", command=self.test_positions).pack(
            side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(diag, text="Test read", command=self.test_read).pack(
            side="left", fill="x", expand=True)
        diag2 = tk.Frame(left, bg=BG)
        diag2.pack(fill="x", pady=(6, 0))
        self.reset_btn = ttk.Button(diag2, text="Reset", command=self.reset_inventory)
        self.reset_btn.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ttk.Button(diag2, text="Copy log", command=self.copy_log).pack(
            side="left", fill="x", expand=True)

        # right column
        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)

        # regex
        c3, f3 = self._card(right, "REGEX  (every quoted term must match)")
        c3.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        f3.columnconfigure(0, weight=1)
        self.preset_var = tk.StringVar(value=self._preset_sel)
        prow = ttk.Frame(f3, style="Card.TFrame")
        prow.grid(row=1, column=0, columnspan=6, sticky="ew", pady=(0, 8))
        prow.columnconfigure(1, weight=1)
        ttk.Label(prow, text="Saved regex", style="Muted.TLabel").grid(row=0, column=0, padx=(0, 8))
        self.preset_box = ttk.Combobox(prow, textvariable=self.preset_var, state="readonly",
                                       values=[n for n, _ in self.presets])
        self.preset_box.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        self.preset_box.bind("<<ComboboxSelected>>", self._on_preset_chosen)
        ttk.Button(prow, text="Save", width=6, command=self._save_preset).grid(row=0, column=2, padx=(0, 4))
        ttk.Button(prow, text="Save as...", width=9, command=self._save_preset_as).grid(row=0, column=3, padx=(0, 4))
        ttk.Button(prow, text="Rename", width=8, command=self._rename_preset).grid(row=0, column=4, padx=(0, 4))
        ttk.Button(prow, text="Delete", width=7, command=self._delete_preset).grid(row=0, column=5)
        self.regex_text = tk.Text(f3, height=3, wrap="word", bg=FIELD, fg=TEXT,
                                  insertbackground=TEXT, relief="flat", padx=8, pady=6,
                                  font=("Consolas", 10), highlightthickness=1,
                                  highlightbackground=BORDER, highlightcolor=ACCENT)
        self.regex_text.grid(row=2, column=0, columnspan=6, sticky="ew")
        self.regex_text.insert("1.0", self.vars["regex"].get())
        self.regex_text.bind("<KeyRelease>", lambda e: self._check_regex())
        self.regex_status = ttk.Label(f3, text="", style="Muted.TLabel")
        self.regex_status.grid(row=3, column=0, sticky="w", pady=(8, 0))
        ttk.Button(f3, text="Regex builder...", command=self.open_builder).grid(
            row=3, column=3, sticky="e", pady=(8, 0), padx=(0, 6))
        ttk.Button(f3, text="Test on clipboard", command=self.test_clipboard).grid(
            row=3, column=4, sticky="e", pady=(8, 0), padx=(0, 6))
        ttk.Button(f3, text="Save settings", command=self._save_config).grid(
            row=3, column=5, sticky="e", pady=(8, 0))
        self._check_regex()

        # live status
        c4, f4 = self._card(right, "LIVE STATUS")
        c4.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for i in range(3):
            f4.columnconfigure(i, weight=1)
        self.status_lbl = tk.Label(f4, text="IDLE", bg=CARD, fg=MUTED,
                                   font=("Segoe UI Semibold", 20), anchor="w")
        self.status_lbl.grid(row=1, column=0, columnspan=3, sticky="w")
        self.detail_lbl = ttk.Label(f4, text="Ready.", style="Muted.TLabel")
        self.detail_lbl.grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 8))
        self.stat_rolls = self._stat(f4, 3, 0, "Chaos used")
        self.stat_rate = self._stat(f4, 3, 1, "Rolls / min")
        self.stat_time = self._stat(f4, 3, 2, "Elapsed")
        self.progress = ttk.Progressbar(f4, mode="determinate", maximum=100)
        self.progress.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(10, 0))

        # inventory grid
        c4b, f4b = self._card(right, "INVENTORY  (whole inventory mode)")
        c4b.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        gcols = int(self.vars["inv_cols"].get())
        grows = int(self.vars["inv_rows"].get())
        cell, gap = 24, 3
        self.grid_canvas = tk.Canvas(f4b, width=gcols * (cell + gap) + gap,
                                     height=grows * (cell + gap) + gap, bg=FIELD,
                                     highlightthickness=0)
        self.grid_canvas.grid(row=1, column=0, rowspan=2, sticky="w")
        self.cells = {}
        for r in range(grows):
            for c in range(gcols):
                x = gap + c * (cell + gap)
                y = gap + r * (cell + gap)
                self.cells[(r, c)] = self.grid_canvas.create_rectangle(
                    x, y, x + cell, y + cell, fill=CELL_COLORS["pending"], outline="")
        # which slots to roll (click and drag on the grid)
        self.cell_px, self.gap_px = cell, gap
        self.grid_dims = (grows, gcols)
        allslots = {(r, c) for r in range(grows) for c in range(gcols)}
        init = getattr(self, "_sel_init", None)
        if init is None:
            self.selected = set()          # nothing selected until you drag over your maps
        else:
            try:
                self.selected = {(int(a), int(b)) for a, b in init} & allslots
            except Exception:
                self.selected = set()
        self._drag = None
        self.grid_canvas.bind("<ButtonPress-1>", lambda e: self._grid_press(e, True))
        self.grid_canvas.bind("<B1-Motion>", self._grid_drag)
        self.grid_canvas.bind("<ButtonRelease-1>", self._grid_release)
        self.grid_canvas.bind("<ButtonPress-3>", lambda e: self._grid_press(e, False))
        self.grid_canvas.bind("<B3-Motion>", self._grid_drag)
        self.grid_canvas.bind("<ButtonRelease-3>", self._grid_release)
        legend = ttk.Frame(f4b, style="Card.TFrame")
        legend.grid(row=1, column=1, sticky="nw", padx=(18, 0))
        for name, key in (("Selected", "pending"), ("Rolling", "rolling"), ("Match", "match"),
                          ("Gave up", "gaveup"), ("Skipped", "skipped"), ("Empty", "empty"),
                          ("Not selected", "off"), ("Paused", "paused")):
            row = ttk.Frame(legend, style="Card.TFrame")
            row.pack(anchor="w", pady=1)
            tk.Label(row, bg=CELL_COLORS[key], width=2).pack(side="left", padx=(0, 6))
            ttk.Label(row, text=name, style="Muted.TLabel").pack(side="left")
        ttk.Label(f4b, style="Muted.TLabel",
                  text="Left-click and drag over the slots that hold maps to select them. "
                       "Right-click and drag to deselect."
                  ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        sel_row = ttk.Frame(f4b, style="Card.TFrame")
        sel_row.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Button(sel_row, text="Select all", command=self._select_all).pack(side="left")
        ttk.Button(sel_row, text="Clear", command=self._select_none).pack(side="left", padx=6)
        ttk.Checkbutton(sel_row, text="Only roll selected slots", variable=self.vars["use_selection"],
                        command=self._refresh_selection_view).pack(side="left", padx=(6, 0))
        self.sel_label = ttk.Label(sel_row, text="", style="Muted.TLabel")
        self.sel_label.pack(side="left", padx=(8, 0))
        self._refresh_selection_view()

        # item + log
        c5, f5 = self._card(right, "LAST ITEM  /  LOG")
        c5.grid(row=3, column=0, sticky="nsew")
        f5.columnconfigure(0, weight=1)
        f5.columnconfigure(1, weight=1)
        f5.rowconfigure(1, weight=1)
        self.item_box = self._textbox(f5, 1, 0)
        self.log_box = self._textbox(f5, 1, 1)
        self.log_box.tag_config("muted", foreground=MUTED)
        self.log_box.tag_config("green", foreground=GREEN)
        self.log_box.tag_config("red", foreground=RED)
        self.log_box.tag_config("gold", foreground=ACCENT)
        self.log_box.tag_config("blue", foreground=BLUE)

    def _textbox(self, parent, row, col):
        box = tk.Text(parent, wrap="word", bg=FIELD, fg=TEXT, relief="flat", padx=8, pady=6,
                      font=("Consolas", 9), state="disabled", highlightthickness=0, height=8)
        box.grid(row=row, column=col, sticky="nsew",
                 padx=(0, 6) if col == 0 else (6, 0))
        return box

    def _stat(self, parent, row, col, label):
        fr = ttk.Frame(parent, style="Card.TFrame")
        fr.grid(row=row, column=col, sticky="w")
        val = tk.Label(fr, text="0", bg=CARD, fg=TEXT, font=("Segoe UI Semibold", 15))
        val.pack(anchor="w")
        ttk.Label(fr, text=label, style="Muted.TLabel").pack(anchor="w")
        return val

    def _pos_row(self, parent, row, label, xk, yk):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Label(parent, text="X", style="Muted.TLabel").grid(row=row, column=1, padx=(10, 2))
        ttk.Entry(parent, textvariable=self.vars[xk], width=6).grid(row=row, column=2)
        ttk.Label(parent, text="Y", style="Muted.TLabel").grid(row=row, column=3, padx=(8, 2))
        ttk.Entry(parent, textvariable=self.vars[yk], width=6).grid(row=row, column=4)
        ttk.Button(parent, text="Pick", width=6,
                   command=lambda: self.pick_position(label, xk, yk)
                   ).grid(row=row, column=5, padx=(10, 0))

    def _spin_row(self, parent, row, label, key, lo, hi, step):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Spinbox(parent, textvariable=self.vars[key], from_=lo, to=hi, increment=step,
                    width=8).grid(row=row, column=2, columnspan=3, sticky="e", padx=(30, 0))

    # ---------- helpers ----------
    def _log(self, msg, color=TEXT):
        tag = {MUTED: "muted", GREEN: "green", RED: "red", ACCENT: "gold", BLUE: "blue"}.get(color)
        self.log_box.config(state="normal")
        self.log_box.insert("end", time.strftime("%H:%M:%S  ") + msg + "\n", tag)
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def _set_item(self, text):
        self.item_box.config(state="normal")
        self.item_box.delete("1.0", "end")
        self.item_box.insert("1.0", text)
        self.item_box.config(state="disabled")

    def _set_cell(self, r, c, state):
        item = self.cells.get((r, c))
        if item:
            self.grid_canvas.itemconfig(item, fill=CELL_COLORS.get(state, CELL_COLORS["pending"]))

    # ---------- first run and error handling ----------
    def _show_welcome(self):
        messagebox.showinfo(
            "Welcome to the PoE Map Chaos Roller",
            "Quick start\n\n"
            "1. In Path of Exile use Windowed Fullscreen, open your stash, and put your maps "
            "in your inventory.\n"
            "2. Click Pick next to Chaos orb, then hover your chaos orb stack in the game until "
            "the countdown ends.\n"
            "3. Pick First slot (top-left inventory cell) and Last slot (bottom-right cell of the "
            "full inventory).\n"
            "4. Drag over the inventory grid in the program to select the slots that hold maps.\n"
            "5. Set a regex with Regex builder... (or type one), then try Test positions and "
            "Test read.\n"
            "6. Press Start (F9). F10 pauses, F8 stops, and moving the mouse into a screen "
            "corner aborts.\n\n"
            "Settings are saved automatically.\n\n"
            "Please note: automating the game goes against Grinding Gear Games' rules and can "
            "get an account banned. Use this at your own risk.",
            parent=self)

    def report_callback_exception(self, exc, val, tb):
        """Tk errors would be invisible in a windowed .exe, so write them to a file."""
        import traceback
        try:
            with open(CRASH_FILE, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S\n")
                        + "".join(traceback.format_exception(exc, val, tb)) + "\n")
        except Exception:
            pass
        try:
            self._log(f"Internal error: {val}  (details saved to {CRASH_FILE})", RED)
        except Exception:
            pass

    # ---------- map regex builder window ----------
    def open_builder(self):
        if self.builder is not None:
            try:
                if self.builder.winfo_exists():
                    self.builder.deiconify()
                    self.builder.lift()
                    return
            except Exception:
                pass
        self.builder = MapRegexBuilder(self)

    def apply_builder_regex(self, rx):
        self.regex_text.delete("1.0", "end")
        self.regex_text.insert("1.0", rx)
        self._check_regex()
        self._save_config(quiet=True)

    # ---------- saved regex presets ----------
    def _regex_now(self):
        return self.regex_text.get("1.0", "end").strip()

    def _regex_dirty(self):
        name = self.preset_var.get()
        for n, rx in self.presets:
            if n == name:
                return self._regex_now() != rx.strip()
        return False

    def _refresh_presets(self, select=None):
        self.preset_box["values"] = [n for n, _ in self.presets]
        if select is not None:
            self.preset_var.set(select)
        self._check_regex()
        self._save_config(quiet=True)

    def _on_preset_chosen(self, event=None):
        name = self.preset_var.get()
        for n, rx in self.presets:
            if n == name:
                self.regex_text.delete("1.0", "end")
                self.regex_text.insert("1.0", rx)
                self._refresh_presets()
                self._log(f"Loaded regex: {name}", MUTED)
                return

    def _save_preset(self):
        """Overwrite the selected saved regex with what is in the box."""
        name = self.preset_var.get()
        if not name:
            self._save_preset_as()
            return
        rx = self._regex_now()
        if not rx:
            messagebox.showinfo("Regex", "The regex box is empty.")
            return
        self.presets = [(n, rx if n == name else old) for n, old in self.presets]
        self._refresh_presets()
        self._log(f"Saved regex: {name}", GREEN)

    def _save_preset_as(self):
        rx = self._regex_now()
        if not rx:
            messagebox.showinfo("Regex", "The regex box is empty.")
            return
        name = simpledialog.askstring("Save regex", "Title for this regex:", parent=self)
        if name is None or not name.strip():
            return
        name = name.strip()
        if name in [n for n, _ in self.presets]:
            if not messagebox.askyesno("Replace?", f'A saved regex called "{name}" already exists. '
                                                   f"Replace it?"):
                return
            self.presets = [(n, rx if n == name else old) for n, old in self.presets]
        else:
            self.presets.append((name, rx))
        self._refresh_presets(select=name)
        self._log(f"Saved regex: {name}", GREEN)

    def _rename_preset(self):
        old = self.preset_var.get()
        if not old:
            messagebox.showinfo("Regex", "Pick a saved regex first.")
            return
        new = simpledialog.askstring("Rename regex", "New title:", initialvalue=old, parent=self)
        if new is None or not new.strip() or new.strip() == old:
            return
        new = new.strip()
        if new in [n for n, _ in self.presets]:
            messagebox.showerror("Regex", f'A saved regex called "{new}" already exists.')
            return
        self.presets = [(new if n == old else n, rx) for n, rx in self.presets]
        self._refresh_presets(select=new)
        self._log(f'Renamed "{old}" to "{new}".', MUTED)

    def _delete_preset(self):
        name = self.preset_var.get()
        if not name:
            messagebox.showinfo("Regex", "Pick a saved regex first.")
            return
        if not messagebox.askyesno("Delete regex", f'Delete the saved regex "{name}"?'):
            return
        self.presets = [(n, rx) for n, rx in self.presets if n != name]
        self._refresh_presets(select="")
        self._log(f'Deleted saved regex "{name}". The box keeps its current text.', MUTED)

    # ---------- diagnostics ----------
    def copy_log(self):
        """Put the on-screen log and the tail of the debug file on the clipboard."""
        parts = ["--- app log ---", self.log_box.get("1.0", "end").strip()]
        try:
            with open(DEBUG_FILE, "r", encoding="utf-8") as f:
                lines = f.read().splitlines()
            parts += ["", f"--- debug file (last {min(len(lines), 200)} lines) ---"] + lines[-200:]
        except Exception:
            parts += ["", "(no debug file found)"]
        try:
            pyperclip.copy("\n".join(parts))
            self._log("Log copied to the clipboard. Paste it into the chat.", MUTED)
        except Exception as e:
            self._log(f"Could not copy the log: {e}", RED)

    def _slot_xy(self, r, c):
        x1, y1 = int(self.vars["inv_x1"].get()), int(self.vars["inv_y1"].get())
        x2, y2 = int(self.vars["inv_x2"].get()), int(self.vars["inv_y2"].get())
        rows, cols = self.grid_dims
        dx = (x2 - x1) / max(cols - 1, 1)
        dy = (y2 - y1) / max(rows - 1, 1)
        return round(x1 + dx * c), round(y1 + dy * r)

    def test_positions(self):
        """Move the cursor (no clicks, no keys) to each saved position so you can see where it goes."""
        if self._grid_busy():
            return
        try:
            rows, cols = self.grid_dims
            stops = [
                ("Chaos orb", (int(self.vars["chaos_x"].get()), int(self.vars["chaos_y"].get()))),
                ("Inventory top-left (First slot)", self._slot_xy(0, 0)),
                ("Inventory top-right", self._slot_xy(0, cols - 1)),
                ("Inventory bottom-right (Last slot)", self._slot_xy(rows - 1, cols - 1)),
                ("Inventory bottom-left", self._slot_xy(rows - 1, 0)),
                ("Map (single)", (int(self.vars["map_x"].get()), int(self.vars["map_y"].get()))),
            ]
            p0, p1, p2 = self._slot_xy(0, 0), self._slot_xy(0, 1), self._slot_xy(1, 0)
            spacing_msg = (f"Slot spacing from your picks: {p1[0] - p0[0]} px across, "
                           f"{p2[1] - p0[1]} px down (cells are square, so these should be close).")
        except (tk.TclError, ValueError):
            messagebox.showerror("Positions", "One of the position fields is invalid.")
            return
        self.stop_event.clear()
        q = self.q

        def work():
            try:
                try:
                    q.put(("log", f"Screen size reported by Python: {tuple(pyautogui.size())}", BLUE))
                except Exception:
                    pass
                q.put(("log", spacing_msg, BLUE))
                for n in range(3, 0, -1):
                    q.put(("status", "TESTING", BLUE, f"Click into the game window... {n}"))
                    time.sleep(1)
                for name, (x, y) in stops:
                    if self.stop_event.is_set():
                        break
                    q.put(("status", "TESTING", BLUE, f"Cursor at: {name}  ({x}, {y})"))
                    q.put(("log", f"Test: {name} at ({x}, {y})", BLUE))
                    pyautogui.moveTo(x, y, duration=0.6)
                    time.sleep(1.6)
                q.put(("diag_done", "Position test finished. No clicks were sent."))
            except pyautogui.FailSafeException:
                q.put(("diag_done", "Position test aborted (mouse hit a screen corner)."))
            except Exception as e:
                q.put(("diag_done", f"Position test error: {e}"))

        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    def test_read(self):
        """Hover the first selected slot, copy the item, and show what the program sees."""
        if self._grid_busy():
            return
        if not self._check_regex():
            return
        terms, raw = parse_terms(self.regex_text.get("1.0", "end"))
        try:
            r, c = min(self.selected) if self.selected else (0, 0)
            pos = self._slot_xy(r, c)
        except (tk.TclError, ValueError):
            messagebox.showerror("Positions", "One of the position fields is invalid.")
            return
        self.stop_event.clear()
        q = self.q

        def work():
            try:
                for n in range(3, 0, -1):
                    q.put(("status", "TESTING", BLUE, f"Click into the game window... {n}"))
                    time.sleep(1)
                q.put(("status", "TESTING", BLUE, f"Reading slot {r + 1},{c + 1} at {pos}"))
                pyperclip.copy("")
                pyautogui.moveTo(pos[0], pos[1], duration=0.4)
                time.sleep(0.3)
                pyautogui.hotkey("ctrl", "c")
                time.sleep(0.3)
                text = pyperclip.paste()
                q.put(("log", f"Test read at slot {r + 1},{c + 1} {pos}:", BLUE))
                if not text.strip():
                    q.put(("log", "  Clipboard is empty: nothing under the cursor, or the copy "
                                  "did not work.", RED))
                else:
                    q.put(("item", text))
                    m = re.search(r"^Rarity:\s*(\w+)", text, re.MULTILINE)
                    q.put(("log", f"  Rarity: {m.group(1) if m else 'not found'}", TEXT))
                    for rx, t in zip(raw, terms):
                        ok = bool(t.search(text))
                        q.put(("log", f"  {'PASS' if ok else 'FAIL'}  {rx}", GREEN if ok else RED))
                q.put(("diag_done", "Test read finished."))
            except pyautogui.FailSafeException:
                q.put(("diag_done", "Test read aborted (mouse hit a screen corner)."))
            except Exception as e:
                q.put(("diag_done", f"Test read error: {e}"))

        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    # ---------- inventory slot selection (click and drag) ----------
    def _grid_busy(self):
        return bool(self.worker and self.worker.is_alive())

    def _cell_from_xy(self, x, y, clamp=False):
        rows, cols = self.grid_dims
        step = self.cell_px + self.gap_px
        c = int((x - self.gap_px) // step)
        r = int((y - self.gap_px) // step)
        if clamp:
            return (min(max(r, 0), rows - 1), min(max(c, 0), cols - 1))
        if 0 <= r < rows and 0 <= c < cols:
            return (r, c)
        return None

    def _drag_rect(self):
        (r1, c1), (r2, c2) = self._drag["start"], self._drag["cur"]
        return [(r, c) for r in range(min(r1, r2), max(r1, r2) + 1)
                for c in range(min(c1, c2), max(c1, c2) + 1)]

    def _draw_preview(self):
        rect = set(self._drag_rect()) if self._drag else set()
        color = BLUE if (self._drag and self._drag["add"]) else RED
        for key, item in self.cells.items():
            if key in rect:
                self.grid_canvas.itemconfig(item, outline=color, width=2)
            else:
                self.grid_canvas.itemconfig(item, outline="", width=1)

    def _grid_press(self, e, add=True):
        if self._grid_busy() or not self.vars["use_selection"].get():
            return
        cell = self._cell_from_xy(e.x, e.y)
        if cell is None:
            return
        # left button selects, right button deselects
        self._drag = {"start": cell, "cur": cell, "add": add}
        self._draw_preview()

    def _grid_drag(self, e):
        if not self._drag:
            return
        cell = self._cell_from_xy(e.x, e.y, clamp=True)
        if cell != self._drag["cur"]:
            self._drag["cur"] = cell
            self._draw_preview()

    def _grid_release(self, e):
        if not self._drag:
            return
        rect = self._drag_rect()
        if self._drag["add"]:
            self.selected.update(rect)
        else:
            self.selected.difference_update(rect)
        self._drag = None
        self._draw_preview()
        self._refresh_selection_view()
        self._save_config(quiet=True)

    def _select_all(self):
        if self._grid_busy():
            return
        rows, cols = self.grid_dims
        self.selected = {(r, c) for r in range(rows) for c in range(cols)}
        self._refresh_selection_view()
        self._save_config(quiet=True)

    def _select_none(self):
        if self._grid_busy():
            return
        self.selected = set()
        self._refresh_selection_view()
        self._save_config(quiet=True)

    def _refresh_selection_view(self):
        use = bool(self.vars["use_selection"].get())
        for key, item in self.cells.items():
            on = (key in self.selected) or not use
            self.grid_canvas.itemconfig(
                item, fill=CELL_COLORS["pending"] if on else CELL_COLORS["off"])
        if use:
            self.sel_label.config(text=f"{len(self.selected)} of {len(self.cells)} selected")
        else:
            self.sel_label.config(text=f"Selection off: all {len(self.cells)} slots are checked")

    def _reset_run_view(self):
        """Wipe the inventory grid and live counters back to a clean slate."""
        self._reset_grid()
        self.rolls = 0
        self.started_at = None
        self.progress["value"] = 0
        self.stat_rolls.config(text="0")
        self.stat_rate.config(text="0")
        self.stat_time.config(text="0:00")

    def reset_inventory(self):
        if self.worker and self.worker.is_alive():
            return
        self._reset_run_view()
        self._set_status("IDLE", MUTED, "Inventory reset. The next start begins at slot 1.")
        self._log("Inventory reset.", MUTED)

    def _reset_grid(self):
        self._refresh_selection_view()

    def _set_status(self, label, color, detail=""):
        self.status_lbl.config(text=label, fg=color)
        self.detail_lbl.config(text=detail)

    def _check_regex(self):
        try:
            _, raw = parse_terms(self.regex_text.get("1.0", "end"))
            if not raw:
                self.regex_status.config(text="No regex entered", foreground=RED)
            else:
                note = "  |  unsaved changes to this saved regex" if self._regex_dirty() else ""
                self.regex_status.config(text=f"{len(raw)} term(s) parsed, valid{note}",
                                         foreground=GREEN)
            return True
        except re.error as e:
            self.regex_status.config(text=f"Invalid regex: {e}", foreground=RED)
            return False

    def test_clipboard(self):
        if not self._check_regex():
            return
        text = pyperclip.paste()
        if not text.strip():
            messagebox.showinfo("Test", "Clipboard is empty. Hover an item in-game and press Ctrl+C first.")
            return
        terms, raw = parse_terms(self.regex_text.get("1.0", "end"))
        results = [bool(t.search(text)) for t in terms]
        self._set_item(text)
        self._log("Clipboard test:", BLUE)
        for r, ok in zip(raw, results):
            self._log(f"  {'PASS' if ok else 'FAIL'}  {r}", GREEN if ok else RED)
        self._log("=> MATCH" if all(results) else "=> no match", ACCENT if all(results) else MUTED)

    def pick_position(self, label, xk, yk, n=3):
        if n > 0:
            self.pos_hint.config(text=f"Hover the {label.lower()} in-game... capturing in {n}", foreground=ACCENT)
            self.after(1000, lambda: self.pick_position(label, xk, yk, n - 1))
        else:
            x, y = pyautogui.position()
            self.vars[xk].set(x)
            self.vars[yk].set(y)
            self.pos_hint.config(text=f"{label} set to ({x}, {y}).", foreground=GREEN)

    # ---------- hotkey ----------
    def _on_key(self, key):
        if key == keyboard.Key.f8:
            self.stop_event.set()
        elif key == keyboard.Key.f9:
            self.q.put(("hotkey_start",))
        elif key == keyboard.Key.f10:
            self.q.put(("hotkey_pause",))   # handled on the UI thread in _poll

    # ---------- pause / resume ----------
    def toggle_pause(self):
        if not self.run_active:
            return
        if self.pause_event.is_set():
            self.pause_event.clear()
            self.pause_btn.config(text="Pause (F10)")
        else:
            self.pause_event.set()
            self.pause_btn.config(text="Resume (F10)")

    def _outline_cell(self, cell, on):
        item = self.cells.get(cell) if cell else None
        if item:
            self.grid_canvas.itemconfig(item, outline=TEXT if on else "", width=3 if on else 1)

    def _on_paused(self, cell):
        self.pause_started = time.time()
        if cell:
            self._set_cell(cell[0], cell[1], "paused")
            self._outline_cell(cell, True)
            where = f"slot {cell[0] + 1},{cell[1] + 1}"
        else:
            where = "the current map"
        self._set_status("PAUSED", "#b48ef0", f"Paused at {where}. Press Resume (F10) to continue.")
        self._log(f"Paused at {where}.", ACCENT)

    def _on_resumed(self, cell):
        if self.pause_started:
            self.paused_total += time.time() - self.pause_started
            self.pause_started = None
        if cell:
            self._set_cell(cell[0], cell[1], "rolling")
            self._outline_cell(cell, False)
        self._set_status("ROLLING", GREEN, "Resumed.")
        self._log("Resumed.", GREEN)

    # ---------- run control ----------
    def start(self):
        if self.worker and self.worker.is_alive():
            return
        if not self._check_regex():
            return
        terms, _ = parse_terms(self.regex_text.get("1.0", "end"))
        if not terms:
            return
        try:
            cfg = {
                "chaos": (int(self.vars["chaos_x"].get()), int(self.vars["chaos_y"].get())),
                "map": (int(self.vars["map_x"].get()), int(self.vars["map_y"].get())),
                "max_rolls": int(self.vars["max_rolls"].get()),
                "stall": int(self.vars["stall_limit"].get()),
                "dmin": float(self.vars["delay_min"].get()),
                "dmax": float(self.vars["delay_max"].get()),
                "countdown": int(self.vars["start_delay"].get()),
                "mode": self.vars["mode"].get(),
                "inv1": (int(self.vars["inv_x1"].get()), int(self.vars["inv_y1"].get())),
                "inv2": (int(self.vars["inv_x2"].get()), int(self.vars["inv_y2"].get())),
                "cols": int(self.vars["inv_cols"].get()),
                "rows": int(self.vars["inv_rows"].get()),
                "per_map": int(self.vars["per_map"].get()),
                "slots": (set(self.selected) if self.vars["use_selection"].get()
                          else set(self.cells)),
                "debug": bool(self.vars["debug_log"].get()),
            }
        except (tk.TclError, ValueError):
            messagebox.showerror("Settings", "One of the numeric settings is invalid.")
            return
        if cfg["dmin"] > cfg["dmax"]:
            cfg["dmin"], cfg["dmax"] = cfg["dmax"], cfg["dmin"]
        if cfg["dmin"] < 0.08 or cfg["dmax"] < 0.12:
            cfg["dmin"] = max(cfg["dmin"], 0.08)
            cfg["dmax"] = max(cfg["dmax"], 0.12, cfg["dmin"])
            self.vars["delay_min"].set(cfg["dmin"])
            self.vars["delay_max"].set(cfg["dmax"])
            self._log("Delays raised to at least 0.08 / 0.12 s. Faster values make the game "
                      "return stale items, which causes false matches.", ACCENT)
        if cfg["mode"] == "inventory" and not cfg["slots"]:
            messagebox.showerror("Inventory", "No slots are selected. Click and drag over "
                                 "the slots that hold maps.")
            return
        if cfg["mode"] == "inventory":
            sx, sy, looks_ok = slot_spacing(cfg["inv1"], cfg["inv2"], cfg["cols"], cfg["rows"])
            if not looks_ok and not messagebox.askyesno(
                    "Check slot positions",
                    f"The slot spacing looks uneven: {sx:.0f} px across, {sy:.0f} px down.\n\n"
                    f"Inventory cells are square, so the Last slot is probably not the bottom-right "
                    f"cell of the full {cfg['cols']}x{cfg['rows']} inventory. Re-pick it, then run "
                    f"Test positions.\n\nContinue anyway?"):
                return
            self._log(f"Slot spacing: {sx:.1f} px across, {sy:.1f} px down.", MUTED)

        self._save_config(quiet=True)
        self.stop_event.clear()
        self.pause_event.clear()
        self.pause_started = None
        self.paused_total = 0.0
        self.run_active = True
        self.rolls = 0
        self.started_at = None
        self.progress["value"] = 0
        self.stat_rolls.config(text="0")
        self.stat_rate.config(text="0")
        self.stat_time.config(text="0:00")
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.pause_btn.config(state="normal", text="Pause (F10)")
        self.reset_btn.config(state="disabled")
        self._log("Started.", GREEN)
        if cfg["debug"]:
            self._log(f"Debug log: {DEBUG_FILE}", MUTED)
        self.worker = threading.Thread(target=self._run, args=(terms, cfg), daemon=True)
        self.worker.start()

    def stop(self):
        self.stop_event.set()

    # ---------- worker thread ----------
    def _sleep(self, secs):
        end = time.time() + secs
        while time.time() < end:
            if self.stop_event.is_set():
                return
            time.sleep(0.02)

    def _run(self, terms, cfg):
        q = self.q
        dmin, dmax = cfg["dmin"], cfg["dmax"]
        total = 0

        dbg_f = None
        if cfg.get("debug"):
            try:
                dbg_f = open(DEBUG_FILE, "w", encoding="utf-8")
            except Exception:
                dbg_f = None

        def dbg(msg):
            if dbg_f:
                try:
                    dbg_f.write(time.strftime("%H:%M:%S ") + msg + "\n")
                    dbg_f.flush()
                except Exception:
                    pass

        def wait():
            self._sleep(random.uniform(dmin, dmax))

        def move(pos):
            pyautogui.moveTo(pos[0] + random.randint(-3, 3), pos[1] + random.randint(-3, 3),
                             duration=random.uniform(0.05, 0.12))

        prev = {"text": None, "pos": None}   # last item read, to catch stale copies

        def read_item(pos):
            pyperclip.copy("")
            move(pos)
            # The game needs a moment to register the hover. Copying sooner returns the
            # PREVIOUS slot's item, which showed up as false matches.
            self._sleep(max(0.1, random.uniform(dmin, dmax)))
            pyautogui.hotkey("ctrl", "c")
            text = ""
            end = time.time() + 0.6
            while time.time() < end and not self.stop_event.is_set():
                self._sleep(0.03)
                text = pyperclip.paste()
                if text:
                    break
            dbg(f"READ at {pos}: {len(text)} chars {text[:140]!r}")
            return text

        def chaos(pos):
            dbg(f"CHAOS -> target {pos}")
            move(cfg["chaos"]); wait()
            pyautogui.click(button="right"); wait()
            move(pos); wait()
            pyautogui.click(button="left"); wait()

        def matches(text):
            return all(t.search(text) for t in terms)

        current = {"cell": None}   # slot being worked on, shown as the paused tile

        def wait_if_paused():
            if not self.pause_event.is_set():
                return
            q.put(("paused", current["cell"]))
            dbg(f"PAUSED at {current['cell']}")
            while self.pause_event.is_set() and not self.stop_event.is_set():
                time.sleep(0.05)
            q.put(("resumed", current["cell"]))
            dbg("RESUMED")

        def roll_one(pos, cap, label):
            """Chaos one map until it matches. Returns (outcome, item_text)."""
            nonlocal total
            last, stalls, used = None, 0, 0
            while True:
                wait_if_paused()
                if self.stop_event.is_set():
                    return "stopped", None
                if total >= cfg["max_rolls"]:
                    return "limit", None
                q.put(("status", "ROLLING", GREEN,
                       f"{label}   |   chaos used {total} of {cfg['max_rolls']}"))
                text = read_item(pos)
                if used == 0:
                    if not text:
                        self._sleep(0.3)
                        text = read_item(pos)      # retry once before calling a slot empty
                    elif prev["text"] == text and prev["pos"] != pos:
                        # Identical to the previous slot's item: most likely a stale copy.
                        dbg(f"{label}: text identical to previous slot {prev['pos']}, re-reading")
                        self._sleep(0.35)
                        text = read_item(pos)
                        if text and text == prev["text"]:
                            q.put(("log", f"{label}: identical to the previous slot's item "
                                          f"(a duplicate map, or a stale copy).", ACCENT))
                if text:
                    prev["text"], prev["pos"] = text, pos
                if not text:
                    return "empty", None
                q.put(("item", text))
                if matches(text):
                    return "match", text
                if "Rarity: Rare" not in text:
                    return "notrare", text
                if "Corrupted" in text:
                    return "corrupted", text
                if used >= cap:
                    return "gaveup", text
                stalls = stalls + 1 if text == last else 0
                last = text
                if stalls >= cfg["stall"]:
                    return "stall", text
                chaos(pos)
                used += 1
                total += 1
                q.put(("rolls", total, cfg["max_rolls"]))

        try:
            # countdown so the user can click into the game
            for s in range(cfg["countdown"], 0, -1):
                if self.stop_event.is_set():
                    q.put(("done", "Stopped before start.", MUTED))
                    return
                q.put(("status", "STARTING", ACCENT, f"Click into the game window... {s}"))
                self._sleep(1)
            q.put(("begin",))
            dbg(f"RUN mode={cfg['mode']} chaos={cfg['chaos']} map={cfg['map']} "
                f"inv1={cfg['inv1']} inv2={cfg['inv2']} grid={cfg['cols']}x{cfg['rows']} "
                f"slots={len(cfg['slots'])} per_map={cfg['per_map']} max_rolls={cfg['max_rolls']}")
            try:
                dbg(f"screen size={tuple(pyautogui.size())} cursor={tuple(pyautogui.position())}")
            except Exception:
                pass

            # ---------- single map ----------
            if cfg["mode"] != "inventory":
                outcome, text = roll_one(cfg["map"], cfg["max_rolls"], "Map")
                if outcome == "match":
                    q.put(("match", text, total))
                else:
                    msgs = {
                        "stopped": ("Stopped by user.", MUTED),
                        "limit": (f"Batch complete ({cfg['max_rolls']} rolls, no match). "
                                  f"Press Start or F9 to run another batch.", ACCENT),
                        "empty": ("Clipboard empty. Is the game focused and the map under "
                                  "the Map position?", RED),
                        "notrare": ("Map is not rare. Alch it first.", RED),
                        "corrupted": ("Map is corrupted and cannot be rerolled.", RED),
                        "stall": ("Item not changing. Out of chaos orbs or clicks missing. "
                                  "Check your cursor.", RED),
                        "gaveup": ("Gave up on this map.", ACCENT),
                    }
                    m, col = msgs[outcome]
                    q.put(("done", m, col))
                return

            # ---------- whole inventory ----------
            cols, rows = cfg["cols"], cfg["rows"]
            x1, y1 = cfg["inv1"]
            x2, y2 = cfg["inv2"]
            dx = (x2 - x1) / max(cols - 1, 1)
            dy = (y2 - y1) / max(rows - 1, 1)
            q.put(("grid_reset",))
            hits = gaveup = skipped = empties = 0
            match_slots = []

            def flush_matches():
                if match_slots:
                    q.put(("log", "Matched slots (row,col): " + "   ".join(match_slots), GREEN))
            q.put(("log", f"Checking {len(cfg['slots'])} selected slot(s).", BLUE))

            for r in range(rows):
                for c in range(cols):
                    if (r, c) not in cfg["slots"]:
                        continue   # not selected: leave this slot alone
                    pos = (round(x1 + dx * c), round(y1 + dy * r))
                    label = f"Slot {r + 1},{c + 1}"
                    current["cell"] = (r, c)
                    q.put(("cell", r, c, "rolling"))
                    before = total
                    outcome, text = roll_one(pos, cfg["per_map"], label)
                    used = total - before
                    dbg(f"{label} @ {pos}: outcome={outcome}, chaos used={used}")

                    if outcome == "stopped":
                        q.put(("cell", r, c, "pending"))
                        flush_matches()
                        q.put(("inv_done", f"Stopped at {label}. {hits} match(es), "
                                           f"{total} chaos used. The next start begins again at slot 1.", False))
                        return
                    if outcome == "limit":
                        q.put(("cell", r, c, "pending"))
                        flush_matches()
                        q.put(("inv_done", f"Roll limit reached at {label}. {hits} match(es), "
                                           f"{total} chaos used. A new activation restarts from "
                                           f"slot 1 and keeps maps that already match.", False))
                        return
                    if outcome == "stall":
                        q.put(("cell", r, c, "gaveup"))
                        flush_matches()
                        q.put(("done", f"{label}: item not changing. Out of chaos orbs or "
                                       f"clicks missing. Check your cursor.", RED))
                        return

                    if outcome == "match":
                        hits += 1
                        match_slots.append(f"{r + 1},{c + 1}")
                        state, color = "match", GREEN
                        note = "already matches" if used == 0 else f"matched after {used} chaos"
                        nm = item_name(text)
                        if nm:
                            note += f"  ({nm})"
                    elif outcome == "gaveup":
                        gaveup += 1
                        state, color = "gaveup", RED
                        note = f"no match after {used} chaos, moving on"
                    elif outcome == "empty":
                        empties += 1
                        state, color, note = "empty", MUTED, None
                    else:
                        skipped += 1
                        state, color = "skipped", MUTED
                        note = "not rare, skipped" if outcome == "notrare" else "corrupted, skipped"

                    q.put(("cell", r, c, state))
                    if note:
                        q.put(("log", f"{label}: {note}", color))

            flush_matches()
            if hits + gaveup + skipped == 0:
                q.put(("inv_done", f"No maps found: all {empties} selected slot(s) read as empty. "
                                   f"Check the selected slots, the First/Last slot positions, "
                                   f"and that the game window is focused.", False))
            else:
                q.put(("inv_done", f"Inventory finished: {hits} match(es), {gaveup} gave up, "
                                   f"{skipped} skipped, {empties} empty, {total} chaos used.", True))
        except pyautogui.FailSafeException:
            q.put(("done", "Emergency abort (mouse hit screen corner).", RED))
        except Exception as e:
            q.put(("done", f"Error: {e}", RED))
        finally:
            if dbg_f:
                try:
                    dbg(f"END total chaos used={total}")
                    dbg_f.close()
                except Exception:
                    pass

    # ---------- UI update loop ----------
    def _poll(self):
        try:
            while True:
                msg = self.q.get_nowait()
                kind = msg[0]
                if kind == "craft":
                    self.craft.handle(msg[1:])
                elif kind == "update_found":
                    self._show_update(msg[1])
                elif kind == "update_progress":
                    self.update_label.config(text=f"Downloading update... {msg[1]}%")
                elif kind == "update_failed":
                    self.update_label.config(text=f"Update failed: {msg[1]}  (use Manual download)")
                    self.update_btn.config(text="Manual download", state="normal",
                                           command=lambda: webbrowser.open(RELEASES_PAGE))
                elif kind == "update_ready":
                    self._close()
                    return
                elif kind == "hotkey_start":
                    self.start()
                elif kind == "hotkey_pause":
                    self.toggle_pause()
                elif kind == "paused":
                    self._on_paused(msg[1])
                elif kind == "resumed":
                    self._on_resumed(msg[1])
                elif kind == "grid_reset":
                    self._reset_grid()
                elif kind == "cell":
                    self._set_cell(msg[1], msg[2], msg[3])
                elif kind == "log":
                    self._log(msg[1], msg[2])
                elif kind == "diag_done":
                    self._set_status("IDLE", MUTED, msg[1])
                    self._log(msg[1], MUTED)
                elif kind == "inv_done":
                    self._set_status("INVENTORY DONE" if msg[2] else "STOPPED", ACCENT, msg[1])
                    self._log(msg[1], ACCENT)
                    self._finish()
                    if msg[2]:
                        self.bell()
                        self.deiconify()
                        self.lift()
                elif kind == "status":
                    self._set_status(msg[1], msg[2], msg[3])
                elif kind == "begin":
                    self.started_at = time.time()
                elif kind == "item":
                    self._set_item(msg[1])
                elif kind == "rolls":
                    self.rolls = msg[1]
                    self.stat_rolls.config(text=str(msg[1]))
                    self.progress["value"] = msg[1] / msg[2] * 100
                elif kind == "match":
                    self.rolls = msg[2]
                    self.stat_rolls.config(text=str(msg[2]))
                    self._set_item(msg[1])
                    self._set_status("MATCH FOUND", ACCENT, f"Matched after {msg[2]} chaos orbs.")
                    self._log(f"MATCH after {msg[2]} chaos orbs!", ACCENT)
                    self._finish()
                    self.bell()
                    self.deiconify()
                    self.lift()
                elif kind == "done":
                    self._set_status("STOPPED" if msg[2] in (MUTED, ACCENT) else "ERROR",
                                     msg[2], msg[1])
                    self._log(msg[1], msg[2])
                    self._finish()
        except queue.Empty:
            pass

        if self.started_at and self.worker and self.worker.is_alive():
            now = time.time()
            el = now - self.started_at - self.paused_total
            if self.pause_started:
                el -= now - self.pause_started
            el = max(el, 0.001)
            self.stat_time.config(text=f"{int(el // 60)}:{int(el % 60):02d}")
            self.stat_rate.config(text=f"{self.rolls / el * 60:.0f}" if el > 5 else "...")
        self.after(100, self._poll)

    def _finish(self):
        self.start_btn.config(state="normal")
        self.stop_btn.config(state="disabled")
        self.run_active = False
        self.pause_event.clear()
        self.pause_btn.config(state="disabled", text="Pause (F10)")
        for cell in list(self.cells):
            self._outline_cell(cell, False)
        self.reset_btn.config(state="normal")

    def _close(self):
        self.stop_event.set()
        self._save_config(quiet=True)
        self.destroy()

    # ---------- auto update ----------
    def _check_update(self):
        try:
            info = fetch_latest_release()
        except Exception:
            return   # offline or rate limited: stay quiet
        if info and parse_version(info["version"]) > parse_version(APP_VERSION):
            self.q.put(("update_found", info))

    def _show_update(self, info):
        self.update_info = info
        frozen = getattr(sys, "frozen", False)
        self.update_label.config(
            text=f"Update available: v{info['version']}  (you have v{APP_VERSION})")
        if not frozen:
            self.update_btn.config(text="Open download page",
                                   command=lambda: webbrowser.open(RELEASES_PAGE))
        self.update_bar.pack(fill="x", pady=(8, 0))

    def _do_update(self):
        if self.run_active:
            messagebox.showinfo("Update", "Stop the current run first, then update.")
            return
        info = self.update_info
        if not info:
            return
        self.update_btn.config(state="disabled")
        self.update_label.config(text="Downloading update... 0%")
        old_exe = sys.executable
        new_exe = os.path.join(os.path.dirname(old_exe), "MapChaosRoller.update.exe")

        def work():
            last = [-1]

            def prog(done, total):
                pct = int(done * 100 / total)
                if pct != last[0]:
                    last[0] = pct
                    self.q.put(("update_progress", pct))
            try:
                download_update(info, new_exe, prog)
                launch_swap(new_exe, old_exe)
            except Exception as e:
                self.q.put(("update_failed", str(e)[:120]))
                return
            self.q.put(("update_ready",))
        threading.Thread(target=work, daemon=True).start()


# =====================================================================
#  MAP REGEX BUILDER  (second window, opened from the Regex box)
# =====================================================================
# NOTE ON THE DATA BELOW
# The modifier list and the descriptions were written from game knowledge and could not be
# checked against poedb or poe.re while building this. Texts can be wrong or out of date.
# Use "Read map from clipboard" in the builder to compare against a real map, and to add
# any modifier that is missing. Edit MAP_MODS freely.

# Stat lines that appear on a map, the short text that finds each one, and what it means.
STAT_LABELS = [
    ("Item Quantity", "m q", "More items drop. Only on maps that still show the old quantity stat."),
    ("Atlas Drops", "as d", "A drop bonus shown on current maps where Item Quantity used to be. The label depends on the league."),
    ("Item Rarity", "m rar", "Drops are more likely to be rare."),
    ("Pack Size", "k size", "Bigger monster packs: more monsters and more loot per map."),
    ("More Maps", "re maps", "Extra maps drop. Shown on Tier 17 (Originator) maps."),
    ("More Currency", "cy:", "Extra currency drops. Shown on Tier 17 (Originator) maps."),
    ("More Scarabs", "re sc", "Extra scarabs drop. Shown on Tier 17 (Originator) maps."),
    ("More Threads", "re thr", "Extra threads drop. Shown on Tier 17 (Originator) maps."),
]

# Fixed text that is on every map. Search pieces must never match these.
BACKGROUND_LINES = [
    "item class: maps", "rarity: rare", "rarity: magic", "rarity: normal", "map tier: #",
    "map (tier #)", "item quantity: +#% (augmented)", "item rarity: +#% (augmented)",
    "monster pack size: +#% (augmented)", "more maps: +#% (augmented)",
    "more currency: +#% (augmented)", "more scarabs: +#% (augmented)",
    "atlas drops: +#% (augmented)", "item level: #", "monster level: #", "quality: +#%",
    "travel to a map of this tier or lower by using this in a personal map device. "
    "maps can only be used once.",
    "corrupted", "unidentified", "implicit modifier", "prefix modifier", "suffix modifier",
    "unscalable value", "area is influenced by the originator's memories",
]

MOD_CATEGORIES = ["Player penalties", "Monster damage", "Monster defences",
                  "Packs and bosses", "Area and monster types"]

# (category, modifier text with # for numbers, danger 1-5, what it does)
POEDB_AFFIXES = [   # (kind, (atlas drops %, item rarity %, pack size %), lines, tags, extra 'more X' %) copied from poedb
    ('Prefix', (10, 6, 4), ['Area contains many Totems'], [], {}),
    ('Prefix', (13, 8, 5), ['(20—30)% increased number of Rare Monsters'], [], {}),
    ('Prefix', (13, 8, 5), ['Area is inhabited by Skeletons'], [], {}),
    ('Prefix', (13, 8, 5), ['Area is inhabited by Goatmen'], [], {}),
    ('Prefix', (13, 8, 5), ['Area is inhabited by Sea Witches and their Spawn'], [], {}),
    ('Prefix', (13, 8, 5), ['Area is inhabited by Undead'], [], {}),
    ('Prefix', (13, 8, 5), ['Area is inhabited by ranged monsters'], [], {}),
    ('Prefix', (16, 9, 6), ['Area is inhabited by Animals'], [], {}),
    ('Prefix', (13, 8, 5), ['Area is inhabited by Demons'], [], {}),
    ('Prefix', (13, 8, 5), ['Area is inhabited by Humanoids'], [], {}),
    ('Prefix', (13, 8, 5), ['Area is inhabited by Solaris fanatics'], [], {}),
    ('Prefix', (13, 8, 5), ['Area is inhabited by Lunaris fanatics'], [], {}),
    ('Prefix', (13, 8, 5), ['Area is inhabited by Ghosts'], [], {}),
    ('Prefix', (16, 9, 6), ['Area is inhabited by Cultists of Kitava'], [], {}),
    ('Prefix', (10, 6, 4), ['Area has increased monster variety'], [], {}),
    ('Prefix', (16, 9, 6), ['Area is inhabited by Abominations'], [], {}),
    ('Prefix', (16, 9, 6), ["Monsters' skills Chain 2 additional times"], [], {}),
    ('Prefix', (16, 9, 6), ['Monsters are Hexproof'], ['Caster', 'Curse'], {}),
    ('Prefix', (13, 8, 5), ['60% less effect of Curses on Monsters'], ['Caster', 'Curse'], {}),
    ('Prefix', (19, 11, 7), ['Area contains two Unique Bosses'], [], {}),
    ('Prefix', (13, 8, 5), ['(25—30)% more Monster Life', 'Monsters cannot be Stunned'], ['Life'], {}),
    ('Prefix', (19, 11, 7), ['Monsters fire 2 additional Projectiles'], [], {}),
    ('Prefix', (13, 8, 5), ['+40% Monster Physical Damage Reduction'], ['Physical'], {}),
    ('Prefix', (13, 8, 5), ['(40—49)% more Monster Life'], ['Life'], {}),
    ('Prefix', (19, 11, 7), ['(22—25)% increased Monster Damage'], ['Damage'], {}),
    ('Prefix', (16, 9, 6), ['Monsters deal (90—110)% extra Physical Damage as Fire'], ['Damage', 'Physical', 'Elemental', 'Fire'], {}),
    ('Prefix', (16, 9, 6), ['Monsters deal (90—110)% extra Physical Damage as Cold'], ['Damage', 'Physical', 'Elemental', 'Cold'], {}),
    ('Prefix', (16, 9, 6), ['Monsters deal (90—110)% extra Physical Damage as Lightning'], ['Damage', 'Physical', 'Elemental', 'Lightning'], {}),
    ('Prefix', (16, 9, 6), ['Monsters gain (31—35)% of their Physical Damage as Extra Chaos Damage', 'Monsters Inflict Withered for 2 seconds on Hit'], ['Damage', 'Physical', 'Chaos'], {}),
    ('Prefix', (19, 11, 7), ['(25—30)% increased Monster Movement Speed', '(35—45)% increased Monster Attack Speed', '(35—45)% increased Monster Cast Speed'], ['Attack', 'Caster', 'Speed'], {}),
    ('Prefix', (10, 6, 4), ['Rare Monsters have Physical Thorns reflecting 800 Physical Damage'], ['Damage', 'Physical'], {}),
    ('Prefix', (10, 6, 4), ['Rare Monsters have Elemental Thorns reflecting 1500 Elemental Damage'], ['Damage', 'Elemental'], {}),
    ('Prefix', (16, 9, 6), ['Unique Boss deals 25% increased Damage', 'Unique Boss has 30% increased Attack and Cast Speed'], ['Attack', 'Caster', 'Speed'], {}),
    ('Prefix', (13, 8, 5), ['Unique Boss has 35% increased Life', 'Unique Boss has 70% increased Area of Effect'], ['Life'], {}),
    ('Prefix', (13, 8, 5), ['Monsters have a 20% chance to Ignite, Freeze and Shock on Hit'], ['Elemental', 'Fire', 'Cold', 'Lightning', 'Ailment'], {}),
    ('Prefix', (10, 6, 4), ['Monsters cannot be Taunted', "Monsters' Action Speed cannot be modified to below Base Value", "Monsters' Movement Speed cannot be modified to below Base Value"], ['Speed'], {}),
    ('Prefix', (10, 6, 4), ['All Monster Damage from Hits always Ignites'], ['Elemental', 'Fire', 'Ailment'], {}),
    ('Prefix', (13, 8, 5), ['+25% Monster Chaos Resistance', '+40% Monster Elemental Resistances'], ['Elemental', 'Chaos', 'Resistance'], {}),
    ('Prefix', (10, 6, 4), ['Monsters have a 50% chance to avoid Poison, Impale, and Bleeding'], ['Physical', 'Chaos', 'Attack', 'Ailment'], {}),
    ('Prefix', (16, 9, 6), ["Monsters' Attacks have 60% chance to Impale on Hit"], [], {}),
    ('Prefix', (13, 8, 5), ['Monsters have +60% chance to Suppress Spell Damage'], [], {}),
    ('Prefix', (13, 8, 5), ['Monsters gain (40—49)% of Maximum Life as Extra Maximum Energy Shield'], [], {}),
    ('Prefix', (16, 9, 6), ['Unique Bosses are Possessed'], [], {}),
    ('Suffix', (10, 6, 4), ['(20—30)% increased Magic Monsters'], [], {}),
    ('Suffix', (16, 9, 6), ['Monsters Poison on Hit'], ['Chaos', 'Ailment'], {}),
    ('Suffix', (10, 6, 4), ['Players cannot inflict Exposure'], ['Damage', 'Elemental'], {}),
    ('Suffix', (13, 8, 5), ['Monsters have 100% increased Area of Effect'], [], {}),
    ('Suffix', (16, 9, 6), ['Monsters have (360—400)% increased Critical Strike Chance', '+(41—45)% to Monster Critical Strike Multiplier'], ['Damage', 'Critical'], {}),
    ('Suffix', (16, 9, 6), ['Players have 60% less Recovery Rate of Life and Energy Shield'], ['Life', 'Defences', 'Energy Shield'], {}),
    ('Suffix', (16, 9, 6), ['Players cannot Regenerate Life, Mana or Energy Shield'], ['Life', 'Mana', 'Defences', 'Energy Shield'], {}),
    ('Suffix', (10, 6, 4), ['Area has patches of Burning Ground'], ['Damage', 'Elemental', 'Fire'], {}),
    ('Suffix', (10, 6, 4), ['Area has patches of Chilled Ground'], [], {}),
    ('Suffix', (10, 6, 4), ['Area has patches of Shocked Ground which increase Damage taken by 50%'], [], {}),
    ('Suffix', (10, 6, 4), ['Area has patches of desecrated ground'], ['Damage', 'Chaos'], {}),
    ('Suffix', (10, 6, 4), ['Area has patches of Consecrated Ground'], [], {}),
    ('Suffix', (13, 8, 5), ['Players are Cursed with Elemental Weakness'], ['Caster', 'Curse'], {}),
    ('Suffix', (13, 8, 5), ['Players are Cursed with Vulnerability'], ['Caster', 'Curse'], {}),
    ('Suffix', (13, 8, 5), ['Players are Cursed with Enfeeble'], ['Caster', 'Curse'], {}),
    ('Suffix', (13, 8, 5), ['Players are Cursed with Temporal Chains'], ['Caster', 'Curse'], {}),
    ('Suffix', (19, 11, 7), ['Players have (-12—-9)% to all maximum Resistances'], ['Elemental', 'Resistance'], {}),
    ('Suffix', (16, 9, 6), ['Monsters cannot be Leeched from'], [], {}),
    ('Suffix', (10, 6, 4), ['Monsters have 70% chance to Avoid Elemental Ailments'], ['Elemental', 'Fire', 'Cold', 'Lightning', 'Ailment'], {}),
    ('Suffix', (10, 6, 4), ['Monsters take (36—40)% reduced Extra Damage from Critical Strikes'], ['Damage', 'Critical'], {}),
    ('Suffix', (13, 8, 5), ['Players gain 50% reduced Flask Charges'], [], {}),
    ('Suffix', (13, 8, 5), ['Players have 30% less Armour', 'Players have 40% reduced Chance to Block'], ['Defences', 'Armour'], {}),
    ('Suffix', (13, 8, 5), ['Monsters have 50% increased Accuracy Rating', 'Players have -20% to amount of Suppressed Spell Damage Prevented'], ['Attack'], {}),
    ('Suffix', (13, 8, 5), ['Players have 25% less Area of Effect'], [], {}),
    ('Suffix', (13, 8, 5), ['Monsters gain a Frenzy Charge on Hit'], [], {}),
    ('Suffix', (13, 8, 5), ['Monsters gain an Endurance Charge on Hit'], [], {}),
    ('Suffix', (13, 8, 5), ['Monsters gain a Power Charge on Hit'], [], {}),
    ('Suffix', (10, 6, 4), ['Monsters Blind on Hit'], [], {}),
    ('Suffix', (10, 6, 4), ['Monsters Maim on Hit with Attacks'], [], {}),
    ('Suffix', (10, 6, 4), ['Monsters Hinder on Hit with Spells'], [], {}),
    ('Suffix', (10, 6, 4), ['Monsters steal Power, Frenzy and Endurance charges on Hit'], [], {}),
    ('Suffix', (13, 8, 5), ['Players have 40% less Cooldown Recovery Rate'], [], {}),
    ('Suffix', (10, 6, 4), ['Buffs on Players expire 70% faster'], [], {}),
    ('Suffix', (13, 8, 5), ['Players have 60% reduced effect of Non-Curse Auras from Skills'], [], {}),
    ('Suffix', (13, 8, 5), ['Players have 25% less Accuracy Rating'], [], {}),
    ('Suffix', (13, 8, 5), ['Area contains a Mirage'], [], {}),
    ('Suffix', (13, 8, 5), ['Area contains an Evocator of Beidat'], [], {}),
    ('Suffix', (13, 8, 5), ['Area contains an Evocator of Ghorr'], [], {}),
    ('Suffix', (13, 8, 5), ["Area contains an Evocator of K'Tash"], [], {}),
    ('Suffix', (13, 8, 5), ['Area contains a buried Pandemonium Sentinel'], [], {}),
    ('Suffix', (13, 8, 5), ['Area contains a buried Apex Sentinel'], [], {}),
    ('Suffix', (13, 8, 5), ['Area contains a buried Stalker Sentinel'], [], {}),
    ('Suffix', (13, 8, 5), ['Area contains a Mirror of Delirium'], [], {}),
    ('Suffix', (13, 8, 5), ['Area contains the Viridian Wildwood'], [], {}),
    ('Uber Prefix', (16, 56, 6), ["Monsters' skills Chain 3 additional times", "Monsters' Projectiles can Chain when colliding with Terrain"], [], {}),
    ('Uber Prefix', (19, 56, 7), ['Monsters have 100% increased Area of Effect', 'Monsters fire 2 additional Projectiles'], [], {}),
    ('Uber Prefix', (19, 56, 7), ['(30—40)% increased Monster Damage'], [], {}),
    ('Uber Prefix', (13, 8, 5), ['Monsters gain (70—80)% of Maximum Life as Extra Maximum Energy Shield'], [], {'maps': 35}),
    ('Uber Prefix', (16, 56, 6), ['Unique Bosses are Possessed'], [], {}),
    ('Uber Prefix', (13, 8, 5), ['Monsters have +100% chance to Suppress Spell Damage'], [], {'maps': 35}),
    ('Uber Prefix', (13, 8, 5), ['Monsters have +50% Chance to Block Attack Damage'], [], {'currency': 47}),
    ('Uber Prefix', (10, 8, 5), ['Rare Monsters have Physical Thorns reflecting 1500 Physical Damage', 'Rare Monsters have Elemental Thorns reflecting 2500 Elemental Damage'], [], {'currency': 47}),
    ('Uber Prefix', (13, 8, 5), ['(90—100)% more Monster Life'], [], {'currency': 47}),
    ('Uber Prefix', (13, 8, 5), ['(35—45)% increased number of Rare Monsters', 'Rare Monsters each have 1 additional Modifiers'], [], {}),
    ('Uber Prefix', (13, 8, 5), ['Monsters inflict 2 Grasping Vines on Hit'], [], {'maps': 40}),
    ('Uber Prefix', (13, 11, 5), ['Rare Monsters have Volatile Cores'], [], {'threads': 53}),
    ('Uber Prefix', (16, 36, 6), ['Monsters gain (180—200)% of their Physical Damage as Extra Damage of a random Element'], [], {}),
    ('Uber Prefix', (16, 36, 6), ['Monsters gain (80—100)% of their Physical Damage as Extra Chaos Damage'], [], {}),
    ('Uber Prefix', (19, 28, 7), ['(25—30)% increased Monster Movement Speed', '(35—45)% increased Monster Attack Speed', '(35—45)% increased Monster Cast Speed'], [], {}),
    ('Uber Prefix', (13, 8, 5), ['Players are assaulted by Bloodstained Sawblades'], [], {'currency': 47}),
    ('Uber Prefix', (16, 8, 20), ['Area contains Drowning Orbs'], [], {}),
    ('Uber Prefix', (13, 8, 5), ['+50% Monster Physical Damage Reduction', '+35% Monster Chaos Resistance', '+55% Monster Elemental Resistances'], [], {'maps': 35}),
    ('Uber Prefix', (13, 8, 5), ['All Monster Damage can Ignite, Freeze and Shock', 'Monsters Ignite, Freeze and Shock on Hit'], [], {'threads': 60}),
    ('Uber Prefix', (13, 11, 20), ['Rare monsters in area are Shaper-Touched'], [], {}),
    ('Uber Prefix', (13, 8, 20), ['Map Boss is accompanied by a Synthesis Boss'], [], {}),
    ('Uber Prefix', (13, 8, 20), ['Area contains Runes of the Searing Exarch'], [], {}),
    ('Uber Prefix', (19, 27, 5), ['Area contains Labyrinth Hazards'], [], {}),
    ('Uber Prefix', (16, 8, 5), ['Players have 40% less effect of Flasks applied to them'], [], {'currency': 47}),
    ('Uber Suffix', (13, 8, 5), ['Monsters have +1 to Maximum Power Charges', 'Monsters gain a Power Charge on Hit'], [], {'maps': 35}),
    ('Uber Suffix', (13, 8, 5), ['Monsters have +1 to Maximum Frenzy Charges', 'Monsters gain a Frenzy Charge on Hit'], [], {'maps': 35}),
    ('Uber Suffix', (13, 8, 5), ['Monsters have +1 to Maximum Endurance Charges', 'Monsters gain an Endurance Charge when hit'], [], {'maps': 35}),
    ('Uber Suffix', (19, 11, 20), ['Players have -20% to all maximum Resistances'], [], {}),
    ('Uber Suffix', (16, 56, 6), ['Monsters have (650—700)% increased Critical Strike Chance', '+(70—75)% to Monster Critical Strike Multiplier'], [], {}),
    ('Uber Suffix', (16, 49, 6), ['Monsters Poison on Hit', "All Damage from Monsters' Hits can Poison", 'Monsters have 100% increased Poison Duration'], [], {}),
    ('Uber Suffix', (16, 25, 6), ['Players have (50—60)% reduced Maximum total Life, Mana and Energy Shield Recovery per second from Leech'], [], {}),
    ('Uber Suffix', (13, 11, 6), ['Players are Cursed with Vulnerability', 'Players are Cursed with Temporal Chains', 'Players are Cursed with Elemental Weakness'], [], {'threads': 35}),
    ('Uber Suffix', (13, 35, 5), ['Players have (25—30)% less Area of Effect'], [], {}),
    ('Uber Suffix', (10, 28, 5), ['Monsters take (35—45)% reduced Extra Damage from Critical Strikes'], [], {}),
    ('Uber Suffix', (13, 8, 5), ['Unique Monsters have 1 random Shrine Buffs'], [], {'maps': 35}),
    ('Uber Suffix', (13, 8, 5), ['Monsters cannot be Stunned', "Monsters' Action Speed cannot be modified to below Base Value", "Monsters' Movement Speed cannot be modified to below Base Value"], [], {'currency': 47}),
    ('Uber Suffix', (13, 8, 5), ['Players are targeted by a Meteor when they use a Flask'], [], {'currency': 45}),
    ('Uber Suffix', (13, 8, 5), ['Players have (25—30)% less Defences'], [], {'threads': 35}),
    ('Uber Suffix', (10, 6, 4), ['Buffs on Players expire 100% faster'], [], {'threads': 35}),
    ('Uber Suffix', (19, 36, 6), ['Monster Damage Penetrates 15% Elemental Resistances'], [], {}),
    ('Uber Suffix', (16, 11, 20), ['Area contains Unstable Tentacle Fiends'], [], {}),
    ('Uber Suffix', (16, 12, 6), ['Debuffs on Monsters expire 100% faster'], [], {'currency': 64}),
    ('Uber Suffix', (13, 8, 20), ['The Maven interferes with Players'], [], {}),
    ('Uber Suffix', (19, 8, 5), ['25% chance for Rare Monsters to Fracture on death'], [], {}),
    ('Uber Suffix', (16, 27, 5), ['Auras from Player Skills which affect Allies also affect Enemies'], [], {}),
    ('Uber Suffix', (16, 8, 17), ['Rare monsters in area Temporarily Revive on death'], [], {}),
    ('Uber Suffix', (16, 8, 5), ['Area contains patches of moving Marked Ground, inflicting random Marks'], [], {'threads': 36}),
]

POEDB_INFO = [   # (category, modifier text, danger 1-5, what it does). The explanations and danger ratings are mine.
    ('Area and monster types', 'Area contains many Totems', 2, 'Fills the map with totems that support monsters or attack you. Often safe to ignore, but they add pressure in tight fights.'),
    ('Area and monster types', 'Area is inhabited by Skeletons', 1, 'Most monsters on the map are skeletons. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by Goatmen', 1, 'Most monsters on the map are goatmen. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by Sea Witches and their Spawn', 2, 'Most monsters on the map are Sea Witches and their Spawn. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by Undead', 1, 'Most monsters on the map are undead. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by ranged monsters', 2, 'Most monsters attack from a distance. Harder for melee builds, easier for builds that already fight at range.'),
    ('Area and monster types', 'Area is inhabited by Animals', 1, 'Most monsters on the map are animals. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by Demons', 2, 'Most monsters on the map are demons. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by Humanoids', 1, 'Most monsters on the map are humanoids. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by Solaris fanatics', 1, 'Most monsters on the map are Solaris fanatics. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by Lunaris fanatics', 1, 'Most monsters on the map are Lunaris fanatics. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by Ghosts', 1, 'Most monsters on the map are ghosts. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by Cultists of Kitava', 2, 'Most monsters on the map are Cultists of Kitava. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area is inhabited by Abominations', 2, 'Most monsters on the map are abominations. This changes who you fight, not how hard they hit, so pick the types your build handles best.'),
    ('Area and monster types', 'Area has increased monster variety', 1, 'Mixes extra monster types into the map. Mild.'),
    ('Packs and bosses', '#% increased number of Rare Monsters', 2, 'More rare monsters per map: more loot and more tough fights.'),
    ('Packs and bosses', 'Area contains two Unique Bosses', 3, 'Two map bosses instead of one, so the boss fights take longer and are more dangerous.'),
    ('Packs and bosses', 'Unique Boss deals #% increased Damage', 3, 'The map boss hits harder.'),
    ('Packs and bosses', 'Unique Boss has #% increased Attack and Cast Speed', 3, 'The map boss acts faster, leaving less time to react.'),
    ('Packs and bosses', 'Unique Boss has #% increased Life', 2, 'The map boss takes longer to kill.'),
    ('Packs and bosses', 'Unique Boss has #% increased Area of Effect', 3, "The map boss's attacks cover much more ground and are harder to dodge."),
    ('Packs and bosses', 'Unique Bosses are Possessed', 3, 'The map boss is possessed, which makes the fight harder.'),
    ('Packs and bosses', 'Rare Monsters have Physical Thorns reflecting # Physical Damage', 3, 'Each time you hit a rare monster it returns a fixed amount of physical damage to you, so builds that hit many times per second suffer.'),
    ('Packs and bosses', 'Rare Monsters have Elemental Thorns reflecting # Elemental Damage', 3, 'Each time you hit a rare monster it returns a fixed amount of elemental damage to you, so builds that hit many times per second suffer.'),
    ('Monster damage', "Monsters' skills Chain # additional times", 3, 'Monster projectiles chain extra times, so they are harder to avoid in a crowd.'),
    ('Monster damage', 'Monsters fire # additional Projectiles', 4, 'Ranged monsters throw extra projectiles, multiplying the damage you take from them.'),
    ('Monster damage', '#% increased Monster Damage', 4, 'Every monster hit does more damage.'),
    ('Monster damage', 'Monsters deal #% extra Physical Damage as Fire', 3, 'Adds a fire portion to monster hits. Fine with capped fire resistance, rough without it.'),
    ('Monster damage', 'Monsters deal #% extra Physical Damage as Cold', 3, 'Adds a cold portion to monster hits. Needs capped cold resistance.'),
    ('Monster damage', 'Monsters deal #% extra Physical Damage as Lightning', 3, 'Adds a lightning portion to monster hits. Needs capped lightning resistance.'),
    ('Monster damage', 'Monsters gain #% of their Physical Damage as Extra Chaos Damage', 3, 'Adds a chaos portion to monster hits. Chaos resistance matters here.'),
    ('Monster damage', 'Monsters Inflict Withered for # seconds on Hit', 3, 'Withered stacks on you and makes you take more chaos damage while it lasts.'),
    ('Monster damage', '#% increased Monster Movement Speed', 3, 'Monsters move faster, so they close in quickly and are harder to kite.'),
    ('Monster damage', '#% increased Monster Attack Speed', 3, 'Monsters attack faster, so you take more hits.'),
    ('Monster damage', '#% increased Monster Cast Speed', 3, 'Monsters cast faster, so you take more spell hits.'),
    ('Monster damage', 'Monsters have a #% chance to Ignite, Freeze and Shock on Hit', 3, 'Monster hits can inflict all three elemental ailments. Ailment protection handles it.'),
    ('Monster damage', 'All Monster Damage from Hits always Ignites', 3, 'Every monster hit ignites you. You need ignite protection or high fire resistance.'),
    ('Monster damage', "Monsters' Attacks have #% chance to Impale on Hit", 3, 'Monster attacks can impale you, so physical hits come back for extra damage.'),
    ('Monster defences', 'Monsters are Hexproof', 2, 'Curses do nothing to monsters. Bad for curse-based builds.'),
    ('Monster defences', '#% less effect of Curses on Monsters', 2, 'Curses are much weaker against monsters. Bad for curse-based builds.'),
    ('Monster defences', '#% more Monster Life', 3, 'Monsters have more life and take longer to kill. Hurts builds with low damage.'),
    ('Monster defences', 'Monsters cannot be Stunned', 2, 'Stuns do nothing. Builds that rely on stunning to stay safe lose that tool.'),
    ('Monster defences', '+#% Monster Physical Damage Reduction', 3, 'Monsters take less physical damage, which weakens physical builds.'),
    ('Monster defences', 'Monsters cannot be Taunted', 1, 'Taunt does not work on monsters. Only matters for taunt-based builds.'),
    ('Monster defences', "Monsters' Action Speed cannot be modified to below Base Value", 3, 'Slows and chills cannot slow monsters. Bad for builds that rely on slowing.'),
    ('Monster defences', "Monsters' Movement Speed cannot be modified to below Base Value", 3, 'Chill and slow effects cannot reduce monster movement speed.'),
    ('Monster defences', '+#% Monster Chaos Resistance', 3, 'Monsters resist chaos damage more, which weakens chaos and poison builds.'),
    ('Monster defences', '+#% Monster Elemental Resistances', 3, 'Monsters resist elemental damage more, which weakens elemental builds.'),
    ('Monster defences', 'Monsters have a #% chance to avoid Poison, Impale, and Bleeding', 2, 'Poison, impale and bleed land less often, which hurts builds that depend on them.'),
    ('Monster defences', 'Monsters have +#% chance to Suppress Spell Damage', 3, 'Monsters take less damage from some of your spell hits, which hurts spell builds.'),
    ('Monster defences', 'Monsters gain #% of Maximum Life as Extra Maximum Energy Shield', 3, 'Gives monsters an extra energy shield layer so they take longer to kill. Damage that bypasses energy shield copes best.'),
    ('Packs and bosses', '#% increased Magic Monsters', 1, 'More magic monsters per map: more density and loot, with only a small rise in danger.'),
    ('Player penalties', 'Players cannot inflict Exposure', 2, 'You cannot apply exposure, which normally lowers enemy resistances. Hurts builds that rely on it.'),
    ('Monster damage', 'Monsters have #% increased Area of Effect', 3, 'Monster slams and blasts cover more ground and are harder to step out of.'),
    ('Area and monster types', 'Area has patches of Shocked Ground which increase Damage taken by #%', 3, 'Shocked ground makes you take more damage while you stand on it.'),
    ('Area and monster types', 'Area has patches of Consecrated Ground', 1, 'Adds patches of consecrated ground, which is normally a benefit rather than a hazard.'),
    ('Monster defences', 'Monsters cannot be Leeched from', 3, 'You cannot leech life or mana from monsters, which hurts leech-based builds.'),
    ('Monster defences', 'Monsters take #% reduced Extra Damage from Critical Strikes', 3, 'Your critical strikes do less extra damage to monsters, which weakens crit builds.'),
    ('Player penalties', 'Players gain #% reduced Flask Charges', 3, 'You gain flask charges more slowly, so flasks are ready less often.'),
    ('Monster damage', 'Monsters have #% increased Accuracy Rating', 2, 'Monsters hit you more often. Mostly matters for evasion builds.'),
    ('Monster defences', 'Monsters gain an Endurance Charge on Hit', 2, 'Monsters gain endurance charges as they hit you, so they take less damage over a fight.'),
    ('Monster damage', 'Monsters Blind on Hit', 2, 'Monster hits blind you, so you miss more attacks.'),
    ('Monster damage', 'Monsters Maim on Hit with Attacks', 2, 'Monster attacks maim you, which slows you down and makes you take more physical damage.'),
    ('Monster damage', 'Monsters Hinder on Hit with Spells', 2, 'Monster spells hinder you, which slows your movement.'),
    ('Monster damage', 'Monsters steal Power, Frenzy and Endurance charges on Hit', 3, 'Monsters take your charges when they hit you, which hurts charge-based builds.'),
    ('Player penalties', 'Players have #% reduced effect of Non-Curse Auras from Skills', 3, 'Your auras are weaker, so builds that rely on auras lose power.'),
    ('Area and monster types', 'Area contains a Mirage', 2, 'Adds the Mirage encounter to the map. Optional extra content with its own fights and rewards.'),
    ('Area and monster types', 'Area contains an Evocator of Beidat', 2, 'Adds an Evocator of Beidat encounter to the map. Extra content with its own fights and rewards.'),
    ('Area and monster types', 'Area contains an Evocator of Ghorr', 2, 'Adds an Evocator of Ghorr encounter to the map. Extra content with its own fights and rewards.'),
    ('Area and monster types', "Area contains an Evocator of K'Tash", 2, "Adds an Evocator of K'Tash encounter to the map. Extra content with its own fights and rewards."),
    ('Area and monster types', 'Area contains a buried Pandemonium Sentinel', 2, 'Adds a buried Pandemonium Sentinel to dig up and fight. Extra content with its own rewards.'),
    ('Area and monster types', 'Area contains a buried Apex Sentinel', 2, 'Adds a buried Apex Sentinel to dig up and fight. Extra content with its own rewards.'),
    ('Area and monster types', 'Area contains a buried Stalker Sentinel', 2, 'Adds a buried Stalker Sentinel to dig up and fight. Extra content with its own rewards.'),
    ('Area and monster types', 'Area contains a Mirror of Delirium', 2, 'Adds a Mirror of Delirium, which starts a Delirium encounter. Extra content with its own fights and rewards.'),
    ('Area and monster types', 'Area contains the Viridian Wildwood', 2, 'Adds the Viridian Wildwood encounter to the map. Extra content with its own fights and rewards.'),
    ('Monster damage', "Monsters' Projectiles can Chain when colliding with Terrain", 3, 'Monster projectiles bounce off walls and terrain, so cover is less reliable.'),
    ('Monster defences', 'Monsters have +#% Chance to Block Attack Damage', 3, 'Monsters block more of your attacks, so attack builds lose damage.'),
    ('Packs and bosses', 'Rare Monsters each have # additional Modifiers', 4, 'Rare monsters get extra modifiers, so each one can be much nastier.'),
    ('Monster damage', 'Monsters inflict # Grasping Vines on Hit', 3, 'Monster hits put stacking grasping vines on you, a debuff that gets worse the more you collect.'),
    ('Packs and bosses', 'Rare Monsters have Volatile Cores', 3, 'Rare monsters come with volatile cores that can explode and hurt you.'),
    ('Monster damage', 'Monsters gain #% of their Physical Damage as Extra Damage of a random Element', 4, "Adds a random element's damage to monster hits, so you need all your resistances capped."),
    ('Area and monster types', 'Area contains Drowning Orbs', 3, 'Adds drowning orbs to the map, an extra hazard.'),
    ('Monster damage', 'All Monster Damage can Ignite, Freeze and Shock', 3, 'All monster damage can cause ignite, freeze and shock, so ailment protection matters.'),
    ('Monster damage', 'Monsters Ignite, Freeze and Shock on Hit', 4, 'Monster hits inflict ignite, freeze and shock automatically. You need protection from all three.'),
    ('Packs and bosses', 'Rare monsters in area are Shaper-Touched', 3, 'Rare monsters get Shaper-touched abilities, which makes them tougher.'),
    ('Packs and bosses', 'Map Boss is accompanied by a Synthesis Boss', 3, 'A second boss from the Synthesis encounters joins the map boss.'),
    ('Area and monster types', 'Area contains Runes of the Searing Exarch', 3, 'Adds Searing Exarch runes to the map, an extra hazard with its own encounter.'),
    ('Area and monster types', 'Area contains Labyrinth Hazards', 2, 'Adds labyrinth traps and hazards to the map.'),
    ('Player penalties', 'Players have #% less effect of Flasks applied to them', 3, 'Your flasks do less, so builds that depend on flasks lose power.'),
    ('Monster damage', 'Monsters have #% increased Poison Duration', 2, 'Poison on you lasts longer.'),
    ('Player penalties', 'Players have #% reduced Maximum total Life, Mana and Energy Shield Recovery per second from Leech', 4, 'Your leech can recover much less per second, which cripples leech-based builds.'),
    ('Packs and bosses', 'Unique Monsters have # random Shrine Buffs', 2, 'Unique monsters start with random shrine buffs, such as extra speed or damage.'),
    ('Player penalties', 'Players are targeted by a Meteor when they use a Flask', 4, 'Using a flask calls a meteor down on you, so flask-heavy builds take constant damage.'),
    ('Player penalties', 'Players have #% less Defences', 4, 'Your armour, evasion and energy shield are all reduced.'),
    ('Monster damage', 'Monster Damage Penetrates #% Elemental Resistances', 4, 'Monster elemental hits ignore part of your resistances, so being capped is not enough.'),
    ('Area and monster types', 'Area contains Unstable Tentacle Fiends', 3, 'Adds unstable tentacle fiends that explode when they die.'),
    ('Monster defences', 'Debuffs on Monsters expire #% faster', 2, 'Curses and other debuffs you place on monsters run out sooner.'),
    ('Area and monster types', 'The Maven interferes with Players', 3, 'The Maven interferes with you during the map, adding extra hazards.'),
    ('Packs and bosses', '#% chance for Rare Monsters to Fracture on death', 3, 'Rare monsters can fracture on death, which adds extra enemies to deal with.'),
    ('Player penalties', 'Auras from Player Skills which affect Allies also affect Enemies', 4, 'Your auras also buff nearby enemies, which is dangerous for aura builds.'),
    ('Packs and bosses', 'Rare monsters in area Temporarily Revive on death', 3, 'Rare monsters come back to life briefly after dying, so you have to kill them twice.'),
    ('Area and monster types', 'Area contains patches of moving Marked Ground, inflicting random Marks', 3, 'Moving patches of ground put random marks on you.'),
]

MAP_MODS = [   # FROM MEMORY, not checked against poedb. Anything poedb also lists is ignored in favour of poedb.
    ('Player penalties', 'Players have #% reduced Chance to Block', 3,
     'Cuts your block chance. It only really hurts builds that rely on blocking.'),
    ('Player penalties', 'Players have #% less Armour', 3,
     'Lowers your armour, so physical hits do more damage. Armour builds feel it most.'),
    ('Player penalties', 'Players have -#% to amount of Suppressed Spell Damage Prevented', 3,
     'Suppressed spells are prevented less, so suppression builds take noticeably more spell damage.'),
    ('Player penalties', 'Players have #% less Cooldown Recovery Rate', 3,
     'Skills with cooldowns, such as movement and guard skills, come back slower.'),
    ('Player penalties', 'Buffs on Players expire #% faster', 3,
     'Your timed buffs, including flask effects, run out sooner. Hurts builds that lean on short buffs.'),
    ('Player penalties', 'Players have #% less Accuracy Rating', 2,
     'You miss more attacks. Spell builds and builds with spare accuracy barely notice.'),
    ('Player penalties', 'Players are Cursed with Enfeeble', 4,
     'Enfeeble lowers your accuracy and your damage output, so clear speed and boss damage both drop.'),
    ('Player penalties', 'Players cannot Regenerate Life, Mana or Energy Shield', 4,
     'Turns off passive regeneration. You depend on leech, flasks and on-hit recovery instead.'),
    ('Player penalties', 'Players are Cursed with Temporal Chains', 4,
     'Slows your action speed, so you move, attack and cast more slowly. Hurts almost every build.'),
    ('Player penalties', 'Players are Cursed with Vulnerability', 4,
     'You take more physical damage while cursed. Dangerous with low physical mitigation.'),
    ('Player penalties', 'Players are Cursed with Elemental Weakness', 4,
     'Lowers your elemental resistances, so fire, cold and lightning hits hurt more.'),
    ('Player penalties', 'Players have #% less Recovery Rate of Life and Energy Shield', 4,
     'Healing and energy shield recovery over time is much slower.'),
    ('Player penalties', 'Players have Elemental Equilibrium', 3,
     'Elemental hits you land make enemies tougher against the other elements. Punishes mixed-element builds.'),
    ('Player penalties', 'Players have -#% to all maximum Resistances', 5,
     'Lowers your maximum resistances, so every elemental and chaos hit does more. Very dangerous for any capped build.'),
    ('Player penalties', 'Players have #% less Area of Effect', 2,
     'Your area skills cover less ground. Annoying for builds that clear with big areas.'),
    ('Player penalties', 'Players are assaulted by Bloodstained Sawblades', 4,
     'Sawblades sweep the map and hit you for heavy damage. Weak defences get chewed through.'),
    ('Monster damage', 'Monsters deal #% extra Physical Damage as Fire', 3,
     'Adds a fire portion to monster hits. Fine with capped fire resistance, rough without it.'),
    ('Monster damage', 'Monsters deal #% extra Physical Damage as Cold', 3,
     'Adds a cold portion to monster hits. Needs capped cold resistance.'),
    ('Monster damage', 'Monsters deal #% extra Physical Damage as Lightning', 3,
     'Adds a lightning portion to monster hits. Needs capped lightning resistance.'),
    ('Monster damage', 'Monsters have #% increased Critical Strike Chance', 4,
     'Monsters crit far more often. Without protection from crit damage every hit is a gamble.'),
    ('Monster damage', '+#% to Monster Critical Strike Multiplier', 3,
     'Monster crits hit harder. Matters most when paired with extra crit chance.'),
    ('Monster damage', 'Monsters fire # additional Projectiles', 4,
     'Ranged monsters throw extra projectiles, multiplying the damage you take from them.'),
    ('Monster damage', "Monsters' skills Chain # additional times", 3,
     'Monster projectiles chain extra times, so they are harder to avoid in a crowd.'),
    ('Monster damage', 'All Monster Damage from Hits always Ignites', 3,
     'Every monster hit ignites you. You need ignite protection or high fire resistance.'),
    ('Monster damage', "All Damage from Monsters' Hits can Poison", 3,
     'Monster hits can poison you. Chaos resistance and poison protection help.'),
    ('Monster damage', 'Monsters Poison on Hit', 3,
     'Monster hits poison you automatically.'),
    ('Monster damage', 'Monsters gain #% of Maximum Life as Extra Maximum Energy Shield', 3,
     'Gives monsters an extra energy shield layer so they take longer to kill. Damage that bypasses energy shield copes best.'),
    ('Monster defences', 'Monsters have +# to Maximum Endurance Charges', 2,
     'Monsters can hold more endurance charges, which makes them take less damage.'),
    ('Monster defences', 'Monsters gain an Endurance Charge when hit', 2,
     'Monsters gain endurance charges as you hit them, so they get tougher during a fight.'),
    ('Monster defences', 'Monsters have +# to Maximum Frenzy Charges', 3,
     'Monsters can hold more frenzy charges, which makes them faster and harder hitting.'),
    ('Monster defences', 'Monsters gain a Frenzy Charge on Hit', 3,
     'Monsters build frenzy charges as they hit you, ramping up their speed and damage.'),
    ('Monster defences', 'Monsters have +# to Maximum Power Charges', 3,
     'Monsters can hold more power charges, which raises their crit chance.'),
    ('Monster defences', 'Monsters gain a Power Charge on Hit', 3,
     'Monsters build power charges as they hit you, ramping up their crit chance.'),
    ('Monster defences', 'Monsters cannot be Stunned', 2,
     'Stuns do nothing. Builds that rely on stunning to stay safe lose that tool.'),
    ('Monster defences', "Monsters' Action Speed cannot be modified to below Base Value", 3,
     'Slows and chills cannot slow monsters. Bad for builds that rely on slowing.'),
    ('Monster defences', "Monsters' Movement Speed cannot be modified to below Base Value", 3,
     'Chill and slow effects cannot reduce monster movement speed.'),
    ('Monster defences', 'Monsters have #% chance to Avoid Elemental Ailments', 2,
     'Ignite, freeze and shock land less often, which hurts ailment-based builds.'),
    ('Monster defences', 'Monsters are Hexproof', 2,
     'Curses do nothing to monsters. Bad for curse-based builds.'),
    ('Monster defences', 'Monsters cannot be Taunted', 1,
     'Taunt does not work on monsters. Only matters for taunt-based builds.'),
    ('Packs and bosses', 'Unique Boss deals #% increased Damage', 3,
     'The map boss hits harder.'),
    ('Packs and bosses', 'Unique Boss has #% increased Attack and Cast Speed', 3,
     'The map boss acts faster, leaving less time to react.'),
    ('Packs and bosses', 'Unique Boss has #% increased Life', 2,
     'The map boss takes longer to kill.'),
    ('Packs and bosses', 'Unique Boss has #% increased Area of Effect', 3,
     "The map boss's attacks cover more ground."),
    ('Packs and bosses', 'Unique Monsters have a random Shrine Buff', 2,
     'Unique monsters start with a random shrine buff, such as extra speed or damage.'),
    ('Packs and bosses', 'Magic Monster Packs each have a Bloodline Mod', 3,
     'Magic packs get bloodline modifiers, which are strong extra buffs.'),
    ('Area and monster types', 'Area has patches of Burning Ground', 2,
     'Burning ground damages you over time while you stand in it.'),
    ('Area and monster types', 'Area has patches of Chilled Ground', 2,
     'Chilled ground slows you down while you stand in it.'),
    ('Area and monster types', 'Area has patches of Desecrated Ground', 2,
     'Desecrated ground damages you over time while you stand in it.'),
    ('Area and monster types', 'Area contains many Totems', 2,
     'Fills the map with totems that help monsters or attack you.'),
    ('Area and monster types', 'Area has increased monster variety', 1,
     'Adds extra monster types to the map. Mild.'),
]

LEARNED_NOTE = "Added from a map you copied. No description yet."

CHEAT_SHEET = [
    ('"..."', "Quotes make one search term. Several quoted terms must all match (AND)."),
    ("a|b", "Either a or b (OR)."),
    ("!", "At the start of a term: the map must NOT match anything in that term."),
    (".*", "Any run of characters on the same line. Used between a label and its number."),
    (".", "Any single character."),
    ("\\d", "A digit."),
    ("[5-9]", "One digit from 5 to 9."),
    ("(9.|\\d..)%", "A number of 90 or more before a % sign: a 9 plus one digit, or any three digits."),
    ("m rar, cy:, k size", "Short pieces of text that find a stat line, like Item Rarity, More Currency or Pack Size."),
    ("250", "The stash search box takes at most 250 characters. The roller has no limit."),
]

_NUM = re.compile(r"\(-?\d+(?:\.\d+)?[-\u2013\u2014]-?\d+(?:\.\d+)?\)"
                  r"|\d+(?:\.\d+)?(?:\(\d+(?:\.\d+)?[-\u2013\u2014]\d+(?:\.\d+)?\))?")


def _num_sub(mt):
    # a range written with a leading minus, such as (-12-9), means the value is negative
    return "-#" if mt.group(0).startswith("(-") else "#"
_UNSCALABLE = re.compile(r"\s*[\u2014\u2013-]\s*Unscalable Value\s*$", re.I)
_STAT_LINE = re.compile(r"^[A-Za-z' ]+:\s*[+-]?\d")
_SKIP_LINE = re.compile(r"^(Item Class|Rarity|Map Tier|Item Level|Monster Level|Quality|"
                        r"Travel to a Map|Corrupted|Unidentified|Mirrored|Requirements|Level:)", re.I)
SUB_SAFE, SUB_SHORT, SUB_MAX = 6, 4, 18
_SUB_OK = re.compile(r"^[a-z' ,:%-]+$")


def to_template(text):
    """'Monsters gain 79(70-80)% of ...' -> 'Monsters gain #% of ...'"""
    t = _UNSCALABLE.sub("", text.strip())
    t = _NUM.sub(_num_sub, t)
    return re.sub(r"\s+", " ", t).strip()


def norm_mod(text):
    return to_template(text).lower()


def extract_mod_lines(text):
    """Modifier lines from copied map text (works for normal and advanced copies)."""
    sections, cur = [], []
    for raw in text.splitlines():
        s = raw.strip()
        if s == "--------":
            sections.append(cur)
            cur = []
        else:
            cur.append(s)
    sections.append(cur)
    out, seen = [], set()
    for sec in sections[1:]:           # the first block is class / rarity / name / base
        for s in sec:
            if (not s or s.startswith("{") or (s.startswith("(") and s.endswith(")"))
                    or _SKIP_LINE.match(s) or _STAT_LINE.match(s)):
                continue
            k = norm_mod(s)
            if k not in seen:
                seen.add(k)
                out.append(s)
    return out


_BONUS_RES = [
    ("atlas", re.compile(r"^(\d+)% increased Atlas Drops in this Area\s*$", re.I)),
    ("rarity", re.compile(r"^(\d+)% increased Rarity of Items found in this Area\s*$", re.I)),
    ("pack", re.compile(r"^(\d+)% increased Pack size(.*)$", re.I)),
]
_MORE_RE = re.compile(r"^(\d+)% more ([A-Za-z ]+?) found in Area\s*$", re.I)
_WEIGHT_PREFIX = re.compile(r"^\d{3,}(?=[A-Za-z(+\-])")     # 10011Area ... -> Area ...
_GLUED_PERCENT = re.compile(r"^\d{3,}(?=\d{2}%)")           # 301125% chance -> 25% chance
_INTERNAL_LINE = re.compile(r"\[\d+\]\s*(.*)$")
_TAG_WORD = re.compile(r"[A-Z][a-z]+(?: [A-Z][a-z]+)*")


def parse_poedb_text(text, kind="Prefix"):
    """Read text copied from a poedb modifier table into a list of modifiers.
    Each: {kind, lines, bonus=(atlas drops, item rarity, pack size), more={maps/currency/threads: %}, tags}.
    Handles weight numbers stuck to the front of a line, rows where the modifier text comes after
    the bonus lines, tags written after an internal [n] line, and extra 'more X found' lines."""
    out, lines, bonus = [], [], {}
    orphan = None        # bonus block seen before its modifier text

    def flush(tags=""):
        nonlocal lines, bonus, orphan
        tag_list = _TAG_WORD.findall(tags.strip())
        if lines:
            out.append(dict(kind=kind, lines=lines, tags=tag_list, more={},
                            bonus=(bonus.get("atlas", 0), bonus.get("rarity", 0), bonus.get("pack", 0))))
        elif bonus:
            orphan = (bonus.get("atlas", 0), bonus.get("rarity", 0), bonus.get("pack", 0), tag_list)
        lines, bonus = [], {}

    for raw in text.splitlines():
        t = raw.strip()
        if not t or re.fullmatch(r"(Base )?(Uber )?(Prefix|Suffix)(es)?", t, re.I) or re.fullmatch(r"\d+Total", t):
            continue
        t = _GLUED_PERCENT.sub("", _WEIGHT_PREFIX.sub("", t))
        mm = _MORE_RE.match(t)
        if mm:
            if out and not lines and not bonus:
                out[-1]["more"][mm.group(2).strip().lower()] = int(mm.group(1))
            continue
        for name, rx in _BONUS_RES:
            mt = rx.match(t)
            if mt:
                bonus[name] = int(mt.group(1))
                if name == "pack":
                    flush(mt.group(2))
                break
        else:
            mi = _INTERNAL_LINE.search(t)
            if mi:
                extra = _TAG_WORD.findall(mi.group(1).strip())
                if extra and out and not out[-1]["tags"]:
                    out[-1]["tags"] = extra
                continue
            if orphan is not None and not lines:
                a, r, p, tg = orphan
                out.append(dict(kind=kind, lines=[t], tags=tg, more={}, bonus=(a, r, p)))
                orphan = None
            else:
                lines.append(t)
    flush()
    return out


def categorize(lines):
    """Rough category for a modifier that has no hand-written entry."""
    t = " ".join(lines).lower()
    if any(w in t for w in ("unique boss", "rare monsters", "magic monster", "unique monsters", "number of rare")):
        return "Packs and bosses"
    if t.startswith("area ") or "area is inhabited" in t or "area has" in t or "area contains" in t:
        return "Area and monster types"
    if "player" in t:
        return "Player penalties"
    if any(w in t for w in ("resistance", "damage reduction", "life", "energy shield", "stunned", "taunted",
                            "cannot be modified", "hexproof", "curses", "avoid", "suppress")):
        return "Monster defences"
    return "Monster damage"


def auto_explain(aff):
    tags = ", ".join(aff.get("tags", []))
    return (f"Imported from poedb ({aff.get('kind', 'modifier')}). No description yet."
            + (f" Tags: {tags}." if tags else ""))


def build_rows(imported_affixes=(), custom_mods=()):
    """All modifiers as one row per modifier line, keyed by the line's lowercase template."""
    info = {norm_mod(t): (c, d, e) for c, t, d, e in POEDB_INFO}
    mem_info = {norm_mod(t): (c, d, e) for c, t, d, e in MAP_MODS}
    rows = {}

    def add_affix(aff, source):
        for line in aff["lines"]:
            tpl = to_template(line)
            key = tpl.lower()
            row = rows.get(key)
            if row is None:
                cat, dng, exp = (info.get(key) or mem_info.get(key)
                                 or (categorize(aff["lines"]), 2, auto_explain(aff)))
                row = dict(key=key, text=tpl, category=cat, danger=dng, explain=exp,
                           source=source, affixes=[])
                rows[key] = row
            entry = dict(kind=aff.get("kind", ""), lines=[to_template(x) for x in aff["lines"]],
                         bonus=tuple(aff.get("bonus", (0, 0, 0))), tags=list(aff.get("tags", [])),
                         more=dict(aff.get("more", {})))
            if entry not in row["affixes"]:
                row["affixes"].append(entry)

    for kind, bonus, lines, tags, more in POEDB_AFFIXES:
        add_affix(dict(kind=kind, bonus=bonus, lines=lines, tags=tags, more=more), "poedb")
    for aff in (imported_affixes or []):
        try:
            add_affix(aff, "imported")
        except Exception:
            continue
    for cat, text, danger, explain in MAP_MODS:
        key = norm_mod(text)
        if key not in rows:
            rows[key] = dict(key=key, text=to_template(text), category=cat, danger=danger,
                             explain=explain, source="seen" if key in SEEN_ON_MAP else "memory",
                             affixes=[])
    for m in (custom_mods or []):
        try:
            key = norm_mod(m["text"])
            if key not in rows:
                rows[key] = dict(key=key, text=to_template(m["text"]), category="Custom (learned)",
                                 danger=int(m.get("danger", 2)), explain=m.get("explain", LEARNED_NOTE),
                                 source="learned", affixes=[])
        except Exception:
            continue
    return rows


# Lines from my memory list that appear on a real map you pasted into the chat.
SEEN_ON_MAP = {
    "players are assaulted by bloodstained sawblades",
    "monsters have +# to maximum endurance charges",
    "monsters gain an endurance charge when hit",
    "unique monsters have a random shrine buff",
}

SOURCE_NOTE = {
    "seen": "seen on a real map you pasted (not on poedb's top-tier list)",
    "poedb": "poedb (checked)",
    "imported": "poedb text you imported",
    "memory": "from memory, NOT checked against poedb",
    "learned": "copied from one of your maps",
}


def number_ge(n):
    """Regex (no % sign) for an integer >= n, 1..999, for lines such as 'Item Rarity: +46%'."""
    n = max(1, min(int(n), 999))

    def ge(digits):
        d, rest = digits[0], digits[1:]
        head = "9" if d == "9" else f"[{d}-9]"
        if not rest:
            return head if d != "0" else "[0-9]"
        if set(rest) <= {"0"}:
            return head + "." * len(rest)
        sub = ge(rest)
        out = [d + (f"({sub})" if "|" in sub else sub)]
        if d != "9":
            nxt = int(d) + 1
            out.append(("9" if nxt == 9 else f"[{nxt}-9]") + "." * len(rest))
        return "|".join(out)

    alts = []
    if n <= 9:
        alts.append(ge(str(n)))
    if n <= 99:
        alts.append(ge(str(max(n, 10))))
    if n <= 100:
        alts.append("\\d..")
    else:
        alts.append(ge(str(n)))
    return "(" + "|".join(alts) + ")"


def _frag_subs(frag, lo, hi):
    out, n = set(), len(frag)
    for length in range(lo, min(hi, n) + 1):
        for i in range(n - length + 1):
            piece = frag[i:i + length]
            if piece[0] == " " or piece[-1] == " ":
                continue
            if _SUB_OK.match(piece):
                out.add(piece)
    return out


def _subs_of(text, lo, hi=SUB_MAX):
    out = set()
    for frag in text.split("#"):
        out |= _frag_subs(frag, lo, hi)
    return out


class PieceIndex:
    """Finds short search pieces that match chosen modifiers and nothing else we know of."""

    def __init__(self, keys, min_len=SUB_SAFE):
        self.min_len = min_len
        self.subs, self.idx, self.corpus = {}, {}, []
        for k in keys:
            self.subs[k] = _subs_of(k, min_len)
            for piece in self.subs[k]:
                self.idx.setdefault(piece, set()).add(k)
            self.corpus.append(k)
        for i, line in enumerate(BACKGROUND_LINES):
            for piece in _subs_of(line, min_len):
                self.idx.setdefault(piece, set()).add(f"\0bg{i}")
            self.corpus.append(line)

    def _pair(self, key, targets):
        """Fallback for text shared with other mods: two pieces joined by .* around the number."""
        frags = [f for f in key.split("#") if len(f.strip()) >= 3]
        if len(frags) < 2:
            return None
        lo = 4 if self.min_len >= SUB_SAFE else 3
        first = sorted(_frag_subs(frags[0], lo, 10), key=lambda t: (len(t), t))
        last = sorted(_frag_subs(frags[-1], lo, 10), key=lambda t: (len(t), t))
        combos = sorted(((a, b) for a in first for b in last if len(a) + len(b) >= self.min_len),
                        key=lambda ab: (len(ab[0]) + len(ab[1]), ab))
        samples = [(c, c.replace("#", "25")) for c in self.corpus]
        own = key.replace("#", "25")
        for a, b in combos[:4000]:
            rx = re.compile(a + ".*" + b)
            if not rx.search(own):
                continue
            if all(c in targets or not rx.search(smp) for c, smp in samples):
                return a + ".*" + b
        return None

    def pick(self, targets):
        """(pieces, uncovered): few pieces that together match every target and nothing else."""
        targets = set(targets)
        groups = {}
        for k in targets:
            for piece in self.subs.get(k, ()):
                owners = self.idx[piece]
                if owners <= targets:
                    sig = frozenset(owners)
                    cur = groups.get(sig)
                    if cur is None or (len(piece), piece) < (len(cur), cur):
                        groups[sig] = piece
        uncovered, chosen = set(targets), []
        while uncovered:
            best = None
            for sig, piece in groups.items():
                gain = len(sig & uncovered)
                if gain:
                    score = (gain / (len(piece) + 1), -len(piece), piece)
                    if best is None or score > best[0]:
                        best = (score, piece, sig)
            if best is None:
                break
            chosen.append(best[1])
            uncovered -= best[2]
        for k in sorted(uncovered):
            piece = self._pair(k, targets)
            if piece:
                chosen.append(piece)
                uncovered.discard(k)
        return sorted(set(chosen)), uncovered


def generate_regex(pieces, avoid, want, want_and, nums, opt10):
    """Returns (terms, warnings). terms = [(quoted search term, plain-English meaning)]."""
    terms, warnings = [], []
    if avoid:
        chosen, left = pieces.pick(avoid)
        if chosen:
            terms.append(('"!' + "|".join(chosen) + '"',
                          f"Skip maps that have any of the {len(avoid) - len(left)} modifier(s) you avoid"))
        for k in left:
            warnings.append(f"Cannot isolate: {k}")
    if want:
        if want_and:
            for k in sorted(want):
                chosen, left = pieces.pick({k})
                if chosen:
                    terms.append(('"' + chosen[0] + '"', f"Must have: {k}"))
                else:
                    warnings.append(f"Cannot isolate: {k}")
        else:
            chosen, left = pieces.pick(want)
            if chosen:
                terms.append(('"' + "|".join(chosen) + '"',
                              f"Must have at least one of the {len(want) - len(left)} modifier(s) you want"))
            for k in left:
                warnings.append(f"Cannot isolate: {k}")
    for name, frag, _ in STAT_LABELS:
        v = nums.get(name)
        if not v:
            continue
        n = (v // 10) * 10 if opt10 else v
        if n <= 0:
            continue
        terms.append((f'"{frag}.*{number_ge(n)}%"', f"{name} is at least {n}%"))
    return terms, warnings


def builder_card(parent, title):
    outer = tk.Frame(parent, bg=BORDER)
    inner = ttk.Frame(outer, style="Card.TFrame", padding=12)
    inner.pack(fill="both", expand=True, padx=1, pady=1)
    ttk.Label(inner, text=title, style="Title.TLabel").grid(
        row=0, column=0, columnspan=8, sticky="w", pady=(0, 8))
    return outer, inner


class MapRegexBuilder(tk.Toplevel):
    """A movable second window for building map regex from avoid / want lists."""
    LIMIT = 250

    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Map Regex Builder")
        self.configure(bg=BG)
        self.geometry("1140x860")
        self.minsize(1000, 740)
        try:
            self.attributes("-topmost", bool(app.vars["on_top"].get()))
        except Exception:
            pass

        st = app.builder_state if isinstance(app.builder_state, dict) else {}
        self.state_of = {}
        for k in st.get("avoid", []):
            self.state_of[str(k)] = "avoid"
        for k in st.get("want", []):
            self.state_of[str(k)] = "want"
        self.want_and = tk.BooleanVar(value=bool(st.get("and", False)))
        self.opt10 = tk.BooleanVar(value=bool(st.get("opt10", True)))
        self.short_pieces = tk.BooleanVar(value=bool(st.get("short", False)))
        saved_nums = st.get("nums", {}) if isinstance(st.get("nums", {}), dict) else {}
        self.num_vars = {name: tk.StringVar(value=str(saved_nums.get(name, "") or ""))
                         for name, _, _ in STAT_LABELS}
        self.search_var = tk.StringVar(value="")
        self.cat_var = tk.StringVar(value="All categories")
        self.regex = ""
        self.iid_key = {}
        self.key_iid = {}   # key -> [iids]
        self.iid_sec = {}

        self._rebuild_database()
        self._build_ui()
        for var in list(self.num_vars.values()) + [self.search_var]:
            var.trace_add("write", self._on_var_change)
        self._refresh_list()
        self._regenerate()
        self.protocol("WM_DELETE_WINDOW", self._close)

    # ---------- data ----------
    def _rebuild_database(self):
        self.by_key = build_rows(self.app.imported_affixes, self.app.custom_mods)
        self.mods = list(self.by_key.values())
        self.pieces = PieceIndex(self.by_key.keys(),
                                 SUB_SHORT if self.short_pieces.get() else SUB_SAFE)
        for k in list(self.state_of):
            if k not in self.by_key:
                del self.state_of[k]

    def _categories(self):
        cats = list(MOD_CATEGORIES)
        if any(m["category"] == "Custom (learned)" for m in self.mods):
            cats.append("Custom (learned)")
        return cats

    # ---------- UI ----------
    def _build_ui(self):
        root = tk.Frame(self, bg=BG)
        root.pack(fill="both", expand=True, padx=16, pady=14)
        root.columnconfigure(0, weight=3)
        root.columnconfigure(1, weight=2)
        root.rowconfigure(1, weight=1)

        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        ttk.Label(head, text="Map Regex Builder", style="Head.TLabel").pack(side="left")
        ttk.Button(head, text="Regex cheat sheet", command=self._show_cheatsheet).pack(side="right")
        ttk.Button(head, text="poedb.tw", command=lambda: webbrowser.open(
            "https://poedb.tw/us/Maps_top_tier")).pack(side="right", padx=(0, 6))
        ttk.Button(head, text="poe.re", command=lambda: webbrowser.open(
            "https://poe.re/maps")).pack(side="right", padx=(0, 6))

        # ----- left: modifier list -----
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)
        lc, lf = builder_card(left, "MODIFIERS   (click the Pick column to cycle: Avoid, Want, none)")
        lc.grid(row=0, column=0, sticky="nsew")
        lf.rowconfigure(2, weight=1)
        lf.columnconfigure(0, weight=1)

        bar = ttk.Frame(lf, style="Card.TFrame")
        bar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        bar.columnconfigure(0, weight=1)
        ttk.Entry(bar, textvariable=self.search_var).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.cat_box = ttk.Combobox(bar, textvariable=self.cat_var, state="readonly", width=20,
                                    values=["All categories"] + self._categories() + ["Prefixes only", "Suffixes only", "Selected only", "poedb only"])
        self.cat_box.grid(row=0, column=1)
        self.cat_box.bind("<<ComboboxSelected>>", lambda e: self._refresh_list())

        self.tree = ttk.Treeview(lf, columns=("state", "danger", "drops", "mod"), show="headings",
                                 selectmode="extended", height=18)
        self.tree.heading("state", text="Pick")
        self.tree.heading("danger", text="Danger")
        self.tree.heading("drops", text="Drops % (atlas/rar/pack)")
        self.tree.heading("mod", text="Modifier")
        self.tree.column("state", width=60, anchor="center", stretch=False)
        self.tree.column("danger", width=84, anchor="center", stretch=False)
        self.tree.column("drops", width=150, anchor="center", stretch=False)
        self.tree.column("mod", width=330, anchor="w")
        self.tree.tag_configure("avoid", foreground=RED)
        self.tree.tag_configure("want", foreground=GREEN)
        self.tree.tag_configure("header", foreground=ACCENT, background=CARD, font=("Segoe UI", 10, "bold"))
        sb = ttk.Scrollbar(lf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.grid(row=2, column=0, sticky="nsew")
        sb.grid(row=2, column=1, sticky="ns")
        self.tree.bind("<<TreeviewSelect>>", self._show_details)
        self.tree.bind("<Button-1>", self._on_click)

        btns = ttk.Frame(lf, style="Card.TFrame")
        btns.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Button(btns, text="Avoid selected", command=lambda: self._set_selected("avoid")).pack(side="left")
        ttk.Button(btns, text="Want selected", command=lambda: self._set_selected("want")).pack(side="left", padx=6)
        ttk.Button(btns, text="Clear selected", command=lambda: self._set_selected(None)).pack(side="left")
        ttk.Button(btns, text="Read map from clipboard", command=self._read_clipboard).pack(side="right")
        ttk.Button(btns, text="Import poedb text...", command=self._import_poedb).pack(side="right", padx=(0, 6))

        # ----- right column -----
        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)

        dc, df = builder_card(right, "WHAT IT DOES")
        dc.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        df.columnconfigure(0, weight=1)
        self.detail = self._textbox(df, 1, 0, height=8)
        self._tags(self.detail)

        nc, nf = builder_card(right, "STAT MINIMUMS  (leave blank to ignore)")
        nc.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        for r, (name, frag, info) in enumerate(STAT_LABELS, start=1):
            ttk.Label(nf, text=name).grid(row=r, column=0, sticky="w", pady=2)
            ttk.Entry(nf, textvariable=self.num_vars[name], width=6).grid(row=r, column=1, padx=(8, 4))
            ttk.Label(nf, text="%", style="Muted.TLabel").grid(row=r, column=2, sticky="w")
            ttk.Label(nf, text=info, style="Muted.TLabel", wraplength=240, justify="left"
                      ).grid(row=r, column=3, sticky="w", padx=(10, 0))
        ttk.Checkbutton(nf, text="Round minimums down to the nearest 10 (shorter regex)",
                        variable=self.opt10, command=self._after_change
                        ).grid(row=len(STAT_LABELS) + 1, column=0, columnspan=4, sticky="w", pady=(8, 0))
        ttk.Radiobutton(nf, text="Wanted mods: any one of them (OR)", value=False,
                        variable=self.want_and, command=self._after_change
                        ).grid(row=len(STAT_LABELS) + 2, column=0, columnspan=4, sticky="w", pady=(4, 0))
        ttk.Radiobutton(nf, text="Wanted mods: all of them (AND)", value=True,
                        variable=self.want_and, command=self._after_change
                        ).grid(row=len(STAT_LABELS) + 3, column=0, columnspan=4, sticky="w")
        ttk.Checkbutton(nf, text="Use short 4-character pieces (fits the stash box, but may match map names)",
                        variable=self.short_pieces, command=self._toggle_short
                        ).grid(row=len(STAT_LABELS) + 4, column=0, columnspan=4, sticky="w", pady=(4, 0))

        oc, of = builder_card(right, "REGEX")
        oc.grid(row=2, column=0, sticky="ew", pady=(0, 10))
        of.columnconfigure(0, weight=1)
        self.out = self._textbox(of, 1, 0, height=3, mono=True)
        self.count_lbl = ttk.Label(of, text="", style="Muted.TLabel")
        self.count_lbl.grid(row=2, column=0, sticky="w", pady=(6, 0))
        ob = ttk.Frame(of, style="Card.TFrame")
        ob.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        ttk.Button(ob, text="Copy", command=self._copy).pack(side="left")
        ttk.Button(ob, text="Use in roller", command=self._use).pack(side="left", padx=6)
        ttk.Button(ob, text="Save as preset...", command=self._save_preset).pack(side="left")
        ttk.Button(ob, text="Clear all", command=self._clear_all).pack(side="right")

        bc, bf = builder_card(right, "BREAKDOWN")
        bc.grid(row=3, column=0, sticky="nsew")
        bf.columnconfigure(0, weight=1)
        bf.rowconfigure(1, weight=1)
        self.breakdown = self._textbox(bf, 1, 0, height=6)
        self._tags(self.breakdown)

    def _textbox(self, parent, row, col, height=6, mono=False):
        box = tk.Text(parent, wrap="word", bg=FIELD, fg=TEXT, relief="flat", padx=8, pady=6,
                      font=("Consolas", 10) if mono else ("Segoe UI", 10), height=height,
                      state="disabled", highlightthickness=0)
        box.grid(row=row, column=col, sticky="nsew")
        return box

    def _tags(self, box):
        box.tag_config("title", foreground=ACCENT, font=("Segoe UI Semibold", 11))
        box.tag_config("muted", foreground=MUTED)
        box.tag_config("red", foreground=RED)
        box.tag_config("green", foreground=GREEN)
        box.tag_config("mono", font=("Consolas", 10), foreground=BLUE)

    def _put(self, box, chunks):
        box.config(state="normal")
        box.delete("1.0", "end")
        for text, tag in chunks:
            box.insert("end", text, tag) if tag else box.insert("end", text)
        box.config(state="disabled")

    # ---------- list ----------
    @staticmethod
    def _stars(n):
        n = max(0, min(5, int(n)))
        return "\u2605" * n + "\u2606" * (5 - n)

    def _tags_for(self, key):
        st = self.state_of.get(key)
        return (st,) if st else ()

    _SECTIONS = (("prefix", "PREFIXES"), ("suffix", "SUFFIXES"), ("other", "OTHER (not in the poedb tables)"))

    @staticmethod
    def _affix_section(aff):
        return "suffix" if "suffix" in aff["kind"].lower() else "prefix"

    def _row_values(self, m, section=None):
        st = self.state_of.get(m["key"])
        label = {"avoid": "AVOID", "want": "WANT"}.get(st, "")
        drops = "-"
        affs = m["affixes"]
        if section in ("prefix", "suffix"):
            affs = [a for a in affs if self._affix_section(a) == section] or affs
        if affs:
            a, r, p = affs[0]["bonus"]
            drops = f"+{a} / +{r} / +{p}"
        return (label, self._stars(m["danger"]), drops, m["text"].replace("#", "X"))

    def _refresh_list(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self.iid_key, self.key_iid, self.iid_sec = {}, {}, {}
        q = self.search_var.get().strip().lower()
        cat = self.cat_var.get()
        order = {c: i for i, c in enumerate(self._categories())}
        shown = sorted(self.mods, key=lambda m: (order.get(m["category"], 99), -m["danger"], m["text"]))
        groups = {"prefix": [], "suffix": [], "other": []}
        for m in shown:
            if cat == "Selected only":
                if m["key"] not in self.state_of:
                    continue
            elif cat == "poedb only":
                if m["source"] not in ("poedb", "imported"):
                    continue
            elif cat not in ("All categories", "", "Prefixes only", "Suffixes only") and m["category"] != cat:
                continue
            if q and q not in m["text"].lower() and q not in m["explain"].lower():
                continue
            secs = {self._affix_section(a) for a in m["affixes"]} or {"other"}
            if cat == "Prefixes only":
                secs &= {"prefix"}
            elif cat == "Suffixes only":
                secs &= {"suffix"}
            for sec in secs:
                groups[sec].append(m)
        n = 0
        for sec, title in self._SECTIONS:
            rows = groups[sec]
            if not rows:
                continue
            self.tree.insert("", "end", iid=f"h_{sec}", values=("", "", "", f"{title}  ({len(rows)})"),
                             tags=("header",))
            for m in rows:
                iid = f"m{n}"
                n += 1
                self.iid_key[iid] = m["key"]
                self.iid_sec[iid] = sec
                self.key_iid.setdefault(m["key"], []).append(iid)
                self.tree.insert("", "end", iid=iid, values=self._row_values(m, sec),
                                 tags=self._tags_for(m["key"]))

    def _on_var_change(self, *args):
        # the search box redraws the list; the stat boxes only change the regex
        if self.search_var.get() != getattr(self, "_last_search", None):
            self._last_search = self.search_var.get()
            self._refresh_list()
        self._after_change()

    def _on_click(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return
        if self.tree.identify_column(event.x) != "#1":
            return
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        if iid not in self.iid_key:
            return "break"
        cur = self.state_of.get(self.iid_key.get(iid))
        nxt = {None: "avoid", "avoid": "want", "want": None}[cur]
        self._apply_states([iid], nxt)
        return "break"

    def _set_selected(self, state):
        self._apply_states(list(self.tree.selection()), state)

    def _apply_states(self, iids, state):
        for iid in iids:
            key = self.iid_key.get(iid)
            if not key:
                continue
            if state is None:
                self.state_of.pop(key, None)
            else:
                self.state_of[key] = state
        if self.cat_var.get() == "Selected only":
            self._refresh_list()
        else:
            done = set()
            for iid in iids:
                key = self.iid_key.get(iid)
                if key in self.by_key:
                    for i2 in self.key_iid.get(key, [iid]):
                        if i2 in done:
                            continue
                        done.add(i2)
                        self.tree.item(i2, values=self._row_values(self.by_key[key], self.iid_sec.get(i2)),
                                       tags=self._tags_for(key))
        self._after_change()

    def _show_details(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        m = self.by_key.get(self.iid_key.get(sel[0]))
        if not m:
            return
        chosen, _ = self.pieces.pick({m["key"]})
        piece = chosen[0] if chosen else None
        src = SOURCE_NOTE.get(m["source"], m["source"])
        chunks = [(m["text"].replace("#", "X") + "\n", "title"),
                  (f"{m['category']}   |   Danger {self._stars(m['danger'])}\n", "muted"),
                  (f"Source: {src}\n\n", "red" if m["source"] == "memory" else "muted"),
                  (m["explain"] + "\n\n", None)]
        for aff in m["affixes"][:3]:
            a, r, p = aff["bonus"]
            more = "".join(f", +{v}% more {k.title()}" for k, v in aff.get("more", {}).items())
            chunks.append((f"{aff['kind']}: adds +{a}% Atlas Drops, +{r}% Item Rarity, +{p}% Pack size{more}", "green"))
            others = [x for x in aff["lines"] if x.lower() != m["key"]]
            chunks.append((("   (also gives: " + "; ".join(others).replace("#", "X") + ")") if others else "", "muted"))
            if aff["tags"]:
                chunks.append(("   [" + ", ".join(aff["tags"]) + "]", "muted"))
            chunks.append(("\n", None))
        chunks.append(("\nShortest search piece that finds only this modifier: ", "muted"))
        if piece:
            chunks.append((piece, "mono"))
        else:
            chunks.append(("none (its text overlaps other modifiers)", "red"))
        self._put(self.detail, chunks)

    # ---------- regex ----------
    def _toggle_short(self):
        self.pieces = PieceIndex(self.by_key.keys(),
                                 SUB_SHORT if self.short_pieces.get() else SUB_SAFE)
        self._show_details()
        self._after_change()

    def _after_change(self, *args):
        self._regenerate()
        self._save()

    def _nums(self):
        out = {}
        for name, _, _ in STAT_LABELS:
            raw = self.num_vars[name].get().strip()
            if raw.isdigit() and int(raw) > 0:
                out[name] = int(raw)
        return out

    def _regenerate(self):
        avoid = {k for k, v in self.state_of.items() if v == "avoid" and k in self.by_key}
        want = {k for k, v in self.state_of.items() if v == "want" and k in self.by_key}
        terms, warnings = generate_regex(self.pieces, avoid, want, bool(self.want_and.get()),
                                         self._nums(), bool(self.opt10.get()))
        self.regex = " ".join(t for t, _ in terms)
        self._put(self.out, [(self.regex or "(nothing selected yet)", None if self.regex else "muted")])
        n = len(self.regex)
        if n > self.LIMIT:
            self.count_lbl.config(text=f"{n} / {self.LIMIT} characters. Too long for the stash search box; "
                                       f"the roller still accepts it.", foreground=RED)
        else:
            self.count_lbl.config(text=f"{n} / {self.LIMIT} characters", foreground=GREEN if n else MUTED)

        chunks = []
        for term, meaning in terms:
            chunks.append((term + "\n", "mono"))
            chunks.append(("   " + meaning + "\n", "muted"))
        for w in warnings:
            chunks.append((w + "\n", "red"))
        check = self._self_test(avoid)
        if check:
            chunks.append(("\n" + check[0] + "\n", check[1]))
        if not chunks:
            chunks = [("Pick modifiers to avoid or want, or type stat minimums.", "muted")]
        self._put(self.breakdown, chunks)

    def _self_test(self, avoid):
        """Check the avoid piece against every known modifier line."""
        if not avoid:
            return None
        chosen, _ = self.pieces.pick(avoid)
        if not chosen:
            return None
        rx = re.compile("|".join(chosen), re.I)
        sample = lambda k: k.replace("#", "25")
        missed = [k for k in avoid if not rx.search(sample(k))]
        wrong = [k for k in self.by_key if k not in avoid and rx.search(sample(k))]
        if missed or wrong:
            return (f"Self-test: {len(missed)} avoided mod(s) missed, {len(wrong)} other mod(s) "
                    f"caught by mistake.", "red")
        return (f"Self-test passed: catches all {len(avoid)} avoided modifier(s) and none of the "
                f"other {len(self.by_key) - len(avoid)}.", "green")

    def _save(self):
        try:
            self.app.builder_state = {
                "avoid": sorted(k for k, v in self.state_of.items() if v == "avoid"),
                "want": sorted(k for k, v in self.state_of.items() if v == "want"),
                "and": bool(self.want_and.get()), "opt10": bool(self.opt10.get()),
                "short": bool(self.short_pieces.get()),
                "nums": {k: v.get() for k, v in self.num_vars.items()},
            }
            self.app._save_config(quiet=True)
        except Exception:
            pass

    # ---------- buttons ----------
    def _copy(self):
        if not self.regex:
            return
        try:
            pyperclip.copy(self.regex)
        except Exception:
            self.clipboard_clear()
            self.clipboard_append(self.regex)
        self.count_lbl.config(text="Copied to the clipboard.", foreground=BLUE)

    def _use(self):
        if not self.regex:
            messagebox.showinfo("Regex", "Nothing selected yet.", parent=self)
            return
        self.app.apply_builder_regex(self.regex)
        self.count_lbl.config(text="Sent to the roller's regex box.", foreground=BLUE)

    def _save_preset(self):
        if not self.regex:
            messagebox.showinfo("Regex", "Nothing selected yet.", parent=self)
            return
        self.app.apply_builder_regex(self.regex)
        self.app._save_preset_as()

    def _clear_all(self):
        if not self.state_of and not self._nums():
            return
        if not messagebox.askyesno("Clear all", "Clear every pick and stat minimum?", parent=self):
            return
        self.state_of.clear()
        for v in self.num_vars.values():
            v.set("")
        self._refresh_list()
        self._after_change()

    def _read_clipboard(self):
        try:
            text = pyperclip.paste()
        except Exception:
            text = ""
        lines = extract_mod_lines(text)
        if not lines:
            messagebox.showinfo("Read map", "No map text found on the clipboard.\n\nHover a map in the "
                                "game, press Ctrl+C, then click this again.", parent=self)
            return
        known = [ln for ln in lines if norm_mod(ln) in self.by_key]
        unknown = [ln for ln in lines if norm_mod(ln) not in self.by_key]
        msg = f"Recognised {len(known)} of {len(lines)} modifier line(s).\n"
        if known:
            msg += "\nKnown:\n  " + "\n  ".join(known)
        if unknown:
            msg += "\n\nNot in the list:\n  " + "\n  ".join(unknown)
            msg += "\n\nAdd the missing ones so you can avoid or want them?"
            if messagebox.askyesno("Read map", msg, parent=self):
                for ln in unknown:
                    self.app.custom_mods.append({"text": to_template(ln), "danger": 2,
                                                 "explain": LEARNED_NOTE})
                self._rebuild_database()
                self.cat_box.config(values=["All categories"] + self._categories() + ["Prefixes only", "Suffixes only", "Selected only", "poedb only"])
                self._refresh_list()
                self._regenerate()
                self.app._save_config(quiet=True)
        else:
            messagebox.showinfo("Read map", msg, parent=self)

    def _import_poedb(self):
        win = tk.Toplevel(self)
        win.title("Import poedb text")
        win.configure(bg=BG)
        win.geometry("720x520")
        ttk.Label(win, style="Sub.TLabel", wraplength=680, justify="left",
                  text="Open a poedb modifier table (for example the Suffix tab), press Ctrl+A then "
                       "Ctrl+C, and paste it below. Pick whether it is the prefix or suffix table."
                  ).pack(anchor="w", padx=14, pady=(14, 6))
        kind = tk.StringVar(value="Suffix")
        ttk.Combobox(win, textvariable=kind, state="readonly", values=["Prefix", "Suffix", "Uber Prefix", "Uber Suffix"],
                     width=14).pack(anchor="w", padx=14, pady=(0, 6))
        box = tk.Text(win, wrap="word", bg=FIELD, fg=TEXT, insertbackground=TEXT, relief="flat",
                      padx=8, pady=6, font=("Consolas", 9))
        box.pack(fill="both", expand=True, padx=14, pady=6)
        status = ttk.Label(win, text="", style="Sub.TLabel")
        status.pack(anchor="w", padx=14)

        def do_import():
            affixes = parse_poedb_text(box.get("1.0", "end"), kind.get())
            if not affixes:
                status.config(text="No modifiers found in that text.", foreground=RED)
                return
            sig = lambda a: (a["kind"], tuple(to_template(x) for x in a["lines"]))
            have = {sig(a) for a in self.app.imported_affixes}
            have |= {sig(dict(kind=k, lines=l)) for k, b, l, t, mo in POEDB_AFFIXES}
            new = []
            for a in affixes:
                if sig(a) not in have:
                    have.add(sig(a))
                    new.append(a)
            self.app.imported_affixes.extend(new)
            self._rebuild_database()
            self.cat_box.config(values=["All categories"] + self._categories()
                                + ["Prefixes only", "Suffixes only", "Selected only", "poedb only"])
            self._refresh_list()
            self._regenerate()
            self.app._save_config(quiet=True)
            status.config(text=f"Read {len(affixes)} modifier(s): {len(new)} new, "
                               f"{len(affixes) - len(new)} already known.", foreground=GREEN)

        ttk.Button(win, text="Import", command=do_import).pack(anchor="e", padx=14, pady=(6, 14))

    def _show_cheatsheet(self):
        win = tk.Toplevel(self)
        win.title("Regex cheat sheet")
        win.configure(bg=BG)
        win.geometry("640x420")
        box = tk.Text(win, wrap="word", bg=FIELD, fg=TEXT, relief="flat", padx=12, pady=10,
                      font=("Segoe UI", 10))
        box.pack(fill="both", expand=True, padx=12, pady=12)
        box.tag_config("sym", font=("Consolas", 11), foreground=ACCENT)
        for sym, meaning in CHEAT_SHEET:
            box.insert("end", sym, "sym")
            box.insert("end", "   " + meaning + "\n\n")
        box.config(state="disabled")

    def _close(self):
        self._save()
        self.destroy()



if __name__ == "__main__":
    try:
        App().mainloop()
    except Exception:
        import traceback
        try:
            with open(CRASH_FILE, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S\n") + traceback.format_exc() + "\n")
        except Exception:
            pass
        try:
            _root = tk.Tk()
            _root.withdraw()
            messagebox.showerror("PoE Map Chaos Roller",
                                 f"The program hit an error and had to close.\n\nDetails were saved to:\n{CRASH_FILE}")
        except Exception:
            pass
        raise
