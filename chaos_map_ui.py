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
import ctypes
import subprocess
import urllib.request
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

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
    "c_max": 500, "c_max_aug": 50, "c_max_regal": 5, "c_max_scour": 5, "c_max_exalt": 5, "c_max_annul": 50, "c_action": "stop", "c_regex": "", "c_final_regex": "", "c_adv": True, "c_smart": False, "c_target_class": "", "c_close_editor": False,
    "c_trans_x": 150, "c_trans_y": 300, "c_max_trans": 5, "c_mode": "single", "c_prep": False,
    "focus_guard": True, "alert_on": True,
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

    def __init__(self, raw, normalize=True):
        self.raw = raw
        # normalize: True = stash-style cleanup, False = raw text, or a function of your own
        self.prep = (normalize_item_text if normalize is True
                     else (normalize if callable(normalize) else (lambda t: t)))
        self.neg = raw.startswith("!")
        self.rx = re.compile(raw[1:] if self.neg else raw, re.IGNORECASE)

    def search(self, text):
        hit = self.rx.search(self.prep(text))
        return (not hit) if self.neg else hit


def craft_match_text(text):
    """For items copied with Ctrl+Alt+C: keep only each modifier's affix name and its stat
    lines. The header words (Prefix Modifier, Tier), the item name and the requirements are
    left out, so a short piece of a name can't match them by accident. Plain Ctrl+C text
    has no such headers and is used as it is."""
    if "Modifier" not in text:
        return normalize_item_text(text)
    out, take = [], False
    for line in text.splitlines():
        t = line.strip()
        if t.startswith("{"):
            take = "Modifier" in t
            m = re.search(r'"([^"]+)"', t)
            if take and m:
                out.append(m.group(1))
            continue
        if t.startswith("--------"):
            take = False
            continue
        if take and t and not (t.startswith("(") and t.endswith(")")):
            out.append(t)
    return "\n".join(out)


def parse_terms(regex_text, normalize=True):
    """Stash-style: every quoted term must match. No quotes = one term."""
    quoted = re.findall(r'"([^"]+)"', regex_text)
    raw = quoted if quoted else ([regex_text.strip()] if regex_text.strip() else [])
    return [Term(t, normalize) for t in raw], raw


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
#  LAYOUT HELPERS
# =====================================================================
def fit_window(win, width, height, min_w=720, min_h=520):
    """Size a window to the wanted size, but never larger than the screen, and centre it."""
    try:
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    except Exception:
        win.geometry(f"{width}x{height}")
        return
    w = max(min_w if sw >= min_w + 40 else sw - 40, min(width, sw - 40))
    h = max(min_h if sh >= min_h + 100 else sh - 100, min(height, sh - 100))
    x, y = max((sw - w) // 2, 0), max((sh - h) // 3, 0)
    win.geometry(f"{w}x{h}+{x}+{y}")
    win.minsize(min(min_w, w), min(min_h, h))


CRAFT_ACTION_TIPS = {
    "stop": "Stop as soon as the item matches. You craft it further yourself.",
    "augment": "Use an Augmentation orb to fill the empty affix. Optionally check a final regex afterwards.",
    "regal": "Use a Regal orb: the item becomes Rare and the run ends.",
    "regal_exalt": "Regal the item, then add one more mod with an Exalted orb.",
    "annul": "Use an Annulment orb once and check the result against the final regex.",
    "annul_to": "Annul up to twice until the item matches the final regex. If the wanted mod is lost, it goes back to Alterations.",
    "scour": "Keeps the match, then Scours the item back to Normal, Transmutes it and spams Alterations again. Repeats until the Scouring Max is reached (then it moves to the next item) or you press Stop.",
}
EXTRA_TIPS = {
    "c_smart": "When the item has one mod and the empty slot is on the side your wanted stat lives on (prefix or suffix), an Augmentation orb is used before the next Alteration. Needs Ctrl+Alt+C copy.",
    "c_prep": "A Normal item gets a Transmutation orb. A Rare item is Scoured first, then Transmuted. Off = anything that isn't Magic is skipped.",
    "focus_guard": "Pauses automatically when Path of Exile is not the active window so clicks never land in another program. Untick if your game window has a different title.",
    "alert_on": "Plays a sound and flashes the taskbar icon when a run finishes, so you can look away while it works.",
}
PRESET_TIPS = {
    "Save": "Saves your current settings into the selected saved craft.",
    "Save as...": "Saves your current settings as a new named craft.",
    "Rename": "Renames the selected saved craft.", "Delete": "Deletes the selected saved craft.",
    "Export...": "Saves the selected craft to a file you can send to a friend.",
    "Import...": "Loads a craft file someone sent you and adds it to your list.",
}


class Tooltip:
    """Small dark popup that appears when the mouse rests on a widget."""

    def __init__(self, widget, text, delay=350):
        self.w, self.text, self.delay = widget, text, delay
        self.tip, self.job = None, None
        widget.bind("<Enter>", self._enter, add="+")
        widget.bind("<Leave>", self._leave, add="+")
        widget.bind("<ButtonPress>", self._leave, add="+")
        widget.bind("<Destroy>", self._leave, add="+")

    def _enter(self, event=None):
        self._cancel()
        try:
            self.job = self.w.after(self.delay, self.show)
        except Exception:
            self.job = None

    def _cancel(self):
        if self.job is not None:
            try:
                self.w.after_cancel(self.job)
            except Exception:
                pass
            self.job = None

    def show(self, event=None):
        self._cancel()
        if self.tip is not None:
            return
        try:
            tw = tk.Toplevel(self.w)
            tw.wm_overrideredirect(True)
            try:
                tw.attributes("-topmost", True)
            except Exception:
                pass
            outer = tk.Frame(tw, bg=ACCENT)
            outer.pack()
            tk.Label(outer, text=self.text, justify="left", wraplength=330, bg=FIELD, fg=TEXT,
                     font=("Segoe UI", 9), padx=10, pady=7).pack(padx=1, pady=1)
            tw.update_idletasks()
            w, h = tw.winfo_reqwidth(), tw.winfo_reqheight()
            sw, sh = tw.winfo_screenwidth(), tw.winfo_screenheight()
            x = self.w.winfo_rootx() + 12
            y = self.w.winfo_rooty() + self.w.winfo_height() + 6
            if x + w > sw - 8:
                x = max(8, sw - w - 8)
            if y + h > sh - 8:
                y = max(8, self.w.winfo_rooty() - h - 6)
            tw.wm_geometry(f"+{x}+{y}")
            self.tip = tw
        except Exception:
            self.tip = None

    def _leave(self, event=None):
        self._cancel()
        if self.tip is not None:
            try:
                self.tip.destroy()
            except Exception:
                pass
            self.tip = None


class InfoIcon(tk.Canvas):
    """A small round (i) badge. Hover it, or click it, to read what the neighbouring option does."""

    def __init__(self, parent, text, bg=CARD):
        super().__init__(parent, width=17, height=17, bg=bg, highlightthickness=0, cursor="question_arrow")
        self._oval = self.create_oval(1, 1, 15, 15, outline=MUTED, width=1)
        self._txt = self.create_text(8, 8, text="i", fill=MUTED, font=("Segoe UI", 8, "bold"))
        self.tooltip = Tooltip(self, text, delay=150)
        self.bind("<Enter>", lambda e: self._tint(ACCENT), add="+")
        self.bind("<Leave>", lambda e: self._tint(MUTED), add="+")
        self.bind("<Button-1>", lambda e: self.tooltip.show(), add="+")

    def _tint(self, color):
        try:
            self.itemconfigure(self._oval, outline=color)
            self.itemconfigure(self._txt, fill=color)
        except Exception:
            pass


def _bg_of(widget):
    try:
        return widget.cget("bg")
    except Exception:
        pass
    try:
        return ttk.Style().lookup(widget.cget("style") or "TFrame", "background") or CARD
    except Exception:
        return CARD


def tipped(parent, cls, tip, **kw):
    """Make `cls(**kw)` with an info icon beside it. Returns the wrapper frame: pack or grid that.
    The real widget is on `.w`."""
    fr = tk.Frame(parent, bg=_bg_of(parent))
    w = cls(fr, **kw)
    w.pack(side="left", fill="x", expand=True)
    InfoIcon(fr, tip, bg=_bg_of(parent)).pack(side="left", padx=(5, 0))
    Tooltip(w, tip, delay=700)
    fr.w = w
    return fr


class ScrollFrame(tk.Frame):
    """A frame whose content scrolls vertically when the window is too short for it, instead
    of being cut off. Put widgets in .inner."""

    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0, borderwidth=0)
        self.vbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.vbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.inner = tk.Frame(self.canvas, bg=BG)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self._bar_on = False
        self.inner.bind("<Configure>", self._fit)
        self.canvas.bind("<Configure>", self._fit)
        self.bind_all("<MouseWheel>", self._wheel, add="+")

    def _fit(self, event=None):
        w, h = self.canvas.winfo_width(), self.canvas.winfo_height()
        rh = self.inner.winfo_reqheight()
        self.canvas.itemconfigure(self._win, width=w, height=max(h, rh))
        self.canvas.configure(scrollregion=(0, 0, w, max(h, rh)))
        need = rh > h + 2
        if need and not self._bar_on:
            self.vbar.pack(side="right", fill="y")
            self._bar_on = True
        elif not need and self._bar_on:
            self.vbar.pack_forget()
            self._bar_on = False
            self.canvas.yview_moveto(0)

    def _wheel(self, event):
        if not self._bar_on:
            return
        try:
            w = self.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return
        # only react when the pointer is over this frame; lists, text boxes and
        # drop-downs keep their own scrolling
        if w is not None and w.winfo_class() in ("Text", "Treeview", "Listbox", "TCombobox", "TSpinbox"):
            return
        node = w
        while node is not None and node is not self:
            node = getattr(node, "master", None)
        if node is self:
            self.canvas.yview_scroll(int(-event.delta / 120), "units")


class HScrollFrame(tk.Frame):
    """A single row of widgets (put them in .inner) that scrolls sideways when the window is
    too narrow, with a slim scrollbar that only shows when it is needed. The mouse wheel
    scrolls it while the pointer is over it."""

    def __init__(self, parent, bg=CARD):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, borderwidth=0, height=34)
        self.hbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=self.hbar.set)
        self.canvas.pack(side="top", fill="x", expand=True)
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self._bar_on = False
        self.inner.bind("<Configure>", self._fit)
        self.canvas.bind("<Configure>", self._fit)
        self.bind_all("<MouseWheel>", self._wheel, add="+")

    def _fit(self, event=None):
        iw, ih = self.inner.winfo_reqwidth(), self.inner.winfo_reqheight()
        cw = self.canvas.winfo_width()
        self.canvas.configure(height=ih, scrollregion=(0, 0, max(iw, cw), ih))
        need = iw > cw + 2
        if need and not self._bar_on:
            self.hbar.pack(side="top", fill="x", pady=(2, 0))
            self._bar_on = True
        elif not need and self._bar_on:
            self.hbar.pack_forget()
            self._bar_on = False
            self.canvas.xview_moveto(0)

    def _wheel(self, event):
        if not self._bar_on:
            return
        try:
            node = self.winfo_containing(event.x_root, event.y_root)
        except Exception:
            return
        while node is not None and node is not self:
            node = getattr(node, "master", None)
        if node is self:
            self.canvas.xview_scroll(int(-event.delta / 120) * 3, "units")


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
    ("scour", "Use a Scouring orb, then Transmute and start over"),
)
CRAFT_ORB_LABEL = {"trans": "Transmutation", "alt": "Alteration", "augment": "Augmentation",
                   "regal": "Regal", "annul": "Annulment", "scour": "Scouring", "exalt": "Exalted"}
CRAFT_COUNT_KEYS = ("trans", "alt", "augment", "regal", "annul", "scour", "exalt")
CRAFT_OUTCOME = {   # code -> (status label, colour, grid cell state)
    "match": ("MATCH", GREEN, "match"), "done": ("DONE", GREEN, "match"),
    "limit": ("LIMIT", ACCENT, "gaveup"), "wrong": ("WRONG ITEM", RED, "skipped"),
    "empty": ("EMPTY", RED, "empty"), "stalled": ("STALLED", RED, "gaveup"),
    "ended": ("ENDED", RED, "gaveup"), "stopped": ("STOPPED", MUTED, "pending"),
}
CRAFT_PRESET_KEYS = {"regex": str, "final": str, "action": str, "target_class": str,
                     "smart": bool, "prep": bool, "adv": bool, "max": dict}
CRAFT_MAX_VARS = {"alt": "c_max", "augment": "c_max_aug", "regal": "c_max_regal",
                  "scour": "c_max_scour", "exalt": "c_max_exalt", "annul": "c_max_annul",
                  "trans": "c_max_trans"}
HISTORY_FILE = os.path.join(DATA_DIR, "chaos_map_history.json")


def craft_rarity(text):
    for line in text.splitlines():
        if line.startswith("Rarity:"):
            return line.split(":", 1)[1].strip()
    return ""


def game_in_focus():
    """True when the active window is Path of Exile (or when this can't be checked)."""
    if sys.platform != "win32":
        return True
    try:
        u = ctypes.windll.user32
        h = u.GetForegroundWindow()
        n = u.GetWindowTextLengthW(h)
        buf = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(h, buf, n + 1)
        return "path of exile" in buf.value.lower()
    except Exception:
        return True


def history_load():
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def history_add(entry):
    """Append one run to the history file (newest last, capped at 500 runs)."""
    try:
        data = history_load()
        data.append(entry)
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(data[-500:], f, indent=1)
    except Exception:
        pass


class HistoryWindow(tk.Toplevel):
    """Every finished run: what ran, how it ended, how many orbs it used, and the items it hit."""

    def __init__(self, app):
        super().__init__(app)
        self.title("Run history")
        self.configure(bg=BG)
        fit_window(self, 980, 640, 760, 480)
        self.entries = []
        root = tk.Frame(self, bg=BG)
        root.pack(fill="both", expand=True, padx=14, pady=12)
        root.rowconfigure(0, weight=1)
        root.columnconfigure(0, weight=1)
        card, f = builder_card(root, "RUNS  (newest first)")
        card.grid(row=0, column=0, sticky="nsew")
        f.rowconfigure(1, weight=1)
        f.columnconfigure(0, weight=1)
        self.tree = ttk.Treeview(f, columns=("time", "mode", "result", "orbs"), show="headings",
                                 selectmode="browse", height=10)
        for col, text, w, anc in (("time", "When", 150, "w"), ("mode", "Tab", 70, "center"),
                                  ("result", "Result", 90, "center"), ("orbs", "Orbs used", 460, "w")):
            self.tree.heading(col, text=text, anchor=anc)
            self.tree.column(col, width=w, anchor=anc, stretch=(col == "orbs"))
        sb = ttk.Scrollbar(f, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.grid(row=1, column=0, sticky="nsew")
        sb.grid(row=1, column=1, sticky="ns")
        self.tree.bind("<<TreeviewSelect>>", self._show)
        self.detail = tk.Text(f, height=12, wrap="word", bg=FIELD, fg=TEXT, relief="flat",
                              font=("Consolas", 9), padx=8, pady=6, state="disabled",
                              highlightthickness=0)
        self.detail.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        bar = ttk.Frame(f, style="Card.TFrame")
        bar.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        tipped(bar, ttk.Button, "Saves the whole history to a text file.", text="Export to text file...", command=self._export).pack(side="left")
        tipped(bar, ttk.Button, "Permanently deletes every recorded run.", text="Clear history", command=self._clear).pack(side="left", padx=6)
        ttk.Button(bar, text="Refresh", command=self.reload).pack(side="left")
        self.reload()

    @staticmethod
    def orbs_text(e):
        c = e.get("counts", {})
        if "chaos" in c:
            return f"{c['chaos']} Chaos"
        parts = [f"{c[k]} {CRAFT_ORB_LABEL[k]}" for k in CRAFT_COUNT_KEYS if c.get(k)]
        return ", ".join(parts) or "-"

    def reload(self):
        self.entries = list(reversed(history_load()))
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        for i, e in enumerate(self.entries):
            self.tree.insert("", "end", iid=str(i), values=(
                e.get("time", ""), "Map" if e.get("mode") == "map" else "Craft",
                e.get("result", ""), self.orbs_text(e)))
        self._put("Select a run to see its details.")

    def _put(self, text):
        self.detail.config(state="normal")
        self.detail.delete("1.0", "end")
        self.detail.insert("1.0", text)
        self.detail.config(state="disabled")

    def _show(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        e = self.entries[int(sel[0])]
        lines = [f"{e.get('time', '')}   {e.get('result', '')}",
                 e.get("detail", ""),
                 f"Orbs: {self.orbs_text(e)}"]
        if e.get("secs"):
            lines.append(f"Time: {int(e['secs'] // 60)}m {int(e['secs'] % 60)}s")
        if e.get("regex"):
            lines.append(f"Regex: {e['regex']}")
        if e.get("items"):
            lines += ["", "Items that matched:", e["items"]]
        self._put("\n".join(lines))

    def _export(self):
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".txt",
                                            initialfile="craft_history.txt",
                                            filetypes=[("Text", "*.txt")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                for e in self.entries:
                    f.write(f"{e.get('time', '')}  [{e.get('mode', '')}]  {e.get('result', '')}\n")
                    f.write(f"  {e.get('detail', '')}\n  Orbs: {self.orbs_text(e)}\n")
                    if e.get("regex"):
                        f.write(f"  Regex: {e['regex']}\n")
                    if e.get("items"):
                        f.write("  Items:\n" + "\n".join("    " + l for l in e["items"].splitlines()) + "\n")
                    f.write("\n")
        except Exception as ex:
            messagebox.showerror("Export", f"Could not save: {ex}", parent=self)

    def _clear(self):
        if messagebox.askyesno("Clear history", "Delete the whole run history?", parent=self):
            try:
                with open(HISTORY_FILE, "w", encoding="utf-8") as f:
                    f.write("[]")
            except Exception:
                pass
            self.reload()


class CraftTab(ttk.Frame):
    """Crafting tab. Spams Alteration orbs on a magic item until the target regex matches, then
    stops or applies a follow-up (Augmentation, Regal, Annulment, Scouring...). Can work on one
    item or on the selected slots of the inventory, can start from a Normal or Rare item
    (Transmute / Scour first), and can use an Augmentation orb when the open slot fits.

    With Augmentation or Annulment you can add a *final regex*. If the item matches it after
    the follow-up the run succeeds, otherwise it goes back to spamming Alterations. A Regal
    makes the item rare, so it always ends work on that item."""

    def __init__(self, parent, app):
        super().__init__(parent, style="Card.TFrame")
        self.app = app
        self.vars = app.vars
        self.worker = None
        self.counts = {k: 0 for k in CRAFT_COUNT_KEYS}
        self.selected = set()
        self.cells = {}
        self._drag = None
        self.cell_px, self.gap_px = 24, 3
        self._build()

    # ---------- UI ----------
    def _build(self):
        app = self.app
        self.configure(style="TFrame")
        scroll = ScrollFrame(self)
        scroll.pack(fill="both", expand=True)
        root = tk.Frame(scroll.inner, bg=BG)
        root.pack(fill="both", expand=True, padx=18, pady=16)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)

        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        ttk.Label(head, text="Alteration Crafting", style="Head.TLabel").pack(anchor="w")
        ttk.Label(head, text="Spams Alteration orbs on magic items until they match your regex, then "
                             "finishes them your way.  F9 = start   |   F8 = stop   |   F10 = pause",
                  style="Sub.TLabel").pack(anchor="w")

        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))
        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(3, weight=1)

        # mode
        c0, f0 = app._card(left, "MODE")
        c0.pack(fill="x", pady=(0, 12))
        tipped(f0, ttk.Radiobutton, 'Crafts one item. Put it where the Item position points.', text="Single item", value="single", variable=self.vars["c_mode"]
                        ).grid(row=1, column=0, sticky="w", padx=(0, 16))
        tipped(f0, ttk.Radiobutton, 'Works through many items in a row. Drag over the inventory grid to choose which slots to use.', text="Whole inventory", value="inventory", variable=self.vars["c_mode"]
                        ).grid(row=1, column=1, sticky="w")

        # positions
        c1, f1 = app._card(left, "SCREEN POSITIONS")
        c1.pack(fill="x", pady=(0, 12))
        _mx = ttk.Label(f1, text="Max", style="Muted.TLabel")
        _mx.grid(row=0, column=6, padx=(10, 0), sticky="e")
        Tooltip(_mx, "The most of that orb used on ONE item. When reached, that item is given up on and the run moves on. For Scouring with \"Scour and start over\", it is how many hits to collect before moving on.")
        rows = (("Transmutation orb", "c_trans_x", "c_trans_y", "c_max_trans"),
                ("Alteration orb", "c_alt_x", "c_alt_y", "c_max"),
                ("Augmentation orb", "c_aug_x", "c_aug_y", "c_max_aug"),
                ("Regal orb", "c_regal_x", "c_regal_y", "c_max_regal"),
                ("Scouring orb", "c_scour_x", "c_scour_y", "c_max_scour"),
                ("Exalted orb", "c_exalt_x", "c_exalt_y", "c_max_exalt"),
                ("Annulment orb", "c_annul_x", "c_annul_y", "c_max_annul"),
                ("Item (single)", "c_item_x", "c_item_y", None),
                ("First slot", "inv_x1", "inv_y1", None),
                ("Last slot", "inv_x2", "inv_y2", None))
        for i, (label, xk, yk, mx) in enumerate(rows, start=1):
            self._pos_row(f1, i, label, xk, yk)
            if mx:
                ttk.Spinbox(f1, textvariable=self.vars[mx], from_=1, to=100000, increment=5,
                            width=6).grid(row=i, column=6, padx=(10, 0))
        self.pos_hint = ttk.Label(
            f1, style="Muted.TLabel", wraplength=270, justify="left",
            text="Click Pick, then hover the target in-game. Only the orbs you use need to be set. "
                 "Max = the most of that orb used on each item. First/Last slot are the same "
                 "ones as on the Map chaos tab.")
        self.pos_hint.grid(row=len(rows) + 1, column=0, columnspan=7, sticky="w", pady=(8, 0))

        # settings
        c2, f2 = app._card(left, "SETTINGS")
        c2.pack(fill="x", pady=(0, 12))
        app._spin_row(f2, 1, "Delay min (s)", "delay_min", 0.03, 2.0, 0.01)
        app._spin_row(f2, 2, "Delay max (s)", "delay_max", 0.05, 3.0, 0.01)
        app._spin_row(f2, 3, "Stall limit", "stall_limit", 2, 20, 1)
        app._spin_row(f2, 4, "Start countdown (s)", "start_delay", 1, 30, 1)
        ttk.Label(f2, style="Muted.TLabel", wraplength=270, justify="left",
                  text="These four are shared with the Map chaos tab."
                  ).grid(row=5, column=0, columnspan=6, sticky="w", pady=(6, 0))
        extras = (
            ("c_smart", "Smart augment",
             "When the item has one mod and the empty slot is on the side your wanted stat lives "
             "on (prefix or suffix), use an Augmentation orb before rolling again. Needs Ctrl+Alt+C copy."),
            ("c_prep", "Prepare the item",
             "A Normal item gets a Transmutation orb. A Rare item is Scoured first, then "
             "Transmuted. Off = only Magic items are crafted."),
            ("focus_guard", "Only run while Path of Exile is the active window",
             "Waits when you switch to another window, so clicks never land elsewhere."),
            ("alert_on", "Sound and taskbar flash when a run finishes", ""),
        )
        r = 6
        for var, text, note in extras:
            tipped(f2, ttk.Checkbutton, EXTRA_TIPS[var], text=text, variable=self.vars[var]
                   ).grid(row=r, column=0, columnspan=6, sticky="w", pady=(10, 0))
            r += 1
            if note:
                ttk.Label(f2, style="Muted.TLabel", wraplength=270, justify="left", text=note
                          ).grid(row=r, column=0, columnspan=6, sticky="w")
                r += 1

        # controls
        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        self.start_btn = ttk.Button(ctl, text="▶  Start (F9)", style="Start.TButton", command=self.start)
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(self.start_btn, 'Starts the run. Click into the game window during the countdown. Hotkey: F9.')
        self.pause_btn = ttk.Button(ctl, text="Pause (F10)", style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(self.pause_btn, 'Pauses and resumes the run without losing your place. Hotkey: F10.')
        self.stop_btn = ttk.Button(ctl, text="■  Stop (F8)", style="Stop.TButton",
                                   command=app.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True)
        Tooltip(self.stop_btn, 'Stops the run. Hotkey: F8. Moving the mouse to a screen corner also aborts.')
        diag = tk.Frame(left, bg=BG)
        diag.pack(fill="x", pady=(8, 0))
        tipped(diag, ttk.Button, 'Moves your mouse to each saved position, one at a time, WITHOUT clicking. Use it to check your coordinates are right before a real run.', text="Test positions", command=self.test_positions).pack(
            side="left", fill="x", expand=True, padx=(0, 6))
        tipped(diag, ttk.Button, 'Copies the item under the Item/Map position and shows whether your regex matches it. Nothing is spent and nothing is clicked.', text="Test read", command=self.test_read).pack(
            side="left", fill="x", expand=True)
        tipped(left, ttk.Button, 'Opens a list of every finished run: result, orbs used, time taken and the item that matched.', text="Run history...", command=app.open_history).pack(fill="x", pady=(6, 0))
        tipped(left, ttk.Checkbutton, "Uses the game's advanced copy so each mod shows its name and prefix/suffix. Required by Smart augment and by name-based regexes. Turn off only if you want plain Ctrl+C text.", text="Copy with Ctrl+Alt+C (shows affix names)",
                        variable=self.vars["c_adv"]).pack(anchor="w", pady=(8, 0))

        # target
        c3, f3 = app._card(right, "TARGET  (every quoted term must match)")
        c3.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        f3.columnconfigure(0, weight=1)
        prow = ttk.Frame(f3, style="Card.TFrame")
        prow.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        prow.columnconfigure(1, weight=1)
        ttk.Label(prow, text="Saved craft", style="Muted.TLabel").grid(row=0, column=0, padx=(0, 8))
        self.cpreset_var = tk.StringVar(value=app.craft_preset_sel)
        self.cpreset_box = ttk.Combobox(prow, textvariable=self.cpreset_var, state="readonly",
                                        values=[p["name"] for p in app.craft_presets])
        self.cpreset_box.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        self.cpreset_box.bind("<<ComboboxSelected>>", self._on_preset_chosen)
        pbar = HScrollFrame(prow)
        pbar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        for text, cmd in (("Save", self._save_preset), ("Save as...", self._save_preset_as),
                          ("Rename", self._rename_preset), ("Delete", self._delete_preset),
                          ("Export...", self._export_preset), ("Import...", self._import_preset)):
            tipped(pbar.inner, ttk.Button, PRESET_TIPS[text], text=text, command=cmd
                   ).pack(side="left", padx=(0, 4))
        top = ttk.Frame(f3, style="Card.TFrame")
        top.grid(row=2, column=0, sticky="ew")
        ttk.Label(top, text="Spam Alterations until the item matches:").pack(side="left")
        tipped(top, ttk.Button, 'Opens a list of every mod for your item type. Click mods to build the target regex without typing.', text="Item regex editor...", style="Accent.TButton",
                   command=self.open_editor).pack(side="right")
        ttk.Entry(f3, textvariable=self.vars["c_regex"], font=("Consolas", 10)).grid(
            row=3, column=0, sticky="ew", pady=(4, 8))
        ttk.Label(f3, text="Then:").grid(row=4, column=0, sticky="w")
        for i, (val, text) in enumerate(CRAFT_ACTIONS):
            tipped(f3, ttk.Radiobutton, CRAFT_ACTION_TIPS.get(val, text), text=text, value=val,
                   variable=self.vars["c_action"], command=self._sync_final
                   ).grid(row=5 + i, column=0, sticky="w", pady=1)
        n = 5 + len(CRAFT_ACTIONS)
        self.final_lbl = ttk.Label(f3, text="Final regex (optional). After the follow-up, the item "
                                   "must match this or the run goes back to Alterations:",
                                   style="Muted.TLabel", wraplength=560, justify="left")
        self.final_lbl.grid(row=n, column=0, sticky="w", pady=(10, 0))
        f3.bind("<Configure>", lambda e: self.final_lbl.config(wraplength=max(e.width - 40, 200)))
        self.final_entry = ttk.Entry(f3, textvariable=self.vars["c_final_regex"],
                                     font=("Consolas", 10))
        self.final_entry.grid(row=n + 1, column=0, sticky="ew", pady=(4, 0))
        self.regex_status = ttk.Label(f3, text="", style="Muted.TLabel")
        self.regex_status.grid(row=n + 2, column=0, sticky="w", pady=(8, 0))
        for k in ("c_regex", "c_final_regex"):
            self.vars[k].trace_add("write", lambda *a: self._check())
        self._sync_final()
        self._check()

        # status
        c4, f4 = app._card(right, "LIVE STATUS")
        c4.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for i in range(4):
            f4.columnconfigure(i, weight=1)
        self.status_lbl = tk.Label(f4, text="IDLE", bg=CARD, fg=MUTED,
                                   font=("Segoe UI Semibold", 20), anchor="w")
        self.status_lbl.grid(row=1, column=0, columnspan=4, sticky="w")
        self.detail_lbl = ttk.Label(f4, text="Ready.", style="Muted.TLabel", wraplength=560)
        self.detail_lbl.grid(row=2, column=0, columnspan=4, sticky="w", pady=(0, 8))
        self.stat = {}
        labels = {"trans": "Transmutes", "alt": "Alterations", "augment": "Augments",
                  "regal": "Regals", "annul": "Annuls", "scour": "Scours", "exalt": "Exalts"}
        for i, k in enumerate(CRAFT_COUNT_KEYS):
            self.stat[k] = app._stat(f4, 3 + i // 4, i % 4, labels[k])

        # inventory grid
        gc, gf = app._card(right, "INVENTORY  (whole inventory mode)")
        gc.grid(row=2, column=0, sticky="ew", pady=(0, 12))
        rows_n, cols_n = app.grid_dims
        cell, gap = self.cell_px, self.gap_px
        self.canvas = tk.Canvas(gf, width=cols_n * (cell + gap) + gap, height=rows_n * (cell + gap) + gap,
                                bg=FIELD, highlightthickness=0)
        self.canvas.grid(row=1, column=0, rowspan=2, sticky="w")
        for r_ in range(rows_n):
            for c_ in range(cols_n):
                x, y = gap + c_ * (cell + gap), gap + r_ * (cell + gap)
                self.cells[(r_, c_)] = self.canvas.create_rectangle(
                    x, y, x + cell, y + cell, fill=CELL_COLORS["off"], outline="")
        init = getattr(app, "craft_sel_init", None) or []
        try:
            self.selected = {(int(a), int(b)) for a, b in init
                             if 0 <= int(a) < rows_n and 0 <= int(b) < cols_n}
        except Exception:
            self.selected = set()
        self.canvas.bind("<ButtonPress-1>", lambda e: self._grid_press(e, True))
        self.canvas.bind("<B1-Motion>", self._grid_drag)
        self.canvas.bind("<ButtonRelease-1>", self._grid_release)
        self.canvas.bind("<ButtonPress-3>", lambda e: self._grid_press(e, False))
        self.canvas.bind("<B3-Motion>", self._grid_drag)
        self.canvas.bind("<ButtonRelease-3>", self._grid_release)
        legend = ttk.Frame(gf, style="Card.TFrame")
        legend.grid(row=1, column=1, sticky="nw", padx=(18, 0))
        for name, key in (("Selected", "pending"), ("Working", "rolling"), ("Done", "match"),
                          ("Gave up", "gaveup"), ("Skipped", "skipped"), ("Empty", "empty"),
                          ("Not selected", "off"), ("Paused", "paused")):
            row = ttk.Frame(legend, style="Card.TFrame")
            row.pack(anchor="w", pady=1)
            tk.Label(row, bg=CELL_COLORS[key], width=2).pack(side="left", padx=(0, 6))
            ttk.Label(row, text=name, style="Muted.TLabel").pack(side="left")
        ttk.Label(gf, style="Muted.TLabel",
                  text="Left-click and drag over the slots that hold items to select them. "
                       "Right-click and drag to deselect."
                  ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        sel_row = ttk.Frame(gf, style="Card.TFrame")
        sel_row.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        tipped(sel_row, ttk.Button, 'Selects every inventory slot.', text="Select all", command=self._select_all).pack(side="left")
        tipped(sel_row, ttk.Button, 'Deselects every inventory slot.', text="Clear", command=self._select_none).pack(side="left", padx=6)
        self.sel_label = ttk.Label(sel_row, text="", style="Muted.TLabel")
        self.sel_label.pack(side="left", padx=(8, 0))
        self._repaint_all()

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

    def open_editor(self):
        ed = getattr(self, "editor", None)
        try:
            if ed is not None and ed.winfo_exists():
                ed.deiconify()
                ed.lift()
                return
        except Exception:
            pass
        self.editor = CraftRegexEditor(self.app, self)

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

    # ---------- inventory grid ----------
    def _paint(self, cell, state):
        if cell in self.cells:
            self.canvas.itemconfigure(self.cells[cell], fill=CELL_COLORS[state])

    def _repaint_all(self):
        for cell in self.cells:
            self._paint(cell, "pending" if cell in self.selected else "off")
        self.sel_label.config(text=f"{len(self.selected)} slot(s) selected")

    def _cell_at(self, x, y):
        rows_n, cols_n = self.app.grid_dims
        step = self.cell_px + self.gap_px
        r_, c_ = (y - self.gap_px) // step, (x - self.gap_px) // step
        return max(0, min(rows_n - 1, int(r_))), max(0, min(cols_n - 1, int(c_)))

    def _drag_cells(self):
        (r0, c0), (r1, c1) = self._drag["start"], self._drag["cur"]
        return {(r_, c_) for r_ in range(min(r0, r1), max(r0, r1) + 1)
                for c_ in range(min(c0, c1), max(c0, c1) + 1)}

    def _grid_press(self, e, add):
        if self.busy():
            return
        c = self._cell_at(e.x, e.y)
        self._drag = {"start": c, "cur": c, "add": add}
        self._grid_preview()

    def _grid_drag(self, e):
        if self._drag:
            self._drag["cur"] = self._cell_at(e.x, e.y)
            self._grid_preview()

    def _grid_preview(self):
        self._repaint_all()
        for cell in self._drag_cells():
            self._paint(cell, "pending" if self._drag["add"] else "off")

    def _grid_release(self, e):
        if not self._drag:
            return
        cells = self._drag_cells()
        if self._drag["add"]:
            self.selected |= cells
        else:
            self.selected -= cells
        self._drag = None
        self._repaint_all()
        self.app._save_config(quiet=True)

    def _select_all(self):
        if not self.busy():
            self.selected = set(self.cells)
            self._repaint_all()
            self.app._save_config(quiet=True)

    def _select_none(self):
        if not self.busy():
            self.selected = set()
            self._repaint_all()
            self.app._save_config(quiet=True)

    # ---------- saved crafts (presets) ----------
    def _fields(self):
        v = self.vars
        return {"regex": v["c_regex"].get(), "final": v["c_final_regex"].get(),
                "action": v["c_action"].get(), "target_class": v["c_target_class"].get(),
                "smart": bool(v["c_smart"].get()), "prep": bool(v["c_prep"].get()),
                "adv": bool(v["c_adv"].get()),
                "max": {k: int(v[name].get()) for k, name in CRAFT_MAX_VARS.items()}}

    def _apply_preset(self, p):
        v = self.vars
        v["c_regex"].set(p.get("regex", ""))
        v["c_final_regex"].set(p.get("final", ""))
        if p.get("action") in dict(CRAFT_ACTIONS):
            v["c_action"].set(p["action"])
        v["c_target_class"].set(p.get("target_class", ""))
        v["c_smart"].set(bool(p.get("smart", False)))
        v["c_prep"].set(bool(p.get("prep", False)))
        v["c_adv"].set(bool(p.get("adv", True)))
        for k, name in CRAFT_MAX_VARS.items():
            val = p.get("max", {}).get(k)
            if isinstance(val, int) and 1 <= val <= 100000:
                v[name].set(val)
        self._sync_final()
        self._check()

    def _refresh_presets(self, select=None):
        names = [p["name"] for p in self.app.craft_presets]
        self.cpreset_box.config(values=names)
        if select is not None:
            self.cpreset_var.set(select)
        self.app.craft_preset_sel = self.cpreset_var.get()
        self.app._save_config(quiet=True)

    def _find(self, name):
        return next((p for p in self.app.craft_presets if p["name"] == name), None)

    def _on_preset_chosen(self, event=None):
        p = self._find(self.cpreset_var.get())
        if p:
            self._apply_preset(p)
            self._refresh_presets()
            self._log(f"Loaded saved craft: {p['name']}", BLUE)

    def _save_preset(self):
        name = self.cpreset_var.get()
        p = self._find(name)
        if not p:
            return self._save_preset_as()
        p.update(self._fields())
        self._refresh_presets()
        self._log(f"Saved craft: {name}", GREEN)

    def _save_preset_as(self):
        name = simpledialog.askstring("Save craft", "Name for this craft:", parent=self.app)
        name = (name or "").strip()
        if not name:
            return
        if self._find(name) and not messagebox.askyesno("Save craft", f"Replace \"{name}\"?",
                                                        parent=self.app):
            return
        entry = self._find(name)
        if entry:
            entry.update(self._fields())
        else:
            self.app.craft_presets.append({"name": name, **self._fields()})
        self._refresh_presets(select=name)
        self._log(f"Saved craft: {name}", GREEN)

    def _rename_preset(self):
        p = self._find(self.cpreset_var.get())
        if not p:
            return
        name = simpledialog.askstring("Rename craft", "New name:", initialvalue=p["name"],
                                      parent=self.app)
        name = (name or "").strip()
        if not name or (name != p["name"] and self._find(name)):
            return
        p["name"] = name
        self._refresh_presets(select=name)

    def _delete_preset(self):
        p = self._find(self.cpreset_var.get())
        if p and messagebox.askyesno("Delete craft", f"Delete \"{p['name']}\"?", parent=self.app):
            self.app.craft_presets.remove(p)
            self._refresh_presets(select="")

    def _export_preset(self):
        p = self._find(self.cpreset_var.get()) or {"name": "Current craft", **self._fields()}
        path = filedialog.asksaveasfilename(
            parent=self.app, defaultextension=".json", filetypes=[("Craft file", "*.json")],
            initialfile=re.sub(r"[^\w\- ]", "", p["name"]).strip() + ".json")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"mapchaosroller_craft": 1, **p}, f, indent=2)
            self._log(f"Exported \"{p['name']}\" for sharing.", GREEN)
        except Exception as e:
            messagebox.showerror("Export", f"Could not save: {e}", parent=self.app)

    @staticmethod
    def clean_preset(d):
        """Accept only the known fields with the right types, and a regex that compiles."""
        if not isinstance(d, dict):
            return None
        out = {"name": str(d.get("name", "Imported craft"))[:60].strip() or "Imported craft"}
        for k, typ in CRAFT_PRESET_KEYS.items():
            val = d.get(k)
            if k == "max":
                out[k] = {a: b for a, b in (val or {}).items()
                          if a in CRAFT_MAX_VARS and isinstance(b, int) and 1 <= b <= 100000} \
                    if isinstance(val, dict) else {}
            elif isinstance(val, typ):
                out[k] = val[:2000] if typ is str else val
        if out.get("action") not in dict(CRAFT_ACTIONS):
            out.pop("action", None)
        try:
            parse_terms(out.get("regex", ""))
            parse_terms(out.get("final", ""))
        except re.error:
            return None
        return out

    def _import_preset(self):
        path = filedialog.askopenfilename(parent=self.app, filetypes=[("Craft file", "*.json")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            messagebox.showerror("Import", f"Could not read that file: {e}", parent=self.app)
            return
        items = data if isinstance(data, list) else [data]
        added = []
        for d in items:
            p = self.clean_preset(d)
            if not p:
                continue
            base, n = p["name"], 2
            while self._find(p["name"]):
                p["name"] = f"{base} ({n})"
                n += 1
            self.app.craft_presets.append(p)
            added.append(p["name"])
        if not added:
            messagebox.showerror("Import", "That file is not a valid craft file.", parent=self.app)
            return
        self._refresh_presets(select=added[-1])
        self._apply_preset(self._find(added[-1]))
        self._log(f"Imported: {', '.join(added)}", GREEN)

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
            if k in self.stat:
                self.stat[k].config(text=str(v))

    def _pos(self, key):
        return (int(self.vars[key + "_x"].get()), int(self.vars[key + "_y"].get()))

    def busy(self):
        return bool(self.worker and self.worker.is_alive())

    # ---------- tests ----------
    def test_positions(self):
        """Move the cursor to each saved position (no clicks, no keys) so you can see where it goes."""
        app = self.app
        if self.busy() or (app.worker and app.worker.is_alive()):
            return
        try:
            stops = [(f"{CRAFT_ORB_LABEL[k]} orb", self._pos(key)) for k, key in
                     (("trans", "c_trans"), ("alt", "c_alt"), ("augment", "c_aug"),
                      ("regal", "c_regal"), ("scour", "c_scour"), ("exalt", "c_exalt"),
                      ("annul", "c_annul"))]
            stops.append(("Item (single)", self._pos("c_item")))
            rows_n, cols_n = app.grid_dims
            stops += [("Inventory top-left (First slot)", app._slot_xy(0, 0)),
                      ("Inventory bottom-right (Last slot)", app._slot_xy(rows_n - 1, cols_n - 1))]
        except (tk.TclError, ValueError):
            messagebox.showerror("Positions", "One of the position fields is invalid.")
            return
        app.stop_event.clear()
        q = app.q
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")

        def work():
            try:
                for n in range(3, 0, -1):
                    q.put(("craft", "status", "TESTING", BLUE, f"Click into the game window... {n}"))
                    time.sleep(1)
                for name, (x, y) in stops:
                    if app.stop_event.is_set():
                        break
                    q.put(("craft", "status", "TESTING", BLUE, f"Cursor at: {name}  ({x}, {y})"))
                    q.put(("craft", "log", f"Test: {name} at ({x}, {y})", BLUE))
                    pyautogui.moveTo(x, y, duration=0.6)
                    time.sleep(1.4)
                q.put(("craft", "diag_done", "Position test finished. No clicks were sent."))
            except pyautogui.FailSafeException:
                q.put(("craft", "diag_done", "Position test aborted (mouse hit a screen corner)."))
            except Exception as e:
                q.put(("craft", "diag_done", f"Position test error: {e}"))
        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()

    def test_read(self):
        if not self._check():
            return
        if self.busy():
            return
        terms, raw = parse_terms(self.vars["c_regex"].get(), craft_match_text)
        item = self._pos("c_item")
        adv = bool(self.vars["c_adv"].get())
        self._log("Test read in 3 seconds. Click into the game window...", BLUE)

        def work():
            for _ in range(3):
                time.sleep(1)
            pyperclip.copy("")
            pyautogui.moveTo(item[0], item[1], duration=0.1)
            time.sleep(0.3)
            pyautogui.hotkey(*(("ctrl", "alt", "c") if adv else ("ctrl", "c")))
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
            mode = self.vars["c_mode"].get()
            slots = []
            if mode == "inventory":
                if not self.selected:
                    messagebox.showinfo("Inventory", "Drag over the slots that hold your items first.")
                    return
                for (r_, c_) in sorted(self.selected):
                    slots.append((f"Slot {r_ + 1},{c_ + 1}", app._slot_xy(r_, c_), (r_, c_)))
            else:
                slots.append(("Item", self._pos("c_item"), None))
            cfg = {
                "slots": slots,
                "orbs": {k: self._pos(key) for k, key in
                         (("trans", "c_trans"), ("alt", "c_alt"), ("augment", "c_aug"),
                          ("regal", "c_regal"), ("annul", "c_annul"), ("scour", "c_scour"),
                          ("exalt", "c_exalt"))},
                "max": {k: int(self.vars[name].get()) for k, name in CRAFT_MAX_VARS.items()},
                "action": self.vars["c_action"].get(),
                "stall": int(self.vars["stall_limit"].get()),
                "dmin": float(self.vars["delay_min"].get()),
                "dmax": float(self.vars["delay_max"].get()),
                "countdown": int(self.vars["start_delay"].get()),
                "adv": bool(self.vars["c_adv"].get()),
                "smart": bool(self.vars["c_smart"].get()),
                "prep": bool(self.vars["c_prep"].get()),
                "focus": bool(self.vars["focus_guard"].get()),
                "target_class": self.vars["c_target_class"].get(),
                "regex": self.vars["c_regex"].get(),
                "final_regex": self.vars["c_final_regex"].get(),
            }
        except (tk.TclError, ValueError):
            messagebox.showerror("Settings", "One of the numeric settings is invalid.")
            return
        terms, _ = parse_terms(self.vars["c_regex"].get(), craft_match_text)
        final, _ = parse_terms(self.vars["c_final_regex"].get(), craft_match_text)
        if cfg["action"] not in ("augment", "annul", "annul_to"):
            final = []
        if cfg["action"] == "annul_to" and not final:
            messagebox.showinfo("Annul only to this regex",
                                "Enter the final regex the item should end up matching.")
            return
        app.stop_event.clear()
        app.pause_event.clear()
        app.run_active = False
        self.counts = {k: 0 for k in CRAFT_COUNT_KEYS}
        self._show_counts(self.counts)
        self._repaint_all()
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.pause_btn.config(state="normal", text="Pause (F10)")
        self._log(f"Starting on {len(slots)} item(s): Alterations until the target matches, then "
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
        elif kind == "cell":
            self._paint(msg[1], msg[2])
        elif kind == "testread":
            _, text, terms, raw = msg
            if not text.strip():
                self._log("Nothing copied. Is the game focused and the item under the Item position?", RED)
                return
            self._set_item(text)
            results = [bool(t.search(text)) for t in terms]
            for r_, ok in zip(raw, results):
                self._log(f"  {'PASS' if ok else 'FAIL'}  {r_}", GREEN if ok else RED)
            self._log("=> MATCH" if all(results) else "=> no match",
                      ACCENT if all(results) else MUTED)
        elif kind == "diag_done":
            self._set_status("IDLE", MUTED, msg[1])
            self._log(msg[1], BLUE)
            self.start_btn.config(state="normal")
            self.stop_btn.config(state="disabled")
        elif kind == "done":
            self._set_status(msg[2], msg[3], msg[1])
            self._log(msg[1], msg[3])
            self.start_btn.config(state="normal")
            self.stop_btn.config(state="disabled")
            self.pause_btn.config(state="disabled", text="Pause (F10)")
            self.app.pause_event.clear()
            self.app.alert(msg[2] in ("MATCH", "DONE"))

    # ---------- worker ----------
    def _run(self, terms, final, cfg):
        app, q = self.app, self.app.q
        dmin, dmax = cfg["dmin"], cfg["dmax"]
        counts = self.counts
        started = time.time()
        matched = []            # (label, item text) for the history
        cur = {"pos": None, "cell": None, "ic": {}}

        def put(*m):
            q.put(("craft",) + m)

        def wait():
            app._sleep(random.uniform(dmin, dmax))

        def move(pos):
            pyautogui.moveTo(pos[0] + random.randint(-3, 3), pos[1] + random.randint(-3, 3),
                             duration=random.uniform(0.05, 0.12))

        def wait_game():
            if not cfg.get("focus"):
                return
            shown = False
            while not app.stop_event.is_set() and not game_in_focus():
                if not shown:
                    put("status", "WAITING FOR GAME", ACCENT,
                        "Path of Exile is not the active window. Click back into it to continue "
                        "(or untick the setting if your window has another name).")
                    shown = True
                time.sleep(0.2)

        def read():
            pyperclip.copy("")
            move(cur["pos"])
            app._sleep(max(0.1, random.uniform(dmin, dmax)))
            pyautogui.hotkey(*(("ctrl", "alt", "c") if cfg.get("adv") else ("ctrl", "c")))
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
            wait_game()
            if cur["ic"][orb] >= cfg["max"][orb]:
                raise LimitHit(orb)
            move(cfg["orbs"][orb]); wait()
            pyautogui.click(button="right"); wait()
            move(cur["pos"]); wait()
            pyautogui.click(button="left"); wait()
            cur["ic"][orb] += 1
            counts[orb] += 1
            put("counts", dict(counts))

        def paused():
            wait_game()
            if not app.pause_event.is_set():
                return
            put("status", "PAUSED", ACCENT, "Paused. Press F10 or Resume to continue.")
            if cur["cell"]:
                put("cell", cur["cell"], "paused")
            while app.pause_event.is_set() and not app.stop_event.is_set():
                time.sleep(0.05)
            if cur["cell"]:
                put("cell", cur["cell"], "rolling")

        def match_all(ts, text):
            return all(t.search(text) for t in ts)

        def finish(label, color, detail):
            history_add({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "mode": "craft",
                         "result": label, "detail": detail, "counts": dict(counts),
                         "secs": round(time.time() - started, 1), "regex": cfg.get("regex", ""),
                         "items": "\n\n".join(f"[{lb}]\n{tx}" for lb, tx in matched)})
            put("done", detail, label, color)

        smart = {"on": False, "sides": {}}
        if cfg.get("smart"):
            if not cfg.get("adv"):
                put("log", "Smart augment needs Ctrl+Alt+C copy (to see prefix/suffix). It is off "
                           "for this run.", ACCENT)
            else:
                side_map = craft_side_map(cfg.get("target_class"))
                pos_terms = [t for t in terms if not t.neg]
                smart["sides"] = {id(t): craft_term_sides(t, side_map) for t in pos_terms}
                smart["on"] = bool(pos_terms)
                if smart["on"]:
                    desc = ", ".join(
                        "/".join({"P": "prefix", "S": "suffix"}[x] for x in sorted(v)) or "unknown side"
                        for v in smart["sides"].values())
                    put("log", f"Smart augment on. Wanted stat can be a: {desc}.", BLUE)

        def smart_wants_augment(text):
            """True when the item has one mod and the empty slot is on a side that could
            still give the target."""
            sides = craft_item_sides(text)
            if len(sides) != 1:
                return False
            open_side = "S" if sides[0] == "P" else "P"
            if any(t.neg and not t.search(text) for t in terms):
                return False          # an avoided stat is already on the item
            unsat = [t for t in terms if not t.neg and not t.search(text)]
            if len(unsat) != 1:
                return False          # nothing missing, or more than one orb could fix
            return open_side in smart["sides"].get(id(unsat[0]), set())

        prep_on = bool(cfg.get("prep")) or cfg["action"] == "scour"
        hits = [0]

        def craft_one(pos, label, cell, single):
            """Work on one item. Returns (code, detail); see CRAFT_OUTCOME."""
            cur["pos"], cur["cell"] = pos, cell
            hits[0] = 0
            cur["ic"] = {k: 0 for k in CRAFT_COUNT_KEYS}
            last, stalls = None, 0
            try:
                while True:
                    paused()
                    if app.stop_event.is_set():
                        return "stopped", "Stopped."
                    text = read()
                    if not text:
                        return "empty", ("Clipboard empty. Is the game focused and the item under "
                                         "the Item position?" if single else "Empty slot.")
                    put("item", text)
                    rar = craft_rarity(text)
                    if rar != "Magic":
                        if prep_on and rar == "Normal":
                            put("status", "TRANSMUTING", ACCENT, f"{label}: Normal item, using a Transmutation orb.")
                            use("trans")
                            continue
                        if prep_on and rar == "Rare":
                            put("status", "SCOURING", ACCENT, f"{label}: Rare item, Scouring it first.")
                            use("scour")
                            continue
                        return "wrong", (f"The item is {rar or 'unknown'}, not Magic. Alterations only "
                                         f"work on magic items." + (
                                             " Tick \"Prepare the item\" to Scour/Transmute automatically."
                                             if rar in ("Normal", "Rare") else ""))

                    if smart["on"] and not match_all(terms, text) and smart_wants_augment(text):
                        put("status", "SMART AUGMENT", ACCENT,
                            f"{label}: one mod and the open slot fits. Using an Augmentation orb.")
                        use("augment")
                        after = read()
                        if not after:
                            return "empty", "Clipboard empty after the Augmentation orb."
                        text = after
                        put("item", text)

                    if match_all(terms, text):
                        put("log", f"{label}: target matched.", GREEN)
                        act = cfg["action"]
                        if act == "stop":
                            matched.append((label, text))
                            return "match", f"{label}: target hit after {cur['ic']['alt']} Alterations."
                        if act == "scour":
                            # keep the hit, scour it, and start over from Transmute
                            hits[0] += 1
                            matched.append((label, text))
                            put("log", f"{label}: hit #{hits[0]} after {cur['ic']['alt']} Alterations. "
                                       f"Scouring and starting over.", GREEN)
                            if cur["ic"]["scour"] >= cfg["max"]["scour"]:
                                return "match", (f"{label}: {hits[0]} hit(s) found. Scouring limit "
                                                 f"({cfg['max']['scour']}) reached.")
                            put("status", "SCOURING", ACCENT,
                                f"{label}: hit #{hits[0]}. Scouring, then starting over.")
                            use("scour")
                            for k_ in cur["ic"]:
                                if k_ != "scour":
                                    cur["ic"][k_] = 0
                            last, stalls = None, 0
                            continue
                        if act in ("regal", "regal_exalt"):
                            put("status", "REGAL", ACCENT,
                                f"{label}: target hit. Using a Regal orb.")
                            use("regal")
                            if act == "regal_exalt":
                                use("exalt")
                            after = read()
                            if after:
                                put("item", after)
                                matched.append((label, after))
                            return "done", (f"{label}: target hit after {cur['ic']['alt']} Alterations. "
                                            f"Regal orb"
                                            f"{' and Exalted orb' if act == 'regal_exalt' else ''} used.")
                        if act == "annul_to":
                            # Annul until the final regex matches. A magic item has at most two
                            # mods, so two annuls is the most that can ever help.
                            done_ok, lost, after = False, False, text
                            for _ in range(2):
                                paused()
                                if app.stop_event.is_set():
                                    return "stopped", "Stopped."
                                put("status", "ANNULLING", ACCENT,
                                    f"{label}: target hit. Annulling until the final regex matches.")
                                use("annul")
                                after = read()
                                if not after:
                                    return "empty", "Clipboard empty after the Annulment orb."
                                put("item", after)
                                if match_all(final, after):
                                    done_ok = True
                                    break
                                if not match_all(terms, after):
                                    lost = True
                                    break
                            if done_ok:
                                matched.append((label, after))
                                return "match", (f"{label}: done after {cur['ic']['alt']} Alterations and "
                                                 f"{cur['ic']['annul']} Annulment orbs.")
                            put("log", "Annulled the wanted mod away. Back to Alterations."
                                if lost else "Final regex still not matched. Back to Alterations.", MUTED)
                            text, last, stalls = after, None, 0
                            if craft_rarity(after) != "Magic":
                                return "ended", f"{label}: the item is no longer magic."
                        else:
                            put("status", CRAFT_ORB_LABEL[act].upper(), ACCENT,
                                f"{label}: target hit. Using an {CRAFT_ORB_LABEL[act]} orb.")
                            use(act)
                            after = read()
                            if not after:
                                return "empty", "Clipboard empty after the follow-up orb."
                            put("item", after)
                            if after == text:
                                put("log", f"The {CRAFT_ORB_LABEL[act]} orb changed nothing "
                                           f"(no open affix, or the click missed).", ACCENT)
                            if final and not match_all(final, after):
                                put("log", "Final regex not matched. Back to Alterations.", MUTED)
                                text = after
                                last, stalls = None, 0
                                if craft_rarity(after) != "Magic":
                                    return "ended", f"{label}: the item is no longer magic."
                            else:
                                matched.append((label, after))
                                return "match", (f"{label}: done after {cur['ic']['alt']} Alterations and 1 "
                                                 f"{CRAFT_ORB_LABEL[act]} orb.")

                    if cur["ic"]["alt"] >= cfg["max"]["alt"]:
                        return "limit", f"{label}: reached the {cfg['max']['alt']} Alteration limit."
                    stalls = stalls + 1 if text == last else 0
                    last = text
                    if stalls >= cfg["stall"]:
                        return "stalled", (f"{label}: item not changing. Out of Alteration orbs or "
                                           f"clicks missing. Check your cursor.")
                    put("status", "ALTERING", GREEN,
                        f"{label}: Alterations used {cur['ic']['alt']} of {cfg['max']['alt']}")
                    use("alt")
            except LimitHit as e:
                o = str(e)
                return "limit", f"{label}: reached the max of {cfg['max'][o]} {CRAFT_ORB_LABEL[o]} orbs."

        try:
            for s in range(cfg["countdown"], 0, -1):
                if app.stop_event.is_set():
                    finish("STOPPED", MUTED, "Stopped before start.")
                    return
                put("status", "STARTING", ACCENT, f"Click into the game window... {s}")
                app._sleep(1)
            slots = cfg["slots"]
            single = len(slots) == 1 and slots[0][2] is None
            results = {"match": 0, "other": 0}
            for n, (label, pos, cell) in enumerate(slots, start=1):
                if cell:
                    put("cell", cell, "rolling")
                    put("log", f"Item {n} of {len(slots)}: {label}", BLUE)
                code, detail = craft_one(pos, label, cell, single)
                status, color, cell_state = CRAFT_OUTCOME[code]
                if cell:
                    put("cell", cell, cell_state)
                if single or code in ("stalled", "stopped"):
                    finish(status, color, detail)
                    return
                put("log", detail, GREEN if code in ("match", "done") else MUTED)
                results["match" if code in ("match", "done") else "other"] += 1
            finish("DONE", GREEN if results["match"] else ACCENT,
                   f"Finished {len(slots)} items: {results['match']} matched, "
                   f"{results['other']} skipped or gave up.")
        except pyautogui.FailSafeException:
            finish("ABORTED", RED, "Emergency abort (mouse hit screen corner).")
        except Exception as e:
            finish("ERROR", RED, f"Error: {e}")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"PoE Map Chaos Roller {APP_VERSION}")
        self.configure(bg=BG)
        fit_window(self, 1020, 940, 900, 560)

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
        # scrolling the page with the wheel must not change numbers or dropdowns under the cursor
        for cls_ in ("TSpinbox", "TCombobox"):
            try:
                self.unbind_class(cls_, "<MouseWheel>")
            except Exception:
                pass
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
                    font=("Segoe UI Semibold", 10))
        s.configure("Head.TLabel", background=BG, foreground=TEXT,
                    font=("Segoe UI Semibold", 16))
        s.configure("Sub.TLabel", background=BG, foreground=MUTED)
        s.configure("TEntry", fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT, padding=6)
        s.map("TEntry", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
              darkcolor=[("focus", ACCENT)])
        s.map("TSpinbox", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
              darkcolor=[("focus", ACCENT)])
        s.map("TCombobox", bordercolor=[("focus", ACCENT)], lightcolor=[("focus", ACCENT)],
              darkcolor=[("focus", ACCENT)])
        s.configure("Accent.TButton", background="#3a2f1b", foreground=ACCENT, padding=(12, 6),
                    borderwidth=1, bordercolor=ACCENT, focusthickness=0)
        s.map("Accent.TButton", background=[("active", "#4d3d22"), ("disabled", CARD)],
              foreground=[("disabled", MUTED)])
        s.configure("TSpinbox", fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT,
                    arrowcolor=MUTED, padding=4)
        for w in ("TCheckbutton", "TRadiobutton"):
            s.configure(w, background=CARD, foreground=TEXT, indicatorbackground=FIELD,
                        indicatorforeground=ACCENT, upperbordercolor=BORDER,
                        lowerbordercolor=BORDER, focuscolor=CARD, indicatorsize=17,
                        indicatormargin=(0, 0, 8, 0), padding=(4, 5),
                        font=("Segoe UI", 10))
            s.map(w, background=[("active", CARD)],
                  indicatorcolor=[("selected", ACCENT), ("pressed", BORDER), ("!selected", FIELD)],
                  indicatorbackground=[("selected", ACCENT), ("!selected", FIELD)],
                  foreground=[("disabled", MUTED)])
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
                    font=("Segoe UI Semibold", 10), padding=(6, 6))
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
        self.craft_state = data.pop("craft_editor_state", {})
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
        self.craft_sel_init = data.pop("craft_selected", None)
        raw_cp = data.pop("craft_presets", None)
        self.craft_presets = []
        for d in (raw_cp if isinstance(raw_cp, list) else []):
            cp = CraftTab.clean_preset(d)
            if cp:
                self.craft_presets.append(cp)
        self.craft_preset_sel = data.pop("craft_preset_selected", "") or ""
        if self.craft_preset_sel not in [c["name"] for c in self.craft_presets]:
            self.craft_preset_sel = ""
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
            data["craft_presets"] = self.craft_presets
            data["craft_preset_selected"] = self.craft_preset_sel
            data["craft_selected"] = [list(x) for x in sorted(self.craft.selected)] \
                if getattr(self, "craft", None) else (self.craft_sel_init or [])
            data["craft_editor_state"] = getattr(self, "craft_state", {})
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
        map_scroll = ScrollFrame(self.tabs)
        map_tab = map_scroll.inner
        self.tabs.add(map_scroll, text="  Map chaos  ")
        root = tk.Frame(map_tab, bg=BG)
        root.pack(fill="both", expand=True, padx=18, pady=16)
        root.columnconfigure(0, weight=0)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(1, weight=1)

        # header
        head = tk.Frame(root, bg=BG)
        head.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 14))
        ttk.Label(head, text="Map Chaos Roller", style="Head.TLabel").pack(anchor="w")
        tk.Label(head, text=f"v{APP_VERSION}", bg=BG, fg=MUTED, font=("Segoe UI", 9)
                 ).place(relx=1.0, y=2, anchor="ne")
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
        tipped(f0, ttk.Radiobutton, 'Rolls one map. Put the map in your stash or inventory and set its position under Screen positions.', text="Single map", value="single",
                        variable=self.vars["mode"]).grid(row=1, column=0, sticky="w", padx=(0, 16))
        tipped(f0, ttk.Radiobutton, 'Works through many items in a row. Drag over the inventory grid to choose which slots to use.', text="Whole inventory", value="inventory",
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
        tipped(f2, ttk.Checkbutton, 'Keeps this window above other windows, including a windowed-fullscreen game.', text="Keep window on top", variable=self.vars["on_top"],
                        command=lambda: self.attributes("-topmost", self.vars["on_top"].get())
                        ).grid(row=8, column=0, columnspan=3, sticky="w", pady=(8, 0))
        tipped(f2, ttk.Checkbutton, 'Writes a detailed log file next to the program. Only needed if you are troubleshooting.', text="Write debug log file", variable=self.vars["debug_log"]
                        ).grid(row=9, column=0, columnspan=5, sticky="w", pady=(4, 0))

        # controls
        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        self.start_btn = ttk.Button(ctl, text="▶  Start (F9)", style="Start.TButton", command=self.start)
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(self.start_btn, 'Starts the run. Click into the game window during the countdown. Hotkey: F9.')
        self.pause_btn = ttk.Button(ctl, text="Pause (F10)", style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(self.pause_btn, 'Pauses and resumes the run without losing your place. Hotkey: F10.')
        self.stop_btn = ttk.Button(ctl, text="■  Stop (F8)", style="Stop.TButton",
                                   command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True)
        Tooltip(self.stop_btn, 'Stops the run. Hotkey: F8. Moving the mouse to a screen corner also aborts.')
        diag = tk.Frame(left, bg=BG)
        diag.pack(fill="x", pady=(8, 0))
        tipped(diag, ttk.Button, 'Moves your mouse to each saved position, one at a time, WITHOUT clicking. Use it to check your coordinates are right before a real run.', text="Test positions", command=self.test_positions).pack(
            side="left", fill="x", expand=True, padx=(0, 6))
        tipped(diag, ttk.Button, 'Copies the item under the Item/Map position and shows whether your regex matches it. Nothing is spent and nothing is clicked.', text="Test read", command=self.test_read).pack(
            side="left", fill="x", expand=True)
        diag2 = tk.Frame(left, bg=BG)
        diag2.pack(fill="x", pady=(6, 0))
        _rf = tipped(diag2, ttk.Button, 'Clears the inventory grid colours so you can start a fresh pass.', text="Reset", command=self.reset_inventory)
        self.reset_btn = _rf.w
        _rf.pack(side="left", fill="x", expand=True, padx=(0, 6))
        tipped(diag2, ttk.Button, 'Copies the activity log to your clipboard, handy for bug reports.', text="Copy log", command=self.copy_log).pack(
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
        tipped(prow, ttk.Button, 'Saves the regex into the selected preset (replaces what it had).', text="Save", width=6, command=self._save_preset).grid(row=0, column=2, padx=(0, 4))
        tipped(prow, ttk.Button, 'Saves the regex as a new named preset.', text="Save as...", width=9, command=self._save_preset_as).grid(row=0, column=3, padx=(0, 4))
        _rn = ttk.Button(prow, text="Rename", width=8, command=self._rename_preset)
        _rn.grid(row=0, column=4, padx=(0, 4))
        Tooltip(_rn, "Renames the selected preset.")
        _dl = ttk.Button(prow, text="Delete", width=7, command=self._delete_preset)
        _dl.grid(row=0, column=5)
        Tooltip(_dl, "Deletes the selected preset.")
        self.regex_text = tk.Text(f3, height=3, wrap="word", bg=FIELD, fg=TEXT,
                                  insertbackground=TEXT, relief="flat", padx=8, pady=6,
                                  font=("Consolas", 10), highlightthickness=1,
                                  highlightbackground=BORDER, highlightcolor=ACCENT)
        self.regex_text.grid(row=2, column=0, columnspan=6, sticky="ew")
        self.regex_text.insert("1.0", self.vars["regex"].get())
        self.regex_text.bind("<KeyRelease>", lambda e: self._check_regex())
        self.regex_status = ttk.Label(f3, text="", style="Muted.TLabel")
        self.regex_status.grid(row=3, column=0, sticky="w", pady=(8, 0))
        tipped(f3, ttk.Button, 'Opens the Map Regex Builder: tick the modifiers you want or want to avoid and it writes the regex for you.', text="Regex builder...", style="Accent.TButton", command=self.open_builder).grid(
            row=3, column=3, sticky="e", pady=(8, 0), padx=(0, 6))
        tipped(f3, ttk.Button, 'Checks the item text on your clipboard against the regex above. Hover an item in-game and press Ctrl+C first.', text="Test on clipboard", command=self.test_clipboard).grid(
            row=3, column=4, sticky="e", pady=(8, 0), padx=(0, 6))
        tipped(f3, ttk.Button, 'Saves positions and options now. They are also saved automatically when you close the program.', text="Save settings", command=self._save_config).grid(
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
        tipped(sel_row, ttk.Button, 'Selects every inventory slot.', text="Select all", command=self._select_all).pack(side="left")
        tipped(sel_row, ttk.Button, 'Deselects every inventory slot.', text="Clear", command=self._select_none).pack(side="left", padx=6)
        tipped(sel_row, ttk.Checkbutton, 'On: only the slots you painted on the grid are rolled. Off: every slot in the inventory area is used.', text="Only roll selected slots", variable=self.vars["use_selection"],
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

        # crafting tab (built last: it uses the inventory grid size set up above)
        self.craft = CraftTab(self.tabs, self)
        self.tabs.add(self.craft, text="  Alteration crafting  ")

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

    SPIN_TIPS = {
        "max_rolls": "How many Chaos orbs to spend before pausing for a new batch (single map), or per run.",
        "stall_limit": "If the item text stops changing this many times in a row, the run stops. It usually means you are out of orbs or the clicks are missing.",
        "delay_min": "Shortest wait between actions, in seconds. Raise it if the game drops clicks.",
        "delay_max": "Longest wait between actions, in seconds. Each action waits a random time between min and max.",
        "start_delay": "Seconds you get after pressing Start to click into the game window.",
        "per_map": "In inventory mode: most Chaos orbs spent on each map before moving on to the next.",
    }

    def _spin_row(self, parent, row, label, key, lo, hi, step):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        tp = self.SPIN_TIPS.get(key)
        if tp:
            InfoIcon(parent, tp).grid(row=row, column=1, padx=(6, 0))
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

    def _on_craft_tab(self):
        try:
            return self.tabs.index(self.tabs.select()) == 1
        except Exception:
            return False

    # ---------- alert + history ----------
    def alert(self, success=True):
        """Sound and taskbar flash when a run ends (if enabled); raise the window on success."""
        if not self.vars["alert_on"].get():
            return
        try:
            if sys.platform == "win32":
                import winsound
                winsound.MessageBeep(winsound.MB_ICONASTERISK if success else winsound.MB_ICONHAND)
                class FLASHWINFO(ctypes.Structure):
                    _fields_ = [("cbSize", ctypes.c_uint), ("hwnd", ctypes.c_void_p),
                                ("dwFlags", ctypes.c_uint), ("uCount", ctypes.c_uint),
                                ("dwTimeout", ctypes.c_uint)]
                hwnd = ctypes.windll.user32.GetParent(self.winfo_id()) or self.winfo_id()
                info = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, 0x3 | 0xC, 6, 0)  # all + until focus
                ctypes.windll.user32.FlashWindowEx(ctypes.byref(info))
            else:
                self.bell()
        except Exception:
            pass

    def open_history(self):
        w = getattr(self, "history_win", None)
        try:
            if w is not None and w.winfo_exists():
                w.reload()
                w.lift()
                return
        except Exception:
            pass
        self.history_win = HistoryWindow(self)

    def _map_history(self, result, detail, items=""):
        el = (time.time() - self.started_at - self.paused_total) if self.started_at else 0
        history_add({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "mode": "map", "result": result,
                     "detail": detail, "counts": {"chaos": self.rolls}, "secs": round(max(el, 0), 1),
                     "regex": self.regex_text.get("1.0", "end").strip(), "items": items})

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
        cfg_focus = [bool(self.vars["focus_guard"].get())]

        def wait_if_paused():
            if cfg_focus[0]:
                shown = False
                while not self.stop_event.is_set() and not game_in_focus():
                    if not shown:
                        q.put(("status", "WAITING FOR GAME", ACCENT,
                               "Path of Exile is not the active window. Click back into it to continue."))
                        shown = True
                    time.sleep(0.2)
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
                    (self.craft if self._on_craft_tab() else self).start()
                elif kind == "hotkey_pause":
                    (self.craft if self._on_craft_tab() else self).toggle_pause()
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
                    self._map_history("INVENTORY DONE" if msg[2] else "STOPPED", msg[1])
                    self._finish()
                    if msg[2]:
                        self.alert(True)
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
                    self._map_history("MATCH", f"Matched after {msg[2]} chaos orbs.", msg[1])
                    self._finish()
                    self.alert(True)
                    self.bell()
                    self.deiconify()
                    self.lift()
                elif kind == "done":
                    self._set_status("STOPPED" if msg[2] in (MUTED, ACCENT) else "ERROR",
                                     msg[2], msg[1])
                    self._log(msg[1], msg[2])
                    self._map_history("STOPPED" if msg[2] in (MUTED, ACCENT) else "ERROR", msg[1])
                    self._finish()
                    if msg[2] != MUTED:
                        self.alert(False)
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
        fit_window(self, 1140, 860, 960, 560)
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
        tipped(head, ttk.Button, 'A short guide to the regex symbols the stash search understands.', text="Regex cheat sheet", command=self._show_cheatsheet).pack(side="right")
        tipped(head, ttk.Button, 'Opens poedb.tw in your browser (map and modifier reference).', text="poedb.tw", command=lambda: webbrowser.open(
            "https://poedb.tw/us/Maps_top_tier")).pack(side="right", padx=(0, 6))
        tipped(head, ttk.Button, 'Opens poe.re in your browser (a regex helper site).', text="poe.re", command=lambda: webbrowser.open(
            "https://poe.re/maps")).pack(side="right", padx=(0, 6))

        # ----- left: modifier list -----
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 12))
        left.rowconfigure(0, weight=1)
        left.columnconfigure(0, weight=1)
        lc, lf = builder_card(left, "MODIFIERS   (click = Avoid,  Ctrl+click or right-click = Want,  click again to clear)")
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
        self.tree.bind("<Button-3>", self._on_rclick)

        btn_scroll = HScrollFrame(lf)     # scrolls sideways when the window is narrow
        btn_scroll.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        btns = btn_scroll.inner
        tipped(btns, ttk.Button, 'Marks the highlighted modifiers as ones you do NOT want. Maps with them are rejected.', text="Avoid selected", command=lambda: self._set_selected("avoid")).pack(side="left")
        tipped(btns, ttk.Button, 'Marks the highlighted modifiers as ones you want. You can also Ctrl+click a row.', text="Want selected", command=lambda: self._set_selected("want")).pack(side="left", padx=6)
        tipped(btns, ttk.Button, 'Removes the want/avoid mark from the highlighted modifiers.', text="Clear selected", command=lambda: self._set_selected(None)).pack(side="left")
        tipped(btns, ttk.Button, 'Clears all selected modifiers in the list.', text="Deselect all", command=self._deselect_all).pack(side="left", padx=(6, 0))
        ttk.Label(btns, text="Wanted:", style="Muted.TLabel").pack(side="left", padx=(14, 4))
        tipped(btns, ttk.Radiobutton, 'A map is a match if it has ANY ONE of your wanted modifiers.', text="OR (any)", value=False, variable=self.want_and,
                        command=self._after_change).pack(side="left")
        tipped(btns, ttk.Radiobutton, 'A map is a match only if it has ALL of your wanted modifiers.', text="AND (all)", value=True, variable=self.want_and,
                        command=self._after_change).pack(side="left", padx=(6, 0))
        tipped(btns, ttk.Button, 'Paste modifier text copied from poedb.tw to add new modifiers to the list.', text="Import poedb text...", command=self._import_poedb).pack(side="left", padx=(20, 0))
        tipped(btns, ttk.Button, 'Reads a map you copied in-game (Ctrl+C) and shows which of its modifiers are in the list.', text="Read map from clipboard", command=self._read_clipboard).pack(side="left", padx=(6, 0))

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
        tipped(nf, ttk.Checkbutton, 'Rounds your minimum percentages down to a multiple of 10 so the regex gets shorter. Slightly less precise.', text="Round minimums down to the nearest 10 (shorter regex)",
                        variable=self.opt10, command=self._after_change
                        ).grid(row=len(STAT_LABELS) + 1, column=0, columnspan=4, sticky="w", pady=(8, 0))
        tipped(nf, ttk.Checkbutton, 'Uses very short name fragments so the regex fits the stash search box. They can occasionally match the wrong map.', text="Use short 4-character pieces (fits the stash box, but may match map names)",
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
        tipped(ob, ttk.Button, 'Copies the regex to your clipboard.', text="Copy", command=self._copy).pack(side="left")
        tipped(ob, ttk.Button, 'Sends this regex to the Map chaos tab so you can start rolling.', text="Use in roller", command=self._use).pack(side="left", padx=6)
        tipped(ob, ttk.Button, 'Saves this regex under a name so you can load it later from the Map chaos tab.', text="Save as preset...", command=self._save_preset).pack(side="left")
        tipped(ob, ttk.Button, 'Resets every want/avoid mark and the regex.', text="Clear all", command=self._clear_all).pack(side="right")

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

    def _click_toggle(self, event, state):
        """Click anywhere on a row to add it (state), click again to remove it. Ctrl+click
        always means Want. Shift+click selects a range without changing anything."""
        if event.state & 0x0001:   # Shift held: normal range selection
            return None
        if event.state & 0x0004:   # Ctrl held: Want
            state = "want"
        if self.tree.identify_region(event.x, event.y) not in ("cell", "tree"):
            return None
        iid = self.tree.identify_row(event.y)
        if not iid:
            return None
        if iid not in self.iid_key:
            return "break"
        cur = self.state_of.get(self.iid_key.get(iid))
        self._apply_states([iid], None if cur == state else state)
        try:
            self.tree.selection_set(iid)
        except Exception:
            pass   # the list was rebuilt (Selected only filter)
        return "break"

    def _on_click(self, event):
        return self._click_toggle(event, "avoid")

    def _on_rclick(self, event):
        return self._click_toggle(event, "want")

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

    def _deselect_all(self):
        """Remove every Avoid and Want pick. Stat minimums are left alone."""
        if not self.state_of:
            return
        self.state_of.clear()
        self._refresh_list()
        self._after_change()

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



# =====================================================================
#  ITEM REGEX EDITOR  (opened from the Alteration crafting tab)
#  Data: the T1 / T2 modifier sheet (game data, Dec 1 2026), stored compressed at the
#  bottom of this file. Regex terms are the affix NAMES (for example "Zaffre" or "of the
#  Hunt"), shortened to the least text that still picks out only the chosen affixes.
# =====================================================================
CRAFT_GROUPS = (
    ("One-handed weapons", ("Claws", "Daggers", "Rune Daggers", "One Hand Swords",
                            "Thrusting One Hand Swords", "One Hand Axes", "One Hand Maces",
                            "Sceptres", "Wands")),
    ("Two-handed weapons", ("Two Hand Swords", "Two Hand Axes", "Two Hand Maces", "Staves",
                            "Warstaves", "Bows", "Fishing Rods")),
    ("Armour", ("Helmets", "Body Armours", "Gloves", "Boots", "Shields", "Quivers")),
    ("Jewellery", ("Amulets", "Rings", "Belts")),
    ("Jewels", ("Jewels", "Abyss Jewels", "Large Cluster Jewels", "Medium Cluster Jewels",
                "Small Cluster Jewels")),
    ("Flasks and tinctures", ("Life Flasks", "Mana Flasks", "Hybrid Flasks", "Utility Flasks",
                              "Tinctures", "Charms")),
    ("Other", ("Trinkets", "Heist Cloaks", "Heist Brooches", "Heist Gear", "Heist Tools", "Idols")),
)
CRAFT_POOL_ORDER = ("Regular", "Essence", "Shaper", "Elder", "Crusader", "Redeemer", "Hunter",
                    "Warlord", "Delve (Fossil)", "Veiled", "Cluster")
CRAFT_CLUSTERS = ("Large Cluster Jewels", "Medium Cluster Jewels", "Small Cluster Jewels")
_craft_cache = {}


def craft_data():
    """Decompress the embedded modifier sheet once. Returns (by_class, enchants)."""
    if not _craft_cache:
        import base64
        import zlib
        data = json.loads(zlib.decompress(base64.b64decode("".join(_CRAFT_DATA_B64))))
        by_class = {}
        for r in data["f"]:
            by_class.setdefault(data["classes"][r[0]], []).append(r)
        _craft_cache["by_class"] = by_class
        _craft_cache["ench"] = data.get("ench", {})
    return _craft_cache["by_class"], _craft_cache["ench"]


_craft_w = {}


def craft_weights():
    if not _craft_w:
        import base64
        import zlib
        _craft_w.update(json.loads(zlib.decompress(base64.b64decode("".join(_CRAFT_W_B64)))))
    return _craft_w


def craft_odds(r, ilvl, sub=""):
    """Spawn weight and estimated Alteration chance for one editor row at an item level.
    Returns None when the game data has nothing for this row (essence, veiled and fossil mods)."""
    w = craft_weights()
    names = [t[2] for t in (r[6], r[7] if len(r) > 7 else None) if t]
    ent = w["r"].get(f"{r[0]}|{r[2]}|{r[3]}|{r[4]}|{names[0] if names else ''}")
    if ent is None:
        if str(r[0]) in w["t"] and r[2] not in ("Essence", "Veiled", "Delve (Fossil)"):
            return 0, 0.0              # known item type, but this mod cannot roll on it now
        return None
    def at(lst):
        return sum(wt for lvl, wt in lst if lvl <= ilvl)
    allv = list(w["t"].get(str(r[0]), {"": 0}))
    picks = [sub] if sub in allv else allv       # no base type chosen: average over all of them
    ws, chs = [], []
    for vn in picks:
        if vn not in ent:
            chs.append(0.0)
            continue
        ek, tiers = ent[vn]
        tot = w["t"][str(r[0])][vn]
        own, opp = ("P", "S") if r[3] == "P" else ("S", "P")
        o = at(tot.get("", {}).get(own, [])) + (at(tot[ek][own]) if ek and ek in tot else 0)
        p_ = at(tot.get("", {}).get(opp, [])) + (at(tot[ek][opp]) if ek and ek in tot else 0)
        wt = at(tiers)
        if wt > 0 and o > 0:
            # one mod: weight / pool. Two mods: the first is drawn from both sides, the second
            # from the opposite side. Both counts are assumed equally likely.
            ws.append(wt)
            chs.append(wt / (o + p_) * (1 + 0.5 * p_ / o))
        else:
            chs.append(0.0)
    if not ws:
        return 0, 0.0
    return round(sum(ws) / len(ws)), sum(chs) / len(chs)


def craft_all(r):
    """Every tier present on the row (a few rows, mostly essence mods, have no T1)."""
    return [t for t in (r[6], r[7] if len(r) > 7 else None) if t]


def craft_ts(r, tiers):
    """The tiers a regex should cover: T1 only, or T1 + T2. A row that lacks the tier asked
    for still counts, using the one it has."""
    ts = [t for t in (r[6], r[7] if tiers == 2 and len(r) > 7 else None) if t]
    return ts or craft_all(r)[:1]


def craft_item_sides(text):
    """Sides of the modifiers on an item copied with Ctrl+Alt+C: a list of "P" / "S"."""
    out = []
    for line in text.splitlines():
        t = line.strip()
        if t.startswith("{") and "Modifier" in t:
            if "Prefix Modifier" in t:
                out.append("P")
            elif "Suffix Modifier" in t:
                out.append("S")
    return out


def craft_side_map(cls=None):
    """Lower-case affix names and stat texts -> set of sides ("P", "S") they can occupy,
    for one item type, or for every item type when cls is empty or unknown."""
    by_class, _ = craft_data()
    classes = [cls] if cls in by_class else list(by_class)
    m = {}
    for c in classes:
        for r in by_class[c]:
            for t in craft_all(r):
                for key in (craft_term_of(t).lower(), t[0].lower()):
                    if key:
                        m.setdefault(key, set()).add(r[3])
    return m


def craft_term_sides(term, side_map):
    """The sides an affix matching this search term can sit on."""
    sides = set()
    for key, sd in side_map.items():
        if term.rx.search(key):
            sides |= sd
    return sides


def craft_row_key(r):
    return f"{r[2]}|{r[3]}|{r[4]}|{r[1]}"


def craft_term_of(t):
    """The text a regex searches for: the affix name, or the notable for cluster enchants."""
    m = re.search(r"Added Passive Skill is (.+)$", t[0])
    return m.group(1) if m else (t[2] if len(t) > 2 else "")


def _craft_rx_escape(s):
    return re.sub(r"([.*+?^${}()|\[\]\\])", r"\\\1", s)


def craft_shortest(n, others):
    """Shortest piece of n (3+ characters, no leading or trailing space) that no other name
    or stat text on this item type contains."""
    for k in range(min(3, len(n)), len(n) + 1):
        for i in range(0, len(n) - k + 1):
            bit = n[i:i + k]
            if bit.startswith(" ") or bit.endswith(" "):
                continue
            if not any(o != n and bit in o for o in others):
                return bit
    return n


def craft_regex(rows_all, states, tiers=2, mode="any", short=True, enchants=None, in_enchant=False):
    """Build the regex text. states maps row key -> 'want' / 'avoid'. Returns (regex, shared)."""
    pool = {}
    for r in rows_all:
        for t in craft_all(r):
            if craft_term_of(t):
                n = craft_term_of(t).lower()
                pool[n] = pool.get(n, 0) + 1
    names = list(pool)
    texts = set()
    for r in rows_all:
        for t in craft_all(r):
            texts.add(t[0].lower())
    for v in (enchants or {}).values():
        texts.add(v.lower())
    want, avoid, shared = [], [], []
    by_key = {craft_row_key(r): r for r in rows_all}
    for k, st in states.items():
        r = by_key.get(k)
        if not r:
            continue
        for t in craft_ts(r, tiers):
            if not craft_term_of(t):
                continue
            n = craft_term_of(t).lower()
            if pool.get(n, 0) > 1 and not in_enchant:
                shared.append(craft_term_of(t))
            others = names + [x for x in texts if n not in x]
            bit = craft_shortest(n, others) if short else n
            (want if st == "want" else avoid).append(_craft_rx_escape(bit))

    def uniq(a):
        return list(dict.fromkeys(a))
    out = []
    if want:
        out.append('"' + "|".join(uniq(want)) + '"' if mode == "any"
                   else " ".join(f'"{x}"' for x in uniq(want)))
    if avoid:
        out.append('"!' + "|".join(uniq(avoid)) + '"')
    return " ".join(out), uniq(shared)


class CraftRegexEditor(tk.Toplevel):
    """Item regex editor: pick an item type, click the stats you want or want to avoid, and
    send the finished regex to the crafting tab."""
    LIMIT = 250

    def __init__(self, app, craft):
        super().__init__(app)
        self.app, self.craft = app, craft
        self.title("Item Regex Editor")
        self.configure(bg=BG)
        fit_window(self, 1180, 820, 960, 560)
        try:
            self.attributes("-topmost", bool(app.vars["on_top"].get()))
        except Exception:
            pass
        self.by_class, self.ench = craft_data()
        st = app.craft_state if isinstance(app.craft_state, dict) else {}
        self.sel = st.get("sel", {}) if isinstance(st.get("sel", {}), dict) else {}
        self.cls = st.get("cls") if st.get("cls") in self.by_class else "Two Hand Axes"
        self.enchant = st.get("ench", "")
        self.tiers = tk.IntVar(value=int(st.get("tiers", 2)))
        self.mode = tk.StringVar(value=st.get("mode", "any"))
        self.short = tk.BooleanVar(value=bool(st.get("short", True)))
        self.off_pools = set(st.get("off", ["Essence"]))
        try:
            self.ilvl = tk.IntVar(value=max(1, min(100, int(st.get("ilvl", 84)))))
        except Exception:
            self.ilvl = tk.IntVar(value=84)
        self.search_var = tk.StringVar(value="")
        self.sub_var = tk.StringVar(value="All base types")
        self.ench_var = tk.StringVar(value=self.enchant)
        self.iid_key, self.iid_sec = {}, {}
        self.key_iids = {}
        self._build()
        self._load_class(self.cls, self.enchant)
        self.search_var.trace_add("write", lambda *a: self._refresh())
        self.protocol("WM_DELETE_WINDOW", self._close)

    # ---------- state ----------
    def _bucket(self):
        return f"{self.cls}|{self.enchant}" if self.enchant else self.cls

    def _states(self):
        return self.sel.setdefault(self._bucket(), {})

    def _save(self):
        self.app.craft_state = {"sel": self.sel, "cls": self.cls, "ench": self.enchant,
                                "tiers": self.tiers.get(), "mode": self.mode.get(),
                                "short": bool(self.short.get()), "off": sorted(self.off_pools),
                                "ilvl": int(self.ilvl.get())}
        self.app._save_config(quiet=True)

    def _close(self):
        self._save()
        self.destroy()

    # ---------- UI ----------
    def _build(self):
        root = tk.Frame(self, bg=BG)
        root.pack(fill="both", expand=True, padx=14, pady=12)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(0, weight=1)

        lc, lf = builder_card(root, "ITEM TYPE")
        lc.grid(row=0, column=0, sticky="ns", padx=(0, 12))
        lf.rowconfigure(1, weight=1)
        self.types = ttk.Treeview(lf, show="tree", selectmode="browse", height=28)
        self.types.column("#0", width=210)
        self.types.tag_configure("grp", foreground=ACCENT)
        for gi, (g, items) in enumerate(CRAFT_GROUPS):
            self.types.insert("", "end", iid=f"g{gi}", text=g, open=True, tags=("grp",))
            for c in items:
                if c in self.by_class:
                    self.types.insert(f"g{gi}", "end", iid=f"c:{c}", text="  " + c)
        self.types.grid(row=1, column=0, sticky="ns")
        self.types.bind("<<TreeviewSelect>>", self._on_type)

        right = tk.Frame(root, bg=BG)
        right.grid(row=0, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)

        sc, sf = builder_card(right, "STATS   (click a row to Want it, right-click to Avoid it, click again to clear)")
        sc.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        sf.rowconfigure(3, weight=1)
        sf.columnconfigure(0, weight=1)
        app_vars = self.app.vars
        bar = ttk.Frame(sf, style="Card.TFrame")
        bar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        bar.columnconfigure(0, weight=1)
        ttk.Entry(bar, textvariable=self.search_var).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.sub_box = ttk.Combobox(bar, textvariable=self.sub_var, state="readonly", width=22)
        self.sub_box.grid(row=0, column=1, padx=(0, 8))
        self.sub_box.bind("<<ComboboxSelected>>", lambda e: self._refresh())
        self.ench_box = ttk.Combobox(bar, textvariable=self.ench_var, width=30)
        self.ench_box.bind("<<ComboboxSelected>>", self._on_enchant)
        self.ench_box.bind("<KeyRelease>", self._ench_typing)
        self.ench_box.bind("<Return>", self._ench_commit)
        self.ench_box.bind("<FocusOut>", self._ench_commit)
        self._ench_job = None
        Tooltip(self.ench_box, "Type to search the enchants. The list narrows as you type; "
                               "press Enter to pick the top match, or choose one from the list.")
        tier_box = ttk.Frame(bar, style="Card.TFrame")
        tier_box.grid(row=0, column=3, padx=(4, 0))
        tipped(tier_box, ttk.Checkbutton, 'Closes this editor automatically once you press Use as target / final regex, so you can go straight to crafting.', text="Close window after Use as target / final regex",
                        variable=app_vars["c_close_editor"]).grid(row=0, column=0, sticky="w",
                                                                  pady=(0, 4))
        tiers_row = ttk.Frame(tier_box, style="Card.TFrame")
        tiers_row.grid(row=1, column=0, sticky="w")
        tipped(tiers_row, ttk.Radiobutton, 'Lists only the best tier of each mod.', text="T1 only", value=1, variable=self.tiers,
                        command=self._refresh).pack(side="left")
        tipped(tiers_row, ttk.Radiobutton, 'Lists the best two tiers of each mod and matches either.', text="T1 + T2", value=2, variable=self.tiers,
                        command=self._refresh).pack(side="left", padx=(14, 0))
        il_row = ttk.Frame(tier_box, style="Card.TFrame")
        il_row.grid(row=2, column=0, sticky="w", pady=(4, 0))
        ttk.Label(il_row, text="Item level").pack(side="left")
        ttk.Spinbox(il_row, textvariable=self.ilvl, from_=1, to=100, width=5
                    ).pack(side="left", padx=(6, 0))
        self.ilvl.trace_add("write", lambda *a: self._ilvl_changed())
        InfoIcon(il_row, "Weight = how often the game picks this stat compared with the others (higher is "
                         "more common). Odds ≈ the estimated chance that one Alteration gives this stat, "
                         "counting every tier your item level allows. Pick your base item's level here. "
                         "Based on game data; assumes an Alteration gives 1 or 2 mods equally often. "
                         "Armour: choose the base type in the drop-down for exact odds, otherwise it "
                         "averages them. A dash means no data (essence, veiled and fossil mods).").pack(
            side="left", padx=(6, 0))
        pool_wrap = ttk.Frame(sf, style="Card.TFrame")
        pool_wrap.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        tipped(pool_wrap, ttk.Button, 'Ticks every item-type filter so all mods are listed.', text="Select all", command=lambda: self._all_pools(True)
                   ).pack(side="left", padx=(0, 4))
        tipped(pool_wrap, ttk.Button, 'Unticks every item-type filter.', text="Deselect all", command=lambda: self._all_pools(False)
                   ).pack(side="left", padx=(0, 10))
        self.pool_scroll = HScrollFrame(pool_wrap)
        self.pool_scroll.pack(side="left", fill="x", expand=True)
        self.pool_row = self.pool_scroll.inner

        self.tree = ttk.Treeview(sf, columns=("state", "pool", "name", "t1", "t2", "wt", "odds", "mod"),
                                 show="headings", selectmode="browse", height=16)
        for col, text, w, anc in (("state", "Pick", 60, "center"), ("pool", "Pool", 84, "center"),
                                  ("name", "Affix name (T1 / T2)", 190, "w"),
                                  ("t1", "T1 (ilvl)", 170, "center"), ("t2", "T2 (ilvl)", 150, "center"),
                                  ("wt", "Weight", 64, "center"), ("odds", "Odds ≈", 70, "center"),
                                  ("mod", "Stat", 420, "w")):
            self.tree.heading(col, text=text, anchor=anc)
            self.tree.column(col, width=w, anchor=anc, stretch=(col == "mod"))
        self.tree.tag_configure("want", foreground=GREEN)
        self.tree.tag_configure("avoid", foreground=RED)
        self.tree.tag_configure("header", foreground=ACCENT, background=CARD,
                                font=("Segoe UI", 10, "bold"))
        sb = ttk.Scrollbar(sf, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.grid(row=3, column=0, sticky="nsew")
        sb.grid(row=3, column=1, sticky="ns")
        self.tree.bind("<Button-1>", self._on_click)
        self.tree.bind("<Button-3>", self._on_rclick)

        rc, rf = builder_card(right, "REGEX")
        rc.grid(row=1, column=0, sticky="ew")
        rf.columnconfigure(0, weight=1)
        opts = ttk.Frame(rf, style="Card.TFrame")
        opts.grid(row=1, column=0, sticky="w")
        ttk.Label(opts, text="Wanted stats:", style="Muted.TLabel").pack(side="left", padx=(0, 8))
        tipped(opts, ttk.Radiobutton, 'The item matches if it has ANY ONE of the selected stats.', text="OR  (any one of them)", value="any", variable=self.mode,
                        command=self._regen).pack(side="left")
        tipped(opts, ttk.Radiobutton, 'The item matches only if it has ALL of the selected stats.', text="AND  (all of them)", value="all", variable=self.mode,
                        command=self._regen).pack(side="left", padx=(8, 16))
        tipped(opts, ttk.Checkbutton, 'Uses the shortest unique piece of each mod name, keeping the regex short.', text="Shorten names", variable=self.short,
                        command=self._regen).pack(side="left")
        self.count_lbl = ttk.Label(opts, text="0 / 250", style="Muted.TLabel")
        self.count_lbl.pack(side="left", padx=(16, 0))
        tipped(opts, ttk.Button, 'Clears the selected stats and the regex.', text="Clear", command=self._clear).pack(side="left", padx=(16, 0))
        self.rx_box = tk.Text(rf, height=3, wrap="word", bg=FIELD, fg=TEXT, relief="flat",
                              font=("Consolas", 10), padx=8, pady=6, highlightthickness=1,
                              highlightbackground=BORDER)
        self.rx_box.grid(row=2, column=0, sticky="ew", pady=(8, 6))
        self.note = ttk.Label(rf, text="", style="Muted.TLabel", wraplength=900, justify="left")
        self.note.grid(row=3, column=0, sticky="w")
        btns = ttk.Frame(rf, style="Card.TFrame")
        btns.grid(row=4, column=0, sticky="w", pady=(8, 0))
        tipped(btns, ttk.Button, 'Sends the regex to the crafting tab as the TARGET: Alterations are spammed until the item matches.', text="Use as target regex", style="Accent.TButton", command=lambda: self._send("c_regex")
                   ).pack(side="left")
        tipped(btns, ttk.Button, 'Sends the regex to the crafting tab as the FINAL check used after Augment or Annul.', text="Use as final regex", style="Accent.TButton", command=lambda: self._send("c_final_regex")
                   ).pack(side="left", padx=6)
        tipped(btns, ttk.Button, 'Copies the regex to your clipboard.', text="Copy", command=self._copy).pack(side="left")

    # ---------- data ----------
    def _rows(self):
        rows = self.by_class[self.cls]
        if self.enchant:
            # notables belong to one enchant; the other stats (small passives, suffixes and
            # so on) are marked "All" or left blank and apply to every enchant
            rows = [r for r in rows
                    if r[1] in ("", "All") or self.enchant in r[1].split("; ")]
        return rows

    def _load_class(self, cls, enchant=""):
        self.cls, self.enchant = cls, enchant
        rows = self.by_class[cls]
        subs = sorted({s for r in rows for s in (r[1].split("; ") if r[1] and r[1] != "All" else [])})
        if cls in CRAFT_CLUSTERS:
            self.sub_box.grid_remove()
            self.ench_box.grid(row=0, column=2, padx=(0, 8))
            names = sorted((self.ench.get(cls) or {}).keys())
            self.ench_box.config(values=names)
            if self.enchant not in names:
                self.enchant = names[0] if names else ""
            self.ench_var.set(self.enchant)
        else:
            self.ench_box.grid_remove()
            self.enchant = ""
            if subs:
                self.sub_box.grid(row=0, column=1, padx=(0, 8))
            else:
                self.sub_box.grid_remove()
            self.sub_box.config(values=["All base types"] + subs)
            self.sub_var.set("All base types")
        pools = [p for p in CRAFT_POOL_ORDER if p in {r[2] for r in rows}]
        for w in self.pool_row.winfo_children():
            w.destroy()
        self.pool_vars = {}
        for p in pools:
            v = tk.BooleanVar(value=p not in self.off_pools)
            self.pool_vars[p] = v
            ttk.Checkbutton(self.pool_row, text=p, variable=v,
                            command=self._on_pool).pack(side="left", padx=(0, 10))
        try:
            self.types.selection_set(f"c:{cls}")
            self.types.see(f"c:{cls}")
        except Exception:
            pass
        self._refresh()

    def _on_type(self, event=None):
        sel = self.types.selection()
        if not sel or not sel[0].startswith("c:"):
            return
        c = sel[0][2:]
        if c != self.cls:
            self._load_class(c)

    def _ench_matches(self, text):
        words = text.lower().split()
        names = sorted((self.ench.get(self.cls) or {}).keys())
        hits = [n for n in names if all(w in n.lower() for w in words)]
        # names that start with what you typed come first
        hits.sort(key=lambda n: (not n.lower().startswith(text.lower().strip()), n.lower()))
        return hits

    def _ench_typing(self, event=None):
        if event is not None and event.keysym in ("Return", "Tab", "Up", "Down", "Escape",
                                                  "Left", "Right", "Shift_L", "Shift_R",
                                                  "Control_L", "Control_R"):
            return
        text = self.ench_var.get()
        full = sorted((self.ench.get(self.cls) or {}).keys())
        hits = self._ench_matches(text) if text.strip() else full
        self.ench_box.config(values=hits or full)
        if self._ench_job is not None:
            try:
                self.after_cancel(self._ench_job)
            except Exception:
                pass
        if hits and text.strip():
            # show the best match's stats after a short pause in typing
            self._ench_job = self.after(400, lambda: self._ench_apply(hits[0], keep_text=True))

    def _ench_apply(self, name, keep_text=False):
        self._ench_job = None
        if name != self.enchant:
            self.enchant = name
            self._refresh()
        if not keep_text:
            self.ench_var.set(name)
            self.ench_box.config(values=sorted((self.ench.get(self.cls) or {}).keys()))

    def _ench_commit(self, event=None):
        if self._ench_job is not None:
            try:
                self.after_cancel(self._ench_job)
            except Exception:
                pass
            self._ench_job = None
        text = self.ench_var.get()
        hits = self._ench_matches(text) if text.strip() else []
        names = sorted((self.ench.get(self.cls) or {}).keys())
        if text in names:
            self._ench_apply(text)
        elif hits:
            self._ench_apply(hits[0])
        else:
            self.ench_var.set(self.enchant)       # nothing matched: put the current one back
            self.ench_box.config(values=names)
        if event is not None and event.keysym == "Return":
            self.focus_set()

    def _on_enchant(self, event=None):
        self._ench_apply(self.ench_var.get())

    def _all_pools(self, on):
        for v in self.pool_vars.values():
            v.set(on)
        self._on_pool()

    def _on_pool(self):
        self.off_pools = {p for p, v in self.pool_vars.items() if not v.get()} | \
            {p for p in self.off_pools if p not in self.pool_vars}
        self._refresh()

    def _visible(self):
        q = self.search_var.get().strip().lower()
        sub = self.sub_var.get()
        out = []
        for r in self._rows():
            if r[2] in self.off_pools:
                continue
            if not self.enchant and sub not in ("", "All base types"):
                if r[1] not in ("", "All") and sub not in r[1].split("; "):
                    continue
            hay = (" ".join(t[0] + " " + (t[2] if len(t) > 2 else "") for t in craft_all(r))
                   + " " + r[4]).lower()
            if q and q not in hay:
                continue
            out.append(r)
        return out

    @staticmethod
    def _range(t):
        if not t:
            return "-"
        nums = re.findall(r"\([^)]*\)|\d+(?:\.\d+)?", t[0].split(" / ")[0])
        return f"{' to '.join(nums[:2])}  ({t[1]})" if nums else f"({t[1]})"

    def _refresh(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self.iid_key, self.iid_sec, self.key_iids = {}, {}, {}
        rows = self._visible()
        states = self._states()
        n = 0
        for side, title in (("P", "PREFIXES"), ("S", "SUFFIXES")):
            part = sorted((r for r in rows if r[3] == side),
                          key=lambda r: (CRAFT_POOL_ORDER.index(r[2]) if r[2] in CRAFT_POOL_ORDER else 99,
                                         craft_all(r)[0][0]))
            if not part:
                continue
            self.tree.insert("", "end", iid=f"h_{side}", values=("", "", "", "", "", "", "", f"{title}  ({len(part)})"),
                             tags=("header",))
            for r in part:
                k = craft_row_key(r)
                iid = f"r{n}"
                n += 1
                self.iid_key[iid] = k
                self.tree.insert("", "end", iid=iid, values=self._values(r, states.get(k)),
                                 tags=((states[k],) if k in states else ()))
        self._regen()

    def _values(self, r, st):
        t2 = r[7] if len(r) > 7 and r[7] else None
        label = {"want": "WANT", "avoid": "AVOID"}.get(st, "")
        names = [craft_term_of(t) for t in ([r[6]] if r[6] else []) + ([t2] if t2 and self.tiers.get() == 2 else [])]
        if not names:
            names = [craft_term_of(craft_all(r)[0])]
        wt, odds = "-", "-"
        try:
            o = craft_odds(r, int(self.ilvl.get()), self._cur_sub())
        except Exception:
            o = None
        if o is not None:
            wt = str(o[0]) if o[0] else "0"
            odds = ("%.1f%%" % (o[1] * 100) if o[1] >= 0.001 else "<0.1%") if o[0] else "can't roll"
        return (label, r[2], " / ".join(names), self._range(r[6]),
                self._range(t2) if self.tiers.get() == 2 else "", wt, odds,
                craft_all(r)[0][0].split(" / ")[0])

    def _ilvl_changed(self):
        try:
            int(self.ilvl.get())
        except Exception:
            return
        if getattr(self, "_il_job", None):
            try:
                self.after_cancel(self._il_job)
            except Exception:
                pass
        self._il_job = self.after(350, self._refresh)

    def _cur_sub(self):
        try:
            return self.sub_var.get()
        except Exception:
            return ""

    def _click_toggle(self, event, state):
        """Click anywhere on a row to add it (state), click again to remove it."""
        if self.tree.identify_region(event.x, event.y) != "cell":
            return None
        iid = self.tree.identify_row(event.y)
        if not iid:
            return None
        k = self.iid_key.get(iid)
        if not k:
            return "break"
        states = self._states()
        nxt = None if states.get(k) == state else state
        if nxt:
            states[k] = nxt
        else:
            states.pop(k, None)
        r = next(x for x in self._rows() if craft_row_key(x) == k)
        self.tree.item(iid, values=self._values(r, nxt), tags=((nxt,) if nxt else ()))
        self._regen()
        return "break"

    def _on_click(self, event):
        return self._click_toggle(event, "want")

    def _on_rclick(self, event):
        return self._click_toggle(event, "avoid")

    def _clear(self):
        self.sel[self._bucket()] = {}
        self._refresh()

    # ---------- regex ----------
    def _regen(self):
        rx, shared = craft_regex(self._rows(), self._states(), self.tiers.get(), self.mode.get(),
                                 bool(self.short.get()), self.ench.get(self.cls), bool(self.enchant))
        self.rx_box.delete("1.0", "end")
        self.rx_box.insert("1.0", rx or "Click stats in the list to add them")
        over = len(rx) > self.LIMIT
        self.count_lbl.config(text=f"{len(rx)} / {self.LIMIT}", foreground=RED if over else MUTED)
        msg = ("Longer than the 250-character game search limit. That only matters if you paste "
               "it into the game's search box; this program has no limit. ") if over else ""
        if shared:
            msg += "Shared names (also used by other stats on this item type): " + \
                   ", ".join(dict.fromkeys(shared)) + ". "
        self.note.config(text=msg + "Terms are affix names, so the crafting tab copies items "
                                    "with Ctrl+Alt+C to see them.")
        self._current = rx
        self._save()

    def _send(self, var):
        if not getattr(self, "_current", ""):
            messagebox.showinfo("Regex", "Pick at least one stat first.", parent=self)
            return
        self.app.vars[var].set(self._current)
        if var == "c_regex":
            self.app.vars["c_target_class"].set(self.cls)
        self.craft._log(f"Regex editor: set the {'target' if var == 'c_regex' else 'final'} regex.", BLUE)
        if self.app.vars["c_close_editor"].get():
            self._close()

    def _copy(self):
        if getattr(self, "_current", ""):
            self.clipboard_clear()
            self.clipboard_append(self._current)


# ---- embedded modifier sheet (zlib + base64) ----
_CRAFT_DATA_B64 = (
    "eNrsnVuT20ayoP8KwxEnRg65NQRxIek32brOsWytWrb2jMMPUDdazRWb6AVJedrrH7+ZdUNdgSqQagCUnmyxUVVZ96ysrPz+3zcX63y7LbbffP"
    "/7Nz+u8z+333z3zZP8w4eiwv97s98Uk/qfv8C/XuSby8n5n2V1ib+8va72291q82Fi/k388vg/hfLvV/kF+eH8orjdVeR/38Hv+N8fSiLB+S7/"
    "xH6vtvz/3/5Z6qXzX1gJ4t+8hGer7TUK96Yk3/+v/eoTrcmLYn1T7GiJl3eTx9VNuSd/eL4uaWk/lCX5+/n1qliT1I9v9mua5g3kSb4p1uTf/y"
    "r+LNbkk/d32+1E/POn1VUxeQYN/BH/9Srf5PW/Xty9r1aX9b9/3a3Wq91d/cPb1eZit6fN8+N1Xt2QH6vV5iMV4kWx2u4mP67L/GP9zx+qsry4"
    "Luofnhd5Jf7xtiyJXC8v6X9/yqsPBWQBXVhUtdivisvV/sb8/fwmX6/1n//47psrGDy/T7/7Blum+LBfkxJfYzmbi6rIt8UlVh3+Hc2++e73bx"
    "4+iJLpWZQuv53syslN/p/VDZRGP1lE333z7/zqqiogY/JpDJ/Gtk/nKXTAeg8fwpeNpb8r8tty83Rd3BSbXb5+kt/kH4rXRXUB/4TvMhTqQRqd"
    "gUT/NVnxVBORYEJTTP5c7a4nj3e7/OLj5Pzjao2NsshgvhSfchilOA2I1A+S+CyddsgLKv8LDNDb8s+iIpk5avZTeZGvYUyUW5obNi1W4vHl5X"
    "byIM3OFnPSYA+iaXoWZdNvJ+TjCf96EeNoXK8uVuUee3CzX68biyrXl3VJ07qoRXQWRRErK4vPogX0FH5dFzWD0VvdQfOsV1veQDRxtjhbzlja"
    "OIMBMdfSYg8/3ezKm/etjfFsVRV2CZdn0YxLuJiezSJoDfxalTCv3pcbXcB5chZNedoUxuE81dLOE6xdccP6vklCMRpfX99tVxfaMHy8uXx8cb"
    "Gv8ou7NzSz775ZkHE5T8/m6rjkGfCh9M8JTBP4bDadEll5RhOeE3b3k9UFjNCy+seWDtEMsk3asyW1TuzZziHbpze3RUVz9an8eXkBq1dx+by4"
    "+an4VKz5wH0YYQnkp0l5NeGfweqFq14K+b7Oq/xDufmHz3DVS3tVrItCKpKuQjN7keRjVnAGNaSLx02Oax5rPJe0ctIFDAwYuPku3+zaWuen1Y"
    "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"
    "i72p4VGtmgPD6i5eu+scgsZUhRb2She2oced+j0Njy4CEIRBPpVG9kR8tjStHDGQ7iiWwcBMO2ZoMFzkaQ4OGZfUptOc0k/S4aDto69o+6Z2GC"
    "7aPhov2j4aGdo++oq21xthmEj4qIW+TiVmOy1tB8rPJiHomKmBvBj1QjXyrZbnNBFZuQna0SkA4qPRYMCjE8OAW+pDVyEWzs6l9qBhU1sz6TJQ"
    "x8Gzt3p2tmxO5tnsksZTDxP4zy9X1Am9k+6jyeqn/QRIOhCuevQVQK4ymaOvAPKOAPLoxAHk0ekByKMTApBHpwsgj75kAHk0XAB5NFoAefQVQN"
    "4OII9ODUAenQCAPBongDw6MQB5dIoA8miAAPLoZAHk0WAB5NEoAOTRiADk0VcAeSuAPDohAHl0sgDy6IsAkEdfAeTuRhg3gDw6LQB59BVA3gIg"
    "j04KQB59BZDbAeRRAIC8wSFsJhwLjucQ5gaSc7vkMf3ODGpz9EWj2aMvAM0e9cvljsbE5Y765XJHQ+FyR+PgckcnwOWOxs7ljsbG5Y7653JHfX"
    "O5o3vickfD43JHvXC5o/FzuaOeudzRILjcUa9c7ui0uNzRcLnc0aC53NEQudzROLjc0SC43NGYuNzRYLjc0SC43NGguNzRcLncUe9c7mg0XO5o"
    "PFzuaKRc7mj4XO5oFFzuaNBc7mh0XO5obFzuaIRc7mhQXO6ody531DOXOxoxlzvqj8sd9cHlju6Ryx31zOWOeuRyR0PmckdfIJc7GgGXOxojlz"
    "saGZc7GgiXO+qFyx31w+WOeudyRz1zuaPeuNxRn1zuqA8ud9QDlzvqg8sd9cHljvrhckf9cLmj++dyR/fP5Y764HJHfXC5o7643FFfXO5oAFzu"
    "qFcudzQYLnc0EC53dJ9c7ug+udxRb1zuqF8udzR0Lnc0Yi53dL9c7ujeudxRL1zuqBcudzQYLnc0EC53NDwudzQcLnd0IlzuqF8ud9Q7lzu6Zy"
    "53dO9c7mgYXO6ofy531AOXO+qByz2zQCXp20p+10UdELEBiadgi0Nzju1M3Q5Jm1PvQsE2fQUbMuea8mp7iACntDAJ8FhnFYCSc89r5K63ELjs"
    "BwlB9gm7EJSHa/Ae2oUQ2nyQJPUZwCoOA87CbAjsF642BAkjdA2rLD/B3Xt5g/MysGWCZDCLRgDUq/zDartrL/j+uPWzk+XWz+6PWz8bPLd+Nn"
    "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"
    "HeyUBR3smIUN7JV5R3K8o7OSGUd3KyKO/kNFHeyReB8k6+orzdjTBulHdyWijv5CvKuwXlnZwUyjv5UlHeydhR3slIUd7JF4DyTr4clHfyxaC8"
    "k35R3smYUN5JvyjvZCgo72QcKO/kBFDeydhR3snYUN5J/yjvpG+Ud3JPKO9keCjvpBeUdzJ+lHfSM8o7GQTKO+kV5Z0MF+WdDBrlnQwR5Z2MA+"
    "WdjAblnQwC5Z2MCeWdDAblnQwC5Z0MCuWdDBflnfSO8k5Gg/JOxoPyTkaK8k6Gj/JORoHyTgaN8k5Gh/JOxobyTkaI8k4GhfJOekd5Jz2jvJMR"
    "o7yT/lDeSR8o7+QeUd5JzyjvpEeUdzJklHfyBaK8kxGgvJMxoryTkaG8k4GgvJNeUN5JPyjvpHeUd9IzyjvpDeWd9InyTvpAeSc9oLyTPlDeSR"
    "8o76QflHfSD8o7uX+Ud3L/KO+kD5R30gfKO+kL5Z30hfJOBoDyTnpFeSeDQXknA0F5J/eJ8k7uE+Wd9IbyTvpFeSdDR3knI0Z5J/eL8k7uHeWd"
    "9ILyTnpBeSeDQXknA0F5J8NDeSfDQXknJ4LyTvpFeSe9o7yTe0Z5J/eO8k6GgfJO+kd5Jz2gvJMeUN7pyaK80/tDeaeDR3mng0d5p18yyju9V5"
    "R3OjKUdzo+lHc6eJR3Og6UdzpulHfaK8o7HSnKOx0DyjsdDco7PSWUdzpclHc6DpR3OkqUdzpwlHf6JaO803GgvNOeUd5pXyjvdLwo73R0KO90"
    "0CjvdMAo73RsKO/09FHe6WhR3ulJoLzTk0B5pz2ivNNTomGnA6Jhp340bEtoPKpaESf0qc87A59gdgZ/Oh0hrNsiswVA+MsGs5RBp+jU5Y+90Q"
    "X6J4/H3kXqhuYeJu47PS3cdzpk3Hf6Fffd1A7DxX2n48V9pyPDfadfcd96I4wXjZ2OAI2dDhGNnZ4CGttSCVCO6EttyOCXDe8gNrBkFa6BUsEy"
    "4WJwd2XR23yY/pPAdJKWW1Y3bDo9YbJ36kP2JusM2rjlfrrroGSLB+YkNp3aU3dhXTBU3nd6YrzvdAS87/Qr79tKrU6/8r478r7TE+d9p27e9/"
    "ZtDkggL9WSfOnFAjUAyLpq6ZOVndacnhD3Oz0h7nc6XIp2egoU7XS0FO30K0W7naKdnhpFOz0BinZ6YhTt9BQp2ukAKdrpyVK008FStNOBUrTT"
    "r2TqVjJ1ekJk6vRkydTpaZKp06/MZncjjJvZnJ4Ws9lSHeBxXlR3P5awmZZ/brjb/8xx0KZfT/jn6D6EV5h3LHy8bcpZTt0tubgl/0qbdtOm05"
    "OiTadfKm06HTttOh0pbTq14ImlsfTyimyLdjyxBbesRE2uIVveaGLSFVmnLF1Y4vQL4GmnXw5PO+2XMp2OiTKd9kuZTodCmU7HQZlOT4AynY6d"
    "Mp2OjTKd9k+ZTvumTKf3RJlOh0eZTnuhTKfjp0ynPVOm00FQptNeKdPpcCnT6aAp0+kQKdPpOCjT6Wgo0+kgKNPpmCjT6WAo0+kgKNPpoCjT6X"
    "Ap02nvlOl0NJTpdDyU6XSklOl0+JTpdBSU6XTQlOl0dJTpdGyU6XSElOl0UJTptHfKdNozZTodMWU67Y8ynfZBmU7vkTKd9kyZTnukTKdDpkyn"
    "XyBlOh0BZTodI2U6HRllOh0IZTrthTKd9kOZTnunTKc9U6bT3ijTaZ+U6bQPynTaA2U67YMynfZBmU77oUyn/VCm0/unTKf3T5lO+6BMp31Qpt"
    "O+KNNpX5TpdACU6bRXynQ6GMp0OhDKdHqflOn0PinTaW+U6bRfynQ6dMp0OmLKdHq/lOn03inTaS+U6bQXynQ6GMp0OhDKdDo8ynQ6HMp0eiKU"
    "6bRfynTaO2U6vWfKdHrvlOl0GJTptH/KdNoDZTrtgTKdnSxlOrs/ynQ2eMp0NnjKdPYlU6aze6VMZyOjTGfjo0xng6dMZ+OgTGfjpkxnI+U8Z2"
    "PgPGej4Txnp8R5zobLec7GwXnORsl5zgbOec6+ZM5zNg7Oc9Yz5znri/OcjZfznI2O85wNmKScjY2knJ0+STkbLUk5OwkGcdYjgzg7JQZxNiAG"
    "cTZCyK9FZrY1Pv3P7bq8hCcLXIMiY5A7DLB4efKCAzeX9NaBuEaw5LVTBH0rCFsXhIUhJ0mYLjakiQHzzewc4md4j3N198sGN0n1SQW1rtGwvd"
    "cr8Gog+yjzgp/qb9lYRkECDJMmnA0Zv5t9xe82tcNw8bvZePG72cjwu9lX/K7eCORFOLThL1fUSenlFS7mcMK3RsxBF4C4iYHIgujQzYDlZAul"
    "46ZiNosHgymd6getuEEePEil+kHKt+Th8XyzIfJ8s1Pg+WYnDMTNRkOazU6MNJuNgDSbdSfN4gofFsA+I4zMZjNcV7qsV+YWMGr2FSnbESmbnT"
    "hSNrMiZX3UpZnD2N5NXXIRZ01L/MHqmMwUzU4I3ZoNF91qFU2+y4GVVqxgv74nn7AgvcYFousmRr5ubFkgHWMNJ0/qX1bkc2HT2FcjZ9lmX4mw"
    "7UTY7NSIsNkp0ketlRJsAPr0TV6vGsBpl/SdnLJ0OLmeBifNnpqtIj5C92V8ny+cGNVsgGhXq0yvwBKF96EMNaSGg6b9vaDrrxRdkaUxgECOEM"
    "uOgUDHc/dsm0bI8GCq2VeYaitMNTshmGp2sjDVzGQ5qqcnB6rMVMGt55o2WFkT39E/QxvqMTtNSmz2lRLrboRxU2Kz06LEZl9Zqy2s1eykWKtZ"
    "d9YqtawH2KhNx22b+b0LaLU9Z79+HBVsNRspbDX7AlCk2ZeDIs36RZFmY0KRZv2iSLOhoEizcaBIsxNAkWZjR5FmY0ORZv2jSLO+UaTZPaFIs+"
    "GhSLNeUKTZ+FGkWc8o0mwQKNKsVxRpNmjeZzZE3mc2Dt5nNhreZzYI3mc2Jt5nNhjeZzYI3mc2KN5nNlzeZ9Y77zMbDe8zGw/vMxsp7zMbPu8z"
    "GwXvMxs07zMbHe8zGxvvMxsh7zMbFO8z6533mfXM+8xGzPvM+uN9Zn3wPrN75H1mPfM+sx55n9mQeZ/ZF8j7zEbA+8zGyPvMRsb7zAbC+8x64X"
    "1m/fA+s955n1nPvM+sN95n1ifvM+uD95n1wPvM+uB9Zn3wPrN+eJ9ZP7zP7P55n9n98z6zPnifWR+8z6wv3mfWF+8zGwDvM+uV95kNhveZDYT3"
    "md0n7zO7T95n1hvvM+uX95kNnfeZjZj3md0v7zO7d95n1gvvM+uF95kNhveZDYT3mQ2P95kNh/eZnQjvM+uX95n1zvvM7pn3md077zMbBu8z65"
    "/3mfXA+8x64H3OLdi3+vaX2tvFu75F7c89dTrzQR1hl3i7X4t3fCmG03N+nRGD6115g53BIw/YxKov/7zFUi3aUND/Lm+v3XKpgcjg89d3oCMT"
    "M+yFUywasZTfDGLVyGgjbpUt3tM5DkpsCzo+qScmdaCGYQKuzzhdV6hkyfFF2oXAegQJQSpuFwLILzZMQrsQ4uARJEl9XLGK8/Z6j160MHEvw6"
    "ThGk6QMEItssryE7gJSKPWX5YgGcyi0xRdvj+strv2gsWFNaUgfROxsL1Rgk+Z6VGV6wX0E4xl8O/86oqR4uDTmHq5mZ/iUeCH9b5wTo3TAAfb"
    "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"
)


_CRAFT_W_B64 = (
    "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"
    "DTFqitljA/bB5lSyi6UQ+t3b6lshcKpVcGzNOrAebpXMA8nQeYb6nxHn3FVK+zjdl127l0VN012ilLEnifzgDv01nhfZoY3m/LbzPP3xdIp8bF"
    "fQq7N9NGfYk2xZe/vz88Ph3b2GWECutud0vFz7I13xfIdri+rDbdL/kfm/XucDo+TyfcAPSLTuAe9B1hANXtsHFhADRlmAa9eJgGTR2mQROHad"
    "CEYRot2S4gJMZGdmsbOPbPEipCZwkVaWnR64OavLWHf4c2X2V6lUhbWYOlQ67ycJXkvhFHcgJqsDcHBbd0+wL1qLJ/vZZFumsPl71V0l/wyUJ0"
    "6HwhOi1V9Y7/4enNrj55CeqJqp80EUA0ZQQQnTsCyFAYFxnjKn5wKL90hBFNHWFE54gwMpT4N/K6Spz3k/tbXHAnz/qAenTtldtssv20l/jEr4"
    "GwIodIZ2ARTRRuRROGW9Hk4VaGBgm8b3497ArD2Z55S7TVncNjacJILmqENxXn727P3w6kKr/AjqcJjknXEDNG54gZo1cWM2aWxwVBR9S/z+AD"
    "PfAmhutlQf45FrDdwC2XXk9vaYS/knXtgseiNXgGqouG3tFLhd7R+UPvGoVFK3Xv0XT11PNYTFthlw6cYmcFTrHrDJxiVxk4xa4+cIpNmHWbpQ"
    "3CYtcbhMWuJwiLXUcQFrtkIAi7lkAQdolAEDZn/ANLEP/ALhf/wK43/oGlj38wVci63uzfne51DI+8rOYS3ebm9KSJCh2r33zjzal0YjuDq7Cj"
    "MpyNIA8o/fH+uHm8Lw+k7mpcWFXFrqjYwsdzqexpd22VSUIwumLNxdZR2/UMqemCE9j8wQnsMjECLHmMgF9D8SFODXqnY5yaCUMEWAMKt6evzl"
    "HNT2+quTMSTO7K9p+RnUs6s2RhASw5rG9okD6JRMCfv5XH4EX3K/OYyBb6ePrboYyUtnUE2lBXeGJw3tDUc67VER/R0ZhbT2p+ns3HtLNZmXZ2"
    "Iaadzcm0sxmZdqbZTTnob4sZumgucrSrWr38tC/3d3Jclb/bI2ksy9nV4ocaRvC1xKljcnbbFl3ZZGLZCYntRkv/7uhZhG6jqLjFstN2yhn05l"
    "Q6guvjs1NhQzn1tKTEZDibjwxns/HTbDjR/M1mc3s/kOSNOvFhV0Mzs7loZmYSkkaL/VlmjvtK2n371gfC9nxna0BPiw+H5ZdLhunk1yGMxbBR"
    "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"
    "zv//4fLjvf6Q=="
)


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
