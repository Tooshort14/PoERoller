"""
PoE Roller - GUI version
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
import math
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog

import pyautogui
import pyperclip
from pynput import keyboard

pyautogui.FAILSAFE = True   # mouse into a screen corner aborts
pyautogui.PAUSE = 0

APP_VERSION = "1.1.1"
# Bump WHATS_NEW_ID when the notes change; the popup shows once per id.
WHATS_NEW_ID = "2026-12-04a"
WHATS_NEW = [
    ("Essence odds window and prices", [
        "Pick the item type first. The Craft list then shows only the essences that work on it. Hover an essence "
        "to see the modifier it guarantees.",
        "Search the Craft list by essence name (zeal) or by what it gives on your item type (attack speed on a "
        "Two Hand Sword). The list narrows as you type.",
        "Horticrafting odds now has Fetch prices for lifeforce (poe.ninja).",
        "Essence and lifeforce prices can be entered per divine as well as in chaos. Costs also show the total "
        "in divines once you fill in what a Divine is worth.",
    ]),
    ("Annul / Exalt fix-up (Horticrafting and Essence tabs)", [
        "Optional. When the item has your wanted mods but too many, Annul it down to only those mods; if an "
        "Annulment removes a wanted mod the run starts over. The log shows the chance of surviving.",
        "Set a required prefix / suffix split (e.g. 2 prefix 1 suffix on a cluster jewel) and the number of "
        "mods to keep. If one wanted mod is missing and a slot is open it can Exalt, up to your limit.",
    ]),
    ("Horticrafting and essence odds", [
        "Odds now use the current game data (3.30). The old data was from 2022 and was missing newer mods.",
        "Cluster jewel notables each show their own name (they all read the same before), and suffix "
        "notables are no longer merged into one.",
        "Cost breakdowns show a TOTAL expected cost and update as soon as prices are fetched or typed.",
    ]),
    ("Only stats that can roll", [
        "The Item Regex Editor now hides stats that can never roll on the chosen item (and base type or "
        "cluster enchant). Untick \"Hide stats that can't roll\" to see them. Jewels, flasks and abyss "
        "jewels are only partly covered by the weight data, so nothing is hidden there.",
        "The essence odds window only offers Deafening essences and, for each, only the item types it works on.",
    ]),
    ("Settings tab and searchable lists", [
        "New Settings tab: rebind the Start, Stop and Pause keys.",
        "The craft and essence lists can be searched by typing. Clicking a stat in an odds window updates the "
        "regex, and price fetching uses poe.ninja's current endpoints.",
    ]),
    ("Horticrafting (new tab)", [
        "Repeats a Horticrafting Station craft until the item in the station matches your regex.",
        "Set the station item slot and the craft button, set the craft up by hand, press the Start key (F9 by default).",
        "Stops on a match, at your max crafts, or when the item stops changing (out of lifeforce / uses).",
        "New Essence crafting tab: essence, check the regex, repeat. Deafening essences reroll a Rare directly; "
        "lower tiers are Scoured between tries (Auto reads the essence to decide). Its odds and cost "
        "window gives expected essences and Scourings and the chaos cost (type prices or fetch them).",
        "Pick any of the 73 station crafts: the tab shows its lifeforce cost and totals what a run used.",
        "Odds and cost window: chance per craft, expected crafts and lifeforce / chaos cost for tag reforges, "
        "more / less likely, add-and-remove and influenced reforges on every item type, including jewels and "
        "cluster jewels (per enchant). Paste an item to mark what it has now.",
    ]),
    ("Alteration crafting", [
        "Crafting odds window: how many Alterations / Augments for your stats, the item level you need, "
        "and the cost in chaos. Prices can be typed (orbs per chaos or chaos each) or fetched with one button.",
        "Cluster jewels: T1 to T4 tick boxes, and a T3 / T4 column for stats that have them.",
        "Click a stat, then tick its own tiers under 'This stat only' (T1 on the must-have, T1-T3 on the rest).",
        "'Land this stat with Regal / Exalt' leaves a stat out of the Alteration target and adds a full-craft "
        "estimate (Alterations, then Regal + Exalt, scour and restart) to the odds window.",
        "Smart augment: separate rules for 'one of my prefix + suffix is showing' and 'my one stat is on the open side'.",
        "Settle for at least N of the final stats, or at least N prefixes and M suffixes.",
        "Paste item: copy an item in game, press Paste item and its stats are ticked for you.",
    ]),
    ("Running", [
        "Orb check: before a run, each orb you will use is read and the program stops if a position is on "
        "the wrong orb or warns if a stack is small.",
        "Prepare the item: Normal items get a Transmutation, Rare items are Scoured then Transmuted.",
        "Whole-inventory mode on the crafting tab, a focus guard, and a sound / taskbar flash when done.",
        "Run history now shows totals, orbs per hit, time per hit and chaos spent.",
    ]),
    ("Settings", [
        "Export settings / Import settings (Settings tab) share your presets and options with a friend. "
        "Importing asks whether to include screen positions.",
        "Hover the (i) icons for what each option does.",
    ]),
]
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
    "h_item_x": 900, "h_item_y": 500, "h_btn_x": 900, "h_btn_y": 800, "h_max": 200, "h_stall": 4, "h_delay": 0.5,
    "e_ess_x": 300, "e_ess_y": 400, "e_scour_x": 400, "e_scour_y": 300, "e_item_x": 900, "e_item_y": 500,
    "e_max": 100, "e_stall": 3, "e_mode": "auto", "e_regex": "", "e_adv": True, "e_settle": 0,
    "e_craft": "0", "e_price_ess": "", "e_price_unit": "chaos", "c_price_div": "", "h_price_unit": "chaos",
    "key_start": "f9", "key_stop": "f8", "key_pause": "f10",
    "h_regex": "", "h_adv": True, "h_settle": 0, "h_craft": "0", "h_o_auto": True, "h_o_class": "Rings", "h_o_base": "0", "h_o_ilvl": 84,
    "h_o_inf1": False, "h_o_inf2": False, "h_o_inf3": False, "h_o_inf4": False, "h_o_inf5": False, "h_o_inf6": False,
    "h_price_W": "", "h_price_V": "", "h_price_P": "", "h_price_R": "", "h_price_S": "",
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
    "c_max": 500, "c_max_aug": 50, "c_max_regal": 5, "c_max_scour": 5, "c_max_exalt": 5, "c_max_annul": 50, "c_action": "stop", "c_regex": "", "c_final_regex": "", "c_settle": 0, "c_settle_p": 0, "c_settle_s": 0,
    "c_final_sides": "", "c_final_sides_rx": "", "c_adv": True, "c_smart": True, "c_smart_pair": True, "c_smart_open": True, "c_target_class": "", "c_close_editor": False,
    "c_trans_x": 150, "c_trans_y": 300, "c_max_trans": 5, "c_mode": "single", "c_prep": True, "c_orb_check": True,
    "focus_guard": True, "alert_on": True, "c_price_league": "", "c_price_alt": "", "c_price_regal": "", "c_price_exalt": "", "c_price_scour": "", "c_price_trans": "", "c_price_aug": "", "c_price_mode": "per",
}
for _p in ("h", "e"):
    DEFAULTS.update({_p + "_fix": False, _p + "_fix_keep": 0, _p + "_fix_pre": 0, _p + "_fix_suf": 0,
                     _p + "_fix_ann": 6, _p + "_fix_exa": 1,
                     _p + "_ann_x": 500, _p + "_ann_y": 300, _p + "_exa_x": 600, _p + "_exa_y": 300})

_MOD_HDR = re.compile(r"\{[^}\n]*?\b(Prefix|Suffix) Modifier", re.I)


def mod_counts(text):
    """(prefixes, suffixes) on an item copied with Ctrl+Alt+C."""
    p = s_ = 0
    for m in _MOD_HDR.finditer(text or ""):
        if m.group(1).lower() == "prefix":
            p += 1
        else:
            s_ += 1
    return p, s_


def annul_keep_chance(total, keep):
    """Chance that Annulling down from `total` mods to `keep` mods never removes one of the `keep`
    wanted mods: each Annul removes one mod at random, so this is 1 / C(total, keep)."""
    if total <= keep or keep < 0:
        return 1.0
    return 1.0 / math.comb(total, keep)


def run_fixup(app, cfg, text, pos_terms, matches, read, use_orb, log, paused):
    """Annul / Exalt fix-up for an item that has (nearly) the wanted mods. Returns
    (result, text, annuls, exalts); result is "match", "lost" (an Annul removed a wanted mod),
    "unfixable" or "stop"."""
    ann = exa = 0
    keep = cfg["fx_keep"] or len(pos_terms)
    wp, ws = cfg["fx_pre"], cfg["fx_suf"]
    was_ok, last = None, None
    while True:
        if app.stop_event.is_set():
            return "stop", text, ann, exa
        paused()
        p, s_ = mod_counts(text)
        total = p + s_
        if total == 0:
            if not cfg.get("_warned"):
                cfg["_warned"] = True
                log("Fix-up needs the Ctrl+Alt+C copy so mods can be counted (turn it on).")
            return ("match" if matches(text) else "unfixable"), text, ann, exa
        ok = matches(text)
        if last == "annul" and was_ok and not ok:
            log(f"The Annulment removed a wanted mod (after {ann} annul(s)). Starting over.")
            return "lost", text, ann, exa
        split_bad = (wp and p != wp) or (ws and s_ != ws)
        if ok and total <= keep and not split_bad:
            return "match", text, ann, exa
        pmax = 2 if re.search(r"Item Class:\s*(Abyss )?Jewel", text, re.I) else 3
        if ok and (total > keep or (wp and p > wp) or (ws and s_ > ws)):
            if ann >= cfg["fx_ann"]:
                log(f"Hit the limit of {cfg['fx_ann']} annuls on this item.")
                return "unfixable", text, ann, exa
            if ann == 0:
                log(f"Annulling {total} mods down to {keep}: chance to keep every wanted mod "
                    f"{annul_keep_chance(total, keep) * 100:.1f}%.")
            action, orb = "annul", cfg["fx_ann_pos"]
        else:
            miss = sum(1 for t in pos_terms if not t.search(text))
            if (not ok and miss != 1) or exa >= cfg["fx_exa"] or (p >= pmax and s_ >= pmax):
                return "unfixable", text, ann, exa
            action, orb = "exalt", cfg["fx_exa_pos"]
        was_ok, last = ok, action
        use_orb(orb)
        if action == "annul":
            ann += 1
        else:
            exa += 1
        new = read()
        if not new:
            return "unfixable", text, ann, exa
        if new == text:
            log("The item did not change. Out of orbs or a missed click.")
            return "unfixable", text, ann, exa
        text = new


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


PRICE_API = "https://poe.ninja/poe1/api/economy"
# poe.ninja asks apps to identify themselves; put your contact (Discord / e-mail) here.
PRICE_UA = "MapChaosRoller-prices (PoE crafting helper; only fetched when a user presses the button)"
PRICE_NAMES = {"alt": "Orb of Alteration", "aug": "Orb of Augmentation", "regal": "Regal Orb",
               "exalt": "Exalted Orb", "scour": "Orb of Scouring", "trans": "Orb of Transmutation"}
_price_cache = {}


def parse_price_lines(data):
    """Chaos value of ONE orb for each craft currency, from a poe.ninja stash currency overview."""
    chaos = {}
    for ln in (data.get("lines") or []):
        try:
            chaos[str(ln.get("currencyTypeName", ""))] = float(ln.get("chaosEquivalent"))
        except (TypeError, ValueError):
            continue
    return {k: chaos[n] for k, n in PRICE_NAMES.items() if chaos.get(n, 0) > 0}


def _ninja_json(url, get=None):
    req = urllib.request.Request(url, headers={"User-Agent": PRICE_UA, "Accept": "application/json"})
    try:
        with (get or urllib.request.urlopen)(req, timeout=15) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"poe.ninja answered HTTP {e.code} {e.reason}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"could not reach poe.ninja ({e.reason})") from None


def _ninja_league(league, get=None):
    if league:
        return league
    leagues = _ninja_json(f"{PRICE_API}/leagues", get)
    first = leagues[0] if isinstance(leagues, list) and leagues else {}
    league = str(first.get("id") or first.get("name") or "")
    if not league:
        raise RuntimeError("Could not find the current league name.")
    return league


def _ninja_exchange(league, kind, get=None):
    """{item name -> chaos each} from poe.ninja's exchange overview (Currency, Essence, ...)."""
    q = urllib.parse.urlencode({"league": league, "type": kind})
    data = _ninja_json(f"{PRICE_API}/exchange/current/overview?{q}", get)
    names = {str(it.get("id")): str(it.get("name")) for it in (data.get("items") or [])}
    primary = str((data.get("core") or {}).get("primary") or "chaos")
    out = {}
    for ln in data.get("lines") or []:
        nm = names.get(str(ln.get("id")))
        try:
            val = float(ln.get("primaryValue"))
        except (TypeError, ValueError):
            continue
        if nm and val > 0 and primary == "chaos":
            out[nm] = val
    return out


def fetch_prices(league="", get=None):
    """(league used, {alt, aug, regal, exalt, scour, trans -> chaos each}). Cached for 15 minutes."""
    now = time.time()
    hit = _price_cache.get(league)
    if hit and now - hit[0] < 900:
        return hit[1], hit[2]
    league = _ninja_league(league, get)
    prices = {}
    errs = []
    try:
        ex = _ninja_exchange(league, "Currency", get)
        prices = {k: ex[n] for k, n in PRICE_NAMES.items() if ex.get(n, 0) > 0}
    except Exception as e:
        errs.append(str(e))
    if not prices:
        try:
            q = urllib.parse.urlencode({"league": league, "type": "Currency"})
            prices = parse_price_lines(_ninja_json(f"{PRICE_API}/stash/current/currency/overview?{q}", get))
        except Exception as e:
            errs.append(str(e))
    if not prices:
        raise RuntimeError(errs[-1] if errs else f"No prices came back for league '{league}'. Check the league name.")
    _price_cache[""] = _price_cache[league] = (now, league, prices)
    return league, prices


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
    "regal_check": "For crafting a whole item: once the two stats match, Regal it, then check the final regex (all your stats). If it misses, Scour the item, Transmute it and start the Alterations again. Stops when the final regex matches or the Scouring Max is reached.",
    "regal_exalt_check": "Like the Regal option, but also adds an Exalted orb before checking the final regex. Use this to chase a third stat: Alteration/Augment for two stats, then Regal + Exalt for the last. Misses are Scoured and restarted until the final regex matches or the Scouring Max is reached.",
    "scour": "Keeps the match, then Scours the item back to Normal, Transmutes it and spams Alterations again. Repeats until the Scouring Max is reached (then it moves to the next item) or you press Stop.",
}
HORTI_TIPS = {
    "h_adv": "Copies the item with Ctrl+Alt+C so affix names can be matched as well as stat lines.",
    "focus_guard": "Pauses automatically when Path of Exile is not the active window so clicks never land in another program.",
    "alert_on": "Plays a sound and flashes the taskbar icon when a run finishes, so you can look away while it works.",
}

EXTRA_TIPS = {
    "c_smart": "When the item has one mod and the empty slot is on the side your wanted stat lives on (prefix or suffix), an Augmentation orb is used before the next Alteration. Needs Ctrl+Alt+C copy.",
    "c_smart_pair": "For a target of two or more stats (for example a prefix AND a suffix): an Augmentation orb is used only when the item shows one of your stats and the open slot is where the other lives.",
    "c_smart_open": "For a target of a single stat: an Augmentation orb is used when the item has one mod and the open slot is the side your stat lives on (prefix or suffix).",
    "c_orb_check": "Before the first craft, hovers each orb you will use and reads its stack size. Stops with a message if a position is not on the right orb, and warns when a stack is smaller than your max per item.",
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
    ("regal_check", "Regal, then check the final regex (miss = Scour and start over)"),
    ("regal_exalt_check", "Regal + Exalt, then check the final regex (miss = Scour and start over)"),
)
# how the "Then:" list is laid out: (caption, actions)
CRAFT_ACTION_GROUPS = (
    ("Finish here", ("stop", "regal", "regal_exalt")),
    ("Add a mod, then check the final regex  (miss = back to Alterations)", ("augment", "annul", "annul_to")),
    ("Full craft  (miss = Scour, Transmute and start over)", ("regal_check", "regal_exalt_check")),
    ("Keep every hit", ("scour",)),
)
CRAFT_FINAL_ACTIONS = ("augment", "annul", "annul_to", "regal_check", "regal_exalt_check")
CRAFT_RESTART_ACTIONS = ("scour", "regal_check", "regal_exalt_check")
CRAFT_ORB_LABEL = {"trans": "Transmutation", "alt": "Alteration", "augment": "Augmentation",
                   "regal": "Regal", "annul": "Annulment", "scour": "Scouring", "exalt": "Exalted"}
CRAFT_COUNT_KEYS = ("trans", "alt", "augment", "regal", "annul", "scour", "exalt")
CRAFT_OUTCOME = {   # code -> (status label, colour, grid cell state)
    "match": ("MATCH", GREEN, "match"), "done": ("DONE", GREEN, "match"),
    "limit": ("LIMIT", ACCENT, "gaveup"), "wrong": ("WRONG ITEM", RED, "skipped"),
    "empty": ("EMPTY", RED, "empty"), "stalled": ("STALLED", RED, "gaveup"),
    "ended": ("ENDED", RED, "gaveup"), "stopped": ("STOPPED", MUTED, "pending"),
}
CRAFT_PRESET_KEYS = {"regex": str, "final": str, "settle": int, "settle_p": int, "settle_s": int,
                     "sides": str, "sides_rx": str, "action": str, "target_class": str,
                     "smart": bool, "smart_pair": bool, "smart_open": bool, "prep": bool, "adv": bool,
                     "orb_check": bool,
                     "max": dict}
CRAFT_MAX_VARS = {"alt": "c_max", "augment": "c_max_aug", "regal": "c_max_regal",
                  "scour": "c_max_scour", "exalt": "c_max_exalt", "annul": "c_max_annul",
                  "trans": "c_max_trans"}
CRAFT_ORB_ITEM = {"trans": "Orb of Transmutation", "alt": "Orb of Alteration",
                  "augment": "Orb of Augmentation", "regal": "Regal Orb", "annul": "Orb of Annulment",
                  "scour": "Orb of Scouring", "exalt": "Exalted Orb"}


def craft_orbs_needed(action, smart, prep):
    """Which orbs a run will click, so they can be checked before it starts."""
    need = ["alt"]
    if smart or action == "augment":
        need.append("augment")
    if action in ("regal", "regal_exalt", "regal_check", "regal_exalt_check"):
        need.append("regal")
    if action in ("regal_exalt", "regal_exalt_check"):
        need.append("exalt")
    if action in ("annul", "annul_to"):
        need.append("annul")
    if prep or action in CRAFT_RESTART_ACTIONS:
        need += ["trans", "scour"]
    return list(dict.fromkeys(need))


def parse_stack(text, orb):
    """(is this the right orb, stack size or None) from a copied currency stack."""
    right = CRAFT_ORB_ITEM[orb].lower() in (text or "").lower()
    m = re.search(r"Stack Size:\s*([\d.,]+)\s*/", text or "")
    n = None
    if m:
        try:
            n = int(re.sub(r"[.,]", "", m.group(1)))
        except ValueError:
            n = None
    return right, n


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


def price_chaos(app_vars, key):
    """Chaos cost of ONE orb from what is typed in the price boxes (orbs per chaos, or chaos each)."""
    try:
        val = float(str(app_vars[key].get()).replace(",", ".").strip())
        if str(app_vars["c_price_mode"].get()) == "per":
            return 1.0 / val if val > 0 else None
        return val if val >= 0 else None
    except Exception:
        return None


def history_stats(entries, prices=None):
    """Totals over craft runs: orbs used, items hit, per-hit averages and (with prices) the chaos spent.
    prices maps a count key (alt, augment, ...) to chaos per orb, or None when not typed in."""
    runs = [e for e in entries if e.get("mode") == "craft"]
    tot = {k: 0 for k in CRAFT_COUNT_KEYS}
    hits = secs = 0
    for e in runs:
        c = e.get("counts", {}) if isinstance(e.get("counts"), dict) else {}
        for k in tot:
            try:
                tot[k] += int(c.get(k, 0))
            except (TypeError, ValueError):
                pass
        h = e.get("hits", 0)
        hits += int(h) if isinstance(h, (int, float)) else 0
        try:
            secs += float(e.get("secs", 0) or 0)
        except (TypeError, ValueError):
            pass
    out = {"runs": len(runs), "hits": hits, "totals": tot, "secs": secs}
    if hits:
        out["per_hit"] = {k: v / hits for k, v in tot.items() if v}
        out["secs_per_hit"] = secs / hits
    if prices:
        out["spent"] = sum(tot[k] * prices[k] for k in tot if prices.get(k) is not None)
        out["unpriced"] = [k for k in tot if tot[k] and prices.get(k) is None]
        if hits:
            out["spent_per_hit"] = out["spent"] / hits
    return out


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
        self.stats = tk.Label(f, text="", bg=CARD, fg=GREEN, font=("Segoe UI", 9), anchor="w",
                              justify="left", wraplength=900)
        self.stats.grid(row=4, column=0, columnspan=2, sticky="w", pady=(8, 0))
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
        if not isinstance(c, dict):
            c = {}
        if "chaos" in c:
            return f"{c['chaos']} Chaos"
        if "crafts" in c:
            return f"{c['crafts']} station crafts"
        if "essence" in c:
            return f"{c['essence']} Essences, {c.get('scour', 0)} Scouring"
        parts = [f"{c[k]} {CRAFT_ORB_LABEL[k]}" for k in CRAFT_COUNT_KEYS if c.get(k)]
        return ", ".join(parts) or "-"

    def reload(self):
        self.entries = list(reversed(history_load()))
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        for i, e in enumerate(self.entries):
            self.tree.insert("", "end", iid=str(i), values=(
                e.get("time", ""), {"map": "Map", "horti": "Horti", "essence": "Essence"}.get(e.get("mode"), "Craft"),
                e.get("result", ""), self.orbs_text(e)))
        self._put("Select a run to see its details.")
        self._show_stats()

    def _show_stats(self):
        v = getattr(self.master, "vars", {})
        prices = None
        if "c_price_mode" in v:
            pk = {"trans": "trans", "alt": "alt", "augment": "aug", "regal": "regal", "scour": "scour",
                  "exalt": "exalt"}
            prices = {k: price_chaos(v, f"c_price_{x}") for k, x in pk.items()}
        st = history_stats(self.entries, prices)
        if not st["runs"]:
            self.stats.config(text="No craft runs yet.")
            return
        bits = [f"Craft totals: {st['runs']} run(s), {st['hits']} item(s) hit"]
        if st.get("per_hit"):
            bits.append("per hit: " + ", ".join(f"{x:,.1f} {CRAFT_ORB_LABEL.get(k, k)}"
                                                for k, x in st["per_hit"].items()))
            bits.append(f"{st['secs_per_hit'] / 60:,.1f} min per hit")
        if st.get("spent", 0) > 0:
            t = f"spent about {st['spent']:,.0f} chaos at your prices"
            if "spent_per_hit" in st:
                t += f" ({st['spent_per_hit']:,.1f} per hit)"
            if st.get("unpriced"):
                t += " (not counting " + ", ".join(CRAFT_ORB_LABEL.get(k, k) for k in st["unpriced"]) + ")"
            bits.append(t)
        self.stats.config(text="   |   ".join(bits))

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
        h, c = e.get("hits"), e.get("counts", {})
        if isinstance(h, int) and h > 0 and isinstance(c, dict) and c.get("alt"):
            lines.append(f"Hits: {h}   Alterations per hit: {c['alt'] / h:,.1f}")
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
                             "finishes them your way.  " + hk_help(),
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
                ("First slot|use only for whole inventory", "inv_x1", "inv_y1", None),
                ("Last slot|use only for whole inventory", "inv_x2", "inv_y2", None))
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
        app._spin_row(f2, 1, "Stall limit", "stall_limit", 2, 20, 1)
        ttk.Label(f2, style="Muted.TLabel", wraplength=270, justify="left",
                  text="The stall limit is shared with the Map chaos tab. Delays and countdown are in "
                       "the Settings tab."
                  ).grid(row=5, column=0, columnspan=6, sticky="w", pady=(6, 0))
        extras = (
            ("c_smart", "Smart augment",
             "Uses an Augmentation orb on a one-mod item when the open slot could finish it. "
             "Needs Ctrl+Alt+C copy. Choose when:"),
            ("c_smart_pair", "   When one of my prefix + suffix stats is showing", ""),
            ("c_smart_open", "   When my one wanted stat is on the open side", ""),
            ("c_prep", "Prepare the item",
             "A Normal item gets a Transmutation orb. A Rare item is Scoured first, then "
             "Transmuted. Off = only Magic items are crafted."),
            ("c_orb_check", "Check my orbs before starting",
             "Reads each orb's stack size and checks the position is on the right orb."),
        )
        r = 6
        for var, text, note in extras:
            tipped(f2, ttk.Checkbutton, EXTRA_TIPS[var], text=text.strip(), variable=self.vars[var]
                   ).grid(row=r, column=0, columnspan=6, sticky="w",
                          padx=(22, 0) if text.startswith(" ") else 0,
                          pady=(2, 0) if text.startswith(" ") else (10, 0))
            r += 1
            if note:
                ttk.Label(f2, style="Muted.TLabel", wraplength=270, justify="left", text=note
                          ).grid(row=r, column=0, columnspan=6, sticky="w")
                r += 1

        # controls
        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        self.start_btn = ttk.Button(ctl, text=hk_text("start"), style="Start.TButton", command=self.start)
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(self.start_btn, 'Starts the run. Click into the game window during the countdown. Hotkey: the Start key (Settings tab).')
        self.pause_btn = ttk.Button(ctl, text=hk_text("pause"), style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(self.pause_btn, 'Pauses and resumes the run without losing your place. Hotkey: the Pause key (Settings tab).')
        self.stop_btn = ttk.Button(ctl, text=hk_text("stop"), style="Stop.TButton",
                                   command=app.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True)
        Tooltip(self.stop_btn, 'Stops the run. Hotkey: the Stop key (Settings tab). Moving the mouse to a screen corner also aborts.')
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
        tr = ttk.Frame(f3, style="Card.TFrame")
        tr.grid(row=3, column=0, sticky="ew", pady=(4, 8))
        ttk.Entry(tr, textvariable=self.vars["c_regex"], font=("Consolas", 10)).pack(
            side="left", fill="x", expand=True)
        self.clear_target_btn = tipped(tr, ttk.Button, "Erases the target regex.", text="Clear",
                                       width=6, command=lambda: self.vars["c_regex"].set(""))
        self.clear_target_btn.pack(side="left", padx=(6, 0))
        ttk.Label(f3, text="Then:").grid(row=4, column=0, sticky="w")
        texts = dict(CRAFT_ACTIONS)
        n = 5
        for caption, vals in CRAFT_ACTION_GROUPS:
            ttk.Label(f3, text=caption, style="Muted.TLabel").grid(row=n, column=0, sticky="w",
                                                                  pady=(8, 0))
            n += 1
            for val in vals:
                tipped(f3, ttk.Radiobutton, CRAFT_ACTION_TIPS.get(val, texts[val]), text=texts[val],
                       value=val, variable=self.vars["c_action"], command=self._sync_final
                       ).grid(row=n, column=0, sticky="w", padx=(14, 0), pady=1)
                n += 1
        self.final_lbl = ttk.Label(f3, text="", style="Muted.TLabel", wraplength=560, justify="left")
        self.final_lbl.grid(row=n, column=0, sticky="w", pady=(10, 0))
        f3.bind("<Configure>", lambda e: self.final_lbl.config(wraplength=max(e.width - 40, 200)))
        fr = ttk.Frame(f3, style="Card.TFrame")
        fr.grid(row=n + 1, column=0, sticky="ew", pady=(4, 0))
        self.final_entry = ttk.Entry(fr, textvariable=self.vars["c_final_regex"],
                                     font=("Consolas", 10))
        self.final_entry.pack(side="left", fill="x", expand=True)
        self.clear_final_btn = tipped(fr, ttk.Button, "Erases the final regex.", text="Clear",
                                      width=6, command=lambda: self.vars["c_final_regex"].set(""))
        self.clear_final_btn.pack(side="left", padx=(6, 0))
        sr = ttk.Frame(f3, style="Card.TFrame")
        sr.grid(row=n + 2, column=0, sticky="w", pady=(8, 0))
        ttk.Label(sr, text="Settle for at least", style="Muted.TLabel").pack(side="left")
        self.settle_box = tipped(
            sr, ttk.Spinbox,
            "How many of the final regex stats the item needs before the run stops. 0 = all of them. "
            "Example: the final regex lists 4 stats and you set 3: any item with 3 of the 4 counts as done. "
            "Each quoted stat counts once, so use the editor's AND mode to build the list.",
            from_=0, to=12, width=4, textvariable=self.vars["c_settle"])
        self.settle_box.pack(side="left", padx=6)
        ttk.Label(sr, text="of the final stats   (0 = all of them)", style="Muted.TLabel").pack(side="left")
        pr = ttk.Frame(f3, style="Card.TFrame")
        pr.grid(row=n + 3, column=0, sticky="w", pady=(4, 0))
        ttk.Label(pr, text="or by pool: at least", style="Muted.TLabel").pack(side="left")
        self.settle_p = tipped(
            pr, ttk.Spinbox,
            "Pool-aware settle: the least number of PREFIXES the item needs. 0 = no requirement. "
            "Needs the final regex to come from the editor in AND mode (Use as final regex), "
            "because that is how the program knows which stat is a prefix and which a suffix. "
            "When either pool box is above 0 it replaces the plain count above.",
            from_=0, to=6, width=3, textvariable=self.vars["c_settle_p"])
        self.settle_p.pack(side="left", padx=4)
        ttk.Label(pr, text="prefix(es) and at least", style="Muted.TLabel").pack(side="left")
        self.settle_s = tipped(
            pr, ttk.Spinbox,
            "Pool-aware settle: the least number of SUFFIXES the item needs. 0 = no requirement.",
            from_=0, to=6, width=3, textvariable=self.vars["c_settle_s"])
        self.settle_s.pack(side="left", padx=4)
        ttk.Label(pr, text="suffix(es)", style="Muted.TLabel").pack(side="left")
        self.regex_status = ttk.Label(f3, text="", style="Muted.TLabel")
        self.regex_status.grid(row=n + 4, column=0, sticky="w", pady=(8, 0))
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
        label, _, note = label.partition("|")
        if note:
            lf = ttk.Frame(parent, style="Card.TFrame")
            lf.grid(row=row, column=0, sticky="w", pady=3)
            ttk.Label(lf, text=label).pack(anchor="w")
            ttk.Label(lf, text=f"({note})", style="Muted.TLabel", font=("Segoe UI", 8)).pack(anchor="w")
        else:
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
        act = self.vars["c_action"].get()
        state = "normal" if act in CRAFT_FINAL_ACTIONS else "disabled"
        self.final_entry.config(state=state)
        try:
            self.clear_final_btn.w.config(state=state)
            self.settle_box.w.config(state=state)
            self.settle_p.w.config(state=state)
            self.settle_s.w.config(state=state)
        except Exception:
            pass
        if act in ("regal_check", "regal_exalt_check"):
            txt = ("Final regex (required): every stat you want on the finished item. After the "
                   "Regal" + (" and Exalted orb" if act == "regal_exalt_check" else "") +
                   ", the item must match this. If it does not, it is Scoured and the run starts over:")
        elif act in CRAFT_FINAL_ACTIONS:
            txt = ("Final regex (optional). After the follow-up, the item must match this or the "
                   "run goes back to Alterations:")
        else:
            txt = "Final regex (only used by the options that check it):"
        self.final_lbl.config(text=txt)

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
                "settle": int(v["c_settle"].get() or 0),
                "settle_p": int(v["c_settle_p"].get() or 0), "settle_s": int(v["c_settle_s"].get() or 0),
                "sides": v["c_final_sides"].get(), "sides_rx": v["c_final_sides_rx"].get(),
                "action": v["c_action"].get(), "target_class": v["c_target_class"].get(),
                "smart": bool(v["c_smart"].get()), "prep": bool(v["c_prep"].get()),
                "orb_check": bool(v["c_orb_check"].get()),
                "smart_pair": bool(v["c_smart_pair"].get()), "smart_open": bool(v["c_smart_open"].get()),
                "adv": bool(v["c_adv"].get()),
                "max": {k: int(v[name].get()) for k, name in CRAFT_MAX_VARS.items()}}

    def _apply_preset(self, p):
        v = self.vars
        v["c_regex"].set(p.get("regex", ""))
        v["c_final_regex"].set(p.get("final", ""))
        st = p.get("settle", 0)
        v["c_settle"].set(st if isinstance(st, int) and 0 <= st <= 12 else 0)
        for key, name in (("settle_p", "c_settle_p"), ("settle_s", "c_settle_s")):
            x = p.get(key, 0)
            v[name].set(x if isinstance(x, int) and 0 <= x <= 6 else 0)
        sd = p.get("sides", "")
        v["c_final_sides"].set(sd if isinstance(sd, str) and set(sd) <= {"P", "S"} else "")
        v["c_final_sides_rx"].set(p.get("sides_rx", "") if isinstance(p.get("sides_rx", ""), str) else "")
        if p.get("action") in dict(CRAFT_ACTIONS):
            v["c_action"].set(p["action"])
        v["c_target_class"].set(p.get("target_class", ""))
        v["c_smart"].set(bool(p.get("smart", False)))
        v["c_smart_pair"].set(bool(p.get("smart_pair", True)))
        v["c_smart_open"].set(bool(p.get("smart_open", True)))
        v["c_prep"].set(bool(p.get("prep", False)))
        v["c_orb_check"].set(bool(p.get("orb_check", True)))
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
        if self.busy() or app.any_busy():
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
                "smart_pair": bool(self.vars["c_smart_pair"].get()),
                "smart_open": bool(self.vars["c_smart_open"].get()),
                "prep": bool(self.vars["c_prep"].get()),
                "orb_check": bool(self.vars["c_orb_check"].get()),
                "focus": bool(self.vars["focus_guard"].get()),
                "target_class": self.vars["c_target_class"].get(),
                "regex": self.vars["c_regex"].get(),
                "final_regex": self.vars["c_final_regex"].get(),
                "settle": max(0, int(self.vars["c_settle"].get() or 0)),
                "settle_p": max(0, int(self.vars["c_settle_p"].get() or 0)),
                "settle_s": max(0, int(self.vars["c_settle_s"].get() or 0)),
                "sides": (self.vars["c_final_sides"].get()
                          if self.vars["c_final_sides_rx"].get() == self.vars["c_final_regex"].get() else ""),
            }
        except (tk.TclError, ValueError):
            messagebox.showerror("Settings", "One of the numeric settings is invalid.")
            return
        terms, _ = parse_terms(self.vars["c_regex"].get(), craft_match_text)
        final, _ = parse_terms(self.vars["c_final_regex"].get(), craft_match_text)
        if cfg["action"] not in CRAFT_FINAL_ACTIONS:
            final = []
        elif cfg["settle_p"] or cfg["settle_s"]:
            pos = [t for t in final if not t.neg]
            if len(cfg["sides"]) != len(pos):
                messagebox.showinfo(
                    "Settle by pool",
                    "To settle by prefixes and suffixes, build the final regex in the editor with AND "
                    "mode and press Use as final regex (the program needs to know which stat is a "
                    "prefix and which a suffix). Editing the regex by hand removes that. Set both "
                    "pool boxes to 0 to use the plain count instead.")
                return
        if cfg["action"] in ("annul_to", "regal_check", "regal_exalt_check") and not final:
            messagebox.showinfo("Final regex",
                                "Enter the final regex the finished item should match "
                                "(all the stats you want).")
            return
        app.stop_event.clear()
        app.pause_event.clear()
        app.run_active = False
        self.counts = {k: 0 for k in CRAFT_COUNT_KEYS}
        self._show_counts(self.counts)
        self._repaint_all()
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.pause_btn.config(state="normal", text=hk_text("pause"))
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
            self.pause_btn.config(text=hk_text("pause"))
        else:
            ev.set()
            self.pause_btn.config(text=hk_text("resume"))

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
            self.pause_btn.config(state="disabled", text=hk_text("pause"))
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
            put("status", "PAUSED", ACCENT, f"Paused. Press {HK_DISPLAY['pause']} or Resume to continue.")
            if cur["cell"]:
                put("cell", cur["cell"], "paused")
            while app.pause_event.is_set() and not app.stop_event.is_set():
                time.sleep(0.05)
            if cur["cell"]:
                put("cell", cur["cell"], "rolling")

        def match_all(ts, text):
            return all(t.search(text) for t in ts)

        def match_final(ts, text):
            """Final check: all stats, or at least N of them when 'Settle for at least N' is set."""
            neg = [t for t in ts if t.neg]
            pos = [t for t in ts if not t.neg]
            if not all(t.search(text) for t in neg):     # avoided stats always disqualify
                return False
            sp, ss = cfg.get("settle_p", 0), cfg.get("settle_s", 0)
            sides = cfg.get("sides", "")
            if (sp or ss) and len(sides) == len(pos):
                got = [sd for t, sd in zip(pos, sides) if t.search(text)]
                return got.count("P") >= sp and got.count("S") >= ss
            n = cfg.get("settle", 0)
            if n <= 0 or n >= len(pos):
                return all(t.search(text) for t in pos)
            return sum(1 for t in pos if t.search(text)) >= n

        def finish(label, color, detail):
            history_add({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "mode": "craft",
                         "result": label, "detail": detail, "counts": dict(counts),
                         "hits": len(matched),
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
            pos = [t for t in terms if not t.neg]
            unsat = [t for t in pos if not t.search(text)]
            if len(unsat) != 1:
                return False          # nothing missing, or more than one orb could fix
            if open_side not in smart["sides"].get(id(unsat[0]), set()):
                return False
            # several stats wanted: the lone mod must already be one of them ("pair" rule);
            # a single stat wanted: its side is the open one ("open" rule)
            return bool(cfg.get("smart_pair", True)) if len(pos) >= 2 else bool(cfg.get("smart_open", True))

        prep_on = bool(cfg.get("prep")) or cfg["action"] in CRAFT_RESTART_ACTIONS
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
                        if act in ("regal_check", "regal_exalt_check"):
                            put("status", "REGAL", ACCENT,
                                f"{label}: target hit after {cur['ic']['alt']} Alterations. "
                                f"Using a Regal orb" + (" and an Exalted orb." if act == "regal_exalt_check" else "."))
                            use("regal")
                            if act == "regal_exalt_check":
                                use("exalt")
                            after = read()
                            if not after:
                                return "empty", "Clipboard empty after the Regal orb."
                            put("item", after)
                            hits[0] += 1
                            if match_final(final, after):
                                matched.append((label, after))
                                return "match", (f"{label}: all stats landed on attempt {hits[0]} "
                                                 f"({counts['alt']} Alterations, {counts['augment']} "
                                                 f"Augments in total).")
                            put("log", f"Attempt {hits[0]}: final regex missed. Scouring and starting over.",
                                MUTED)
                            put("status", "SCOURING", ACCENT,
                                f"{label}: attempt {hits[0]} missed. Scouring, then starting over.")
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
                                if match_final(final, after):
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
                            if final and not match_final(final, after):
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
            if cfg.get("orb_check"):
                put("status", "CHECKING ORBS", ACCENT, "Reading the stack size of each orb you will use...")
                for orb in craft_orbs_needed(cfg["action"], smart["on"], prep_on):
                    if app.stop_event.is_set():
                        finish("STOPPED", MUTED, "Stopped before start.")
                        return
                    cur["pos"] = cfg["orbs"][orb]
                    txt = read()
                    right, n = parse_stack(txt, orb)
                    if not txt:
                        finish("ORB CHECK", RED, f"Nothing could be read at the {CRAFT_ORB_LABEL[orb]} "
                                                 f"position. Check the position (Test positions) and that "
                                                 f"the game is in front.")
                        return
                    if not right:
                        finish("ORB CHECK", RED, f"The {CRAFT_ORB_LABEL[orb]} position is not on "
                                                 f"{CRAFT_ORB_ITEM[orb]}. Move it with the picker.")
                        return
                    if n is None:
                        put("log", f"{CRAFT_ORB_LABEL[orb]}: could not read the stack size.", ACCENT)
                    elif n < cfg["max"][orb]:
                        put("log", f"Only {n:,} {CRAFT_ORB_LABEL[orb]} in the stack, less than your max "
                                   f"of {cfg['max'][orb]:,} per item. It may run out.", ACCENT)
                    else:
                        put("log", f"{CRAFT_ORB_LABEL[orb]}: {n:,} in the stack.", GREEN)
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


# =====================================================================
#  HORTICRAFTING ODDS ENGINE
#  Pools come from the game data (RePoE): every prefix/suffix group with its tags and, per tier,
#  the item level it needs and its spawn weight on each base type. Crafts are simulated.
#  The station's own rules are not published by GGG; the rules below follow Craft of Exile.
# =====================================================================
import bisect as _bisect

HORTI_LIFE = {"W": "Wild", "V": "Vivid", "P": "Primal", "R": "Rancour", "S": "Sacred"}
HORTI_LIFE_ORDER = "WVPRS"
HORTI_INFL = ("", "Shaper", "Elder", "Crusader", "Redeemer", "Hunter", "Warlord")

HORTI_MORELIKE = 90      # Craft of Exile: mods already on the item are 90x as likely (FAQ). Some sources use 10x.
_horti_cache = {}


def horti_data():
    if not _horti_cache:
        import base64
        import zlib
        _horti_cache.update(json.loads(zlib.decompress(base64.b64decode("".join(_HORTI_B64)))))
    return _horti_cache


def horti_max_affixes(class_name):
    """(max prefixes, max suffixes). Jewels have 2 and 2; everything else 3 and 3."""
    return (2, 2) if "Jewel" in class_name else (3, 3)


def horti_k_dist(class_name):
    """Chance of the item ending with k modifiers after a reforge (Craft of Exile's values, not
    confirmed in game). Six-affix items: 4 / 5 / 6 at 8/12, 3/12, 1/12. Jewels: 3 / 4 at 65% / 35%."""
    if "Jewel" in class_name:
        return {3: 0.65, 4: 0.35}
    return {4: 8 / 12, 5: 3 / 12, 6: 1 / 12}


class HortiPool:
    """The modifiers one item (class, base type, item level, influences) can roll."""

    def __init__(self, class_idx, variant, ilvl, influences=()):
        d = horti_data()
        e = d["c"][str(class_idx)]
        tagn = d["tags"]
        self.entries = []          # (group, side, tagset, weight, tiers[(lvl, w)], infl)
        for g, side, infl, tg, tiers, nm, *_ in e["m"]:
            if infl and infl not in influences:
                continue
            tl = [(lvl, ws[variant]) for lvl, ws in tiers if ws[variant] > 0]
            # tier number among all tiers this base has (T1 = highest required level)
            ok = [(lvl, w, n + 1) for n, (lvl, w) in enumerate(tl) if lvl <= ilvl]
            wt = sum(w for _, w, _ in ok)
            if wt > 0:
                self.entries.append((g, side, frozenset(tagn[i] for i in tg), wt, ok, infl, nm))
        self.n = len(self.entries)
        self.by_group = {x[0]: i for i, x in enumerate(self.entries)}

    def tagged(self, tag):
        return [i for i, x in enumerate(self.entries) if tag in x[2]]

    def influenced(self):
        return [i for i, x in enumerate(self.entries) if x[5]]


class _Cum:
    """Weighted choice among a fixed list of indices."""

    def __init__(self, idx, weights):
        self.idx = idx
        self.cum = []
        t = 0.0
        for i in idx:
            t += weights[i]
            self.cum.append(t)
        self.total = t

    def draw(self, rnd):
        return self.idx[_bisect.bisect_left(self.cum, rnd() * self.total, 0, len(self.cum) - 1)]


def horti_simulate(pool, craft, want, avoid=(), need=None, have=(), tag=None, k_dist=None, fixed=None,
                   max_p=3, max_s=3, mult=HORTI_MORELIKE, infl_item=(), trials=200000,
                   seed=12345, min_trials=20000, rel_err=0.02, time_cap=10.0, progress=None):
    """Monte Carlo of one station craft. Returns a dict with p (chance one craft gives a result that
    satisfies the wanted stats), se (standard error), trials, and notes.

    craft: 'essence' (fixed = (group, side, tier): that mod is guaranteed, the rest random),
           'reforge' (guaranteed tagged mod), 'more' / 'less' (re-weight mods the item has),
           'augment' (add a tagged mod, remove another), 'influence' (guaranteed influence mod).
    want:  {group: set of accepted tier numbers or None for any tier}
    avoid: groups that must not be on the item.   need: how many wanted stats are enough (None = all)
    have:  groups on the item before the craft (needed by more / less / augment)."""
    import random as _r
    import time as _t
    rng = _r.Random(seed)
    rnd = rng.random
    E = pool.entries
    n = pool.n
    notes = []
    want = {g: t for g, t in want.items()}
    if need is None:
        need = len(want)
    sides = [x[1] for x in E]
    base_w = [x[3] for x in E]
    have = [g for g in have if g in pool.by_group]
    have_i = [pool.by_group[g] for g in have]
    k_dist = k_dist or {4: 1.0}
    ks = sorted(k_dist)
    kc, t = [], 0.0
    for k in ks:
        t += k_dist[k]
        kc.append(t)
    want_i = {pool.by_group[g]: ts for g, ts in want.items() if g in pool.by_group}
    avoid_i = {pool.by_group[g] for g in avoid if g in pool.by_group}
    missing = [g for g in want if g not in pool.by_group]
    if missing:
        notes.append("Not rollable on this base at this item level: " + ", ".join(missing))
    if len(want_i) < need:
        return {"p": 0.0, "se": 0.0, "trials": 0, "notes": notes + ["Not enough of the wanted stats can roll here."]}

    w = list(base_w)
    if craft in ("more", "less"):
        for i in have_i:
            w[i] = w[i] * mult if craft == "more" else w[i] / mult
    allcum = _Cum(list(range(n)), w)
    pcum = _Cum([i for i in range(n) if sides[i] == "P"], w)
    scum = _Cum([i for i in range(n) if sides[i] == "S"], w)
    first = None
    fixed_i = fixed_bad = None
    if craft == "essence":
        if not fixed:
            return {"p": 0.0, "se": 0.0, "trials": 0, "notes": notes + ["This essence does nothing on this item type."]}
        fixed_i = pool.by_group.get(fixed[0])
        ts = want_i.get(fixed_i)
        fixed_bad = fixed_i is not None and ts is not None and fixed[2] not in ts
    if craft == "reforge":
        sub = pool.tagged(tag)
        if not sub:
            return {"p": 0.0, "se": 0.0, "trials": 0, "notes": notes + [f"No {tag} modifier can roll on this base."]}
        first = _Cum(sub, w)
    elif craft == "influence":
        sub = [i for i in pool.influenced() if E[i][5] in infl_item]
        if not sub:
            return {"p": 0.0, "se": 0.0, "trials": 0, "notes": notes + ["No influence modifier can roll. Tick the item's influences."]}
        first = _Cum(sub, w)

    def tier_ok(i):
        ts = want_i.get(i)
        if ts is None:
            return True
        ok = E[i][4]
        r = rnd() * E[i][3]
        acc = 0.0
        for lvl, wt, tn in ok:
            acc += wt
            if r < acc:
                return tn in ts
        return False

    def pick(cur_groups, cnt):
        """Draw one new mod respecting side caps and groups already on the item."""
        for _ in range(400):
            if cnt["P"] >= max_p and cnt["S"] >= max_s:
                return None
            if cnt["P"] >= max_p:
                c = scum
            elif cnt["S"] >= max_s:
                c = pcum
            else:
                c = allcum
            if c.total <= 0:
                return None
            i = c.draw(rnd)
            if i not in cur_groups:
                return i
        return None

    def evaluate(mods):
        if mods & avoid_i:
            return False
        got = 0
        for i in want_i:
            if i in mods:
                got += 1
        return got >= need

    hits = tot = 0
    t0 = _t.time()
    chunk = 5000
    while tot < trials:
        for _ in range(chunk):
            tot += 1
            mods = set()
            ok_tiers = {}
            cnt = {"P": 0, "S": 0}
            if craft == "augment":
                cur = list(have_i)
                curset = set(cur)
                for i in have_i:
                    cnt[sides[i]] += 1
                sub = [i for i in pool.tagged(tag) if i not in curset and cnt[sides[i]] < (max_p if sides[i] == "P" else max_s)]
                if not sub:
                    continue
                c = _Cum(sub, w)
                new = c.draw(rnd)
                rem = rng.choice(cur) if cur else None
                mods = {i for i in cur if i != rem} | {new}
                if new in want_i and not tier_ok(new):
                    mods.discard(new)
                    mods.add(-1)            # placeholder keeps the mod count, never matches
                if evaluate(mods):
                    hits += 1
                continue
            r = rnd()
            k = ks[_bisect.bisect_left(kc, r * kc[-1], 0, len(kc) - 1)]
            if craft in ("more", "less"):
                k = max(k, len(have_i))
            if craft == "essence":
                mods.add(fixed_i if fixed_i is not None else -2)
                cnt[fixed[1]] += 1
                k -= 1
                if fixed_bad:
                    ok_tiers[fixed_i] = False
            if first is not None:
                i = first.draw(rnd)
                if i in want_i and not tier_ok(i):
                    ok_tiers[i] = False
                mods.add(i)
                cnt[sides[i]] += 1
                k -= 1
            for _ in range(k):
                i = pick(mods, cnt)
                if i is None:
                    break
                if i in want_i and not tier_ok(i):
                    ok_tiers[i] = False
                mods.add(i)
                cnt[sides[i]] += 1
            good = {i for i in mods if not ok_tiers.get(i) is False}
            got = sum(1 for i in want_i if i in good)
            if not (mods & avoid_i) and got >= need:
                hits += 1
        p = hits / tot
        se = (p * (1 - p) / tot) ** 0.5
        if progress:
            progress(tot)
        if tot >= min_trials and (hits >= 50 and se / max(p, 1e-12) <= rel_err):
            break
        if _t.time() - t0 > time_cap:
            notes.append("Stopped at the time limit; the estimate is rougher than usual.")
            break
    p = hits / tot
    return {"p": p, "se": (p * (1 - p) / tot) ** 0.5, "trials": tot, "hits": hits, "notes": notes}


# ---- every Horticrafting Station craft (poedb.tw/Horticrafting). Costs: W Wild, V Vivid, P Primal,
# R Rancour, S Sacred lifeforce. model = how the odds are worked out (None = no odds, see note).
def _hc(group, text, cost, model=None, note=""):
    return {"group": group, "text": text, "cost": cost, "model": model, "note": note}


def _build_horti_crafts():
    L = []
    rf = (("Fire", "fire", {"W": 50}), ("Cold", "cold", {"V": 50}), ("Lightning", "lightning", {"P": 50}),
          ("Physical", "physical", {"V": 50}), ("Life", "life", {"W": 75}), ("Defence", "defences", {"P": 75}),
          ("Chaos", "chaos", {"V": 100}), ("Attack", "attack", {"W": 75}), ("Caster", "caster", {"P": 75}),
          ("Speed", "speed", {"V": 150}), ("Critical", "critical", {"P": 150}),
          ("Minion", "minion", {"P": 200, "R": 3}), ("Elemental", "elemental", {"W": 200, "R": 1}),
          ("Attribute", "attribute", {"V": 200, "R": 2}), ("Mana", "mana", {"P": 200, "R": 2}))
    for nm, tg, cost in rf:
        L.append(_hc("Reforge a Rare item", f"Reforge a Rare item with random modifiers, including a {nm} modifier",
                     cost, ("reforge", tg)))
    L.append(_hc("Reforge a Rare item", "Reforge a Rare item with random modifiers, including a Drop modifier",
                 {"V": 200, "R": 1}, None, "No odds: the game data has no 'drop' tag on any modifier."))
    L.append(_hc("Reforge a Rare item", "Reforge a Rare item, being more likely to receive the same modifier types",
                 {"W": 200}, ("more", None)))
    L.append(_hc("Reforge a Rare item", "Reforge a Rare item, being less likely to receive the same modifier types",
                 {"W": 200}, ("less", None)))
    L.append(_hc("Reforge an Influenced Rare item",
                 "Reforge an Influenced Rare item with random modifiers, including a influence modifier",
                 {"P": 5000, "S": 1}, ("influence", None)))
    L.append(_hc("Reforge an Influenced Rare item",
                 "Randomise the Influence types on an Influenced item and reforge it",
                 {"P": 1000}, None, "No odds: which influences you get is not published."))
    aug = (("Fire", "fire", {"W": 15000}), ("Cold", "cold", {"V": 15000}), ("Lightning", "lightning", {"P": 15000}),
           ("Physical", "physical", {"V": 15000}), ("Life", "life", {"W": 17500}), ("Defence", "defences", {"P": 17500}),
           ("Chaos", "chaos", {"V": 17500}), ("Attack", "attack", {"W": 17500}), ("Caster", "caster", {"P": 17500}),
           ("Speed", "speed", {"V": 20000}), ("Critical", "critical", {"P": 20000}))
    for nm, tg, cost in aug:
        c = dict(cost)
        c["S"] = 1
        L.append(_hc("Add a modifier and remove another",
                     f"Add a new {nm} modifier and remove another random modifier from a non-Influenced item",
                     c, ("augment", tg)))
    el = (("Fire", "W"), ("Cold", "V"), ("Lightning", "P"))
    for kind in ("Resistance", "Damage"):
        for a_, ca in el:
            for b_, cb in el:
                if a_ == b_:
                    continue
                cost = {}
                for c_ in (ca, cb):
                    cost[c_] = cost.get(c_, 0) + 300
                if kind == "Damage":
                    cost["R"] = 1
                L.append(_hc(f"{kind} swaps",
                             f"Change a modifier that grants {a_} {kind} into a similar-tier modifier that grants {b_} {kind}",
                             cost, ("swap", None),
                             "Always works if the item has the mod. Tier stays the same, so there is no chance involved."))
    for nm, c_ in (("Maximum Life", "W"), ("Maximum Mana", "P"), ("Strength", "W"), ("Dexterity", "V"),
                   ("Intelligence", "P"), ("Fire Resistance", "W"), ("Cold Resistance", "V"),
                   ("Lightning Resistance", "P")):
        L.append(_hc("Body Armour enchants", f"Enchant a Body Armour: quality grants {nm}", {c_: 3250}, None,
                     "Fixed result, no odds."))
    for tx, c_ in (("Melee Weapon: +0.1 metres Weapon Range per 10% Quality", "W"),
                   ("Weapon: 1% increased Area of Effect per 4% Quality", "W"),
                   ("Weapon: 1% increased Accuracy per 2% Quality", "V"),
                   ("Weapon: 1% increased Attack Speed per 8% Quality", "V"),
                   ("Weapon: 1% increased Critical Strike Chance per 4% Quality", "P"),
                   ("Weapon: 1% increased Elemental Damage per 2% Quality", "P")):
        L.append(_hc("Weapon enchants", f"Enchant a {tx}", {c_: 5000}, None, "Fixed result, no odds."))
    misc = (("Sacrifice a Rare Corrupted Map. Create a new Corrupted Map of the same tier and rarity.", {"W": 200}),
            ("Change a stack of Fossils into a different type of Fossil", {"W": 30}),
            ("Change a stack of Oils into a different colour of Oil", {"V": 30}),
            ("Change a stack of Catalysts into a different type of Catalyst", {"V": 30}),
            ("Change a stack of Essences into a different type of the same tier", {"P": 30}),
            ("Change a stack of Timeless Splinters or a Timeless Emblem into another type", {"P": 4}),
            ("Change a stack of Delirium Orbs into a different type of Delirium Orb", {"P": 30}),
            ("Change a stack of League-Specific Astrolabes into a different type", {"P": 400}),
            ("Change a Divination Card into another random Divination Card", {"V": 75}),
            ("Change a stack of Shaper Fragments into other random Shaper Fragments", {"W": 500}),
            ("Change a stack of Elder Fragments into other random Elder Fragments", {"P": 500}),
            ("Change a stack of Conqueror Fragments into other random Conqueror Fragments", {"V": 500}),
            ("Change Fragments of Terror / Emptiness / Shape / Knowledge into the other", {"V": 800}),
            ("Sacrifice up to half a stack of Divination Cards (0 to twice that amount back)", {"W": 1000}),
            ("Sacrifice a Corrupted Gem to gain 50% of its experience as a Facetor's Lens", {"V": 4000}),
            ("Transform a Support Gem to a random Support Gem of the same colour", {"V": 500, "R": 1}))
    for tx, c_ in misc:
        L.append(_hc("Change stacks, cards, gems and maps", tx, c_, None,
                     "No odds: the possible results and their chances are not published. "
                     "The Start loop still repeats it until the item text matches."))
    return L


HORTI_CRAFTS = _build_horti_crafts()
_ess_cache = {}


def horti_essences():
    """Every essence as a craft entry (name, guaranteed mod per item type)."""
    if not _ess_cache:
        out = []
        for i, e in enumerate(horti_data().get("ess", [])):
            if not e[0].startswith("Deafening"):
                continue          # only Deafening essences are worth using
            note = f"Item level limit in the game data: {e[1]}." if e[1] else ""
            out.append({"group": "Essence", "text": e[0], "cost": {}, "model": ("essence", i), "note": note})
        _ess_cache["l"] = out
    return _ess_cache["l"]


_ess_price_cache = {}


def fetch_essence_prices(league="", get=None):
    """(league, {essence name -> chaos each}) from poe.ninja. Cached 15 minutes."""
    lg = _ninja_league(league, get)
    now = time.time()
    hit = _ess_price_cache.get(lg)
    if hit and now - hit[0] < 900:
        return lg, hit[1]
    out = _ninja_exchange(lg, "Essence", get)
    if not out:
        raise RuntimeError("No essence prices came back.")
    _ess_price_cache[lg] = (now, out)
    return lg, out


LIFE_NAMES = {"W": ("Wild Crystallised Lifeforce",), "V": ("Vivid Crystallised Lifeforce",),
              "P": ("Primal Crystallised Lifeforce",), "S": ("Sacred Crystallised Lifeforce",),
              "R": ("Crystallised Rancour", "Sandswept Crystallised Lifeforce")}
_life_cache = {}


def fetch_lifeforce_prices(league="", get=None):
    """(league, {W, V, P, R, S -> chaos for ONE lifeforce, D -> chaos per Divine Orb}) from poe.ninja.
    Cached 15 minutes. Wild, Vivid and Primal are priced per single unit (poe.ninja quotes tiny values)."""
    lg = _ninja_league(league, get)
    now = time.time()
    hit = _life_cache.get(lg)
    if hit and now - hit[0] < 900:
        return lg, hit[1]
    ex = _ninja_exchange(lg, "Currency", get)
    out = {}
    for k, names in LIFE_NAMES.items():
        for n in names:
            if ex.get(n, 0) > 0:
                out[k] = ex[n]
                break
    if not out:
        raise RuntimeError("No lifeforce prices came back.")
    if ex.get("Divine Orb", 0) > 0:
        out["D"] = ex["Divine Orb"]
    _life_cache[lg] = (now, out)
    return lg, out


def _num(var):
    try:
        x = float(str(var.get()).replace(",", ".").strip())
        return x if x == x else None
    except (ValueError, TypeError, tk.TclError):
        return None


def div_chaos(app_vars):
    """Chaos worth of one Divine Orb, from the box the person fills in (or None)."""
    x = _num(app_vars["c_price_div"])
    return x if x and x > 0 else None


def essence_price_chaos(app_vars):
    """Chaos cost of ONE essence: typed as chaos (orbs per chaos / chaos each) or as essences per divine."""
    if str(app_vars["e_price_unit"].get()) == "div":
        d, n = div_chaos(app_vars), _num(app_vars["e_price_ess"])
        return d / n if d and n and n > 0 else None
    return price_chaos(app_vars, "e_price_ess")


def with_divine(app_vars, chaos):
    """' (= 1.23 divine)' for a chaos amount when the Divine price is known, else ''."""
    d = div_chaos(app_vars)
    return f"  (= {chaos / d:,.2f} divine)" if d and chaos is not None else ""


def horti_cost_text(cost, times=1):
    return ", ".join(f"{cost[k] * times:,.0f} {HORTI_LIFE[k]}" for k in HORTI_LIFE_ORDER if k in cost)


HK_DEFAULT = {"start": "f9", "stop": "f8", "pause": "f10"}
HK_DISPLAY = {"start": "F9", "stop": "F8", "pause": "F10"}
HK_MODS = ("shift", "ctrl", "alt", "cmd", "caps_lock", "num_lock", "scroll_lock")


def hk_show(name):
    """Friendly name of a pynput key name: f9 -> F9, space -> Space, q -> Q."""
    n = str(name or "").strip()
    return n.upper() if len(n) == 1 or (n[:1] == "f" and n[1:].isdigit()) else n.replace("_", " ").title()


def hk_text(kind):
    d = HK_DISPLAY
    return {"start": f"▶  Start ({d['start']})", "stop": f"■  Stop ({d['stop']})",
            "pause": f"Pause ({d['pause']})", "resume": f"Resume ({d['pause']})"}[kind]


def hk_help(*kinds):
    kinds = kinds or ("start", "stop", "pause")
    word = {"start": "start", "stop": "stop", "pause": "pause"}
    return "   |   ".join(f"{HK_DISPLAY[k]} = {word[k]}" for k in kinds)


def hk_of_key(key):
    """pynput key -> lower-case name (f9, space, q) or None."""
    n = getattr(key, "name", None)
    if isinstance(n, str) and n:
        return n.lower()
    ch = getattr(key, "char", None)
    return ch.lower() if isinstance(ch, str) and ch else None


class SearchCombo(ttk.Combobox):
    """A drop-down you can type in: the list narrows to entries containing what you typed,
    Enter picks the first match. current() keeps meaning "index in the full list"."""

    def __init__(self, parent, values=(), **kw):
        kw.pop("state", None)
        super().__init__(parent, state="normal", **kw)
        self._all = list(values)
        ttk.Combobox.configure(self, values=self._all)
        self._good = ""
        self.bind("<<ComboboxSelected>>", self._picked, add="+")
        self.bind("<KeyRelease>", self._typed, add="+")
        self.bind("<Return>", self._enter, add="+")
        self.bind("<FocusOut>", self._focus_out, add="+")
        self.bind("<ButtonPress-1>", self._click, add="+")
        self.bind("<Down>", self._down, add="+")
        self.bind("<Up>", self._up, add="+")
        self.bind("<Escape>", self._esc, add="+")
        self._pop = None
        self._lb = None
        self._shown = []
        self._hints = {}          # entry -> extra text: searched too, and shown when you hover the entry
        self._tip = None
        self._tip_i = -1

    # ---- own drop-down: the entry keeps the keyboard, so typing narrows the list while it is open ----
    def _is_open(self):
        try:
            return self._pop is not None and bool(self._pop.winfo_exists())
        except tk.TclError:
            return False

    def _click(self, event):
        if event.x >= self.winfo_width() - 24:
            if self._is_open():
                self._close()
            else:
                self._open(everything=True)
            return "break"

    def _down(self, event):
        if not self._is_open():
            self._open(everything=False)
        else:
            self._move(1)
        return "break"

    def _up(self, event):
        if self._is_open():
            self._move(-1)
            return "break"

    def _esc(self, event):
        if self._is_open():
            self._close()
            return "break"

    def _open(self, everything=False):
        self._close()
        self.focus_set()
        pop = tk.Toplevel(self)
        pop.overrideredirect(True)
        try:
            pop.attributes("-topmost", True)
        except tk.TclError:
            pass
        frame = tk.Frame(pop, bg=ACCENT, padx=1, pady=1)
        frame.pack(fill="both", expand=True)
        lb = tk.Listbox(frame, bg=FIELD, fg=TEXT, selectbackground=ACCENT, selectforeground=BG,
                        activestyle="none", exportselection=False, borderwidth=0, highlightthickness=0,
                        font=("Segoe UI", 10))
        sb = ttk.Scrollbar(frame, orient="vertical", command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        lb.pack(side="left", fill="both", expand=True)
        lb.bind("<ButtonRelease-1>", self._lb_pick)
        lb.bind("<Motion>", self._lb_hover)
        # clicking the scroll bar (or list border) takes the keyboard from the entry: give it back
        # and don't let the focus-out close the list
        for wdg in (sb, frame, lb):
            wdg.bind("<ButtonPress-1>", self._pop_press, add="+")
        self._pop, self._lb = pop, lb
        self._refill(everything)
        self.winfo_toplevel().bind("<ButtonPress-1>", self._outside, add="+")

    def _refill(self, everything=False):
        if not self._is_open():
            return
        items = list(self._all) if everything else self._matches()
        self._shown = items
        self._hide_tip()
        lb = self._lb
        lb.delete(0, "end")
        for v in items:
            lb.insert("end", v)
        cur = self.get()
        if everything and cur in items:
            i = items.index(cur)
            lb.selection_set(i)
            lb.see(i)
        elif items:
            lb.selection_set(0)
        rows = max(1, min(14, len(items)))
        lb.configure(height=rows)
        self.update_idletasks()
        w = max(self.winfo_width(), 260)
        self._pop.geometry(f"{w}x{rows * 21 + 4}+{self.winfo_rootx()}+{self.winfo_rooty() + self.winfo_height()}")

    def _move(self, d):
        lb = self._lb
        if not lb or not self._shown:
            return
        sel = lb.curselection()
        i = (sel[0] if sel else -1) + d
        i = max(0, min(len(self._shown) - 1, i))
        lb.selection_clear(0, "end")
        lb.selection_set(i)
        lb.see(i)
        self._show_tip(i)

    def set_hints(self, hints):
        """hints: {entry text: what it does}. Typing matches the hint as well as the entry, and
        hovering an entry in the open list shows the hint."""
        self._hints = dict(hints or {})

    def _lb_hover(self, event):
        i = self._lb.nearest(event.y)
        if 0 <= i < len(self._shown):
            self._lb.selection_clear(0, "end")
            self._lb.selection_set(i)
            self._show_tip(i)

    def _show_tip(self, i):
        if i == self._tip_i and self._tip is not None:
            return
        self._hide_tip()
        text = self._hints.get(self._shown[i]) if 0 <= i < len(self._shown) else None
        if not text or not self._is_open():
            return
        try:
            tw = tk.Toplevel(self._pop)
            tw.wm_overrideredirect(True)
            try:
                tw.attributes("-topmost", True)
            except tk.TclError:
                pass
            outer = tk.Frame(tw, bg=ACCENT)
            outer.pack()
            tk.Label(outer, text=text, justify="left", wraplength=360, bg=FIELD, fg=TEXT,
                     font=("Segoe UI", 9), padx=10, pady=6).pack(padx=1, pady=1)
            tw.update_idletasks()
            bb = self._lb.bbox(i)
            y = self._lb.winfo_rooty() + (bb[1] if bb else 0)
            x = self._pop.winfo_rootx() + self._pop.winfo_width() + 4
            sw = tw.winfo_screenwidth()
            if x + tw.winfo_reqwidth() > sw - 8:
                x = max(8, self._pop.winfo_rootx() - tw.winfo_reqwidth() - 4)
            tw.wm_geometry(f"+{x}+{y}")
            self._tip, self._tip_i = tw, i
        except tk.TclError:
            self._tip = None

    def _hide_tip(self):
        tip, self._tip, self._tip_i = self._tip, None, -1
        if tip is not None:
            try:
                tip.destroy()
            except tk.TclError:
                pass

    def _lb_pick(self, event):
        i = self._lb.nearest(event.y)
        if 0 <= i < len(self._shown):
            self._choose(self._shown[i])

    def _choose(self, text):
        self.set(text)
        self._good = text
        self._close()
        self.icursor("end")
        self.event_generate("<<ComboboxSelected>>")

    def _close(self):
        self._hide_tip()
        pop, self._pop, self._lb = self._pop, None, None
        if pop is not None:
            try:
                pop.destroy()
            except tk.TclError:
                pass

    def _outside(self, event):
        if not self._is_open():
            return
        w = event.widget
        if w is self or str(w).startswith(str(self._pop)):
            return
        self._close()

    def _pop_press(self, event=None):
        self._press_t = time.time()
        self.after_idle(self._regain)

    def _regain(self):
        try:
            if self._is_open():
                self.focus_set()
        except tk.TclError:
            pass

    def _inside_pop(self):
        try:
            w = self.focus_get()
        except (KeyError, tk.TclError):
            w = None
        return self._is_open() and w is not None and (w is self or str(w).startswith(str(self._pop)))

    def _focus_out(self, event=None):
        def later():
            if not self._is_open() or self._inside_pop():
                return
            if time.time() - self.__dict__.get("_press_t", 0) < 0.6:
                return          # the click that caused this was on the list's scroll bar
            self._close()
        self.after(150, later)
        if time.time() - self.__dict__.get("_press_t", 0) >= 0.6:
            self._leave(event)

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw.update(cnf)
            cnf = None
        if "values" in kw:
            self._all = list(kw["values"])
        return ttk.Combobox.configure(self, cnf, **kw) if cnf else ttk.Combobox.configure(self, **kw)
    config = configure

    def __setitem__(self, key, value):
        if key == "values":
            self._all = list(value)
        ttk.Combobox.__setitem__(self, key, value)

    def current(self, i=None):
        if i is None:
            t = self.get()
            return self._all.index(t) if t in self._all else -1
        if 0 <= i < len(self._all):
            self.set(self._all[i])
            self._good = self._all[i]
        ttk.Combobox.configure(self, values=self._all)

    def _matches(self):
        q = self.get().strip().lower()
        if not q:
            return list(self._all)
        h = self._hints
        words = q.split()
        return [v for v in self._all
                if all(w in v.lower() or w in h.get(v, "").lower() for w in words)]

    def _typed(self, event):
        if event.keysym in ("Up", "Down", "Return", "Escape", "Tab", "Left", "Right", "Shift_L", "Shift_R"):
            return
        m = self._matches()
        ttk.Combobox.configure(self, values=m or self._all)
        if not self._is_open():
            self._open(everything=False)
        else:
            self._refill(everything=False)

    def _enter(self, event):
        if self._is_open():
            sel = self._lb.curselection()
            if sel and sel[0] < len(self._shown):
                self._choose(self._shown[sel[0]])
                return "break"
            self._close()
        t = self.get()
        if t in self._all:
            self._good = t
            return
        m = self._matches()
        if m:
            self.set(m[0])
            self._good = m[0]
            ttk.Combobox.configure(self, values=self._all)
            self.event_generate("<<ComboboxSelected>>")

    def _picked(self, event=None):
        self._good = self.get()
        ttk.Combobox.configure(self, values=self._all)

    def _leave(self, event=None):
        t = self.get()
        if t not in self._all:
            m = self._matches() if t.strip() else []
            if len(m) == 1:
                self.set(m[0])
                self._good = m[0]
                ttk.Combobox.configure(self, values=self._all)
                self.event_generate("<<ComboboxSelected>>")
                return
            if self._good:
                self.set(self._good)
        ttk.Combobox.configure(self, values=self._all)


class HortiTab(ttk.Frame):
    """Horticrafting tab. Repeats one station craft until the item in the station matches the
    target regex. Loop: read the item (Ctrl+C), check the regex, click the craft button, repeat.
    The program cannot see lifeforce or remaining craft uses, so it stops when the item stops
    changing (stall limit) or when the maximum number of crafts is reached."""

    q_kind = "horti"

    def __init__(self, parent, app):
        super().__init__(parent, style="Card.TFrame")
        self.app = app
        self.vars = app.vars
        self.worker = None
        self.crafts = 0
        self._build()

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
        ttk.Label(head, text="Horticrafting", style="Head.TLabel").pack(anchor="w")
        ttk.Label(head, text="Repeats a Horticrafting Station craft until the item matches your regex.  "
                             + hk_help(),
                  style="Sub.TLabel").pack(anchor="w")
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))
        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)

        c1, f1 = app._card(left, "SCREEN POSITIONS")
        c1.pack(fill="x", pady=(0, 12))
        self._pos_row(f1, 1, "Station item slot", "h_item_x", "h_item_y",
                      "The item you are crafting, inside the Horticrafting Station.")
        self._pos_row(f1, 2, "Craft button", "h_btn_x", "h_btn_y",
                      "The craft you repeat (select it in the station first), or its button.")
        self.pos_hint = ttk.Label(
            f1, style="Muted.TLabel", wraplength=270, justify="left",
            text="Click Pick, then hover the target in-game. Set the craft up in the station by hand "
                 "(choose the craft, put the item in) before pressing Start.")
        self.pos_hint.grid(row=3, column=0, columnspan=6, sticky="w", pady=(8, 0))

        c0, f0 = app._card(left, "CRAFT")
        c0.pack(fill="x", pady=(0, 12))
        f0.columnconfigure(0, weight=1)
        self.craft_var = tk.StringVar()
        self.craft_cb = SearchCombo(f0, textvariable=self.craft_var, width=44,
                                    values=[c["text"] for c in HORTI_CRAFTS])
        self.craft_cb.grid(row=1, column=0, sticky="ew")
        try:
            self.craft_cb.current(max(0, min(int(self.vars["h_craft"].get()), len(HORTI_CRAFTS) - 1)))
        except (ValueError, tk.TclError):
            self.craft_cb.current(0)
        self.craft_cb.bind("<<ComboboxSelected>>", lambda e: self.craft_changed(True))
        self.craft_cost = ttk.Label(f0, text="", style="Muted.TLabel", wraplength=300, justify="left")
        self.craft_cost.grid(row=2, column=0, sticky="w", pady=(4, 0))
        tipped(f0, ttk.Button, "Odds, expected crafts and lifeforce cost for this craft on your item.",
               text="Odds and cost...", style="Accent.TButton", command=self.open_odds
               ).grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.craft_changed()

        c2, f2 = app._card(left, "SETTINGS")
        c2.pack(fill="x", pady=(0, 12))
        rows = (("Max crafts", "h_max", 1, 100000, 10, "The most crafts to do in one run."),
                ("Stall limit", "h_stall", 2, 50, 1,
                 "Stops when the item has not changed after this many crafts in a row (usually out of "
                 "lifeforce or craft uses, or the click is missing)."),
                ("Delay after craft (s)", "h_delay", 0.05, 5.0, 0.05,
                 "Pause after each click so the station can update the item."),
                ("Need at least", "h_settle", 0, 6, 1,
                 "How many of the quoted terms must match. 0 = all of them."))
        for i, (lab, key, lo, hi, st, tp) in enumerate(rows, start=1):
            ttk.Label(f2, text=lab).grid(row=i, column=0, sticky="w", pady=3)
            if tp:
                InfoIcon(f2, tp).grid(row=i, column=1, padx=(6, 0))
            ttk.Spinbox(f2, textvariable=self.vars[key], from_=lo, to=hi, increment=st,
                        width=8).grid(row=i, column=2, sticky="e", padx=(30, 0))
        r = 6
        for var, text in (("h_adv", "Use Ctrl+Alt+C copy (matches affix names too)"),):
            tipped(f2, ttk.Checkbutton, HORTI_TIPS[var], text=text, variable=self.vars[var]
                   ).grid(row=r, column=0, columnspan=6, sticky="w", pady=(8 if r == 6 else 2, 0))
            r += 1

        self._fix_card(left, "h")
        self._controls(left)

        # right: status, target, log
        c3, f3 = app._card(right, "STATUS")
        c3.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.status_lbl = tk.Label(f3, text="IDLE", bg=CARD, fg=MUTED, font=("Segoe UI Semibold", 16))
        self.status_lbl.grid(row=1, column=0, sticky="w")
        self.detail_lbl = ttk.Label(f3, text="", style="Muted.TLabel", wraplength=520, justify="left")
        self.detail_lbl.grid(row=2, column=0, sticky="w")
        self.count_lbl = ttk.Label(f3, text="Crafts: 0")
        self.count_lbl.grid(row=3, column=0, sticky="w", pady=(6, 0))
        self.life_lbl = ttk.Label(f3, text="", style="Muted.TLabel")
        self.life_lbl.grid(row=4, column=0, sticky="w")

        self._target_card(right, "h_regex", "Craft until the item matches:")
        self._log_card(right)

    def _fix_card(self, left, p):
        """Annul / Exalt fix-up options (shared by the Horticrafting and Essence tabs)."""
        c, f = self.app._card(left, "FIX-UP WITH ANNUL / EXALT")
        c.pack(fill="x", pady=(0, 12))
        tipped(f, ttk.Checkbutton,
               "When the item has every wanted mod but too many mods or the wrong prefix/suffix split, "
               "Annul it down (stopping and starting over if a wanted mod is removed). If it is one wanted "
               "mod short and has an open slot, Exalt it. Needs the Ctrl+Alt+C copy so mods can be counted. "
               "Currency is used on the item at the item position of this tab.",
               text="Fix near-misses with Annulment / Exalted orbs",
               variable=self.vars[p + "_fix"]).grid(row=1, column=0, columnspan=6, sticky="w")
        self._pos_row(f, 2, "Annulment orb", p + "_ann_x", p + "_ann_y")
        self._pos_row(f, 3, "Exalted orb", p + "_exa_x", p + "_exa_y")
        rows = (("Keep at most mods", "_fix_keep", 0, 6, 1,
                 "Annul until the item has only this many mods. 0 = the number of wanted terms in your "
                 "regex (e.g. 2 wanted stats: annul down to just those 2)."),
                ("Prefixes wanted", "_fix_pre", 0, 3, 1,
                 "Required number of prefixes (e.g. 2 for a 2 prefix / 1 suffix cluster). 0 = don't care."),
                ("Suffixes wanted", "_fix_suf", 0, 3, 1, "Required number of suffixes. 0 = don't care."),
                ("Max annuls per item", "_fix_ann", 1, 12, 1,
                 "Gives up on the item after this many Annulments."),
                ("Max exalts per item", "_fix_exa", 0, 6, 1,
                 "Exalted orbs to try when one wanted mod is missing and a slot is open. 0 = never Exalt."))
        for i, (lab, key, lo, hi, st, tp) in enumerate(rows, start=4):
            ttk.Label(f, text=lab).grid(row=i, column=0, sticky="w", pady=3)
            InfoIcon(f, tp).grid(row=i, column=1, padx=(6, 0))
            ttk.Spinbox(f, textvariable=self.vars[p + key], from_=lo, to=hi, increment=st,
                        width=8).grid(row=i, column=2, sticky="e", padx=(30, 0))
        return c

    def _fix_cfg(self, p):
        v = self.vars
        return {"fx_on": bool(v[p + "_fix"].get()),
                "fx_ann_pos": self._pos(p + "_ann"), "fx_exa_pos": self._pos(p + "_exa"),
                "fx_keep": max(0, int(v[p + "_fix_keep"].get() or 0)),
                "fx_pre": max(0, int(v[p + "_fix_pre"].get() or 0)),
                "fx_suf": max(0, int(v[p + "_fix_suf"].get() or 0)),
                "fx_ann": max(1, int(v[p + "_fix_ann"].get() or 1)),
                "fx_exa": max(0, int(v[p + "_fix_exa"].get() or 0))}

    def _controls(self, left):
        app = self.app
        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        self.start_btn = ttk.Button(ctl, text=hk_text("start"), style="Start.TButton", command=self.start)
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.pause_btn = ttk.Button(ctl, text=hk_text("pause"), style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.stop_btn = ttk.Button(ctl, text=hk_text("stop"), style="Stop.TButton",
                                   command=app.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True)
        diag = tk.Frame(left, bg=BG)
        diag.pack(fill="x", pady=(8, 0))
        tipped(diag, ttk.Button, "Moves the cursor to each saved position (no clicks).",
               text="Test positions", command=self.test_positions).pack(side="left", padx=(0, 6))
        tipped(diag, ttk.Button, "Copies the item in the station and checks it against the regex.",
               text="Test read", command=self.test_read).pack(side="left")

    def _target_card(self, right, var, label):
        app = self.app
        c4, f4 = app._card(right, "TARGET")
        c4.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        f4.columnconfigure(0, weight=1)
        ttk.Label(f4, text=label).grid(row=1, column=0, sticky="w")
        tr = ttk.Frame(f4, style="Card.TFrame")
        tr.grid(row=2, column=0, sticky="ew", pady=(4, 4))
        ttk.Entry(tr, textvariable=self.vars[var], font=("Consolas", 10)).pack(
            side="left", fill="x", expand=True)
        tipped(tr, ttk.Button, "Copies the target regex from the Alteration crafting tab.",
               text="Use Alteration target", command=lambda: self.vars[var].set(
                   self.vars["c_regex"].get())).pack(side="left", padx=(6, 0))
        tipped(tr, ttk.Button, "Erases the target regex.", text="Clear", width=6,
               command=lambda: self.vars[var].set("")).pack(side="left", padx=(6, 0))
        ttk.Label(f4, style="Muted.TLabel", wraplength=440, justify="left",
                  text='Quoted terms must all match, | means or, a leading ! avoids a stat. Example: '
                       '"increased Physical Damage" "Critical Strike Chance"').grid(
            row=3, column=0, sticky="w")
        self.regex_status = ttk.Label(f4, text="", style="Muted.TLabel")
        self.regex_status.grid(row=4, column=0, sticky="w")

    def _log_card(self, right):
        app = self.app
        c5, f5 = app._card(right, "LOG")
        c5.grid(row=2, column=0, sticky="nsew")
        f5.columnconfigure(0, weight=1)
        f5.rowconfigure(1, weight=1)
        self.log_box = tk.Text(f5, bg=FIELD, fg=TEXT, relief="flat", font=("Consolas", 9),
                               height=12, state="disabled", highlightthickness=0, wrap="word")
        self.log_box.grid(row=1, column=0, sticky="nsew")
        for tag, col in (("muted", MUTED), ("green", GREEN), ("red", RED), ("gold", ACCENT), ("blue", BLUE)):
            self.log_box.tag_config(tag, foreground=col)

    def _check_var(self, var):
        try:
            _, raw = parse_terms(self.vars[var].get())
            if not raw:
                self.regex_status.config(text="No target regex entered", foreground=RED)
                return False
            self.regex_status.config(text=f"{len(raw)} target term(s) parsed, valid", foreground=GREEN)
            return True
        except re.error as e:
            self.regex_status.config(text=f"Invalid regex: {e}", foreground=RED)
            return False

    def _run_ui(self, on):
        self.start_btn.config(state="disabled" if on else "normal")
        self.stop_btn.config(state="normal" if on else "disabled")
        self.pause_btn.config(state="normal" if on else "disabled", text=hk_text("pause"))

    def _test_positions(self, stops):
        app = self.app
        if app.any_busy():
            return
        self._log("Moving to each position in 3 seconds. Click into the game window...", BLUE)
        kind = self.q_kind

        def work():
            try:
                for _ in range(3):
                    time.sleep(1)
                for name, (x, y) in stops:
                    app.q.put((kind, "log", f"Cursor to {name} ({x}, {y})", MUTED))
                    pyautogui.moveTo(x, y, duration=0.3)
                    time.sleep(1.2)
                app.q.put((kind, "diag_done", "Position test finished."))
            except pyautogui.FailSafeException:
                app.q.put((kind, "diag_done", "Position test aborted."))
        threading.Thread(target=work, daemon=True).start()

    def _test_read(self, var, item, adv):
        if not self._check_var(var) or self.busy():
            return
        terms, raw = parse_terms(self.vars[var].get(), craft_match_text)
        kind = self.q_kind
        self._log("Test read in 3 seconds. Click into the game window...", BLUE)

        def work():
            for _ in range(3):
                time.sleep(1)
            pyperclip.copy("")
            pyautogui.moveTo(item[0], item[1], duration=0.1)
            time.sleep(0.3)
            pyautogui.hotkey(*(("ctrl", "alt", "c") if adv else ("ctrl", "c")))
            time.sleep(0.4)
            self.app.q.put((kind, "testread", pyperclip.paste(), terms, raw))
        threading.Thread(target=work, daemon=True).start()

    def craft_changed(self, from_tab=False):
        try:
            i = self.craft_cb.current()
            if i < 0:
                i = int(self.vars["h_craft"].get())
        except (ValueError, tk.TclError):
            i = 0
        i = max(0, min(i, len(HORTI_CRAFTS) - 1))
        if from_tab:
            self.vars["h_craft"].set(str(i))
        else:
            try:
                self.craft_cb.current(i)
            except tk.TclError:
                pass
        c = HORTI_CRAFTS[i]
        self.craft_cost.config(text="Cost per craft: " + horti_cost_text(c["cost"])
                               + (f"\n{c['note']}" if c["note"] else ""))
        win = getattr(self, "odds", None)
        if from_tab and win is not None:
            try:
                win.craft_cb.current(i)
                win._craft_changed()
            except tk.TclError:
                pass

    def open_odds(self):
        win = getattr(self, "odds", None)
        try:
            if win is not None and win.winfo_exists():
                win.deiconify()
                win.lift()
                return
        except tk.TclError:
            pass
        self.odds = HortiOddsWindow(self)

    def _pos_row(self, parent, row, label, xk, yk, note=""):
        lf = ttk.Frame(parent, style="Card.TFrame")
        lf.grid(row=row, column=0, sticky="w", pady=3)
        ttk.Label(lf, text=label).pack(anchor="w")
        if note:
            ttk.Label(lf, text=f"({note})", style="Muted.TLabel", font=("Segoe UI", 8),
                      wraplength=170, justify="left").pack(anchor="w")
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

    def _log(self, msg, color=TEXT):
        tag = {MUTED: "muted", GREEN: "green", RED: "red", ACCENT: "gold", BLUE: "blue"}.get(color)
        self.log_box.config(state="normal")
        self.log_box.insert("end", time.strftime("%H:%M:%S ") + msg + "\n", tag)
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def _set_status(self, label, color, detail=""):
        self.status_lbl.config(text=label, fg=color)
        self.detail_lbl.config(text=detail)

    def _pos(self, key):
        return (int(self.vars[key + "_x"].get()), int(self.vars[key + "_y"].get()))

    def busy(self):
        return bool(self.worker and self.worker.is_alive())

    def _check(self):
        try:
            _, raw = parse_terms(self.vars["h_regex"].get())
            if not raw:
                self.regex_status.config(text="No target regex entered", foreground=RED)
                return False
            self.regex_status.config(text=f"{len(raw)} target term(s) parsed, valid", foreground=GREEN)
            return True
        except re.error as e:
            self.regex_status.config(text=f"Invalid regex: {e}", foreground=RED)
            return False

    # ---------- tests ----------
    def test_positions(self):
        app = self.app
        if app.any_busy():
            return
        try:
            stops = [("Station item slot", self._pos("h_item")), ("Craft button", self._pos("h_btn"))]
            if self.vars["h_fix"].get():
                stops += [("Annulment orb", self._pos("h_ann")), ("Exalted orb", self._pos("h_exa"))]
        except (tk.TclError, ValueError):
            messagebox.showerror("Settings", "One of the positions is invalid.")
            return
        self._log("Moving to each position in 3 seconds. Click into the game window...", BLUE)

        def work():
            try:
                for _ in range(3):
                    time.sleep(1)
                for name, (x, y) in stops:
                    self.app.q.put(("horti", "log", f"Cursor to {name} ({x}, {y})", MUTED))
                    pyautogui.moveTo(x, y, duration=0.3)
                    time.sleep(1.2)
                self.app.q.put(("horti", "diag_done", "Position test finished."))
            except pyautogui.FailSafeException:
                self.app.q.put(("horti", "diag_done", "Position test aborted."))
        threading.Thread(target=work, daemon=True).start()

    def test_read(self):
        if not self._check() or self.busy():
            return
        terms, raw = parse_terms(self.vars["h_regex"].get(), craft_match_text)
        item = self._pos("h_item")
        adv = bool(self.vars["h_adv"].get())
        self._log("Test read in 3 seconds. Click into the game window...", BLUE)

        def work():
            for _ in range(3):
                time.sleep(1)
            pyperclip.copy("")
            pyautogui.moveTo(item[0], item[1], duration=0.1)
            time.sleep(0.3)
            pyautogui.hotkey(*(("ctrl", "alt", "c") if adv else ("ctrl", "c")))
            time.sleep(0.4)
            self.app.q.put(("horti", "testread", pyperclip.paste(), terms, raw))
        threading.Thread(target=work, daemon=True).start()

    # ---------- run control ----------
    def start(self):
        app = self.app
        if app.any_busy():
            return
        if not self._check():
            return
        try:
            cfg = {
                "item": self._pos("h_item"), "btn": self._pos("h_btn"),
                "max": max(1, int(self.vars["h_max"].get())),
                "stall": max(2, int(self.vars["h_stall"].get())),
                "delay": max(0.05, float(self.vars["h_delay"].get())),
                "countdown": int(self.vars["start_delay"].get()),
                "adv": bool(self.vars["h_adv"].get()),
                "focus": bool(self.vars["focus_guard"].get()),
                "regex": self.vars["h_regex"].get(),
                "settle": max(0, int(self.vars["h_settle"].get() or 0)),
                "cost": dict(HORTI_CRAFTS[max(0, min(self.craft_cb.current(), len(HORTI_CRAFTS) - 1))]["cost"]),
            }
            cfg.update(self._fix_cfg("h"))
        except (tk.TclError, ValueError):
            messagebox.showerror("Settings", "One of the numeric settings is invalid.")
            return
        terms, _ = parse_terms(cfg["regex"], craft_match_text)
        app.stop_event.clear()
        app.pause_event.clear()
        app.run_active = False
        self.crafts = 0
        self.count_lbl.config(text="Crafts: 0")
        self.life_lbl.config(text="")
        self.start_btn.config(state="disabled")
        self.stop_btn.config(state="normal")
        self.pause_btn.config(state="normal", text=hk_text("pause"))
        self._log(f"Starting: craft up to {cfg['max']} times until the item matches.", BLUE)
        self.worker = threading.Thread(target=self._run, args=(terms, cfg), daemon=True)
        self.worker.start()

    def toggle_pause(self):
        if not self.busy():
            return
        ev = self.app.pause_event
        if ev.is_set():
            ev.clear()
            self.pause_btn.config(text=hk_text("pause"))
        else:
            ev.set()
            self.pause_btn.config(text=hk_text("resume"))

    def handle(self, msg):
        kind = msg[0]
        if kind == "status":
            self._set_status(msg[1], msg[2], msg[3])
        elif kind == "crafts":
            self.crafts = msg[1]
            self.count_lbl.config(text=f"Crafts: {msg[1]}")
            if len(msg) > 2 and msg[2]:
                self.life_lbl.config(text="Lifeforce used: " + horti_cost_text(msg[2]))
        elif kind == "log":
            self._log(msg[1], msg[2])
        elif kind == "testread":
            _, text, terms, raw = msg
            if not text.strip():
                self._log("Nothing copied. Is the game focused and the item under the Station item slot?", RED)
                return
            results = [bool(t.search(text)) for t in terms]
            for r_, ok in zip(raw, results):
                self._log(f"  {'PASS' if ok else 'FAIL'}  {r_}", GREEN if ok else RED)
            self._log("=> MATCH" if all(results) else "=> no match", ACCENT if all(results) else MUTED)
        elif kind == "diag_done":
            self._set_status("IDLE", MUTED, msg[1])
            self._log(msg[1], BLUE)
        elif kind == "done":
            self._set_status(msg[2], msg[3], msg[1])
            self._log(msg[1], msg[3])
            self.start_btn.config(state="normal")
            self.stop_btn.config(state="disabled")
            self.pause_btn.config(state="disabled", text=hk_text("pause"))
            self.app.pause_event.clear()
            self.app.alert(msg[2] == "MATCH")

    # ---------- worker ----------
    def _run(self, terms, cfg):
        app, q = self.app, self.app.q
        started = time.time()
        state = {"n": 0, "item": "", "ann": 0, "exa": 0}

        def matches(text):
            pos = [t for t in terms if not t.neg]
            neg = [t for t in terms if t.neg]
            if not terms or not all(t.search(text) for t in neg):
                return False
            if not pos:
                return bool(neg)
            need = cfg.get("settle", 0)
            need = len(pos) if need <= 0 else min(need, len(pos))
            return sum(1 for t in pos if t.search(text)) >= need

        def put(*m):
            q.put(("horti",) + m)

        def finish(label, color, detail):
            history_add({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "mode": "horti",
                         "result": label, "detail": detail,
                         "counts": {"crafts": state["n"], "annul": state["ann"], "exalt": state["exa"]},
                         "life": {k: a * state["n"] for k, a in cfg.get("cost", {}).items()},
                         "hits": 1 if label == "MATCH" else 0,
                         "secs": round(time.time() - started, 1), "regex": cfg.get("regex", ""),
                         "items": state["item"] if label == "MATCH" else ""})
            put("done", detail, label, color)

        def wait_game():
            if not cfg.get("focus"):
                return
            shown = False
            while not app.stop_event.is_set() and not game_in_focus():
                if not shown:
                    put("status", "WAITING FOR GAME", ACCENT,
                        "Path of Exile is not the active window. Click back into it to continue.")
                    shown = True
                time.sleep(0.2)

        def paused():
            wait_game()
            if not app.pause_event.is_set():
                return
            put("status", "PAUSED", ACCENT, f"Paused. Press {HK_DISPLAY['pause']} or Resume to continue.")
            while app.pause_event.is_set() and not app.stop_event.is_set():
                time.sleep(0.05)

        def move(pos):
            pyautogui.moveTo(pos[0] + random.randint(-3, 3), pos[1] + random.randint(-3, 3),
                             duration=random.uniform(0.05, 0.12))

        def use_orb(pos):
            wait_game()
            move(pos); app._sleep(0.12)
            pyautogui.click(button="right"); app._sleep(0.12)
            move(cfg["item"]); app._sleep(0.12)
            pyautogui.click(button="left"); app._sleep(cfg["delay"])

        def read():
            pyperclip.copy("")
            move(cfg["item"])
            app._sleep(0.12)
            pyautogui.hotkey(*(("ctrl", "alt", "c") if cfg.get("adv") else ("ctrl", "c")))
            text = ""
            end = time.time() + 0.6
            while time.time() < end and not app.stop_event.is_set():
                app._sleep(0.03)
                text = pyperclip.paste()
                if text:
                    break
            return text

        try:
            for s in range(cfg["countdown"], 0, -1):
                if app.stop_event.is_set():
                    finish("STOPPED", MUTED, "Stopped before start.")
                    return
                put("status", "STARTING", ACCENT, f"Click into the game window... {s}")
                app._sleep(1)
            last, stalls = None, 0
            while True:
                if app.stop_event.is_set():
                    finish("STOPPED", MUTED, f"Stopped after {state['n']} crafts.")
                    return
                paused()
                if app.stop_event.is_set():
                    continue
                text = read()
                if not text:
                    finish("ERROR", RED, "Nothing could be read at the Station item slot. Check the "
                                         "position (Test positions) and that the game is in front.")
                    return
                state["item"] = text
                if cfg.get("fx_on"):
                    pos_t = [t for t in terms if not t.neg]
                    put("status", "FIXING", GREEN, "Annul / Exalt fix-up")
                    res, text, na, ne = run_fixup(app, cfg, text, pos_t, matches, read, use_orb,
                                                  lambda m: put("log", m, BLUE), paused)
                    state["ann"] += na
                    state["exa"] += ne
                    if na or ne:
                        state["item"] = text
                        last = None
                        put("log", f"Fix-up: {na} annul(s), {ne} exalt(s) -> {res}.", BLUE)
                    if res == "match":
                        finish("MATCH", GREEN, f"Matched after {state['n']} crafts, {state['ann']} annuls and "
                                               f"{state['exa']} exalts.")
                        return
                    if res == "stop":
                        continue
                elif matches(text):
                    finish("MATCH", GREEN, f"Matched after {state['n']} crafts.")
                    return
                if state["n"] >= cfg["max"]:
                    finish("LIMIT", ACCENT, f"Reached the maximum of {cfg['max']} crafts.")
                    return
                stalls = stalls + 1 if text == last else 0
                last = text
                if stalls >= cfg["stall"]:
                    finish("STALLED", RED, f"The item has not changed in {stalls} crafts. Probably out of "
                                           f"lifeforce or craft uses, or the craft button click is missing.")
                    return
                put("status", "CRAFTING", GREEN, f"Craft {state['n'] + 1} of up to {cfg['max']}")
                wait_game()
                move(cfg["btn"])
                app._sleep(0.1)
                pyautogui.click(button="left")
                app._sleep(cfg["delay"])
                state["n"] += 1
                put("crafts", state["n"], {k: a * state["n"] for k, a in cfg.get("cost", {}).items()})
        except pyautogui.FailSafeException:
            finish("ABORTED", RED, "Emergency abort (mouse hit screen corner).")
        except Exception as e:
            finish("ERROR", RED, f"Error: {e}")


class EssenceTab(HortiTab):
    """Essence crafting tab. Loop: use an essence on the Normal item, read it, stop if it matches the
    regex, otherwise Scour it back to Normal and repeat. Works with every essence, including the
    guaranteed-modifier ones, because the regex is checked on the whole item."""

    q_kind = "essence"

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
        ttk.Label(head, text="Essence Crafting", style="Head.TLabel").pack(anchor="w")
        ttk.Label(head, text="Uses an essence, checks your regex and repeats (Scouring between tries for lower tiers).  "
                             + hk_help(), style="Sub.TLabel").pack(anchor="w")
        left = tk.Frame(root, bg=BG)
        left.grid(row=1, column=0, sticky="ns", padx=(0, 14))
        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(2, weight=1)

        c1, f1 = app._card(left, "SCREEN POSITIONS")
        c1.pack(fill="x", pady=(0, 12))
        self._pos_row(f1, 1, "Essence", "e_ess_x", "e_ess_y", "The stack of the essence to use.")
        self._pos_row(f1, 2, "Scouring orb", "e_scour_x", "e_scour_y")
        self._pos_row(f1, 3, "Item", "e_item_x", "e_item_y", "The Normal item to craft.")
        self.pos_hint = ttk.Label(f1, style="Muted.TLabel", wraplength=270, justify="left",
                                  text="Click Pick, then hover the target in-game. Start with a Normal "
                                       "(white) item; a Rare one is Scoured first.")
        self.pos_hint.grid(row=4, column=0, columnspan=6, sticky="w", pady=(8, 0))

        tipped(left, ttk.Button, "Odds, expected essences and chaos cost for an essence on your item type.",
               text="Odds and cost...", style="Accent.TButton", command=self.open_odds).pack(anchor="w", pady=(0, 12))
        c2, f2 = app._card(left, "SETTINGS")
        c2.pack(fill="x", pady=(0, 12))
        rows = (("Max essences", "e_max", 1, 100000, 10, "The most essences to use in one run."),
                ("Stall limit", "e_stall", 2, 50, 1, "Stops when the item has not changed after this many "
                 "tries in a row (usually out of essences or scours, or a missed click)."),
                ("Need at least", "e_settle", 0, 6, 1, "How many of the quoted terms must match. 0 = all."))
        for i, (lab, key, lo, hi, st, tp) in enumerate(rows, start=1):
            ttk.Label(f2, text=lab).grid(row=i, column=0, sticky="w", pady=3)
            if tp:
                InfoIcon(f2, tp).grid(row=i, column=1, padx=(6, 0))
            ttk.Spinbox(f2, textvariable=self.vars[key], from_=lo, to=hi, increment=st,
                        width=8).grid(row=i, column=2, sticky="e", padx=(30, 0))
        mf = ttk.Frame(f2, style="Card.TFrame")
        mf.grid(row=8, column=0, columnspan=6, sticky="w", pady=(8, 0))
        ttk.Label(mf, text="Between tries:").pack(anchor="w")
        for val, txt, tp in (("auto", "Auto (read the essence)",
                              "Reads the essence stack. Deafening essences reforge a Rare item directly, so no "
                              "Scouring is used. Every other tier is Scoured between tries."),
                             ("scour", "Scour back to Normal",
                              "For Whispering to Shrieking essences, which only work on Normal items."),
                             ("direct", "Reroll the Rare directly (no Scouring)",
                              "For Deafening essences, which reforge a Rare item.")):
            tipped(mf, ttk.Radiobutton, tp, text=txt, value=val, variable=self.vars["e_mode"]).pack(anchor="w")
        r = 9
        for var, text in (("e_adv", "Use Ctrl+Alt+C copy (matches affix names too)"),):
            tipped(f2, ttk.Checkbutton, HORTI_TIPS.get(var, HORTI_TIPS["h_adv"]), text=text,
                   variable=self.vars[var]).grid(row=r, column=0, columnspan=6, sticky="w",
                                                 pady=(8 if r == 9 else 2, 0))
            r += 1
        self._fix_card(left, "e")
        self._controls(left)

        c3, f3 = app._card(right, "STATUS")
        c3.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        self.status_lbl = tk.Label(f3, text="IDLE", bg=CARD, fg=MUTED, font=("Segoe UI Semibold", 16))
        self.status_lbl.grid(row=1, column=0, sticky="w")
        self.detail_lbl = ttk.Label(f3, text="", style="Muted.TLabel", wraplength=520, justify="left")
        self.detail_lbl.grid(row=2, column=0, sticky="w")
        self.count_lbl = ttk.Label(f3, text="Essences: 0   Scours: 0")
        self.count_lbl.grid(row=3, column=0, sticky="w", pady=(6, 0))
        self.life_lbl = ttk.Label(f3, text="", style="Muted.TLabel")
        self.life_lbl.grid(row=4, column=0, sticky="w")
        self._target_card(right, "e_regex", "Use essences until the item matches:")
        self._log_card(right)

    def craft_changed(self, from_tab=False):
        pass

    def open_odds(self):
        win = getattr(self, "odds", None)
        try:
            if win is not None and win.winfo_exists():
                win.deiconify()
                win.lift()
                return
        except tk.TclError:
            pass
        self.odds = EssenceOddsWindow(self)

    def handle(self, msg):
        if msg[0] == "counts":
            self.count_lbl.config(text=f"Essences: {msg[1]}   Scours: {msg[2]}")
            return
        super().handle(msg)

    def _check(self):
        return self._check_var("e_regex")

    def test_positions(self):
        stops = [("Essence", self._pos("e_ess")), ("Scouring orb", self._pos("e_scour")),
                 ("Item", self._pos("e_item"))]
        if self.vars["e_fix"].get():
            stops += [("Annulment orb", self._pos("e_ann")), ("Exalted orb", self._pos("e_exa"))]
        self._test_positions(tuple(stops))

    def test_read(self):
        self._test_read("e_regex", self._pos("e_item"), bool(self.vars["e_adv"].get()))

    def start(self):
        app = self.app
        if app.any_busy():
            return
        if not self._check():
            return
        try:
            cfg = {"ess": self._pos("e_ess"), "scour": self._pos("e_scour"), "item": self._pos("e_item"),
                   "max": max(1, int(self.vars["e_max"].get())), "stall": max(2, int(self.vars["e_stall"].get())),
                   "dmin": float(self.vars["delay_min"].get()), "dmax": float(self.vars["delay_max"].get()),
                   "countdown": int(self.vars["start_delay"].get()), "adv": bool(self.vars["e_adv"].get()),
                   "focus": bool(self.vars["focus_guard"].get()), "regex": self.vars["e_regex"].get(),
                   "settle": max(0, int(self.vars["e_settle"].get() or 0)), "mode": self.vars["e_mode"].get()}
            cfg.update(self._fix_cfg("e"))
        except (tk.TclError, ValueError):
            messagebox.showerror("Settings", "One of the numeric settings is invalid.")
            return
        terms, _ = parse_terms(cfg["regex"], craft_match_text)
        app.stop_event.clear()
        app.pause_event.clear()
        app.run_active = False
        self.crafts = 0
        self.count_lbl.config(text="Essences: 0   Scours: 0")
        self._run_ui(True)
        self._log(f"Starting: up to {cfg['max']} essences until the item matches.", BLUE)
        self.worker = threading.Thread(target=self._run, args=(terms, cfg), daemon=True)
        self.worker.start()

    def _run(self, terms, cfg):
        app, q = self.app, self.app.q
        started = time.time()
        st = {"ess": 0, "scour": 0, "item": "", "ann": 0, "exa": 0}

        def put(*m):
            q.put(("essence",) + m)

        def finish(label, color, detail):
            history_add({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "mode": "essence", "result": label,
                         "detail": detail, "counts": {"essence": st["ess"], "scour": st["scour"], "annul": st["ann"],
                                    "exalt": st["exa"]},
                         "hits": 1 if label == "MATCH" else 0, "secs": round(time.time() - started, 1),
                         "regex": cfg.get("regex", ""), "items": st["item"] if label == "MATCH" else ""})
            put("done", detail, label, color)

        def matches(text):
            pos = [t for t in terms if not t.neg]
            neg = [t for t in terms if t.neg]
            if not terms or not all(t.search(text) for t in neg):
                return False
            if not pos:
                return bool(neg)
            need = cfg.get("settle", 0)
            need = len(pos) if need <= 0 else min(need, len(pos))
            return sum(1 for t in pos if t.search(text)) >= need

        def wait():
            app._sleep(random.uniform(cfg["dmin"], cfg["dmax"]))

        def move(pos):
            pyautogui.moveTo(pos[0] + random.randint(-3, 3), pos[1] + random.randint(-3, 3),
                             duration=random.uniform(0.05, 0.12))

        def wait_game():
            if not cfg.get("focus"):
                return
            shown = False
            while not app.stop_event.is_set() and not game_in_focus():
                if not shown:
                    put("status", "WAITING FOR GAME", ACCENT, "Path of Exile is not the active window.")
                    shown = True
                time.sleep(0.2)

        def paused():
            wait_game()
            if not app.pause_event.is_set():
                return
            put("status", "PAUSED", ACCENT, f"Paused. Press {HK_DISPLAY['pause']} or Resume to continue.")
            while app.pause_event.is_set() and not app.stop_event.is_set():
                time.sleep(0.05)

        def use_orb(pos):
            use(pos)

        def read():
            pyperclip.copy("")
            move(cfg["item"])
            app._sleep(max(0.1, random.uniform(cfg["dmin"], cfg["dmax"])))
            pyautogui.hotkey(*(("ctrl", "alt", "c") if cfg.get("adv") else ("ctrl", "c")))
            text = ""
            end = time.time() + 0.6
            while time.time() < end and not app.stop_event.is_set():
                app._sleep(0.03)
                text = pyperclip.paste()
                if text:
                    break
            return text

        def use(pos):
            wait_game()
            move(pos); wait()
            pyautogui.click(button="right"); wait()
            move(cfg["item"]); wait()
            pyautogui.click(button="left"); wait()

        try:
            for s in range(cfg["countdown"], 0, -1):
                if app.stop_event.is_set():
                    finish("STOPPED", MUTED, "Stopped before start.")
                    return
                put("status", "STARTING", ACCENT, f"Click into the game window... {s}")
                app._sleep(1)
            direct = cfg.get("mode") == "direct"
            if cfg.get("mode", "auto") == "auto":
                pyperclip.copy("")
                cur_pos = cfg["item"]
                move(cfg["ess"])
                app._sleep(0.15)
                pyautogui.hotkey("ctrl", "c")
                app._sleep(0.3)
                et = pyperclip.paste()
                if "Essence" in et:
                    direct = "Deafening" in et
                    put("log", ("Deafening essence: rerolls the Rare directly, no Scouring." if direct else
                                "This essence only works on Normal items: Scouring between tries."), BLUE)
                else:
                    put("log", "Could not read the essence stack. Scouring between tries.", ACCENT)
            text = read()
            if not text:
                finish("ERROR", RED, "Nothing could be read at the Item position.")
                return
            stalls = 0
            while True:
                if app.stop_event.is_set():
                    finish("STOPPED", MUTED, f"Stopped after {st['ess']} essences.")
                    return
                paused()
                if craft_rarity(text) in ("Unique", "Currency"):
                    finish("ERROR", RED, "That item cannot be crafted (unique or not an item).")
                    return
                if not direct and craft_rarity(text) not in ("Normal", ""):
                    if craft_rarity(text) in ("Unique", "Currency"):
                        finish("ERROR", RED, "That item cannot be crafted (unique or not an item).")
                        return
                    put("status", "SCOURING", GREEN, "Scouring back to Normal...")
                    use(cfg["scour"])
                    st["scour"] += 1
                    after = read()
                    if not after:
                        finish("ERROR", RED, "Nothing could be read after the Scouring orb.")
                        return
                    if after == text:
                        stalls += 1
                        if stalls >= cfg["stall"]:
                            finish("STALLED", RED, "The item is not changing. Out of Scouring orbs or the "
                                                   "click is missing. Check your cursor.")
                            return
                    else:
                        stalls = 0
                    text = after
                    put("counts", st["ess"], st["scour"])
                    continue
                if st["ess"] >= cfg["max"]:
                    finish("LIMIT", ACCENT, f"Reached the maximum of {cfg['max']} essences.")
                    return
                put("status", "ESSENCING", GREEN, f"Essence {st['ess'] + 1} of up to {cfg['max']}")
                use(cfg["ess"])
                st["ess"] += 1
                put("counts", st["ess"], st["scour"])
                new = read()
                if not new:
                    finish("ERROR", RED, "Nothing could be read after the essence.")
                    return
                st["item"] = new
                if cfg.get("fx_on"):
                    pos_t = [t for t in terms if not t.neg]
                    put("status", "FIXING", GREEN, "Annul / Exalt fix-up")
                    res, new, na, ne = run_fixup(app, cfg, new, pos_t, matches, read, use_orb,
                                                 lambda m: put("log", m, BLUE), paused)
                    st["ann"] += na
                    st["exa"] += ne
                    if na or ne:
                        st["item"] = new
                        put("log", f"Fix-up: {na} annul(s), {ne} exalt(s) -> {res}.", BLUE)
                    if res == "match":
                        finish("MATCH", GREEN, f"Matched after {st['ess']} essences, {st['scour']} scours, "
                                               f"{st['ann']} annuls and {st['exa']} exalts.")
                        return
                    if res == "stop":
                        continue
                    if na or ne:
                        text = new
                        stalls = 0
                        continue
                if matches(new):
                    finish("MATCH", GREEN, f"Matched after {st['ess']} essences and {st['scour']} scours.")
                    return
                if new == text or (not direct and craft_rarity(new) in ("Normal", "") and new == text):
                    stalls += 1
                    if stalls >= cfg["stall"]:
                        finish("STALLED", RED, "The essence did nothing. Out of essences, the wrong "
                                               "essence tier for this item, or a missed click.")
                        return
                else:
                    stalls = 0
                text = new
        except pyautogui.FailSafeException:
            finish("ABORTED", RED, "Emergency abort (mouse hit screen corner).")
        except Exception as e:
            finish("ERROR", RED, f"Error: {e}")


class HortiOddsWindow(tk.Toplevel):
    """Odds and lifeforce cost for a Horticrafting Station craft: pick the craft, the item type and
    level, tick the stats you want (and the ones the item has now), and press Work out the odds."""
    CRAFT_VAR = "h_craft"
    REGEX_VAR = "h_regex"
    SETTLE_VAR = "h_settle"
    WANT_CYCLE = (None, 0, 1, 2, 3)
    WANT_TEXT = {None: "", 0: "any", 1: "T1", 2: "T1-2", 3: "T1-3"}

    def __init__(self, tab):
        super().__init__(tab)
        self.tab, self.app = tab, tab.app
        v = self.app.vars
        self.title("Horticrafting odds and cost")
        self.configure(bg=BG)
        fit_window(self, 1100, 720, 820, 520)
        try:
            self.attributes("-topmost", bool(v["on_top"].get()))
        except Exception:
            pass
        d = horti_data()
        self.names = {int(k): n for k, n in d["names"].items()}
        self.cidx = {n: i for i, n in self.names.items()}
        self.by_class, _ = craft_data()
        self.states = self.app.horti_state.setdefault("rows", {}) if isinstance(self.app.horti_state, dict) else {}
        self._res = None
        self._rows = []
        self._text = {}
        self.cls_var = tk.StringVar(value=v["h_o_class"].get() if v["h_o_class"].get() in self.cidx else "Rings")
        self.base_var = tk.StringVar()
        self.craft_var = tk.StringVar()
        self.search = tk.StringVar()
        self.side_var = tk.StringVar(value="Both")
        self.note_var = tk.StringVar()
        root = tk.Frame(self, bg=BG)
        root.pack(fill="both", expand=True, padx=12, pady=12)
        root.columnconfigure(0, weight=3)
        root.columnconfigure(1, weight=2)
        root.rowconfigure(1, weight=1)

        # ---- top: craft + item ----
        c1, f1 = builder_card(root, "CRAFT AND ITEM")
        c1.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 10))
        f1.columnconfigure(1, weight=1)
        ttk.Label(f1, text="Craft").grid(row=1, column=0, sticky="w")
        self.craft_cb = SearchCombo(f1, textvariable=self.craft_var,
                                    values=[c["text"] for c in self._crafts()], width=90)
        self.craft_cb.grid(row=1, column=1, columnspan=7, sticky="ew", padx=(8, 0), pady=2)
        self.craft_cb.bind("<<ComboboxSelected>>", lambda e: self._craft_changed())
        ttk.Label(f1, text="Item type").grid(row=2, column=0, sticky="w")
        self.cls_cb = SearchCombo(f1, textvariable=self.cls_var,
                                  values=[self.names[i] for i in sorted(self.names)], width=24)
        self.cls_cb.grid(row=2, column=1, sticky="w", padx=(8, 12), pady=2)
        self.cls_cb.bind("<<ComboboxSelected>>", lambda e: self._class_changed())
        ttk.Label(f1, text="Base").grid(row=2, column=2, sticky="w")
        self.base_cb = SearchCombo(f1, textvariable=self.base_var, width=34)
        self.base_cb.grid(row=2, column=3, sticky="w", padx=(8, 12))
        self.base_cb.bind("<<ComboboxSelected>>", lambda e: self._refresh())
        ttk.Label(f1, text="Item level").grid(row=2, column=4, sticky="w")
        ttk.Spinbox(f1, textvariable=v["h_o_ilvl"], from_=1, to=100, width=5,
                    command=self._refresh).grid(row=2, column=5, padx=(8, 12))
        ttk.Label(f1, text="Need at least").grid(row=2, column=6, sticky="w")
        ttk.Spinbox(f1, textvariable=v[self.SETTLE_VAR], from_=0, to=6, width=4).grid(row=2, column=7, padx=(8, 0))
        InfoIcon(f1, "How many of your Want stats the item must have. 0 = all of them.").grid(row=2, column=8, padx=(4, 0))
        self.infl_row = ttk.Frame(f1, style="Card.TFrame")
        self.infl_row.grid(row=3, column=0, columnspan=9, sticky="w", pady=(4, 0))
        ttk.Label(self.infl_row, text="Item influences:", style="Muted.TLabel").pack(side="left")
        for i in range(1, 7):
            ttk.Checkbutton(self.infl_row, text=HORTI_INFL[i], variable=v[f"h_o_inf{i}"],
                            command=self._refresh).pack(side="left", padx=(8, 0))
        ttk.Label(f1, textvariable=self.note_var, style="Muted.TLabel", wraplength=900,
                  justify="left").grid(row=4, column=0, columnspan=9, sticky="w", pady=(6, 0))

        # ---- left: the mod list ----
        c2, f2 = builder_card(root, "STATS (click a cell to change it)")
        c2.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        f2.columnconfigure(0, weight=1)
        f2.rowconfigure(2, weight=1)
        bar = ttk.Frame(f2, style="Card.TFrame")
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        ttk.Label(bar, text="Search").pack(side="left")
        e = ttk.Entry(bar, textvariable=self.search, width=26)
        e.pack(side="left", padx=(6, 12))
        self.search.trace_add("write", lambda *a: self._fill())
        for t_ in ("Both", "Prefix", "Suffix"):
            ttk.Radiobutton(bar, text=t_, value=t_, variable=self.side_var,
                            command=self._fill).pack(side="left", padx=(0, 8))
        tipped(bar, ttk.Button, "Reads the item you copied in game (Ctrl+Alt+C) and marks its modifiers as Have.",
               text="Paste item", command=self._paste).pack(side="right")
        tipped(bar, ttk.Button, "Clears every Want / Avoid / Have mark.", text="Clear all",
               command=self._clear).pack(side="right", padx=(0, 6))
        cols = ("want", "avoid", "have", "side", "stat")
        self.tree = ttk.Treeview(f2, columns=cols, show="headings", selectmode="browse")
        for col, text, w, anc in (("want", "Want", 60, "center"), ("avoid", "Avoid", 52, "center"),
                                  ("have", "Have", 48, "center"), ("side", "P/S", 36, "center"),
                                  ("stat", "Modifier (best tier)", 420, "w")):
            self.tree.heading(col, text=text)
            self.tree.column(col, width=w, anchor=anc, stretch=(col == "stat"))
        sb = ttk.Scrollbar(f2, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.grid(row=2, column=0, sticky="nsew")
        sb.grid(row=2, column=1, sticky="ns")
        self.tree.bind("<Button-1>", self._click)
        ttk.Label(f2, style="Muted.TLabel", wraplength=560, justify="left",
                  text="Want: cycles any tier, T1, T1-2, T1-3. Avoid: must not be on the result. Have: the item "
                       "already has it (needed by the more / less likely and add-and-remove crafts).").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))

        # ---- right: results ----
        right = tk.Frame(root, bg=BG)
        right.grid(row=1, column=1, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)
        c3, f3 = builder_card(right, "RESULT")
        c3.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        f3.columnconfigure(0, weight=1)
        f3.rowconfigure(2, weight=1)
        self.big = tk.Label(f3, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 17), anchor="w",
                            justify="left", wraplength=380)
        self.big.grid(row=1, column=0, sticky="w")
        self.out = tk.Text(f3, height=14, wrap="word", bg=FIELD, fg=TEXT, relief="flat", font=("Segoe UI", 10),
                           padx=8, pady=6, highlightthickness=0, state="disabled")
        self.out.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        self.out.tag_configure("h", foreground=ACCENT)
        self.out.tag_configure("m", foreground=MUTED)
        self.out.tag_configure("g", foreground=GREEN)
        btns = ttk.Frame(f3, style="Card.TFrame")
        btns.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        self.calc_btn = ttk.Button(btns, text="Work out the odds", style="Accent.TButton", command=self._calc)
        self.calc_btn.pack(side="left")
        tipped(btns, ttk.Button, "Sends the Want stats to the Horticrafting tab as the target regex (and the "
               "'Need at least' number).", text="Use as target regex", command=self._send).pack(side="left", padx=(8, 0))
        tipped(btns, ttk.Checkbutton, "Every click on a stat also updates the tab's target regex.",
               text="Auto-update regex", variable=v["h_o_auto"]).pack(side="left", padx=(10, 0))
        self._price_card(right, v)
        self._init_values()
        self.protocol("WM_DELETE_WINDOW", self._close)

    # ---------- setup ----------
    LIFE_LABELS = {"W": "Wild", "V": "Vivid", "P": "Primal", "R": "Rancour", "S": "Sacred"}

    def _life_label(self, k):
        if str(self.app.vars["h_price_unit"].get()) == "div":
            return f"{self.LIFE_LABELS[k]} per divine"
        return f"{self.LIFE_LABELS[k]} per 1,000" if k in "WVP" else f"{self.LIFE_LABELS[k]} each"

    def _price_card(self, right, v):
        c4, f4 = builder_card(right, "LIFEFORCE PRICES")
        c4.grid(row=1, column=0, sticky="ew")
        urow = ttk.Frame(f4, style="Card.TFrame")
        urow.grid(row=1, column=0, columnspan=4, sticky="w")
        ttk.Label(urow, text="Prices are", style="Muted.TLabel").pack(side="left")
        ttk.Radiobutton(urow, text="in chaos", value="chaos", variable=v["h_price_unit"]).pack(side="left", padx=(8, 0))
        ttk.Radiobutton(urow, text="lifeforce per divine", value="div", variable=v["h_price_unit"]).pack(side="left", padx=(8, 0))
        self._life_lbls = {}
        for i, k in enumerate("WVPRS"):
            lb = ttk.Label(f4, text=self._life_label(k))
            lb.grid(row=2 + i // 2, column=(i % 2) * 2, sticky="w", pady=2, padx=(0, 6))
            self._life_lbls[k] = lb
            ttk.Entry(f4, textvariable=v["h_price_" + k], width=8).grid(row=2 + i // 2, column=(i % 2) * 2 + 1,
                                                                        padx=(0, 14))
        ttk.Label(f4, text="1 Divine =").grid(row=5, column=0, sticky="w", pady=2)
        ttk.Entry(f4, textvariable=v["c_price_div"], width=8).grid(row=5, column=1, padx=(0, 6))
        ttk.Label(f4, text="chaos", style="Muted.TLabel").grid(row=5, column=2, sticky="w")
        frow = ttk.Frame(f4, style="Card.TFrame")
        frow.grid(row=6, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.fetch_btn = tipped(frow, ttk.Button, "Fills in the lifeforce prices and the Divine price from poe.ninja. "
                                "Only contacts the site when you press it.", text="Fetch prices",
                                command=self._fetch_prices)
        self.fetch_btn.pack(side="left")
        ttk.Label(frow, text="League").pack(side="left", padx=(10, 4))
        ttk.Entry(frow, textvariable=v["c_price_league"], width=14).pack(side="left")
        self.fetch_msg = ttk.Label(f4, text="", style="Muted.TLabel", wraplength=380, justify="left")
        self.fetch_msg.grid(row=7, column=0, columnspan=4, sticky="w", pady=(4, 0))
        ttk.Label(f4, style="Muted.TLabel", wraplength=380, justify="left",
                  text="Type what you pay, or press Fetch prices. Leave blank to see only the lifeforce amounts. "
                       "Per divine needs the Divine price too.").grid(row=8, column=0, columnspan=4, sticky="w",
                                                                      pady=(4, 0))
        v["h_price_unit"].trace_add("write", lambda *a: self.after_idle(self._relabel_life))
        self._watch_prices(["h_price_" + k for k in "WVPRS"] + ["h_price_unit", "c_price_div"])

    def _relabel_life(self):
        try:
            for k, lb in self._life_lbls.items():
                lb.config(text=self._life_label(k))
        except tk.TclError:
            pass

    def _fetch_prices(self):
        if getattr(self, "_fetching", False):
            return
        self._fetching = True
        self.fetch_btn.w.config(state="disabled")
        self.fetch_msg.config(text="Fetching...", foreground=MUTED)
        league = str(self.app.vars["c_price_league"].get()).strip()
        box = {}

        def work():
            try:
                box["ok"] = fetch_lifeforce_prices(league)
            except Exception as e:
                box["err"] = e
        threading.Thread(target=work, daemon=True).start()
        self.after(200, lambda: self._fetch_done(box))

    def _fetch_done(self, box):
        if not box:
            try:
                if self.winfo_exists():
                    self.after(250, lambda: self._fetch_done(box))
            except Exception:
                pass
            return
        self._fetching = False
        try:
            self.fetch_btn.w.config(state="normal")
        except Exception:
            pass
        if "err" in box:
            self.fetch_msg.config(text=f"Could not fetch prices: {box['err']}. Type them by hand instead.",
                                  foreground=RED)
            return
        lg, pr = box["ok"]
        self.fill_life_prices(pr)
        got = [self.LIFE_LABELS[k] for k in "WVPRS" if k in pr]
        miss = [self.LIFE_LABELS[k] for k in "WVPRS" if k not in pr]
        unit = str(self.app.vars["h_price_unit"].get())
        if unit == "div" and "D" not in pr:
            self.app.vars["h_price_unit"].set("chaos")
            self.fill_life_prices(pr)
            self.fetch_msg.config(text=f"Prices for {lg} filled in as chaos (no Divine price came back).",
                                  foreground=ACCENT)
        elif miss:
            self.fetch_msg.config(text=f"Filled in {', '.join(got)} for {lg}. No price listed for {', '.join(miss)}; "
                                       "type it by hand.", foreground=ACCENT)
        else:
            self.fetch_msg.config(text=f"Prices for {lg} filled in "
                                       + ("(lifeforce per divine)." if unit == "div" else "(chaos)."),
                                  foreground=GREEN)

    def fill_life_prices(self, pr):
        """pr: chaos for ONE lifeforce (W, V, P, R, S) and D = chaos per Divine. Writes the boxes in the chosen unit."""
        v = self.app.vars
        if pr.get("D"):
            v["c_price_div"].set(f"{pr['D']:.4g}")
        div = str(v["h_price_unit"].get()) == "div" and pr.get("D")
        for k in "WVPRS":
            if k not in pr:
                continue
            if div:
                v["h_price_" + k].set(f"{pr['D'] / pr[k]:.5g}")
            else:
                v["h_price_" + k].set(f"{pr[k] * (1000 if k in 'WVP' else 1):.4g}")

    def _fixed(self, model):
        return None

    def _crafts(self):
        return HORTI_CRAFTS

    def _remember_craft(self):
        self.app.vars[self.CRAFT_VAR].set(str(self.craft_cb.current()))
        self.tab.craft_changed()

    def _craft(self):
        cr = self._crafts()
        return cr[max(0, min(self.craft_cb.current(), len(cr) - 1))]

    def _init_values(self):
        v = self.app.vars
        try:
            i = int(v[self.CRAFT_VAR].get())
        except (ValueError, tk.TclError):
            i = 0
        self.craft_cb.current(max(0, min(i, len(self._crafts()) - 1)))
        self._load_class(keep_base=True)
        self._craft_changed()

    def _ci(self):
        return self.cidx.get(self.cls_var.get(), 23)

    def _load_class(self, keep_base=False):
        d = horti_data()["c"][str(self._ci())]
        labels = [f"{lab}  ({n} base{'s' if n != 1 else ''})" for lab, _names, n in d["v"]]
        self.base_cb.config(values=labels)
        hints = {}
        for (lab, bnames, n), text in zip(d["v"], labels):
            hints[text] = (f"{n} base{'s' if n != 1 else ''} with the same modifiers:\n" + ", ".join(bnames)
                           if len(d["v"]) == 1 else f"{n} base{'s' if n != 1 else ''}:\n" + ", ".join(bnames))
        self.base_cb.set_hints(hints)
        try:
            bi = int(self.app.vars["h_o_base"].get()) if keep_base else 0
        except (ValueError, tk.TclError):
            bi = 0
        self.base_cb.current(bi if 0 <= bi < len(labels) else 0)
        self._text, self._rowmap = {}, {}
        for r in self.by_class.get(self.cls_var.get(), []):
            if r[6] and len(r[6]) > 2:
                key = (r[4], r[3]) if r[4].startswith("AfflictionNotable") else (r[6][2], r[3])
                if key not in self._rowmap or (r[2] in ("Regular", "Cluster") and self._rowmap[key][2] not in ("Regular", "Cluster")):
                    self._rowmap[key] = r
                    self._text[key] = r[6][0]
        self._fill_note_bases()
        self._refresh()

    def _fill_note_bases(self):
        d = horti_data()["c"][str(self._ci())]
        i = self.base_cb.current()
        if 0 <= i < len(d["v"]):
            names = d["v"][i][1]
            more = d["v"][i][2] - len(names)
            self._bases_note = "Bases in this group: " + ", ".join(names) + (f" and {more} more" if more > 0 else "")
        else:
            self._bases_note = ""

    def _class_changed(self):
        self.app.vars["h_o_class"].set(self.cls_var.get())
        self.app.vars["h_o_base"].set("0")
        self._load_class()

    def _craft_changed(self):
        c = self._craft()
        self._remember_craft()
        kind = c["model"][0] if c["model"] else None
        if kind == "influence":
            self.infl_row.grid()
        else:
            self.infl_row.grid_remove()
        extra = {"more": "Tick what the item has now under Have.",
                 "less": "Tick what the item has now under Have.",
                 "augment": "Tick what the item has now under Have (add one, then a random other one is removed).",
                 "influence": "Tick the item's influences above."}.get(kind, "")
        self.note_var.set((c["note"] + " " if c["note"] else "") + extra + "  Cost per craft: "
                          + horti_cost_text(c["cost"]))
        self._refresh()

    def _influences(self):
        v = self.app.vars
        out = set()
        for i in range(1, 7):
            try:
                if v[f"h_o_inf{i}"].get():
                    out.add(i)
            except tk.TclError:
                pass
        return out

    def _pool(self):
        try:
            ilvl = max(1, min(100, int(self.app.vars["h_o_ilvl"].get())))
        except (ValueError, tk.TclError):
            ilvl = 84
        c = self._craft()
        kind = c["model"][0] if c["model"] else None
        infl = self._influences() if kind == "influence" else set()
        return HortiPool(self._ci(), max(0, self.base_cb.current()), ilvl, infl)

    def _refresh(self):
        self.app.vars["h_o_base"].set(str(max(0, self.base_cb.current())))
        self._fill_note_bases()
        self.pool = self._pool()
        self._fill()

    # ---------- the list ----------
    @staticmethod
    def _key(e):
        """Notables all share the name "Notable", so they are matched by group instead."""
        return (e[0], e[1]) if e[0].startswith("AfflictionNotable") else (e[6], e[1])

    def _label(self, i):
        e = self.pool.entries[i]
        t = self._text.get(self._key(e))
        if not t and e[0].startswith("AfflictionNotable"):
            t = "1 Added Passive Skill is " + re.sub(r"(?<=[a-z])(?=[A-Z])", " ",
                                                      re.sub(r"^AfflictionNotable|_$", "", e[0])).strip()
        if not t:
            t = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", e[0]).strip() + (f"  ({e[6]})" if e[6] else "")
        t = re.sub(r"\[([^\]|]*\|)?([^\]]*)\]", r"\2", t)
        return re.sub(r"\s+", " ", t)

    def _row_for(self, g):
        """The regex-list row for a pool group (matched by its best tier's name)."""
        i = self.pool.by_group.get(g)
        if i is None:
            return None
        e = self.pool.entries[i]
        return self._rowmap.get(self._key(e))

    def _fill(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        q = self.search.get().strip().lower()
        sd = self.side_var.get()
        order = sorted(range(self.pool.n), key=lambda i: (self.pool.entries[i][1], self._label(i).lower()))
        for i in order:
            g, side = self.pool.entries[i][0], self.pool.entries[i][1]
            if sd != "Both" and side != sd[0]:
                continue
            if g == getattr(self, "_hide_g", None):
                continue
            lab = self._label(i)
            if q and q not in lab.lower() and q not in g.lower():
                continue
            self.tree.insert("", "end", iid=str(i), values=self._vals(i, lab))

    def _vals(self, i, lab=None):
        g, side = self.pool.entries[i][0], self.pool.entries[i][1]
        st = self.states.get(g, {})
        infl = self.pool.entries[i][5]
        return (self.WANT_TEXT.get(st.get("w")), "x" if st.get("a") else "", "x" if st.get("h") else "", side,
                (lab or self._label(i)) + (f"  [{HORTI_INFL[infl]}]" if infl else ""))

    def _click(self, event):
        if self.tree.identify_region(event.x, event.y) != "cell":
            return
        iid = self.tree.identify_row(event.y)
        col = self.tree.identify_column(event.x)
        if not iid:
            return
        i = int(iid)
        g = self.pool.entries[i][0]
        st = self.states.setdefault(g, {})
        if col not in ("#2", "#3"):
            cyc = self.WANT_CYCLE
            st["w"] = cyc[(cyc.index(st.get("w")) + 1) % len(cyc)]
            if st["w"] is not None:
                st["a"] = False
        elif col == "#2":
            st["a"] = not st.get("a")
            if st["a"]:
                st["w"] = None
        else:
            st["h"] = not st.get("h")
        if st.get("w") is None and not st.get("a") and not st.get("h"):
            self.states.pop(g, None)
        self.tree.item(iid, values=self._vals(i))
        if self.app.vars["h_o_auto"].get():
            self._send(quiet=True)

    def _clear(self):
        self.states.clear()
        self._fill()

    def _paste(self):
        try:
            text = pyperclip.paste()
        except Exception:
            text = ""
        if not text or len(text) > 20000:
            messagebox.showinfo("Paste item", "Copy an item in the game first (hover it and press "
                                              "Ctrl+Alt+C), then press Paste item.", parent=self)
            return
        _, ench = craft_data()
        res = craft_match_item(text, self.by_class, ench, self.cls_var.get(), "")
        if not res["rows"]:
            messagebox.showinfo("Paste item", f"No modifiers on that item matched {res['cls']}.", parent=self)
            return
        if res["cls"] in self.cidx and res["cls"] != self.cls_var.get():
            self.cls_var.set(res["cls"])
            self._class_changed()
        n = 0
        for r in res["rows"]:
            nm = r[6][2] if r[6] and len(r[6]) > 2 else ""
            for e in self.pool.entries:
                if e[6] == nm and e[1] == r[3]:
                    self.states.setdefault(e[0], {})["h"] = True
                    n += 1
                    break
        mm = re.search(r"^Item Level:\s*(\d+)", text, re.M)
        if mm:
            self.app.vars["h_o_ilvl"].set(int(mm.group(1)))
            self._refresh()
        self._fill()
        self.note_var.set(f"Pasted item: marked {n} modifier(s) as Have.")

    # ---------- calculation ----------
    def _inputs(self):
        c = self._craft()
        model = c["model"]
        want, avoid, have = {}, [], []
        for g, st in self.states.items():
            if g not in self.pool.by_group:
                continue
            if st.get("w") is not None:
                want[g] = None if st["w"] == 0 else set(range(1, st["w"] + 1))
            if st.get("a"):
                avoid.append(g)
            if st.get("h"):
                have.append(g)
        return c, model, want, avoid, have

    def _calc(self):
        c, model, want, avoid, have = self._inputs()
        if not model:
            self._show("", [("No odds for this craft.", "h"), (c["note"] or "", "m")])
            return
        kind = model[0]
        if kind == "swap":
            self._show("100%", [("It always works if the item has the mod.", "g"), (c["note"], "m")])
            return
        if not want:
            self._show("", [("Tick at least one stat under Want.", "h")])
            return
        if kind in ("more", "less", "augment") and not have:
            self._show("", [("Tick the modifiers the item has now under Have.", "h")])
            return
        try:
            need = int(self.app.vars[self.SETTLE_VAR].get() or 0)
        except (ValueError, tk.TclError):
            need = 0
        need = len(want) if need <= 0 else min(need, len(want))
        cn = self.cls_var.get()
        mp, ms = horti_max_affixes(cn)
        if kind in ("more", "less", "augment") and len(have) > mp + ms:
            self._show("", [("The item cannot have that many modifiers.", "h")])
            return
        args = dict(craft=kind, want=want, avoid=avoid, need=need, have=have, tag=model[1],
                    fixed=self._fixed(model), k_dist=horti_k_dist(cn) if kind != "essence" else {4: 1.0}, max_p=mp, max_s=ms, infl_item=self._influences(),
                    trials=4000000, time_cap=9.0)
        self.calc_btn.config(state="disabled")
        self.big.config(text="Working it out...")
        pool = self.pool
        self._res = None

        def work():
            try:
                self._res = (horti_simulate(pool, **args), c, need)
            except Exception as ex:      # shown in the window
                self._res = ({"error": str(ex)}, c, need)
        threading.Thread(target=work, daemon=True).start()
        self.after(150, self._wait)

    def _cost_lines(self, c, exp, p):
        import math
        lines = [("", "")]
        n90 = math.ceil(math.log(0.1) / math.log(1 - p)) if p < 1 else 1
        lines.append(("Lifeforce (expected): " + horti_cost_text(c["cost"], exp), "g"))
        lines.append(("Lifeforce for a 90% chance: " + horti_cost_text(c["cost"], n90), ""))
        ch = self._chaos(c["cost"], exp)
        if ch is not None:
            v = self.app.vars
            lines.append((f"TOTAL expected cost: {ch:,.1f} chaos at your prices" + with_divine(v, ch), "g"))
            c90 = ch * n90 / exp
            lines.append((f"For a 90% chance: {c90:,.1f} chaos" + with_divine(v, c90), "g"))
        else:
            lines.append(("Fetch or type your lifeforce prices on the right to see the cost. "
                          "For lifeforce per divine, also fill in what a Divine is worth.", "m"))
        return lines

    def _wait(self):
        if self._res is None:
            self.after(150, self._wait)
            return
        r, c, need = self._res
        self._done = self._res
        self.calc_btn.config(state="normal")
        if "error" in r:
            self._show("Error", [(r["error"], "m")])
            return
        p = r["p"]
        lines = []
        if p <= 0:
            self._show("0%", [("This result cannot happen with the stats and item picked.", "h")] +
                       [(n, "m") for n in r["notes"]])
            return
        se = r["se"]
        exp = 1 / p
        lines.append((f"Chance per craft: {p * 100:.3g}%  (1 in {exp:,.1f})", "h"))
        if se / p > 0.01:
            lines.append((f"Estimated from {r['trials']:,} simulated crafts, about +/-{se / p * 100:.1f}% of that.", "m"))
        else:
            lines.append((f"Estimated from {r['trials']:,} simulated crafts (error under 1%).", "m"))
        lines.append((f"Expected crafts: {exp:,.1f}", ""))
        import math
        for q in (0.5, 0.9, 0.99):
            lines.append((f"{int(q * 100)}% chance within {math.ceil(math.log(1 - q) / math.log(1 - p)):,} crafts"
                          if p < 1 else f"{int(q * 100)}% within 1 craft", ""))
        lines += self._cost_lines(c, exp, p)
        lines += [(n, "m") for n in r["notes"]]
        lines.append(("", ""))
        lines.append(("These odds follow Craft of Exile's model of the station. The station's real rules are not "
                      "published, so treat them as a close estimate and check a few crafts in game.", "m"))
        self._show(f"{p * 100:.3g}%", lines)

    def _reprice(self):
        """Redo the cost lines after the prices change (no new simulation)."""
        try:
            if not self.winfo_exists() or not getattr(self, "_done", None):
                return
        except Exception:
            return
        if getattr(self, "_res", None) is None:
            return
        self._res = self._done
        self._wait()

    def _watch_prices(self, keys):
        for k in keys:
            self.app.vars[k].trace_add("write", lambda *a: self.after_idle(self._reprice))

    def _chaos(self, cost, times):
        v = self.app.vars
        div = str(v["h_price_unit"].get()) == "div"
        d = div_chaos(v) if div else None
        tot, any_ = 0.0, False
        for k, amt in cost.items():
            pr = _num(v["h_price_" + k])
            if pr is None:
                continue
            if div:
                if not d or pr <= 0:
                    continue
                any_ = True
                tot += amt * times * d / pr
            else:
                any_ = True
                tot += amt * times * (pr / 1000 if k in "WVP" else pr)
        missing = [k for k in cost if _num(v["h_price_" + k]) is None or (div and (not d or _num(v["h_price_" + k]) <= 0))]
        return tot if any_ and not missing else None

    def _show(self, big, lines):
        self.calc_btn.config(state="normal")
        self.big.config(text=big)
        self.out.config(state="normal")
        self.out.delete("1.0", "end")
        for text, tag in lines:
            self.out.insert("end", text + "\n", tag or None)
        self.out.config(state="disabled")

    # ---------- send to the tab ----------
    def _send(self, quiet=False):
        c, model, want, avoid, have = self._inputs()
        if not want:
            if not quiet:
                messagebox.showinfo("Regex", "Tick at least one stat under Want first.", parent=self)
            return
        cn = self.cls_var.get()
        rows_all = self.by_class.get(cn, [])
        states, tmap = {}, {"*": 4}
        for g, tiers in want.items():
            r = self._row_for(g)
            if r is None:
                continue
            k = craft_row_key(r)
            states[k] = "want"
            tmap[k] = set(tiers) if tiers else {1, 2, 3, 4}
        for g in avoid:
            r = self._row_for(g)
            if r is not None:
                states[craft_row_key(r)] = "avoid"
        if not any(st == "want" for st in states.values()):
            if not quiet:
                messagebox.showinfo("Regex", "None of those stats are in the regex list for this item type.",
                                    parent=self)
            return
        rx, _ = craft_regex(rows_all, states, tmap, "all", True)
        self.app.vars[self.REGEX_VAR].set(rx)
        try:
            n = int(self.app.vars[self.SETTLE_VAR].get() or 0)
        except (ValueError, tk.TclError):
            n = 0
        self.tab._log("Odds window: target regex updated." if quiet else "Odds window: set the target regex.", BLUE)

    def _close(self):
        self.tab.odds = None
        self.destroy()


class EssenceOddsWindow(HortiOddsWindow):
    """Same window for essences: expected essences and scours, and what they cost."""
    CRAFT_VAR = "e_craft"
    REGEX_VAR = "e_regex"
    SETTLE_VAR = "e_settle"

    def __init__(self, tab):
        super().__init__(tab)
        self.title("Essence odds and cost")

    def _crafts(self):
        return horti_essences()

    # ---- the essence list follows the item type: only essences that have a mod on it ----
    def _ess_entry(self, i, cname):
        return horti_data()["ess"][self._crafts()[i]["model"][1]][3].get(cname)

    def _ess_text(self, i, cname):
        """What the essence guarantees on this item type, e.g. '(28-30)% increased Attack Speed'."""
        ent = self._ess_entry(i, cname)
        if not ent:
            return ""
        if len(ent) > 4 and ent[4]:
            return ent[4]
        return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", ent[0]).strip()

    def _class_names(self):
        have = set()
        for i in range(len(self._crafts())):
            have |= set(horti_data()["ess"][self._crafts()[i]["model"][1]][3])
        return [n for _i, n in sorted(self.names.items()) if n in have]

    def _fill_crafts(self, keep=None):
        """Fill the Craft drop-down for the current item type. keep = index in the full list to stay on."""
        cn = self.cls_var.get()
        cr = self._crafts()
        self._avail = [i for i in range(len(cr)) if self._ess_entry(i, cn)]
        labels = [cr[i]["text"] for i in self._avail]
        self.craft_cb.config(values=labels)
        hints = {}
        for i in self._avail:
            e = horti_data()["ess"][cr[i]["model"][1]]
            txt = f"Guaranteed: {self._ess_text(i, cn)}\nPlus 3 random modifiers."
            if cr[i]["note"]:
                txt += "\n" + cr[i]["note"]
            hints[cr[i]["text"]] = txt
        self.craft_cb.set_hints(hints)
        pos = self._avail.index(keep) if keep in self._avail else 0
        if labels:
            self.craft_cb.current(pos)

    def _craft(self):
        cr = self._crafts()
        av = self.__dict__.get("_avail") or list(range(len(cr)))
        return cr[av[max(0, min(self.craft_cb.current(), len(av) - 1))]]

    def _remember_craft(self):
        c = self._craft()
        cr = self._crafts()
        self.app.vars[self.CRAFT_VAR].set(str(next((i for i, x in enumerate(cr) if x is c), 0)))

    def _init_values(self):
        v = self.app.vars
        names = self._class_names()
        self.cls_cb.config(values=names)
        if names and self.cls_var.get() not in names:
            self.cls_var.set(names[0])
            v["h_o_class"].set(names[0])
            v["h_o_base"].set("0")
        try:
            want = int(v[self.CRAFT_VAR].get())
        except (ValueError, tk.TclError):
            want = 0
        self._fill_crafts(keep=want)
        self._load_class(keep_base=True)
        self._craft_changed()

    def _class_changed(self):
        """New item type: keep the same essence when it works there, otherwise the first one that does."""
        try:
            keep = next((i for i, x in enumerate(self._crafts()) if x is self._craft()), 0)
        except Exception:
            keep = 0
        self.app.vars["h_o_class"].set(self.cls_var.get())
        self.app.vars["h_o_base"].set("0")
        self._fill_crafts(keep=keep)
        self._load_class()
        self._craft_changed()

    def _fixed(self, model):
        e = horti_data()["ess"][model[1]]
        ent = e[3].get(self.cls_var.get())
        if not ent:
            return None
        g, side, req = ent[0], ent[1], ent[2]
        tiers = None
        vi = max(0, self.base_cb.current())
        for gg, sd, infl, tg, tl, _nm, *_ in horti_data()["c"][str(self._ci())]["m"]:
            if gg == g and sd == side and not infl:
                tiers = [lvl for lvl, ws in tl if ws[vi] > 0]
                break
        tier = 1 + sum(1 for lv in tiers if lv > req) if tiers else 1
        return (g, side, tier)

    def _craft_changed(self):
        c = self._craft()
        self._remember_craft()
        self.infl_row.grid_remove()
        self._refresh()

    def _essence_note(self, c):
        self.note_var.set("Open the Craft list and hover an essence to see the modifier it guarantees. "
                          "You can search by essence name or by the stat it gives on this item type.")

    def _refresh(self):
        try:
            fx = self._fixed(self._craft()["model"])
            self._hide_g = fx[0] if fx else None     # the guaranteed mod is not a random roll
        except Exception:
            self._hide_g = None
        super()._refresh()
        try:
            self._essence_note(self._craft())
        except Exception:
            pass

    def _price_card(self, right, v):
        c4, f4 = builder_card(right, "PRICES")
        c4.grid(row=1, column=0, sticky="ew")
        mrow = ttk.Frame(f4, style="Card.TFrame")
        mrow.grid(row=1, column=0, columnspan=4, sticky="w")
        ttk.Radiobutton(mrow, text="orbs per chaos", value="per", variable=v["c_price_mode"]).pack(side="left")
        ttk.Radiobutton(mrow, text="chaos each", value="each", variable=v["c_price_mode"]).pack(side="left", padx=(8, 0))
        urow = ttk.Frame(f4, style="Card.TFrame")
        urow.grid(row=2, column=0, columnspan=4, sticky="w", pady=(4, 0))
        ttk.Label(urow, text="Essence price is", style="Muted.TLabel").pack(side="left")
        ttk.Radiobutton(urow, text="in chaos (as above)", value="chaos", variable=v["e_price_unit"]).pack(side="left", padx=(8, 0))
        ttk.Radiobutton(urow, text="essences per divine", value="div", variable=v["e_price_unit"]).pack(side="left", padx=(8, 0))
        ttk.Label(f4, text="This essence").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(f4, textvariable=v["e_price_ess"], width=8).grid(row=3, column=1, padx=(6, 14))
        ttk.Label(f4, text="Scouring").grid(row=3, column=2, sticky="w")
        ttk.Entry(f4, textvariable=v["c_price_scour"], width=8).grid(row=3, column=3, padx=(6, 0))
        ttk.Label(f4, text="1 Divine =").grid(row=4, column=0, sticky="w", pady=2)
        ttk.Entry(f4, textvariable=v["c_price_div"], width=8).grid(row=4, column=1, padx=(6, 6))
        ttk.Label(f4, text="chaos", style="Muted.TLabel").grid(row=4, column=2, sticky="w")
        frow = ttk.Frame(f4, style="Card.TFrame")
        frow.grid(row=5, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.fetch_btn = tipped(frow, ttk.Button, "Fills in the Scouring price, this essence's price and the Divine "
                                "price from poe.ninja. Only contacts the site when you press it.",
                                text="Fetch prices", command=self._fetch_prices)
        self.fetch_btn.pack(side="left")
        ttk.Label(frow, text="League").pack(side="left", padx=(10, 4))
        ttk.Entry(frow, textvariable=v["c_price_league"], width=14).pack(side="left")
        self.fetch_msg = ttk.Label(f4, text="", style="Muted.TLabel", wraplength=380, justify="left")
        self.fetch_msg.grid(row=6, column=0, columnspan=4, sticky="w", pady=(4, 0))
        self._watch_prices(("e_price_ess", "c_price_scour", "c_price_mode", "e_price_unit", "c_price_div"))

    def _fetch_prices(self):
        if getattr(self, "_fetching", False):
            return
        self._fetching = True
        self.fetch_btn.w.config(state="disabled")
        self.fetch_msg.config(text="Fetching...", foreground=MUTED)
        league = str(self.app.vars["c_price_league"].get()).strip()
        box = {}

        def work():
            try:
                box["ok"] = fetch_essence_prices(league)
            except Exception as e:
                box["err"] = e
        threading.Thread(target=work, daemon=True).start()
        self.after(200, lambda: self._fetch_done(box))

    def _fetch_done(self, box):
        if not box:
            try:
                if self.winfo_exists():
                    self.after(250, lambda: self._fetch_done(box))
            except Exception:
                pass
            return
        self._fetching = False
        try:
            self.fetch_btn.w.config(state="normal")
        except Exception:
            pass
        if "err" in box:
            self.fetch_msg.config(text=f"Could not fetch prices: {box['err']}. Type them by hand instead.",
                                  foreground=RED)
            return
        lg, prices = box["ok"]
        v = self.app.vars
        try:
            _, cur = fetch_prices(lg)
        except Exception:
            cur = {}
        v["c_price_mode"].set("each")
        if "scour" in cur:
            v["c_price_scour"].set(f"{cur['scour']:.4g}")
        try:
            dv = fetch_lifeforce_prices(lg)[1].get("D")
        except Exception:
            dv = None
        if dv:
            v["c_price_div"].set(f"{dv:.4g}")
        name = self._craft()["text"]
        low = {k.strip().lower(): x for k, x in prices.items()}
        hit = prices.get(name, low.get(name.strip().lower()))
        if hit is None:
            hit = next((x for k, x in low.items() if name.strip().lower() in k), None)
        if hit is not None:
            if str(v["e_price_unit"].get()) == "div" and dv:
                v["e_price_ess"].set(f"{dv / hit:.4g}")
                self.fetch_msg.config(text=f"Prices for {lg} filled in (essences per divine).", foreground=GREEN)
            else:
                v["e_price_unit"].set("chaos")
                v["e_price_ess"].set(f"{hit:.4g}")
                self.fetch_msg.config(text=f"Prices for {lg} filled in (chaos each).", foreground=GREEN)
        else:
            self.fetch_msg.config(text=f"No price listed for {name}. Scouring filled in; type the essence price.",
                                  foreground=ACCENT)

    def _cost_lines(self, c, exp, p):
        import math
        n90 = math.ceil(math.log(0.1) / math.log(1 - p)) if p < 1 else 1
        direct = c["text"].startswith("Deafening")
        sc, sc90 = (0.0, 0) if direct else (max(exp - 1, 0), n90 - 1)
        lines = [("", "")]
        if direct:
            lines.append(("Deafening essences reforge a Rare item, so no Scouring orbs are needed.", "m"))
            lines.append((f"Expected: {exp:,.1f} essences", "g"))
            lines.append((f"For a 90% chance: {n90:,} essences", ""))
        else:
            lines.append((f"Expected: {exp:,.1f} essences and {sc:,.1f} Scouring orbs", "g"))
            lines.append((f"For a 90% chance: {n90:,} essences and {sc90:,} Scouring orbs", ""))
        v = self.app.vars
        pe, ps = essence_price_chaos(v), price_chaos(v, "c_price_scour")
        if pe is not None and (ps is not None or direct):
            ps = ps or 0.0
            lines.append(("", ""))
            lines.append((f"Essences: {exp:,.1f} x {pe:,.2f} = {exp * pe:,.1f} chaos", ""))
            if not direct:
                lines.append((f"Scouring: {sc:,.1f} x {ps:,.2f} = {sc * ps:,.1f} chaos", ""))
            t1, t2 = exp * pe + sc * ps, n90 * pe + sc90 * ps
            lines.append((f"TOTAL expected cost: {t1:,.1f} chaos" + with_divine(v, t1), "g"))
            lines.append((f"For a 90% chance: {t2:,.1f} chaos" + with_divine(v, t2), "g"))
        else:
            lines.append(("Fetch or type the essence and Scouring prices on the right to see the cost. "
                          "For essences per divine, also fill in what a Divine is worth.", "m"))
        return lines


class SettingsTab(ttk.Frame):
    """Keyboard shortcuts and the options every tab shares."""
    ACTIONS = (("start", "Start", "Starts the run on the tab you are looking at."),
               ("stop", "Stop", "Stops any run, from any window."),
               ("pause", "Pause / Resume", "Pauses and resumes the run on the tab you are looking at."))

    def __init__(self, parent, app):
        super().__init__(parent, style="Card.TFrame")
        self.app = app
        self.vars = app.vars
        self.configure(style="TFrame")
        scroll = ScrollFrame(self)
        scroll.pack(fill="both", expand=True)
        root = tk.Frame(scroll.inner, bg=BG)
        root.pack(fill="both", expand=True, padx=18, pady=16)
        ttk.Label(root, text="Settings", style="Head.TLabel").pack(anchor="w")
        ttk.Label(root, text="Keyboard shortcuts and options shared by every tab.",
                  style="Sub.TLabel").pack(anchor="w", pady=(0, 14))
        c1, f1 = app._card(root, "KEYBOARD SHORTCUTS")
        c1.pack(fill="x", pady=(0, 12))
        f1.columnconfigure(3, weight=1)
        self.key_lbl, self.btn = {}, {}
        for i, (act, name, tip) in enumerate(self.ACTIONS, start=1):
            ttk.Label(f1, text=name).grid(row=i, column=0, sticky="w", pady=4)
            InfoIcon(f1, tip).grid(row=i, column=1, padx=(6, 12))
            self.key_lbl[act] = tk.Label(f1, text="", bg=FIELD, fg=ACCENT, width=12, pady=4,
                                         font=("Segoe UI Semibold", 10))
            self.key_lbl[act].grid(row=i, column=2, sticky="w")
            self.btn[act] = ttk.Button(f1, text="Change", width=9, command=lambda a=act: self.capture(a))
            self.btn[act].grid(row=i, column=3, sticky="w", padx=(10, 0))
        ttk.Button(f1, text="Reset to defaults", command=self.reset).grid(row=4, column=0, columnspan=3,
                                                                          sticky="w", pady=(10, 0))
        self.msg = ttk.Label(f1, text="", style="Muted.TLabel", wraplength=520, justify="left")
        self.msg.grid(row=5, column=0, columnspan=4, sticky="w", pady=(8, 0))
        ttk.Label(f1, style="Muted.TLabel", wraplength=520, justify="left",
                  text="Click Change, then press the key you want. Esc cancels. Avoid keys the game uses. "
                       "The keys work while the game is in front.").grid(
            row=6, column=0, columnspan=4, sticky="w", pady=(4, 0))
        c2, f2 = app._card(root, "EVERY TAB")
        c2.pack(fill="x", pady=(0, 12))
        f2.columnconfigure(3, weight=1)
        for i, (lab, key, lo, hi, st, tp) in enumerate((
                ("Delay min (s)", "delay_min", 0.03, 2.0, 0.01, App.SPIN_TIPS["delay_min"]),
                ("Delay max (s)", "delay_max", 0.05, 3.0, 0.01, App.SPIN_TIPS["delay_max"]),
                ("Start countdown (s)", "start_delay", 1, 30, 1, App.SPIN_TIPS["start_delay"])), start=1):
            ttk.Label(f2, text=lab).grid(row=i, column=0, sticky="w", pady=3)
            InfoIcon(f2, tp).grid(row=i, column=1, padx=(6, 12))
            ttk.Spinbox(f2, textvariable=self.vars[key], from_=lo, to=hi, increment=st,
                        width=8).grid(row=i, column=2, sticky="w")
        for i, (var, text, tp) in enumerate((
                ("focus_guard", "Only run while Path of Exile is the active window", EXTRA_TIPS["focus_guard"]),
                ("alert_on", "Sound and taskbar flash when a run finishes", EXTRA_TIPS["alert_on"]),
                ("on_top", "Keep this window on top",
                 "Keeps the program above other windows, including a windowed-fullscreen game."),
                ("debug_log", "Write debug log file",
                 "Writes a detailed log file next to the program. Only needed if you are troubleshooting.")),
                start=4):
            tipped(f2, ttk.Checkbutton, tp, text=text, variable=self.vars[var],
                   command=self._apply).grid(row=i, column=0, columnspan=4, sticky="w",
                                             pady=(8 if i == 4 else 3, 0))
        c3, f3 = app._card(root, "SETTINGS FILE")
        c3.pack(fill="x")
        row = ttk.Frame(f3, style="Card.TFrame")
        row.grid(row=1, column=0, sticky="w")
        tipped(row, ttk.Button, "Saves your options and presets to a file you can share.",
               text="Export settings", command=app._export_settings).pack(side="left", padx=(0, 6))
        tipped(row, ttk.Button, "Loads settings and presets from a file made by Export settings.",
               text="Import settings", command=app._import_settings).pack(side="left", padx=(0, 6))
        ttk.Button(row, text="What's new", command=app.show_whats_new).pack(side="left")
        self.refresh()

    def _apply(self):
        try:
            self.app.attributes("-topmost", bool(self.vars["on_top"].get()))
        except Exception:
            pass

    def refresh(self):
        for act, lbl in self.key_lbl.items():
            lbl.config(text=hk_show(self.app.hk.get(act, "")))
            self.btn[act].config(text="Change", state="normal")

    def note(self, text, color=MUTED):
        self.msg.config(text=text, foreground=color)

    def capture(self, act):
        self.app.hk_capture = act
        self.btn[act].config(text="Press a key...")
        for a, b in self.btn.items():
            if a != act:
                b.config(state="disabled")
        self.note("Press the new key now (Esc to cancel).", ACCENT)

    def reset(self):
        self.app.hk_capture = None
        old = {k: hk_show(v) for k, v in self.app.hk.items()}
        for k, v in HK_DEFAULT.items():
            self.app.hk[k] = v
            self.vars["key_" + k].set(v)
        self.app.hk_refresh(old)
        self.refresh()
        self.note("Back to F9 / F8 / F10.", GREEN)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"PoE Roller {APP_VERSION}")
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
        self.hk = {}
        for k, dflt in HK_DEFAULT.items():
            val = str(self.vars["key_" + k].get() or "").strip().lower()
            self.hk[k] = val if val and val not in self.hk.values() and val not in HK_MODS else dflt
            if self.hk[k] in [v for kk, v in self.hk.items() if kk != k]:
                self.hk[k] = dflt
            self.vars["key_" + k].set(self.hk[k])
            HK_DISPLAY[k] = hk_show(self.hk[k])
        self.hk_capture = None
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
        elif self.whats_new_seen != WHATS_NEW_ID:
            self.after(900, self.show_whats_new)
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
        self.horti_state = data.pop("horti_state", {})
        if not isinstance(self.horti_state, dict):
            self.horti_state = {}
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
        self.whats_new_seen = str(data.pop("whats_new_seen", "") or "")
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
            data["horti_state"] = getattr(self, "horti_state", {})
            data["builder_custom_mods"] = self.custom_mods
            data["builder_imported"] = self.imported_affixes
            data["regex_preset_selected"] = self.preset_var.get()
            data["whats_new_seen"] = self.whats_new_seen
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
        ttk.Label(head, text="PoE Roller", style="Head.TLabel").pack(anchor="w")
        tk.Label(head, text=f"v{APP_VERSION}", bg=BG, fg=MUTED, font=("Segoe UI", 9)
                 ).place(relx=1.0, y=2, anchor="ne")
        ttk.Label(head, text="Rolls a rare map with chaos orbs until it matches your regex.  "
                             + hk_help("start", "stop") + "   |   mouse to screen corner = abort",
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
        self._pos_row(f1, 3, "First slot|use only for whole inventory", "inv_x1", "inv_y1")
        self._pos_row(f1, 4, "Last slot|use only for whole inventory", "inv_x2", "inv_y2")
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
        self._spin_row(f2, 4, "Max chaos per map", "per_map", 1, 1000, 5)
        ttk.Label(f2, style="Muted.TLabel", wraplength=270, justify="left",
                  text="Delays, start countdown, always-on-top and the debug log are in the Settings tab."
                  ).grid(row=5, column=0, columnspan=5, sticky="w", pady=(8, 0))

        # controls
        ctl = tk.Frame(left, bg=BG)
        ctl.pack(fill="x")
        self.start_btn = ttk.Button(ctl, text=hk_text("start"), style="Start.TButton", command=self.start)
        self.start_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(self.start_btn, 'Starts the run. Click into the game window during the countdown. Hotkey: the Start key (Settings tab).')
        self.pause_btn = ttk.Button(ctl, text=hk_text("pause"), style="Pause.TButton",
                                    command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(side="left", fill="x", expand=True, padx=(0, 5))
        Tooltip(self.pause_btn, 'Pauses and resumes the run without losing your place. Hotkey: the Pause key (Settings tab).')
        self.stop_btn = ttk.Button(ctl, text=hk_text("stop"), style="Stop.TButton",
                                   command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", fill="x", expand=True)
        Tooltip(self.stop_btn, 'Stops the run. Hotkey: the Stop key (Settings tab). Moving the mouse to a screen corner also aborts.')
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
        self.horti = HortiTab(self.tabs, self)
        self.tabs.add(self.horti, text="  Horticrafting  ")
        self.essence = EssenceTab(self.tabs, self)
        self.tabs.add(self.essence, text="  Essence crafting  ")
        self.settings = SettingsTab(self.tabs, self)
        self.tabs.add(self.settings, text="  Settings  ")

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
        label, _, note = label.partition("|")
        if note:
            lf = ttk.Frame(parent, style="Card.TFrame")
            lf.grid(row=row, column=0, sticky="w", pady=3)
            ttk.Label(lf, text=label).pack(anchor="w")
            ttk.Label(lf, text=f"({note})", style="Muted.TLabel", font=("Segoe UI", 8)).pack(anchor="w")
        else:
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
            "Welcome to the PoE Roller",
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
            f"6. Press Start ({HK_DISPLAY['start']}). {HK_DISPLAY['pause']} pauses, {HK_DISPLAY['stop']} stops, and moving the mouse into a screen "
            "corner aborts. (Change the keys on the Settings tab.)\n\n"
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
        name = hk_of_key(key)
        cap = getattr(self, "hk_capture", None)
        if cap:
            self.hk_capture = None
            if name == "esc":
                self.q.put(("hk_set", cap, None))
            elif name:
                self.q.put(("hk_set", cap, name))
            return
        if name is None:
            return
        hk = self.hk
        if name == hk["stop"]:
            self.stop_event.set()
        elif name == hk["start"]:
            self.q.put(("hotkey_start",))
        elif name == hk["pause"]:
            self.q.put(("hotkey_pause",))   # handled on the UI thread in _poll

    def hk_refresh(self, old):
        """Apply the key names in self.hk to the text of every button and label."""
        new = {k: hk_show(v) for k, v in self.hk.items()}
        HK_DISPLAY.update(new)
        pairs = []
        for k in ("start", "stop", "pause"):
            o = old.get(k)
            if o and o != new[k]:
                pairs += [(f"{o} = {k}", f"{new[k]} = {k}"), (f"Start ({o})", f"Start ({new[k]})"),
                          (f"Stop ({o})", f"Stop ({new[k]})"), (f"Pause ({o})", f"Pause ({new[k]})"),
                          (f"Resume ({o})", f"Resume ({new[k]})")] if k == "pause" else \
                         [(f"{o} = {k}", f"{new[k]} = {k}"), (f"{k.title()} ({o})", f"{k.title()} ({new[k]})")]
        if not pairs:
            return

        def walk(w):
            try:
                t = str(w.cget("text"))
            except Exception:
                t = ""
            if t:
                nt = t
                for a, b in pairs:
                    nt = nt.replace(a, b)
                if nt != t:
                    try:
                        w.config(text=nt)
                    except Exception:
                        pass
            for c in w.winfo_children():
                walk(c)
        walk(self)

    def hk_set(self, action, name):
        """Called on the UI thread when a key was captured (name None = cancelled)."""
        old = {k: hk_show(v) for k, v in self.hk.items()}
        try:
            if name is None:
                self.settings.note("Cancelled.", MUTED)
            elif name in HK_MODS:
                self.settings.note("Pick a normal key, not Shift, Ctrl or Alt on its own.", RED)
            else:
                other = [k for k, v in self.hk.items() if v == name and k != action]
                if other:
                    self.settings.note(f"{hk_show(name)} is already the {other[0].title()} key. "
                                       f"Pick another.", RED)
                else:
                    self.hk[action] = name
                    self.vars["key_" + action].set(name)
                    self.hk_refresh(old)
                    self.settings.note(f"{action.title()} key is now {hk_show(name)}.", GREEN)
        finally:
            self.settings.refresh()

    def any_busy(self):
        return bool((self.worker and self.worker.is_alive()) or self.craft.busy()
                    or self.horti.busy() or self.essence.busy())

    def _active_runner(self):
        try:
            i = self.tabs.index(self.tabs.select())
        except Exception:
            i = 0
        return (self, self.craft, self.horti, self.essence)[i] if 0 <= i < 4 else self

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
            self.pause_btn.config(text=hk_text("pause"))
        else:
            self.pause_event.set()
            self.pause_btn.config(text=hk_text("resume"))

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
        self._set_status("PAUSED", "#b48ef0", f"Paused at {where}. Press Resume ({HK_DISPLAY['pause']}) to continue.")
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
        if self.any_busy():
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
        self.pause_btn.config(state="normal", text=hk_text("pause"))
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
                                  f"Press Start or {HK_DISPLAY['start']} to run another batch.", ACCENT),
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
                elif kind == "horti":
                    self.horti.handle(msg[1:])
                elif kind == "essence":
                    self.essence.handle(msg[1:])
                elif kind == "hk_set":
                    self.hk_set(msg[1], msg[2])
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
                    self._active_runner().start()
                elif kind == "hotkey_pause":
                    self._active_runner().toggle_pause()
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
        self.pause_btn.config(state="disabled", text=hk_text("pause"))
        for cell in list(self.cells):
            self._outline_cell(cell, False)
        self.reset_btn.config(state="normal")

    def _close(self):
        self.stop_event.set()
        self._save_config(quiet=True)
        self.destroy()

    # ---------- what's new / settings export + import ----------
    def show_whats_new(self):
        win = tk.Toplevel(self)
        win.title("What's new")
        win.configure(bg=BG)
        fit_window(win, 640, 560, 460, 360)
        box = tk.Text(win, wrap="word", bg=FIELD, fg=TEXT, relief="flat", font=("Segoe UI", 10),
                      padx=14, pady=10, highlightthickness=0)
        box.pack(fill="both", expand=True, padx=12, pady=(12, 6))
        box.tag_configure("h", foreground=ACCENT, font=("Segoe UI Semibold", 11), spacing1=8, spacing3=2)
        for title, items in WHATS_NEW:
            box.insert("end", title + "\n", "h")
            for it in items:
                box.insert("end", "  \u2022 " + it + "\n")
        box.config(state="disabled")
        ttk.Button(win, text="Got it", command=win.destroy).pack(pady=(0, 12))
        self.whats_new_seen = WHATS_NEW_ID
        self._save_config(quiet=True)

    def _export_settings(self):
        self._save_config(quiet=True)
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".json",
                                            initialfile="PoERoller-settings.json",
                                            filetypes=[("Settings file", "*.json")])
        if not path:
            return
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            data.pop("whats_new_seen", None)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
            messagebox.showinfo("Export settings", f"Saved to {path}", parent=self)
        except Exception as e:
            messagebox.showerror("Export settings", f"Could not save: {e}", parent=self)

    def _import_settings(self):
        path = filedialog.askopenfilename(parent=self, filetypes=[("Settings file", "*.json")])
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                raise ValueError("not a settings file")
        except Exception as e:
            messagebox.showerror("Import settings", f"Could not read that file: {e}", parent=self)
            return
        if self.any_busy() or self.run_active:
            messagebox.showinfo("Import settings", "Stop the current run first.", parent=self)
            return
        pos = messagebox.askyesno(
            "Import settings",
            "Also import the screen positions (where the orbs and items are)?\n\n"
            "Choose No if this file came from another computer or screen size.", parent=self)
        n = self.apply_imported_settings(data, pos)
        messagebox.showinfo("Import settings", f"Imported {n} settings and presets.", parent=self)

    POS_KEY = re.compile(r"(_x|_y)\d*$")

    def apply_imported_settings(self, data, with_positions=False):
        """Applies a settings file: known options with the right type, plus presets. Returns a count."""
        n = 0
        for k, v in data.items():
            if k not in DEFAULTS or k not in self.vars:
                continue
            if not with_positions and self.POS_KEY.search(k):
                continue
            d = DEFAULTS[k]
            ok = isinstance(v, bool) if isinstance(d, bool) else (
                isinstance(v, (int, float)) and not isinstance(v, bool) if isinstance(d, (int, float))
                else isinstance(v, str))
            if not ok:
                continue
            try:
                self.vars[k].set(v)
                n += 1
            except Exception:
                pass
        rp = data.get("regex_presets")
        if isinstance(rp, list):
            have = {nm for nm, _ in self.presets}
            for it in rp:
                if isinstance(it, list) and len(it) == 2 and all(isinstance(x, str) for x in it) \
                        and it[0] not in have:
                    self.presets.append((it[0][:60], it[1][:2000]))
                    have.add(it[0])
                    n += 1
            self._refresh_presets()
        cp = data.get("craft_presets")
        if isinstance(cp, list):
            have = {p["name"] for p in self.craft_presets}
            for d in cp:
                p = CraftTab.clean_preset(d)
                if p and p["name"] not in have:
                    self.craft_presets.append(p)
                    have.add(p["name"])
                    n += 1
            try:
                self.craft._refresh_presets()
            except Exception:
                pass
        rx = data.get("regex")
        if isinstance(rx, str) and rx.strip():
            self.regex_text.delete("1.0", "end")
            self.regex_text.insert("1.0", rx[:4000])
            n += 1
        for key, attr, typ in (("builder_state", "builder_state", dict), ("craft_editor_state", "craft_state", dict), ("horti_state", "horti_state", dict),
                               ("builder_custom_mods", "custom_mods", list),
                               ("builder_imported", "imported_affixes", list)):
            if isinstance(data.get(key), typ):
                setattr(self, attr, data[key])
                n += 1
        self._save_config(quiet=True)
        return n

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
        _craft_cache["classes"] = data["classes"]
    return _craft_cache["by_class"], _craft_cache["ench"]


_craft_w = {}


def craft_weights():
    if not _craft_w:
        import base64
        import zlib
        _craft_w.update(json.loads(zlib.decompress(base64.b64decode("".join(_CRAFT_W_B64)))))
    return _craft_w


_craft_data_ok = {}


def craft_class_has_data(ci):
    """True when the weight sheet covers this item type well enough that a 0 weight really means the
    stat cannot roll (jewels, flasks and abyss jewels are only partly covered, so a 0 there means
    'unknown')."""
    ci = int(ci)
    if ci not in _craft_data_ok:
        by, _ = craft_data()
        name = _craft_cache["classes"][ci]
        rows = [r for r in by.get(name, []) if r[2] not in ("Essence", "Veiled", "Delve (Fossil)")]
        if name in CRAFT_CLUSTERS or not rows:
            _craft_data_ok[ci] = True
        else:
            alive = sum(1 for r in rows if (_craft_odds_raw(r, 100, "") or (1, 0))[0] > 0)
            _craft_data_ok[ci] = alive / len(rows) >= 0.8
    return _craft_data_ok[ci]


def craft_odds(r, ilvl, sub=""):
    """Spawn weight and estimated Alteration chance for one editor row; None when the data has nothing
    reliable for it (a 0 on an item type the sheet only partly covers is shown as unknown)."""
    o = _craft_odds_raw(r, ilvl, sub)
    if o is not None and o[0] == 0 and not craft_class_has_data(r[0]):
        return None
    return o


def _craft_odds_raw(r, ilvl, sub=""):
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


def craft_calc(rows, states, ntiers, mode, ilvl, sub=""):
    """How many Alterations (and Augmentations) it takes to hit the stats picked in the editor.

    rows/states are the editor's rows and the want/avoid choices. Returns a dict, or a dict with an
    "error" text when there is nothing to work out. The model: an Alteration gives 1 or 2 mods with
    equal chance; the first is drawn from every mod, the second from the opposite side (prefix vs
    suffix). Smart augment adds one mod from the open side when that could finish the item."""
    w = craft_weights()
    want = [r for r in rows if states.get(craft_row_key(r)) == "want"]
    avoid = [r for r in rows if states.get(craft_row_key(r)) == "avoid"]
    if not want:
        return {"error": "Pick at least one stat to Want and the odds appear here."}
    ci = str(want[0][0])
    if ci not in w["t"]:
        return {"error": "No game data for this item type, so no odds."}
    if mode == "all":
        sides = [r[3] for r in want]
        if len(want) > 2 or sides.count("P") > 1 or sides.count("S") > 1:
            return {"error": "AND needs every stat on the item at once, and a magic item holds only one "
                             "prefix and one suffix. Use at most one prefix and one suffix, or switch to OR."}

    def ent_of(r):
        names = [t[2] for t in (r[6], r[7] if len(r) > 7 else None) if t]
        return w["r"].get(f"{r[0]}|{r[2]}|{r[3]}|{r[4]}|{names[0] if names else ''}")

    def at(lst):
        return sum(wt for lvl, wt in lst if lvl <= ilvl)

    allv = list(w["t"][ci])
    picks = [sub] if sub in allv else allv
    results = []
    for vn in picks:
        tot = w["t"][ci][vn]
        # atoms: (side, weight, kind, id) with kind "W" wanted, "A" avoided, "R" everything else
        atoms, used = [], {"P": 0, "S": 0}
        eks = set()
        ok = True
        for kind, group in (("W", want), ("A", avoid)):
            for i, r in enumerate(group):
                ent = ent_of(r)
                if ent is None or vn not in ent:
                    if kind == "W":
                        ok = False         # a wanted stat that cannot roll here: this base never hits
                    continue
                ek, tiers = ent[vn]
                eks.add(ek)
                top = craft_tier_pick(sorted(tiers, key=lambda t: -t[0]), tier_for(ntiers, r))
                sel = sum(wt for lvl, wt in top if lvl <= ilvl)
                allw = at(tiers)
                used[r[3]] += allw
                if sel > 0:
                    atoms.append((r[3], sel, kind, i))
                elif kind == "W":
                    ok = False
        if not ok or not any(a[2] == "W" for a in atoms):
            results.append((0.0, 0.0, 0.0))
            continue
        tp = at(tot.get("", {}).get("P", [])) + sum(at(tot[e]["P"]) for e in eks if e and e in tot)
        ts = at(tot.get("", {}).get("S", [])) + sum(at(tot[e]["S"]) for e in eks if e and e in tot)
        T = tp + ts
        side_tot = {"P": tp, "S": ts}
        # weight of everything that is not one of the listed rows, per side (incl. their other tiers)
        for sd in ("P", "S"):
            atoms.append((sd, max(side_tot[sd] - sum(a[1] for a in atoms if a[0] == sd), 0), "R", -1))
        wid = [a for a in atoms if a[2] == "W"]
        need = {a[3] for a in wid}
        n_need = len(want)
        # in "all" mode every wanted row must be present; each must also have a qualifying atom
        if mode == "all" and len({a[3] for a in wid}) < n_need:
            results.append((0.0, 0.0, 0.0))
            continue

        def success(items):
            if any(a[2] == "A" for a in items):
                return False
            got = {a[3] for a in items if a[2] == "W"}
            return bool(got) if mode != "all" else got >= need

        def opp(side):
            return side_tot["S" if side == "P" else "P"]

        q = qs = u = 0.0
        for a in atoms:
            if a[1] <= 0 or T <= 0:
                continue
            p1 = 0.5 * a[1] / T
            if success([a]):
                q += p1
                qs += p1
            elif a[2] != "A":
                # smart augment: only when the open side can still finish the item
                open_side = "S" if a[0] == "P" else "P"
                wants_open = {b[3] for b in wid if b[0] == open_side}
                if mode == "all":
                    left = need - ({a[3]} if a[2] == "W" else set())
                    trig = len(left) == 1 and bool(left & wants_open)
                else:
                    trig = bool(wants_open)
                if trig and opp(a[0]) > 0:
                    pa = sum(b[1] / opp(a[0]) * (1 if success([a, b]) else 0)
                             for b in atoms if b[0] == open_side and b[1] > 0)
                    qs += p1 * pa
                    u += p1
            if opp(a[0]) <= 0:
                continue
            for b in atoms:
                if b[0] == a[0] or b[1] <= 0:
                    continue
                p2 = 0.5 * (a[1] / T) * (b[1] / opp(a[0]))
                if success([a, b]):
                    q += p2
                    qs += p2
        results.append((q, qs, u))
    n = len(results)
    q = sum(r[0] for r in results) / n
    qs = sum(r[1] for r in results) / n
    u = sum(r[2] for r in results) / n
    out = {"q": q, "qs": qs, "u": u, "variants": n, "avg": n > 1}
    if q > 0:
        out["alts"] = 1 / q
        out["alts90"] = math.log(0.1) / math.log(1 - q) if q < 1 else 1
    if qs > 0:
        out["s_alts"] = 1 / qs
        out["s_augs"] = u / qs
        out["s_alts90"] = math.log(0.1) / math.log(1 - qs) if qs < 1 else 1
    if q <= 0 and qs <= 0:
        out["error"] = ("This item type or base cannot roll that combination at item level "
                        f"{ilvl}. Try a higher item level, T1 + T2, or another base type.")
    return out


def craft_finish(rows, states, fin, ntiers, ilvl, sub=""):
    """Chance that Regal (then Exalt) lands the stat(s) you marked as Regal/Exalt stats, once the
    item already holds the Alteration targets (states). Returns None without data, else a dict
    with p_regal (Regal alone finishes it), p_re (Regal, then Exalt if needed) and the chance
    that the Exalt was needed. A random Regal/Exalt mod is drawn from every mod of the item type
    except the groups already on the item."""
    w = craft_weights()
    alt = [r for r in rows if states.get(craft_row_key(r)) == "want"]
    if not fin:
        return None
    ci = str(fin[0][0])
    if ci not in w["t"]:
        return None

    def ent_of(r):
        names = [t[2] for t in (r[6], r[7] if len(r) > 7 else None) if t]
        return w["r"].get(f"{r[0]}|{r[2]}|{r[3]}|{r[4]}|{names[0] if names else ''}")

    at = lambda lst: sum(wt for lvl, wt in lst if lvl <= ilvl)
    allv = list(w["t"][ci])
    picks = [sub] if sub in allv else allv
    res = []
    for vn in picks:
        tot = w["t"][ci][vn]
        eks, excl, fs, ok = set(), 0.0, [], True
        for r in alt + fin:
            ent = ent_of(r)
            if ent is None or vn not in ent:
                if r in fin:
                    ok = False
                continue
            ek, tiers = ent[vn]
            eks.add(ek)
            if r in fin:
                top = craft_tier_pick(sorted(tiers, key=lambda t: -t[0]), tier_for(ntiers, r))
                fs.append((sum(wt for lvl, wt in top if lvl <= ilvl), at(tiers)))
            else:
                excl += at(tiers)
        if not ok or not fs or any(f[0] <= 0 for f in fs):
            res.append((0.0, 0.0, 1.0))
            continue
        T = (at(tot.get("", {}).get("P", [])) + at(tot.get("", {}).get("S", []))
             + sum(at(tot[e]["P"]) + at(tot[e]["S"]) for e in eks if e and e in tot))
        pool = T - excl
        if pool <= 0:
            res.append((0.0, 0.0, 1.0))
            continue
        if len(fs) == 1:
            p = fs[0][0] / pool
            res.append((p, 1 - (1 - p) ** 2, 1 - p))
        elif len(fs) == 2:
            (a, aw), (b, bw) = fs
            pe = a / pool * (b / max(pool - aw, 1e-9)) + b / pool * (a / max(pool - bw, 1e-9))
            res.append((0.0, pe, 1.0))
        else:
            res.append((0.0, 0.0, 1.0))            # more than two cannot land from one Regal + one Exalt
    n = len(res)
    return {"p_regal": sum(r[0] for r in res) / n, "p_re": sum(r[1] for r in res) / n,
            "exalt_used": sum(r[2] for r in res) / n, "n_fin": len(fin)}


def craft_min_ilvl(want, ntiers, mode, sub=""):
    """(lowest item level that can roll the chosen tiers, item level of the very best tier), using
    the item levels shown in the list. OR: the easiest wanted stat. AND: every wanted stat has to
    be able to roll."""
    lows, tops = [], []
    for r in want:
        ts = craft_ts(r, ntiers)
        lv = [t[1] for t in ts if len(t) > 1 and isinstance(t[1], (int, float))]
        if lv:
            lows.append(min(lv))
            tops.append(max(lv))
    if not lows:
        return None
    return (max(lows), max(tops)) if mode == "all" else (min(lows), min(tops))


def craft_example_item(cls, enchant, ilvl, want, mode, ntiers):
    """A small made-up item showing roughly what a hit looks like (affix names and stat lines)."""
    pre = [r for r in want if r[3] == "P"]
    suf = [r for r in want if r[3] == "S"]
    chosen = ([pre[0]] if pre else []) + ([suf[0]] if suf else []) if mode == "all" else want[:1]
    names, lines = [], []
    for r in chosen:
        t = craft_ts(r, ntiers)[0]
        names.append((r[3], craft_term_of(t)))
        lines.append(t[0].split(" / ")[0])
    special = {"Staves": "Staff", "Warstaves": "Warstaff", "Boots": "Boots", "Gloves": "Gloves"}
    base = special.get(cls, cls[:-1] if cls.endswith("s") else cls)
    p = next((n for sd, n in names if sd == "P"), "")
    sx = next((n for sd, n in names if sd == "S"), "")
    title = " ".join(x for x in (p, base, sx) if x)
    head = ["Rarity: Magic", title, "--------", f"Item Level: {ilvl}"]
    if enchant:
        head.append(f"Enchant: {enchant}")
    return "\n".join(head + ["--------"] + lines)


_STAT_NOTE = re.compile(r"\s*\((?:implicit|crafted|fractured|enchant|augmented|unscalable value)\)\s*$", re.I)


def craft_norm_stat(line):
    """A stat line with its numbers and ranges replaced by #, so an item's roll compares with a list row.
    Handles 85(80-89) (Ctrl+Alt+C) and (80-89) (the list) alike."""
    t = _STAT_NOTE.sub("", str(line)).lower().strip()
    rng = r"\(\s*-?[\d.]+\s*[-\u2013]\s*-?[\d.]+\s*\)"
    t = re.sub(r"-?\d+(?:\.\d+)?\s*" + rng, "#", t)
    t = re.sub(rng, "#", t)
    t = re.sub(r"-?\d+(?:\.\d+)?", "#", t)
    return re.sub(r"\s+", " ", t)


def _craft_sigs(r):
    return [tuple(craft_norm_stat(p) for p in t[0].split(" / ")) for t in craft_all(r)]


def craft_match_item(text, by_class, ench, cur_cls, cur_ench=""):
    """Finds the list rows that a copied item's modifiers correspond to (Ctrl+C or Ctrl+Alt+C text).
    Returns {"cls", "enchant", "rows", "mods"}."""
    lines = [l.rstrip() for l in str(text or "").splitlines()]
    low = (text or "").lower()
    cls = cur_cls
    m = re.search(r"^Item Class:\s*(.+)$", text or "", re.M)
    want_cls = m.group(1).strip().lower() if m else ""
    cm = re.search(r"\b(large|medium|small) cluster jewel", low)
    if cm:
        cls = f"{cm.group(1).title()} Cluster Jewels"
    elif want_cls:
        for c in by_class:
            if c.lower() == want_cls or c.lower().rstrip("s") == want_cls.rstrip("s"):
                cls = c
                break
    if cls not in by_class:
        cls = cur_cls
    mods = []                         # (side, name or None, [stat lines]) from Ctrl+Alt+C headers
    hdr = re.compile(r'^\{\s*(?:[\w ]*?)(Prefix|Suffix) Modifier(?: "([^"]+)")?')
    cur = None
    for l in lines:
        t = l.strip()
        if t.startswith("{"):
            h = hdr.match(t)
            cur = (h.group(1)[0], h.group(2), []) if h else None
            if cur:
                mods.append(cur)
        elif t.startswith("--------"):
            cur = None
        elif cur is not None and t and not (t.startswith("(") and t.endswith(")")):
            cur[2].append(t)
    plain = {craft_norm_stat(l) for l in lines if l.strip() and not l.strip().startswith(("{", "-"))}
    regular_first = lambda rs: sorted(rs, key=lambda r: r[2] != "Regular")

    def evaluate(c, en):
        rows = [r for r in by_class.get(c, []) if (c not in CRAFT_CLUSTERS or not en or r[1] == en)]
        out = []
        if mods:
            for sd, nm, ls in mods:
                cands = [r for r in rows if not sd or sd == r[3]]
                if nm:
                    cands = [r for r in cands if any(nm.lower() == (t[2] or "").lower() for t in craft_all(r))]
                sig = tuple(craft_norm_stat(x) for x in ls)
                narrow = [r for r in cands if sig in _craft_sigs(r)] if ls else []
                pick = narrow or (cands if nm else [])
                if pick:
                    out.append(regular_first(pick)[0])
        else:
            seen = {}
            for r in rows:
                for sg in _craft_sigs(r):
                    if sg and all(p in plain for p in sg):
                        k = (r[3], sg)
                        if k not in seen or (r[2] == "Regular" and seen[k][2] != "Regular"):
                            seen[k] = r
                        break
            out = list(seen.values())
        return list({craft_row_key(r): r for r in out}.values())
    en_use = cur_ench
    found = evaluate(cls, en_use)
    if cls in CRAFT_CLUSTERS:                  # the jewel's enchant decides which notables exist
        top = len(found)
        for en in (ench.get(cls) or {}):
            f2 = evaluate(cls, en)
            if len(f2) > top:
                top, found, en_use = len(f2), f2, en
    return {"cls": cls, "enchant": en_use if cls in CRAFT_CLUSTERS else "", "rows": found,
            "mods": len(mods)}


def craft_all(r):
    """Every tier present on the row (a few rows, mostly essence mods, have no T1)."""
    return [t for t in r[6:10] if t]


def tier_for(spec, r):
    """The tier spec for one stat row. spec may be a plain count / set of tiers, or a dict holding a
    default under "*" plus per-stat overrides keyed by row key."""
    if isinstance(spec, dict):
        return spec.get(craft_row_key(r), spec["*"])
    return spec


def craft_tier_pick(seq, spec):
    """Choose entries of a best-first list by tier spec: a count N (T1..TN) or a set of tier numbers."""
    if isinstance(spec, int):
        return list(seq[:spec])
    return [seq[i - 1] for i in sorted(spec) if 0 < i <= len(seq)]


def craft_ts(r, tiers):
    """The tiers a regex should cover: a count (T1 only, T1 + T2) or a set of tier numbers (cluster
    jewels). A row that lacks the tiers asked for still counts, using the best one it has."""
    tiers = tier_for(tiers, r)
    ts = [t for t in craft_tier_pick(list(r[6:10]) + [None] * (10 - len(r[6:10])), tiers) if t]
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


def craft_regex(rows_all, states, tiers=2, mode="any", short=True, enchants=None, in_enchant=False,
                sides_out=None):
    """Build the regex text. states maps row key -> 'want' / 'avoid'. Returns (regex, shared)."""
    pool = {}
    for r in rows_all:
        for t in craft_all(r):
            if craft_term_of(t):
                n = craft_term_of(t).lower()
                pool[n] = pool.get(n, 0) + 1
    names = list(pool)
    for r in rows_all:                      # a copied item also shows each mod's header name
        for t in craft_all(r):
            if len(t) > 2 and t[2] and t[2].lower() not in pool:
                names.append(t[2].lower())
    names = list(dict.fromkeys(names))
    texts = set()
    for r in rows_all:
        for t in craft_all(r):
            texts.add(t[0].lower())
    for v in (enchants or {}).values():
        texts.add(v.lower())
    want, avoid, shared = [], [], []      # one list of name pieces per stat (its tiers)
    want_sides = []                        # P or S for each entry of want
    by_key = {craft_row_key(r): r for r in rows_all}
    for k, st in states.items():
        r = by_key.get(k)
        if not r:
            continue
        bits = []
        for t in craft_ts(r, tiers):
            if not craft_term_of(t):
                continue
            n = craft_term_of(t).lower()
            if pool.get(n, 0) > 1 and not in_enchant:
                shared.append(craft_term_of(t))
            own = t[0].lower()
            others = names + [x for x in texts if x != own]
            bit = craft_shortest(n, others) if short else n
            esc = _craft_rx_escape(bit)
            if (bit == n and not re.search(r"Added Passive Skill is (.+)$", t[0])
                    and any(o != n and n in o for o in others)):
                # The whole name also sits inside another name or stat line, so pin it to its own line.
                esc = "^" + esc + "$"
            bits.append(esc)
        if bits:
            (want if st == "want" else avoid).append(list(dict.fromkeys(bits)))
            if st == "want":
                want_sides.append(r[3])

    def uniq(a):
        return list(dict.fromkeys(a))
    flat = lambda groups: uniq([b for g in groups for b in g])

    def q(body, neg=False):
        """A quoted term; (?m) lets ^ and $ pin a name to its own line."""
        return '"' + ("!" if neg else "") + ("(?m)" if "^" in body or "$" in body else "") + body + '"'
    out = []
    if want:
        # OR: one term holding every tier of every stat. AND: one term per stat, so the item
        # needs each stat (at any of its chosen tiers), not every tier of the same stat.
        out.append(q("|".join(flat(want))) if mode == "any"
                   else " ".join(q(x) for x in uniq(["|".join(g) for g in want])))
        if sides_out is not None and mode != "any":
            seen = {}
            for g, sd in zip(want, want_sides):
                seen.setdefault("|".join(g), sd)
            sides_out.extend(seen.values())
    if avoid:
        out.append(q("|".join(flat(avoid)), True))
    return " ".join(out), uniq(shared)


class CraftOddsWindow(tk.Toplevel):
    """Small window beside the Item regex editor: an example item for the stats you picked and how
    many Alterations / Augmentations it should take to roll one."""

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.title("Crafting odds")
        self.configure(bg=BG)
        self.resizable(True, True)
        try:
            self.attributes("-topmost", bool(editor.app.vars["on_top"].get()))
        except Exception:
            pass
        self.minsize(330, 420)
        root = tk.Frame(self, bg=BG)
        root.pack(fill="both", expand=True, padx=12, pady=12)
        root.columnconfigure(0, weight=1)
        c1, f1 = builder_card(root, "EXAMPLE ITEM")
        c1.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        f1.columnconfigure(0, weight=1)
        self.ctx = ttk.Label(f1, text="", style="Muted.TLabel", wraplength=300, justify="left")
        self.ctx.grid(row=1, column=0, sticky="w", pady=(0, 6))
        self.item = tk.Text(f1, height=8, width=34, wrap="word", bg=FIELD, fg=TEXT, relief="flat",
                            font=("Consolas", 10), padx=8, pady=6, highlightthickness=1,
                            highlightbackground=BORDER, state="disabled")
        self.item.grid(row=2, column=0, sticky="ew")
        self.item.tag_configure("blue", foreground=BLUE)
        self.item.tag_configure("muted", foreground=MUTED)
        self.minl = tk.Label(f1, text="", bg=CARD, fg=GREEN, font=("Segoe UI Semibold", 10),
                             anchor="w", justify="left", wraplength=300)
        self.minl.grid(row=3, column=0, sticky="w", pady=(8, 0))
        c2, f2 = builder_card(root, "HOW MANY ORBS")
        c2.grid(row=1, column=0, sticky="nsew")
        root.rowconfigure(1, weight=1)
        f2.columnconfigure(0, weight=1)
        self.big = tk.Label(f2, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 17),
                            anchor="w", justify="left", wraplength=300)
        self.big.grid(row=1, column=0, sticky="w")
        self.sub = ttk.Label(f2, text="", style="Muted.TLabel", wraplength=300, justify="left")
        self.sub.grid(row=2, column=0, sticky="w", pady=(0, 10))
        self.big2 = tk.Label(f2, text="", bg=CARD, fg=GREEN, font=("Segoe UI Semibold", 12),
                             anchor="w", justify="left", wraplength=300)
        self.big2.grid(row=3, column=0, sticky="w")
        self.sub2 = ttk.Label(f2, text="", style="Muted.TLabel", wraplength=300, justify="left")
        self.sub2.grid(row=4, column=0, sticky="w", pady=(0, 10))
        prices = ttk.Frame(f2, style="Card.TFrame")
        prices.grid(row=5, column=0, sticky="ew", pady=(0, 6))
        v = editor.app.vars
        ttk.Label(prices, text="Your prices:", style="Muted.TLabel").grid(
            row=0, column=0, sticky="w")
        mrow = ttk.Frame(prices, style="Card.TFrame")
        mrow.grid(row=0, column=1, columnspan=3, sticky="w")
        tipped(mrow, ttk.Radiobutton, "Type how many Alterations / Augments you get for 1 Chaos Orb, "
               "like the in-game Currency Exchange shows (for example 5 : 1).",
               text="orbs per chaos", value="per", variable=v["c_price_mode"]).pack(side="left")
        tipped(mrow, ttk.Radiobutton, "Type what ONE orb costs, in chaos (for example 0.2).",
               text="chaos each", value="each", variable=v["c_price_mode"]).pack(side="left", padx=(8, 0))
        ttk.Label(prices, text="Alteration").grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(prices, textvariable=v["c_price_alt"], width=7).grid(row=1, column=1, padx=(6, 14))
        ttk.Label(prices, text="Augment").grid(row=1, column=2, sticky="w")
        ttk.Entry(prices, textvariable=v["c_price_aug"], width=7).grid(row=1, column=3, padx=(6, 0))
        ttk.Label(prices, text="Regal").grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(prices, textvariable=v["c_price_regal"], width=7).grid(row=2, column=1, padx=(6, 14))
        ttk.Label(prices, text="Exalt").grid(row=2, column=2, sticky="w")
        ttk.Entry(prices, textvariable=v["c_price_exalt"], width=7).grid(row=2, column=3, padx=(6, 0))
        ttk.Label(prices, text="Scour").grid(row=3, column=0, sticky="w", pady=2)
        ttk.Entry(prices, textvariable=v["c_price_scour"], width=7).grid(row=3, column=1, padx=(6, 14))
        ttk.Label(prices, text="Transmute").grid(row=3, column=2, sticky="w")
        ttk.Entry(prices, textvariable=v["c_price_trans"], width=7).grid(row=3, column=3, padx=(6, 0))
        frow = ttk.Frame(prices, style="Card.TFrame")
        frow.grid(row=4, column=0, columnspan=4, sticky="w", pady=(6, 0))
        self.fetch_btn = tipped(
            frow, ttk.Button,
            "Fills in today's prices (in chaos each) from poe.ninja for the league named here; leave the "
            "league blank for the current challenge league. It only asks when you press the button, and "
            "reuses the answer for 15 minutes. Needs internet.",
            text="Fetch prices", command=self._fetch_prices)
        self.fetch_btn.pack(side="left")
        ttk.Label(frow, text="League").pack(side="left", padx=(10, 4))
        ttk.Entry(frow, textvariable=v["c_price_league"], width=14).pack(side="left")
        self.fetch_msg = ttk.Label(prices, text="", style="Muted.TLabel", wraplength=300, justify="left")
        self.fetch_msg.grid(row=5, column=0, columnspan=4, sticky="w")
        for k in ("c_price_alt", "c_price_aug", "c_price_mode", "c_price_regal", "c_price_exalt",
                  "c_price_scour", "c_price_trans"):
            v[k].trace_add("write", lambda *a: self._price_changed())
        self.cost = tk.Label(f2, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10),
                             anchor="w", justify="left", wraplength=300)
        self.cost.grid(row=6, column=0, sticky="w", pady=(0, 8))
        self.note = ttk.Label(f2, text="", style="Muted.TLabel", wraplength=300, justify="left")
        self.note.grid(row=7, column=0, sticky="w")
        self.fc_card, ff = builder_card(root, "FULL CRAFT (REGAL + EXALT)")
        self.fc_card.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        ff.columnconfigure(0, weight=1)
        self.fbig = tk.Label(ff, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 13),
                             anchor="w", justify="left", wraplength=300)
        self.fbig.grid(row=1, column=0, sticky="w")
        self.fsub = ttk.Label(ff, text="", style="Muted.TLabel", wraplength=300, justify="left")
        self.fsub.grid(row=2, column=0, sticky="w", pady=(0, 6))
        self.fcost = tk.Label(ff, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 10),
                              anchor="w", justify="left", wraplength=300)
        self.fcost.grid(row=3, column=0, sticky="w")
        self.fc_card.grid_remove()
        self.protocol("WM_DELETE_WINDOW", self.withdraw)
        self.after(120, self.place_beside)
        self.update_view()

    def place_beside(self):
        try:
            ed = self.editor
            ed.update_idletasks()
            self.update_idletasks()
            w, h = max(self.winfo_reqwidth(), 340), max(self.winfo_reqheight(), 440)
            x = ed.winfo_rootx() + ed.winfo_width() + 8
            y = ed.winfo_rooty()
            sw = self.winfo_screenwidth()
            if x + w > sw - 8:
                x = max(8, sw - w - 8)
            self.geometry(f"{w}x{h}+{x}+{y}")
        except Exception:
            pass

    @staticmethod
    def one_in(x):
        if x < 10:
            return f"{x:.1f}"
        return f"{x:,.0f}"

    def _price_changed(self):
        job = getattr(self, "_pjob", None)
        if job:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._pjob = self.after(300, self.update_view)

    def _price(self, key):
        """Chaos cost of ONE orb, from what was typed (orbs per chaos, or chaos each)."""
        return price_chaos(self.editor.app.vars, key)

    def _fetch_prices(self):
        if getattr(self, "_fetching", False):
            return
        self._fetching = True
        self.fetch_btn.w.config(state="disabled")
        self.fetch_msg.config(text="Fetching...", foreground=MUTED)
        league = str(self.editor.app.vars["c_price_league"].get()).strip()
        box = {}

        def work():
            try:
                box["ok"] = fetch_prices(league)
            except Exception as e:
                box["err"] = e
        threading.Thread(target=work, daemon=True).start()
        self.after(200, lambda: self._fetch_done(box))

    def _fetch_done(self, box):
        if not box:
            try:
                if self.winfo_exists():
                    self.after(250, lambda: self._fetch_done(box))
            except Exception:
                pass
            return
        self._fetching = False
        try:
            self.fetch_btn.w.config(state="normal")
        except Exception:
            pass
        if "err" in box:
            self.fetch_msg.config(text=f"Could not fetch prices: {box['err']}. Type them by hand instead.",
                                  foreground=RED)
            return
        lg, prices = box["ok"]
        v = self.editor.app.vars
        v["c_price_mode"].set("each")
        for k, val in prices.items():
            v[f"c_price_{k}"].set(f"{val:.4g}")
        self.fetch_msg.config(text=f"Prices for {lg} filled in (chaos each).", foreground=GREEN)

    def _full_craft(self, res, alt_states, fin, ntiers, ilvl, sub):
        ed = self.editor
        self.fc_card.grid()
        fr = craft_finish(ed._rows(), alt_states, fin, ntiers, ilvl, sub)
        if fr is None or fr["p_re"] <= 0:
            self.fbig.config(text="Cannot land it", fg=RED)
            self.fsub.config(text="Regal and Exalt cannot add the marked stat(s) at this item level, or "
                                  "there are more than two of them (one Regal + one Exalt adds two mods).")
            self.fcost.config(text="")
            return
        a = res.get("s_alts", res.get("alts"))
        g = res.get("s_augs", 0.0)
        if a is None:
            self.fbig.config(text="-", fg=MUTED)
            self.fsub.config(text="Fix the Alteration stats above first.")
            self.fcost.config(text="")
            return
        n_fin = fr["n_fin"]
        cycles = 1 / fr["p_re"]
        ex = fr["exalt_used"]
        per = {"alt": a, "aug": g, "regal": 1.0, "exalt": ex, "scour": 1.0, "trans": 1.0}
        tot = {k: v * cycles for k, v in per.items()}
        tot["scour"] = tot["trans"] = max(cycles - 1, 0)
        self.fbig.config(text=f"1 in {self.one_in(cycles)} tries", fg=ACCENT)
        self.fsub.config(text=f"Chance Regal alone lands it: {fr['p_regal'] * 100:.1f}%. With the Exalt: "
                              f"{fr['p_re'] * 100:.1f}%. Per finished item: about {self.one_in(tot['alt'])} "
                              f"Alterations, {self.one_in(tot['aug'])} Augments, {self.one_in(tot['regal'])} "
                              f"Regals, {self.one_in(tot['exalt'])} Exalts, {self.one_in(tot['scour'])} "
                              f"Scours and {self.one_in(tot['trans'])} Transmutes.")
        pr = {k: self._price(f"c_price_{k}") for k in ("alt", "aug", "regal", "exalt", "scour", "trans")}
        missing = [n for n, k in (("Alteration", "alt"), ("Augment", "aug"), ("Regal", "regal"),
                                  ("Exalt", "exalt"), ("Scour", "scour"), ("Transmute", "trans"))
                   if pr[k] is None and tot[k] > 0.005]
        if missing:
            self.fcost.config(text="Type the price of " + ", ".join(missing) + " to see the cost.", fg=MUTED)
        else:
            cost = sum(tot[k] * pr[k] for k in tot)
            self.fcost.config(text=f"Expected cost for the whole item: about {cost:,.1f} chaos", fg=ACCENT)

    def _text(self, widget, text):
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.config(state="disabled")

    def update_view(self):
        ed = self.editor
        try:
            rows, states = ed._rows(), ed._states()
            ntiers, mode = ed._tier_map(), ed.mode.get()
            ilvl = int(ed.ilvl.get())
            sub = ed._cur_sub()
            fk = ed._fin_keys()
            alt_states = {k: v for k, v in states.items() if not (v == "want" and k in fk)}
            res = craft_calc(rows, alt_states, ntiers, mode, ilvl, sub)
            want = [r for r in rows if states.get(craft_row_key(r)) == "want"]
            fin = [r for r in want if craft_row_key(r) in fk]
            alt_want = [r for r in want if r not in fin]
        except Exception as e:
            self.big.config(text="")
            self.note.config(text=f"Could not work this out: {e}")
            return
        self.ctx.config(text=f"{ed.cls}" + (f" ({ed.enchant})" if ed.enchant else "") +
                             f"  |  item level {ilvl}  |  {'ALL' if mode == 'all' else 'ANY ONE'} of the wanted stats")
        if want:
            self._text(self.item, craft_example_item(ed.cls, ed.enchant, ilvl, want, mode if not fin else "all", ntiers))
        else:
            self._text(self.item, "Click stats in the list to Want them and an example item appears here.")
        for lab in (self.big, self.sub, self.big2, self.sub2, self.cost, self.minl):
            lab.config(text="")
        self.fc_card.grid_remove()
        mi = craft_min_ilvl(want, ntiers, mode if not fin else "all", sub) if want else None
        if mi:
            lo, top = mi
            txt = f"Minimum item level: {lo}"
            if top != lo:
                txt += f"   (the best tier needs {top})"
            self.minl.config(text=txt, fg=GREEN if ilvl >= lo else RED)
        if "error" in res and "alts" not in res and "s_alts" not in res:
            self.big.config(text="-", fg=MUTED)
            self.note.config(text=res["error"], foreground=RED if want else MUTED)
            return
        self.big.config(text=f"1 in {self.one_in(res['alts'])} Alterations", fg=ACCENT)
        self.sub.config(text=f"Half of all attempts finish within about {self.one_in(res['alts'] * 0.693)} "
                             f"Alterations, nine in ten within about {self.one_in(res['alts90'])}.")
        if "s_alts" in res:
            self.big2.config(text=f"With Smart augment: 1 in {self.one_in(res['s_alts'])} Alterations "
                                  f"+ about {self.one_in(res['s_augs'])} Augments")
            self.sub2.config(text=f"About {self.one_in(res['s_alts'] + res['s_augs'])} orbs in total per hit "
                                  f"(Alterations plus Augments).")
        pa, pg = self._price("c_price_alt"), self._price("c_price_aug")
        if pa is not None:
            if "s_alts" in res and pg is not None:
                avg = res["s_alts"] * pa + res["s_augs"] * pg
                safe = avg * res["s_alts90"] / res["s_alts"]
                self.cost.config(text=f"Expected cost with Smart augment: about {avg:,.1f} chaos "
                                      f"(budget {safe:,.1f} to be 90% sure)", fg=ACCENT)
            else:
                avg = res["alts"] * pa
                safe = res["alts90"] * pa
                self.cost.config(text=f"Expected cost with Alterations only: about {avg:,.1f} chaos "
                                      f"(budget {safe:,.1f} to be 90% sure)", fg=ACCENT)
        else:
            self.cost.config(text="Type your Alteration price above to see the cost in chaos (Augment too, for Smart augment).",
                             fg=MUTED)
        if fin:
            self._full_craft(res, alt_states, fin, ntiers, ilvl, sub)
        notes = ["An estimate from the game's mod weights. It assumes an Alteration gives one or two "
                 "mods equally often, and counts only the tiers you chose (T1 only / T1 + T2)."]
        if res.get("avg"):
            notes.append("Pick a base type in the drop-down for exact odds; this averages all of them.")
        if mode == "all" and len(want) > 1:
            notes.append("AND needs one prefix and one suffix on the same item, which is why it is much rarer.")
        self.note.config(text=" ".join(notes), foreground=MUTED)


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
        raw_sel = st.get("sel", {}) if isinstance(st.get("sel", {}), dict) else {}
        self.sel = {b: {k: v for k, v in d.items() if v in ("want", "avoid")}
                    for b, d in raw_sel.items() if isinstance(d, dict)}
        self.cls = st.get("cls") if st.get("cls") in self.by_class else "Two Hand Axes"
        self.enchant = st.get("ench", "")
        try:
            tiers0 = max(1, min(2, int(st.get("tiers", 2))))
        except Exception:
            tiers0 = 2
        self.tiers = tk.IntVar(value=tiers0)
        saved_ct = st.get("ctiers", [1, 2])
        if not isinstance(saved_ct, list):
            saved_ct = [1, 2]
        self.ctier_vars = {i: tk.BooleanVar(value=(i in saved_ct) if isinstance(saved_ct, list) else i <= 2)
                           for i in (1, 2, 3, 4)}
        raw_rt = st.get("rowtiers", {}) if isinstance(st.get("rowtiers", {}), dict) else {}
        def _ok_tiers(v):
            return sorted({i for i in v if isinstance(i, int) and i in (1, 2, 3, 4)}) if isinstance(v, list) else []
        self.rt = {b: {k: t for k, t in ((k, _ok_tiers(v)) for k, v in d.items()) if t}
                   for b, d in raw_rt.items() if isinstance(d, dict)}
        raw_fin = st.get("finish", {}) if isinstance(st.get("finish", {}), dict) else {}
        self.fin = {b: {k for k in v if isinstance(k, str)} for b, v in raw_fin.items() if isinstance(v, list)}
        self.rt_key = None
        self.mode = tk.StringVar(value=st.get("mode", "any"))
        self.short = tk.BooleanVar(value=bool(st.get("short", True)))
        self.off_pools = set(st.get("off", ["Essence"]))
        self.hide_dead = tk.BooleanVar(value=True)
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
        self.odds = CraftOddsWindow(self)

    # ---------- state ----------
    def _bucket(self):
        return f"{self.cls}|{self.enchant}" if self.enchant else self.cls

    def _states(self):
        return self.sel.setdefault(self._bucket(), {})

    def _save(self):
        try:
            il = max(1, min(100, int(self.ilvl.get())))
        except Exception:                 # the box is empty while the user is typing
            il = 84
        self.app.craft_state = {"sel": self.sel, "cls": self.cls, "ench": self.enchant,
                                "tiers": self.tiers.get(), "mode": self.mode.get(),
                                "ctiers": [i for i, v in self.ctier_vars.items() if v.get()],
                                "short": bool(self.short.get()), "off": sorted(self.off_pools),
                                "rowtiers": {b: d for b, d in self.rt.items() if d},
                                "finish": {b: sorted(v) for b, v in self.fin.items() if v},
                                "ilvl": il}
        self.app._save_config(quiet=True)

    def _update_odds(self):
        ow = getattr(self, "odds", None)
        if ow is None:
            return
        try:
            if ow.winfo_exists():
                ow.update_view()
        except Exception:
            pass

    def show_odds(self):
        ow = getattr(self, "odds", None)
        try:
            if ow is not None and ow.winfo_exists():
                ow.deiconify()
                ow.lift()
                ow.update_view()
                return
        except Exception:
            pass
        self.odds = CraftOddsWindow(self)

    def _close(self):
        self._save()
        try:
            if getattr(self, "odds", None) is not None:
                self.odds.destroy()
        except Exception:
            pass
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
        ctier_row = ttk.Frame(tier_box, style="Card.TFrame")
        ctier_row.grid(row=1, column=0, sticky="w")
        self.ctier_row, self.tiers_row = ctier_row, tiers_row
        for i, tip in ((1, "Match the best tier (T1) of each stat."),
                       (2, "Also match the second tier (T2)."),
                       (3, "Also match the third tier (T3). Cluster jewels only."),
                       (4, "Also match the fourth tier (T4). Cluster jewels only; only some stats have one.")):
            tipped(ctier_row, ttk.Checkbutton, tip, text=f"T{i}", variable=self.ctier_vars[i],
                   command=self._tier_changed).pack(side="left", padx=(0 if i == 1 else 12, 0))
        ctier_row.grid_remove()
        rt_row = ttk.Frame(tier_box, style="Card.TFrame")
        rt_row.grid(row=3, column=0, sticky="w", pady=(4, 0))
        self.rt_label = ttk.Label(rt_row, text="This stat only: click a stat in the list", style="Muted.TLabel")
        self.rt_label.pack(side="left")
        self.rt_vars = {i: tk.BooleanVar(value=False) for i in (1, 2, 3, 4)}
        self.rt_boxes = []
        for i in (1, 2, 3, 4):
            cb = tipped(rt_row, ttk.Checkbutton,
                        "Tiers to match for the stat you last clicked, instead of the ticks above. "
                        "Example: T1 only on your must-have stat, T1-T3 on the others.",
                        text=f"T{i}", variable=self.rt_vars[i], command=self._rt_apply)
            cb.pack(side="left", padx=(8, 0))
            self.rt_boxes.append(cb)
        self.rt_reset = tipped(rt_row, ttk.Button, "Go back to the tiers ticked above for this stat.",
                               text="Reset", command=self._rt_reset)
        self.rt_reset.pack(side="left", padx=(10, 0))
        self.fin_var = tk.BooleanVar(value=False)
        self.fin_box = tipped(
            tier_box, ttk.Checkbutton,
            "Land this stat with Regal / Exalt instead of Alterations. It is left out of the TARGET "
            "regex (the Alteration phase) but stays in the FINAL regex, and the odds window adds a "
            "full-craft estimate: Alterations for the other stats, then Regal and Exalt for this one.",
            text="Land this stat with Regal / Exalt", variable=self.fin_var, command=self._fin_toggle)
        self.fin_box.grid(row=4, column=0, sticky="w", pady=(2, 0))
        il_row = ttk.Frame(tier_box, style="Card.TFrame")
        il_row.grid(row=2, column=0, sticky="w", pady=(4, 0))
        ttk.Label(il_row, text="Item level").pack(side="left")
        ttk.Spinbox(il_row, textvariable=self.ilvl, from_=1, to=100, width=5
                    ).pack(side="left", padx=(6, 0))
        self.ilvl.trace_add("write", lambda *a: self._ilvl_changed())
        tipped(il_row, ttk.Checkbutton, "Leaves out stats the game data says can never roll on this item "
               "(and base type), so you don't search for something impossible.",
               text="Hide stats that can't roll", variable=self.hide_dead, command=self._refresh
               ).pack(side="left", padx=(14, 0))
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
                   ).pack(side="left", padx=(0, 4))
        tipped(pool_wrap, ttk.Button,
               "Copy an item in the game (Ctrl+Alt+C shows the affix names, plain Ctrl+C works too), "
               "then press this. The item type is picked for you and the stats on the item are ticked "
               "as Want. Handy for 'make me another one of these'. Existing picks are kept.",
               text="Paste item", command=self._paste_item).pack(side="left", padx=(0, 10))
        self.pool_scroll = HScrollFrame(pool_wrap)
        self.pool_scroll.pack(side="left", fill="x", expand=True)
        self.pool_row = self.pool_scroll.inner

        self.tree = ttk.Treeview(sf, columns=("state", "pool", "name", "t1", "t2", "t3", "t4", "wt", "odds", "mod"),
                                 show="headings", selectmode="browse", height=16)
        for col, text, w, anc in (("state", "Pick", 52, "center"), ("pool", "Pool", 70, "center"),
                                  ("name", "Affix name (T1 / T2)", 165, "w"),
                                  ("t1", "T1 (ilvl)", 140, "center"), ("t2", "T2 (ilvl)", 130, "center"),
                                  ("t3", "T3 (ilvl)", 120, "center"), ("t4", "T4 (ilvl)", 120, "center"),
                                  ("wt", "Weight", 54, "center"), ("odds", "Odds ≈", 60, "center"),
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
        tipped(opts, ttk.Button, 'Opens the odds window: an example item and how many Alterations and Augmentations your picked stats should take.', text="Odds window", command=self.show_odds).pack(side="left", padx=(8, 0))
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

    def _row_tiers(self):
        return self.rt.setdefault(self._bucket(), {})

    def _default_set(self):
        spec = self._tier_spec()
        return set(range(1, spec + 1)) if isinstance(spec, int) else set(spec)

    def _tier_map(self):
        """The default tier spec plus any per-stat overrides, in the form tier_for() reads."""
        ov = {k: set(v) for k, v in self._row_tiers().items() if v}
        if not ov:
            return self._tier_spec()
        d = {"*": self._tier_spec()}
        d.update(ov)
        return d

    def _rt_select(self, k):
        """Show the clicked stat's tiers in the This-stat-only boxes."""
        self.rt_key = k
        r = next((x for x in self._rows() if craft_row_key(x) == k), None)
        if r is None:
            return
        cl = self.cls in CRAFT_CLUSTERS
        have = self._row_tiers().get(k) or sorted(self._default_set())
        nm = craft_term_of(craft_all(r)[0])
        self.rt_label.config(text=f"{nm[:22]}:")
        self.fin_var.set(k in self._fin_keys())
        for i, v in self.rt_vars.items():
            v.set(i in have)
        for i, cb in zip((1, 2, 3, 4), self.rt_boxes):
            try:
                cb.w.config(state="normal" if (cl or i <= 2) else "disabled")
            except Exception:
                pass

    def _fin_keys(self):
        return self.fin.setdefault(self._bucket(), set())

    def _fin_toggle(self):
        k = self.rt_key
        if not k:
            self.fin_var.set(False)
            return
        if self.fin_var.get():
            self._fin_keys().add(k)
        else:
            self._fin_keys().discard(k)
        self._refresh()

    def _rt_apply(self):
        k = self.rt_key
        if not k:
            return
        chosen = {i for i, v in self.rt_vars.items() if v.get()}
        if not chosen:
            chosen = {1}
            self.rt_vars[1].set(True)
        if chosen == self._default_set():
            self._row_tiers().pop(k, None)
        else:
            self._row_tiers()[k] = sorted(chosen)
        self._tier_changed()

    def _rt_reset(self):
        if self.rt_key:
            self._row_tiers().pop(self.rt_key, None)
            self._rt_select(self.rt_key)
            self._tier_changed()

    def _tier_spec(self):
        """Tiers to match: a count for normal items, a set of tier numbers for cluster jewels."""
        if self.cls in CRAFT_CLUSTERS:
            chosen = {i for i, v in self.ctier_vars.items() if v.get()}
            return chosen or {1}
        return int(self.tiers.get())

    def _tier_changed(self):
        self._show_tier_controls()
        self._refresh()
        if self.rt_key:
            self._rt_select(self.rt_key)

    def _show_tier_controls(self):
        cl = self.cls in CRAFT_CLUSTERS
        try:
            if cl:
                self.tiers_row.grid_remove()
                self.ctier_row.grid()
            else:
                self.ctier_row.grid_remove()
                self.tiers_row.grid()
            spec = self._tier_spec()
            cols = ["state", "pool", "name", "t1", "t2"]
            if cl and 3 in spec:
                cols.append("t3")
            if cl and 4 in spec:
                cols.append("t4")
            self.tree.configure(displaycolumns=cols + ["wt", "odds", "mod"])
        except Exception:
            pass

    def _load_class(self, cls, enchant=""):
        self.cls, self.enchant = cls, enchant
        self.rt_key = None
        self._show_tier_controls()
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

    def _paste_item(self):
        try:
            text = pyperclip.paste()
        except Exception:
            text = ""
        if not text or len(text) > 20000:
            messagebox.showinfo("Paste item", "Copy an item in the game first (hover it and press "
                                              "Ctrl+Alt+C), then press Paste item.", parent=self)
            return
        res = craft_match_item(text, self.by_class, self.ench, self.cls, self.enchant)
        if not res["rows"]:
            messagebox.showinfo("Paste item", "No modifiers on that item matched the list for "
                                              f"{res['cls']}. Is it the right item type?", parent=self)
            return
        if res["cls"] != self.cls:
            self._load_class(res["cls"], res["enchant"])
            try:
                self.types.selection_set(f"c:{res['cls']}")
                self.types.see(f"c:{res['cls']}")
            except Exception:
                pass
        elif res["enchant"] != self.enchant:
            self.enchant = res["enchant"]
            self.ench_var.set(self.enchant)
        states = self._states()
        added = 0
        for r in res["rows"]:
            if states.get(craft_row_key(r)) != "want":
                states[craft_row_key(r)] = "want"
                added += 1
        self._refresh()
        names = ", ".join(craft_term_of(craft_all(r)[0]) for r in res["rows"])
        self.note.config(text=f"Pasted item: {res['cls']}"
                              + (f" ({res['enchant']})" if res["enchant"] else "")
                              + f". Ticked {len(res['rows'])} stat(s): {names}.")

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
            if self.hide_dead.get() and r[2] not in ("Essence", "Veiled", "Delve (Fossil)"):
                try:
                    o = craft_odds(r, 100, self._cur_sub())
                except Exception:
                    o = None
                if o is not None and o[0] == 0:
                    continue                       # can never roll on this item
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
            self.tree.insert("", "end", iid=f"h_{side}", values=("", "", "", "", "", "", "", "", "", f"{title}  ({len(part)})"),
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
        label = {"want": "WANT", "avoid": "AVOID"}.get(st, "")
        spec = tier_for(self._tier_map(), r)
        shown = craft_ts(r, spec)
        names = [craft_term_of(t) for t in shown]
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
        tier = lambda i: r[5 + i] if len(r) > 5 + i else None
        wanted = (lambda i: i in spec) if not isinstance(spec, int) else (lambda i: i <= spec)
        cell = lambda i: self._range(tier(i)) if (i == 1 or wanted(i)) else ""
        if craft_row_key(r) in self._row_tiers():
            names[0] = "* " + names[0]          # this stat has its own tier choice
        if craft_row_key(r) in self._fin_keys() and st == "want":
            names[0] = "(R/E) " + names[0]      # landed with Regal / Exalt
        return (label, r[2], " / ".join(names), cell(1), cell(2), cell(3), cell(4), wt, odds,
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
            if self.cls in CRAFT_CLUSTERS:
                return self.enchant       # notables depend on the jewel's enchant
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
        self._rt_select(k)
        self._regen()
        return "break"

    def _on_click(self, event):
        return self._click_toggle(event, "want")

    def _on_rclick(self, event):
        return self._click_toggle(event, "avoid")

    def _clear(self):
        self.sel[self._bucket()] = {}
        self.rt[self._bucket()] = {}
        self.fin[self._bucket()] = set()
        self._refresh()

    # ---------- regex ----------
    def _regen(self):
        rx, shared = craft_regex(self._rows(), self._states(), self._tier_map(), self.mode.get(),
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
        fk = self._fin_keys()
        tstates = {k: v for k, v in self._states().items() if not (v == "want" and k in fk)}
        if len(tstates) != len(self._states()):
            self._current_target = craft_regex(self._rows(), tstates, self._tier_map(), self.mode.get(),
                                               bool(self.short.get()), self.ench.get(self.cls),
                                               bool(self.enchant))[0]
        else:
            self._current_target = rx
        self._save()
        self._update_odds()

    def _send(self, var):
        if not getattr(self, "_current", ""):
            messagebox.showinfo("Regex", "Pick at least one stat first.", parent=self)
            return
        if var == "c_regex" and self._fin_keys() and not getattr(self, "_current_target", ""):
            messagebox.showinfo("Regex", "Every stat you picked is set to land with Regal / Exalt, so "
                                         "there is nothing for the Alterations to aim at. Leave at "
                                         "least one stat unmarked.", parent=self)
            return
        self.app.vars[var].set(self._current_target if var == "c_regex" and self._fin_keys()
                               else self._current)
        if var == "c_final_regex":
            sides = []
            craft_regex(self._rows(), self._states(), self._tier_map(), self.mode.get(),
                        bool(self.short.get()), self.ench.get(self.cls), bool(self.enchant), sides)
            self.app.vars["c_final_sides"].set("".join(sides))
            self.app.vars["c_final_sides_rx"].set(self._current)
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
    "HSeTHiePnf//3f/we+/XvG"
)


_CRAFT_W_B64 = (
    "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"
    "rTIHL1huK/x6c1iHlFWusSwx0cqKpeIrA0qpUEoLrXRpK/128/7+uCvbsL8lLQVXnZvqGs6VSw+oFnnetGBVN7woMlv1F7LzBLQK0lhILJq2SI"
    "u8cagZD3yvUN8rlGsrKifcVXq/2j+GtLJCSVAOVSxD2rKlVpKr+b4zZm52m/0upE33lrbt5gGfkBWqpfJlVciyHlhXndTHFynmHUa7fCFPrw4v"
    "fto8OP0vWy6bulvSprkxSpt2wrO+vh/wNKalgnozWqiuJZ1eo1eeepygz+rvYZVLtlAqF6Sp2XoMrA7plqd8a9sVgnpzphsM48q9EqIG/FPUDm"
    "lcqC5F8rxp7myRnWLMr969W98eX+zfvfjrfve/Kr2lz3m12ZZe3Z5SZLn2OpluTYwItWTiJ5Tg1dNh9aIuht12OW0NqiQs6KLXvQ7Y8+nwuA5o"
    "y4ia+Qim+/0yO9189VTkef/04n71q5yjv/hmfVg5c5GcqgFryZtWy7hoxhDKTtHfcW+RxcgWVE/RM+Wn6VLNFslJjev39eEo56d9UyLpn1Tvyb"
    "lyFAvB1dLgpF572BwrjyFd1e7WdU28mYvSnOvFCKenV/S3m3eOEqbWLrTQ85AsO+VrXh3Wq8Dkqm4nlXPXnkcsyClO9rD/L9knqnm8T5V0OZl2"
    "OcVZLuenw+pDtV6UtbdO/mE/7Y/rh0DT48qbUaqmb4yyU7S8PoTXgwUnar6nmhvLSX7ayLvbyWl+6aFv/rEJzfdzote97cIv52pji55itK+3q0"
    "fZg6WvPsoWbyss9Epz0TaOxSl6yq5UN47VbvXisL4tx8DnF+8O+4cXVRkeUzXMcppGYqZp5dlKofcV9an+sn/mJt9i+nSEtiwAWRhfbjfQTA2A"
    "RAbHqQGwqlejEHK6X0xdmK9268P759DimbGmQS9oO0Eu7FJVo8ikpSrbhOPMl3qTQ/lZllUrrE5hSD0PnLI0ryq81V49FEvV2/NClYdzbpen2l"
    "ua1mS/yq1Qp2tmRE+Ks3bLwW7Hsjx06vLUY++L4/7F6+1ejv59k4Bi4exPMolm2oXkeepC9uyiXKyM1TLvx/XjRh4LeWYz2sBkmasGR6ohp9sB"
    "qt4xbeWVi6NwwdppVr2nWC/HnJ5Acjq9K1V7J9dYunr9HCxZz3wh0cjTdoKbpw8fDuvHx75+ICdkRdiPLCevLllR68Ov1bSjXLhtbjfr3e3ziK"
    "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"
    "P8fFEs0="
)


_HORTI_B64 = (
    "eNrsvXmT2ziS8P1VFBUxsb3RUr/iKWr/c/tqz9htPy5Pd7zb0VFBS6wqjVVirQ7b1RvPd38SBwnwAAEQAFX2MKIPUWIhgQSY/CGRSPzvRXY4XP"
    "zXH39cvDkdj9l+s7uZPD8cst0qm+TXkye7m2x/MQ2jqT/934snd6dtdkS3X7zY7LNn6V16k73L9qtsd4RPF9OLy4upN59eXMOvV2v889WPf4Pv"
    "f/C8mRf+598mm91qn6WHbD1BJUxIERd/Ti9+zras5PfZYXM4plAJWqY/vfgIf3XFF7wvb7pCIn78wfNn3gJkHHNSOFcKEpCvHyZP9nf5ae9YTu"
    "66IV9qXQB/9A7K9qYX23yVbq/uNrvN3enuKl2vszUvCm58sl4fJj944cyf/ycS8IO/nAXBf9a74+k2NZeSzDwqxItmXtIQ8iy9geHlXMzLbf45"
    "c9olv2Tbu8xtr7/dZZNf0t168uRr5lxjpbA36WpAaZdf8v3aubj/c9p8ztzagPdgRt2YyctVdn/cu++Ty9tNtl07VdLlMf2cubdkH273p8MRvd"
    "cGHmcfvuT2nlh5MwtpVh5ZdXF2dCmV9zvIctxj//fP6R8Xv2fZfTsDxXN1BvLj1ocbC+3LQH6o9MglMz8wYiA7cnLXDWmnE6R41dEQ+LMwJMMh"
    "jmaLWJ2BdKR4i5lPpQTRLPR0IMiqnG4KstEpEgqyIUJKQVZVJscgN+LENtWqPAkI2egvBRDqaSu7QMiqliQkZENLYhKyas+0SMiqDqUoZLedUh"
    "RyI86OMqXyhChkscsIC6WbbTsLLTT8QaHf+nwvZ77fm4WCWOWh8wEql0YsZEdO7roh7ZSCFK86HOJglkQUjX3A5DBRpyEdOUE4C2M6uJNZMteh"
    "IatyumnIRrdIaMiGCCkNWVWZnIbciBObVavyJDRko78UaKinteyiIataktCQDS2JaciyRdPiIatalPKQ7ZZKiciVQDsKVZAopCKLHYep6BI9gn"
    "ftXLQ7bbfqZBQlbc+6H8z8uDcZgZdK4QEMYoR8JmRkR07uuiHtxBJrDAnPm8+8qPBN4s6Zq7ORjqRoOUu8YpCD0FCLjixL6uYjG50j4SMbIqR8"
    "ZFlpckJyJVBsZi1LlFCSjV5ToKSelrOLkizrScJJNvQk5iTr9k2LlCxrUspK9lsrpSV3Iu2oVUmmkJisdiBhptv9Jvtkg5kWYeuTv5gF897MtF"
    "BazA7BLxcZMZMdObnrhrSTDFK88vALFuC9T+jwW8CCrh+pM5OOpEUIS7rF+Itg/C0iHWiyLaqbmmx0j4SabIiQUpNtrcmxyZlEsbm1LVICTjY6"
    "TgGceprPLnCyrSgJOdlQlJicrFs5LXKyrUopOtlvrhSd3Im0o1clmUJ0stuDmJ2eZel1trPBTkmrbznwZkH/yOxEafk7hIlMYsROduTkrhvSTj"
    "SJDrqH4OufB3Rpdu7PgshTZycdSQkMufmSjr8YQjWTpQ472RbVzU42ukfCTjZESNnJttbk7ORMotje2hYpYScbHafATj3NZxc72VaUhJ1sKErM"
    "TtatnBY72VallJ3sN1fKTu5E2tGrkkwhO9ntwY4IptPmcItjmEIROdGVQ3hc0uMxXX1ScrmBx41SI/jbFpXqoK+f4JIOFaJ68jnfrF/d7DZHbv"
    "kfP6Ep+uVqg3/Cz+UPYYDWJv82Wd2iRxGXiO6ZfMxQC0khaxFOkWrgP2DmAAkjcnh7gIXFs0WLKL5F1/v8bvLL5niokJWjBhHYubzPttsnqAee"
    "b7M7ZJq39YXeA7pFobfCZBbT3lrGM88LGt2FhR0qsGVRPixiB3T4RotZvOgQzyHYeSpQBbNKwOFc4wGBWEb6vMKTEnQ9HhynORlPDUg7j16b6H"
    "bmerCXwHkqUsO8/qZ4gaKlyEsomAVJ11hr4T7Hxp/nwfPouUaJjt8NDBjPZL87MfI8PdCAy3OppoGc566Ik57RqUmJp+cYGZ0BZgRbsctPAq6x"
    "lu2KmbX0JdZSDK4oIkP0Xl7MorlVcEXCBMZpMUvsgKudBimBY+SpD6U45CIhl2SR35hcdSoQJLOIOq0XoOzECrk6qkAHuSYaT8iiY9uwBrraGF"
    "G66OpIsdro6roeyq8NRxXpQFctY4xWYunjHQWz2O+Frs7Mvwa6OtKzCrraezsoo6szC27Cro66QJdd3elGF17d18RJ32hVRRVfnQyOzlg/dXxd"
    "xDr2C1zOVDvBEgV99MLXRSh8N0feLIqs4isSJjBQyWxpB1/tNEiJHmONmVAS8H57mIstPQv8qlMDCLSI6cbnZSKZC6oDrKsaiAk2iDQeErAa9B"
    "1PdhL2JFgbg0qXYF1pVhthnVdE+eXhqiYdEKtlkgM8myHvC3h3LXpBrLOXgAbEulK0CsXae0koU6w7Q26Csa46QZdjHWpHF2QHqIqT7tGriyrK"
    "uhkgnbGX6iyLghrUZ/9k7QjVDi1m9nTFJuIl0iiexXZdsYl4nWiJ3GZWYNZOi5RQEpld1cHkzSOy4Qmv+8GWKz+MLdCsThUg9CUJi7khxBN3Vk"
    "AdZ51VQcyzztZbu4DWxsDSBVpnutUmWvc1UX6LOKtKB9NqmeYQz2+w0MSbLeNeTOvsZaDBtM40rQK1Ft8WylTr0KKbYK2zftDlWpf60QXbIeri"
    "pIc0K6OKto4GCYmNvd1A0fUDH57mu2N2d3/EDiavyrbvbh8Om1XNjyywaPf03lotPVQNf1KUJENb/F22/5B+yg7k1l/z9+muzP08vajJuTrmEN"
    "B+PO136NNdts3g3U5Lgb95n11vs9URddgMdNVSjTfoTyaF4EMbCz+WWuWPS0lfhGNEENctGCI+eeXNooboCkSbC/LIwzoLWgVxsOxaFIPioZ4w"
    "nokfxfBpQLRrnTdheTCJ7AXkWiQHv0ONrJJ9hxLIo69rfXKI+zgeGwbBru1uJ+q61nsDaZ23tgGug0m0qdVukSWEuu0+DJuth4sx1gyVWNML9O"
    "wHqZBIBb2hc97/0Y5wJKEj7BysXvljU9SXziGjMY5hb0NSTKGwh1GXQHXl4YGJnUqwptcDQ63L62ZRp0+gDpQONLSUsNR6H6ixqTux3a8g63Il"
    "lOp0zHXiqlPJMm61rmYdeB3o8erGVwe2W5tirfeCEsq6aLkS0boUbFfRCpI7+dZyx4rOjmOICxlfFRBXuC9FXC+ar3wpeu76MK5vYABgbdZ35l"
    "sdsGL5o1NVh+PT0xvNKD1sUCxW4NA5bVerp/u8FnE/geh5lXlc7UuUwO5S81kMZsW5TSjVgTXYHWyEqTlh7XeDoi/WoWCJ08W+ZAnzun0NdEKv"
    "W9FSb619VWtw72BPmsRv68Ka6ztw7XeFmh/XSevVHLpORdtVt5Lsbhev7Q4WpdxiELxQ8vMKQwF71qwvBaMtNn3NgR/hPRBuKHjAiuWPTlUdTL"
    "rUfIQCdDw9eYQgQ4ffg4I1JSZsH9YCH3jeA4MdiOzm4NDX5mA6V0bbre1x8GBjTI2DHfSDIgi7lCx5STkQLUFhxy+DThYONAMWqjnufGMYdqBt"
    "DRoe7HmT0LALq65Pww76Qg2HnTRfDYedirarbyXZ3ThsvYfF2bwYEeM9ZApMHOuawcaWb0tQjLKr9F4bAqs4d0bFQ9Ysf3zKElNqGOuNbDjHy0"
    "/KnSco9YcuF+tKRE9veeTGLPD6gLETmZLQXH1fWccqUn8yHm6YKaGxk55QY2O3ortfWU5kS+jY9WuhO5w30UZzbtE2MMVjJ/rW4OPhnrpuQHZi"
    "3rUB2UlvKBGym/YrEbJb0XYVriS7k5AddLE4Y5g+Igszxgjrx+0i99HRwbYYGW3b672ONPdIijc3kDxo1fJHqC4xtEah5gMVzQK6AhP5s7gHJu"
    "tKRLk6vUquTn1MdiKzG5MXobYbTWNJWYOTBxxoSqDspC/UQNmt6O43lxPZElB2/nLoJGXtJ2Ch5cSWkbIThWuQ8oDPXTcqOzHx2qjspDuUUNlN"
    "+5VQ2a1ouwpXkt2Jyg66WJyQTB+VE90lXagfj/L2Io1RTXqbBphF++78yYNWLX+E6vrSOX50hjcckhlSt1MMa6Q94o11JaLZLoXIcD4LF31Q2Y"
    "nMblTWfjDjcsUZ4sE8i6w84EhTYmUnnaHGym5Fd7+6nMiWsLLzt0MnK+tLJyOfJBXFq8BmtOxE5Rq0POCT103LTqy8Ni076Q4lWnbTfiVadiva"
    "rsKVZHfSsoMuFm3Ie5afPpLdeEEVk59/Tg+bfPc+RWOTHv1N46BgV0BGfr3a45/p0d9eiMwef/Q3LWRCSqmA8KvipoogFnqC05BWxeDTuAOchx"
    "S1taXwGtH+DGW8Rnp8ll2jBh9o8eVeR5EQdMSILxRC2dRR6V+q6nmyWp326eqBJIxEOzJI4Sn9ni/Yg6HnUy9N8Xdc2SVQuiicY0cXxTNMdKJ2"
    "DgSdlN9AOhc6atKbUynMaroQwzFZR/GtBc8BgGJhwSVsubBAPEu50AqHTU7GKQMgF7XvZB0nAutY41SI08euBVZciCm5xH7hou1QFEFgL5Qygq"
    "AtGO0IAkE8gQ0EKc9Vb3uAvFliiCAolrz7KfXmEBPkz3tCSOjLykdZu+f9ICTsHAM+TDoDvzeEGBUuhxCj4qUQYqZ2OYSYDhtVDDHSkjKG2JEi"
    "tYdGYuQYEoowBA508em5T30xpK8VUsAQI63IMSSUYojn04XMfiBiVP8+IGImUBFE7Ahx+uCpg4iRGBmIGBQu3odCUQQvGyrDSBQLYASyzvtW/C"
    "HlSdntL5QuTFCikciTPqyFH7UXjaD6d5e/RPG/UT8ciTtHQuDHcABebxwxKlyOI0bFS3HEUO9yHpELwFY+NOURIzUp84gdKVKzaCRGziOxgEd8"
    "eIQDQx7pbYgUgMRILXIgURiqyMb5UV8gMap/HyAxE6gIJHaEOH3y1IHESIwMSAwKF0f99wKSxUIEJEu068ACkCw65iXdXK9IJPFS9rQGEAcZ9i"
    "aSRSifSMedYNVJDYuoayyE6Cw9P+yLJEaFy5HEqHgpkpgqXs4kChLg8DovNmUSIz0pM4kdKVLLaCRGziSo+FarCK/cMDFjkv62SAFKjPQihxL5"
    "WPXhvRHMe3tJjOrfB0rMBCpCiR0hTh89dSgxEiODEoPCxfHVvaAkES3ZoPhuK0s2SZchQBuMTRdtEql3P1ii8JuoJ5TIy8f2LOjpJ0k6x0IMQf"
    "4LsSmWQYlR4XIoMSpeCiWmipdDiYKEuGuEqkKJkZ6UocSOFKllNBIjh5JEACUheDLiuRmU9LdFClBipBc5lCiYOZh7BYvenhKj+veBEjOBilBi"
    "R4jTR08dSozEyKDEoPCOpRv4bk2hJKpCSVmNaqzt+2x9Wh3Fazr1mPN9cb9slYeQRDu3dFaBTgo8ajtkFaCOpaD0g3CCey38KAnkl4J4gVpLQE"
    "qSuMUJXlCVQ+AM59XmerO6zCGK/5itX2Z3r7PP2ZaILd1IB/rz1cf8y9VNdne1RTdd/YgE4dP68B+hgVQUNAFJEyjtUMWfu/t0mz2/vob9BWQ0"
    "o5Zt8LdX6+zj6fr6KsO/FhFJEI8RV4YHKWJCy6jhj4PidZeJ+veN9oKR2oDjlpCYrCYROVBdCxG5lMKZZQdi+F1O+/xf8O1mix6fbE0lRIXdKX"
    "+9OqCfi4laOAur3mNWzISU04pHCiavXFdSGhDJvHQQsvFQ4SYH2tNeYVI3pn79OeIISrcl8PL0l90t6SYoB6prEpSLVjUJyqUUA40piGG7g1w9"
    "qB1LTlZBCq1FqYJUY3XKEKSSQMeqhGhBKe4JUrX1KjVy41aw1EGq5jJWszLckkpfkopDFZTyjVAKta3L1CxQUoj+KGVevO7ylkHvaC90qcnilr"
    "60WMpcdyosZVFKl4E2FyNjqdL/IzDRoQ+2xg1LocbpwXVzNtcNU+bq014ZU2oLv1amBlOSlgTzWRBahSlz1SnAlIVWKcCURSkGGlMQ0w1TNp7U"
    "jqUyqzDVlglBAFPNVTVTmPK1YAp86JHfE6ZqDmg1mOJW3tRhqo8kfinoMcMUalvXLMRHh6T1hynz4nWX5Qx6R3uBTk0Wt2SnBVPmulOBKYtSug"
    "y0uRgZTPmJxEQvwNa4gSk9q+ejdTFNmDJXn/aKnvLsNFjoeKYkLQkilMfPJkyZq04Bpiy0SgGmLEox0JiCmG6YsvGkipf4nu8+P0hY6ultmh/K"
    "VDrUF7dCXxaDnY6NAGXM4SuC/5JL0FNCEv7hfXbYHI4pVIQWG9OGVsrel3dd/Y1uQyNDEJ4hUj5XTgsPORWVD9AcwiLYAlV7AjGPIKkRL5Kl8U"
    "PLSzTlqBdC2uslXNS7qIQfCwIDGJk0xfBiSWTXxXE4NIxABkgOO41DI4dSGlA0jAabmDSwXGaMhxHMoVSrrNZEgq3C+HzfC5z+l5clSmDowBDz"
    "+DSMEjmgcvhIMJQayl524tUwqm0A12Btb0DY4JKt6lpJdAlrQ3SueEWxD7cht1+bucDpVPtzWxypPboxEWPCbbZE5QM0pwujFqHGKFnA8QxeMS"
    "xjsO0oRkiT27QEwtFNMc34nCyJbG1usy1Qwm12Ok3GbXakKHKbbQ2qcpszuTJbbVtwF7cJD0tp57YFOzlhMQuNua23IZZzm20lyrjNziMh4zb7"
    "9rIHt9lWrSK3OWi7Irc5lGxV10qiJdxmt3PFi5d9uA15GFvMBeSFrC3T6nFb4ik9ukiMqb/Nlqh8gOZ0YVSiQ/doaATFoQEJikldanOblsAomC"
    "2KI73QiVZIuDa4WZcoITc73SYjNztSFMnNugpV0c2dYJm9ti65C94SLacbeMMCaqxhTh97pvDW2xrL4c26FmX0ZuexkNGbfavZg96s61YR3xw0"
    "XhHfHEq2qmwl0RJ8s9y7mN/enI7HbF/jtxdZCqfhhNHUr9LbGxCb797Aq+4OQsu45VsPUljd4R+v7uiv/PIt+bvD5BYeoeIkTt6IFCWymIsS6s"
    "ifvt5cZ01J6VeshC38qCaH/sUEF9eCdY6F5YM0iZDW71l6n++epgfoXdLh7/bZ9eYrGUmeV4rk7XshbJ3BATAoQjKsGvsWorMgBx1CsxTI4UjO"
    "sSRGcORv+AeP6yFx4c2+YYVz5Oag9AaxOVZVk9SGEshMsmOJHJkNZ/RKLhtOJI9rjlXKYZpTC8hAzbEN7OQzx8pscJnrtjZwbCiBVlXaJbGEL6"
    "ddJzpOjSAXpAJVRS4/1jEFcf2ANQ3k4iXJns6GHF3ksiwsH6RJKiiEjleSjpswQmvlRsilJAdtfjFGLmNJXcjF9VAHFDX6RhG5jEvXRC5jVeki"
    "lz2BqvbXWKIKclk3enLksi5SHbmMVdqBXFYtoCpyGdtAA+QyVqYmcpm3VRO57Am0qtIuiYrIZdh1ouPjCHIt1L1c6FAldVOwrO/I1UAuXpLs6W"
    "zI0UUuy8LyQZqkgkLo0DPpuInns8TQy6UkB85XjkJT5DKW1IVcXA91QFGjbxSRy7h0TeQyVpUuctkTqGp/jSWqIJd1oydHLusi1ZHLWKUdyGXV"
    "Aqoil7ENNEAuY2VqIpd5WzWRy55AqyrtkqiIXIZdJ96KSaALh4apYhfaAKRsDtDe3bAvdvGSJE9oU44udlkWlg/SJBUc4kSKx04SwVaQ2Iy7lA"
    "RF81kcm3KXsaQu7lIqvNk5itxlXLomdxmrSpe77AlUNcLGElW4y7rVk3OXdZHq3GWs0g7usmoCVbnL3AgagJexNjXBy0JjNcnLokSrSu0Uqche"
    "hr0n3k7Zg73QjgF1kwD5aRd92YuXJHtKG3J02cuysHyQJqkgESeyw8syX0DeUN8MvpQkxYtZ4pvCl7GkLvhSKrzZO4rwZVy6JnwZq0oXvuwJVD"
    "XDxhJV4Mu62ZPDl3WR6vBlrNIO+LJqA1Xhy4IVNKAvY3Vq0peN1mril02RVtXaLVMRwAw7ULwvsgeAJTq+cD+p763WALBE3T3dlKMLYJaF5YM0"
    "SQWLEqVlLtiu5ZnG1itJSoLZ0njV0VhSF4ApFd7sHUUAMy5dE8CMVaULYPYEqtphY4kqAGbd7MkBzLpIdQAzVmkHgFm1gaoAZsEKGgCYsTo1Ac"
    "xGazUBzKZIq2rtlqkIYIYdSAK+bjfw9NZ3Nr7c4+cdlje9KoChEf4+u8l2GUplnO/oxhS6cxg/MXvuZ5TwGJLVZnu0FfN0RM9a+ddo/X7m/yd+"
    "aCZwy+SQrfJdFb7Qhxfb9PDpPfwG1vABckcX28GmF9fol0Io+Z0IJLuwE8jGUWk4LonIK8qboPvbSKzc801NBHI40lby9oEeMDOjh3wLkauluE"
    "BUHPhGRaV9KTvhdZatbkvtk+2uWBNb9MPV9T6/a+ShBiXfPew36MAESDA0839CYA69XeTpppvfi93wWASoLT2UNWAZKs5WBT5pxdkqwUjNSsdy"
    "bGalvGZuirNpqiVdxfnrwm1ZP1tlOLxrqYRIPE110VaL+U/RbP7TQrceJfENY9oriS/OpnwOBO0Yei7txdka1Z0I43zVauTGOH9VHoExasufcb"
    "bKsIwaZ6qCOMkGRdFQEUUXPe2V/5M3S/rD6FxKo+gc18gmjnqJyEyRgENdHkVtEJi9CE14dYh03m/c/AT5+n4KrUHpoLXo4NJB69GJpn36uBtO"
    "+5QoxdNBFSYn1PNUR/xeGLQ+HZw67wuqMYBqYhlU7Rv+LlQdtAu6abXPe0CMq4M2TItYh62ZDFrPU5vHYaIU0HXQ+gjpdcBaiBKWUHyFjCVqnt"
    "RlTzOW/IQOnu4NsGifuwxgYX/70ibABkJ0WOCdOboA68ei8iBnZRjpACwqqtfIgdgc/TebCGCHrYUYYIetRyfA9unjboDtU6IMYIdVmBRgz1Qd"
    "4dth2PqIARbXoxfALgBgl7Y9rQ5MfwfCDtsJ3Qjb500gRNhhG6aDsAPXTIKwZ6rN4zBScoQdtj4ihB2yFqIEMBRhF4oe2KD3klEMhgytr/RkWJ"
    "Q4QMKwKOFgYJNhw1C8VjSH+AN9ig194XQ+nsVabtjQ7zl4lrPAXmzAsLUQU+yw9eik2D593E2xfUqUUeywCpNS7JmqI3xBDFsfMcXievSiWAiQ"
    "ssywTmx/B8QO2wcSiBVOJGG363KpB7HDNkwHYgeumQRiz1Sbx2Gj5BA7bH1EEDtkLcQpdSjG4m1FSiBbsp32klIIxizoH9qKdrbLQDasbwI0BN"
    "lYDLKQMhKFKuuCbCRcl4KzlRda7lhUVI8BFIAjP/gptgWyw9ZCDLLD1qMTZPv0cTfI9ilRBrLDKkwKsmeqjvAlMWx9xCCL69ELZOHQqJ9so6wT"
    "69+BssP2QjfK9vNqCGF22KbpwOzANZPA7Jlq8zjslBxmh62PCGaHrIU4R5E2zEZRT3MWoACpsH9oLMoSIINZ2FBpdafWQrhlxoM861601IbZhd"
    "AiLuLZUssry06X1hxAcNq8LZQdsg5ikB2yFp0Y26d3uzG2T4kyjB1SXVKIPUtlhK+GIWsjBlhcix4AC8v3+s4WCb46sfcd+DpkD0h2b4nhFULS"
    "PV/TEztkw3TQddB6ScD1LHV5DJZJDq1D1kaErMPVQZzTSRtY46SnAQtRPFTcP4wgkYcRBD45A90asJZnrzdtFmSp9xb63tdEuCC8hNfNXMv9mv"
    "Tz3yM/SGhvO9ewtRBT67D16OTWXp3cDa69ipSR67Aqk7LrmaojfEcMWx8xvyY9Iwk8FID6U2CZYJ28ADoIdthe6GbYfqtxQoYdtmk6FDtwzSQc"
    "e6baPA47JWfZYesjotkha9GRIuuXFOxIa46sp/l2TZN1ZfsV5LojaRZJOoUV/FjJ1vUDbKuqZpNDf88lAyuZFX3/PjtsDscU6lBNz8IXuy/vuf"
    "obWTklibDAYuCiuTJa6NSVlNxtI77UVE839xRDBaVJQ3Y0Xa8hUyEnCO57sl4fYNluFmCjCoIW/1nvg5JJDQTgjDhIQACzqroADjddiWAk6aYP"
    "OK50I6BBma401QRI55KYzXUlisM+N91T4pxl+8cjmyvlcDTmRjkMzVyZqE7qcqW3BlA5a12DlZxLsqK9TlEl4bjpHnFOpYJdQh12mbc9vJ6Hch"
    "D2ppdQ5cFCmZMWZvxiRU7uuiHtiOHpjAYsAY8HP8bpd1RBRkfKYkbWUGA1HW88VWcZi1IkOGOhQ2RAY0GEFGksKkxONS6Eia2oRWkytrHQUyp0"
    "089CdvGNRR3JEMeCjsSQY9WGaZGORQ1KYcduK6XE40acHVVK5QnZx1qHiTLyFPDTTMkjfrTRNuyWRxvCCZLe8FMmHul+4hKyY7k//NiRk7tuiM"
    "C/stBg7eUsJJFVP0TJLE40vDgaUiANEpw5T5Ab4rwXWq4cm3K6AchGp0gAyIYIuU/HpsoUHDtOxHVMJW3Kk2CQjf5SwKCetrLTzWNTSxIQsqGl"
    "Dm+PTXum5/KxqUO538dqO+XOHyfi7ChTKk/sBrLXZaLcLgUMLTQ8QWg7b8sDvpzVDhTUgaEgUXnq0K7XpREM2ZGTu25IO6aEgfp4iBazBQVwD9"
    "Ex2pCmikM6clCSPOqBjP3ZwtPBIatyunHIRrdIcMiGCCkOWVWZHIfciBPbVavyJDhko78UcKintezCIatakuCQDS2JcciyRdMCIqtalAKR7ZZK"
    "kciVQDsKVZAoxCKLHSfOFlKAUVvAuvhhR5tDmw87nPXnx73RKJ6rPIFBPAvNgnzsyMldN6QdWWKNMbGEdAFBTJ2Tc5QRUIONdARF4YxG7sO+eU"
    "i25WutlVmW1M1HNvpGwkc2REj5yLLS5ITkSqDYzFqWKKEkG72mQEk9DWcXJVnWk4STbOhJzEm2zZsWKFlWpBSVrDdWykrOJNpRqopIIS1Z7T1x"
    "Qop+vIR2JrY89ov6Ads6vLTwVZ7E0EfJ/U14yY6c3HVD2jEG/H0aa7kA6AvqwvQjGH9LjcAiHUlxMltSWocBD4k6tFbXLEvqBiYbnSMBJhsipM"
    "BkWWlyYHIlUGxqLUuUAJONXlMApp6WswuYLOtJAkw29CQGJuv2TYuYLGtSSkz2WytFJnci7ahVSaYQmqx2oDgpQj9oSlo9ymjVr38kdqIU/ge5"
    "5MPECJrsyMldN6QdZRKdALgAxh89ugbM8hwynAXq0KQjaRHABpp5EQe3IKNenZpsi+rGJhvdI8EmGyKk2GRba3JuciZRbG9ti5SQk42OUyCnnu"
    "azi5xsK0qCTjYUJUYn61ZOC51sq1LKTvabK2UndyLt6FVJppCd7PagKHDpdZ4eb+E7zGphDZ32myPa3X953G8+ZU9v0Zgvkmyw5M4retfVAd92"
    "tcL3FROpiCxoM3MA77WPkDCgKHtCCp+Q0it8dXk87Z6dSKqSQiw1QnRNvfAVH+DOqzW9tZAMO/qquaVQeZOiwAn883yX3W1gaLUw1/tsfVpl6z"
    "fpLoXnPdt/xn90eJofjiwcgWYW2aXIaBT3XGXX15vVBvT7UJjEWdUgokInXKmT5+VfoB65/LTZbg8VQHvyOd+sn2+zO2R/oTvS4+nwZLNFlwdW"
    "nRTddZVut1dZcStoBt17VRw866NJLekgNFZwuZOy4ElZJg9v0kEQlMcDdw+FOTqYpvJmEI4BBnTnkM5T3jnkc+gnfwJ9yROIAoYXek8gB4aP4j"
    "loUuQ5eqUFLc9aDe4ddY568BB6lvcEQ9SzPCQVjj1HB7RlviLf/QySPlVw/R3Or0Nr8BH9XJUb+bOo2v6n5UsCl1ZD3XO0txt/z1KjBhOftRbn"
    "tUtt7HyOejCeHl66OAyOYTb2UWqDNo7r6KokpLOrzbstgnZ5jkkraMf1tRKroM0dZCQDjGgWOwdtVB0ZaBdTD9ugHYZq47XxLrUC2g6ka4G2A/"
    "k6oC19AtFWtrk70B7iOegB2g56pQ9ou6yGzgvNQT20QNvFe0IDtF08JHqg7aADNEE7TLpAG3YuBjZB20F7DUHbRY30QdtlLc5rl3qBtoN6aIC2"
    "deni+ElT0F7IXAVBNAsSV6BdvuTbQBstrTn0aHNHLckAYzFLnIM2qo4UtOnUwzZoR0ul8dp8l1oBbQfStUDbgXwd0F5IfYUeyRnhCLSHeA56gL"
    "aDXukD2i6rofNCc1APLdB28Z7QAG0XD4keaDvoAE3Qjr0O0I7DWby0CdoO2msI2i5qpA/aLmtxXrvUC7Qd1EMDtK1LF8fcmoJ2IjWgS7Tl3BFo"
    "l8cztYI2YOXSHWgn6kvmy3pOdxeknSjEjhRzD9ukvQjUBmzjZWqFtB1I1yJtB/J1SFv6CKJ0JLE70h7kQeiB2g66pQ9qu6yGzivNQT20UNvFm0"
    "IDtV08JXqo7aADNFF7sehAbQhsXUQ2UdtBew1R20WN9FHbZS3Oa5d6obaDemigtnXp4uCRNxt4zT1Q0I6qoE3erm2nltOXav24R7oONZ9Fy7YX"
    "Krt98r44d1fhsF/kuCaH/VKxzcN+UQL/tsN+qWDVw37R7XT+P68d7nhHfvrxhyhCreOPdsR/1XrUr2l5X6rFPU0Px8t7fEZz5fj4FXx/dUA/cG"
    "cf10Lu4JYJ+VseY/WLRr6fsKNojlHtF95y0K6ZitvO2TUrsYGE9rXQ5D2HMpjRtC+EIzWkPu78yGhObYzmKbfzn/zZXP0AyaLTSmIbwOLxeGZf"
    "pRx7DdGWErzs26hOqrKvuAYyOWhRg4ccyjDRlUxISTK2u0G89K6PKYulZKDH87oX3wxT0LKJDFPieoSSIaYsItEbKo5wGnNNTOlXXjdLsCQijX"
    "GWzMLABFPERaNwj8QMU/oX3okpfVTcjSl9SlTGlP5aUMcUCzLk5q6/EDGmLHpjSgyYkljGFKsWTwVT+qtUiil22yLFlP42qhem9FecMqYYtEgZ"
    "UyzIMNGVTIgUU/p2g3jhUh9TkAe4c6AjD2hsEVOQQAmmNLe3G2IKtxhTf0MtixzjOpjSr7xulkgC0WAIw1m4NMEUcdFw7kzgm2FK/8I7MaWPir"
    "sxpU+JypjSXwvqmGJBhtzc9RcixpTSxmhjCiyNWoYUq/ZOBVL6K1QKKXbbIoWU/haqF6T0V5wypBi0SBlSLMgw0ZVMiBRS+naD6GjV93jhFVzb"
    "QRVPYMUo290cqcnwUdzOer1BQ5SsPhU/knP1SDLF8m+q8VGGBdV4wry83FbFyGv+xWafsURd7+BRPpZW4R13OOEex6hcwe93D1fX8Ef1/F/UiB"
    "YlZPi0XISdSEItF1gJGQ6lh62SOQYZXDZDFNPO49jEtKgGlAyuliaznK8KzDgOXgeOeEz7tKQW04J4JBlcIRyxGLejxJGzmLtOYhlcrw2gOY9O"
    "Gsxz3moM0iHiepTkNPBwEGU7JGAFzvhOsELbVUVPop8goFMEqx4FdYJVn/JyWxVTQpsyHVyfYUSDfA3IykR8ZEhW9mWLyEq/94RkpV+ULlnZV4"
    "s2WTmsgrJ9tV8HIVnp96mArPQL0iAr+woRklWPdqiSlSN7Z4JW9hWri1aulKLLVq7rMUiXdFREla5sjwhxpDLhK7yy1klYKPhI9EQGAYpsUiSs"
    "HgV1Elaf8nJbFVNCnDJFSJ+xhGKwfTPEMpEfGyKWfdkixNLvPiFi6Reli1j21aKNWA6roGxl7ddBiFj6fSpALP2CNBDLvkKEiNWjHaqI5crgmT"
    "CWfc3qMpYzrehClvOKDNIpXTVRxSzbg0Icaa2KWYuOiU8YzKK5Kmb1KKgTs/qUl9uqmBLmlFmgeg0mOI4lNMMsE/kLQ8yyL1uEWfrdJ8Qs/aJ0"
    "Mcu+WrQxy2EVlM2s/ToIMUu/TwWYpV+QBmbZV4gQs3q0QxWzXBk8E8yyr1ldzHKmFV3Mcl6RQTqlqyaqmGV7UIgjxVUxK+lYuY+8WZSoYlaPgj"
    "oxq095ua2KKWFOYuIZRaf2xGaYZSI/McQs+7JFmKXffULM0i9KF7Psq0UbsxxWQdnM2q+DELP0+1SAWfoFaWCWfYUIMatHO1Qxy5XBM8Es+5rV"
    "xSxnWtHFLOcVGaRTumqiilm2B4V40fByle937fvxqmmY3py2x839dpPt6bp+mcKgloHprrzx6keyyk9PFoCnVpCbjSu7nkgUHq3scIvPjwZNsK"
    "0l1VOxjsVdRGFcOlHPn3loDyRR5BrnDn0gKUXLojs36VUqwQ4KqIllhwS05C6tCeJzg6Lfa6cPkGyguHyyiyEgGe7q2T8/ZqgrUQG7bM1TH+xv"
    "2G7V0tUe0K3dObSS+SyptQn9kUoO0HNXhKPBc1eFwaH1budo0XrZDXw8tx6bNPloasReLueukjDB53A2XJDis16BcoRKK1AcEqtaAZ5tz90fPO"
    "qeuyolKp+7Jp3MfPbK1RH60VTo0di9Fqg+d5VKuj5vRcRLx71hG9VUzU4WpwtYhe3qyVgdsB2SLKM2YRt5nFthO5zPwqgnbJdu7AYZLdoPtTKF"
    "7UWsNNSWc4g3dUvb7mqij9vu6iLkbfOeF/O2edl9edudInsD9wBV0n7zuKuTMnK7s+SKyF0OUjly0+NiHSK3uw7RZ26HddGFbndVsUHdDmvXE7"
    "sHqNHjMX/9wdtdnXTJ21VNxOEEvdG7dMXLDXY0Cz3b6F09K6sDvWPiH7GJ3kh2O3rHs3jeE73LBtUhCZznYegAvXEr5GPNi5GHyS17q1bFg3Hv"
    "uYZvh5UR0rd554vp27zsvvTtUJO98XuIOmm/gBxWShnA3dlzRQBXr0CRZtQhgDvsEX0Cd1kZXQR3+NawweAOVdUXwl1qrC+FD1EnZ33Xo1K6HO"
    "5sGGEQf3M6HrN9HcTz/T7/gtce/SqHP8u+otuPD6RunleJA1tzv/6IQ5nJtkb2VzxS2yirRspWiswtVo8etIrnDMJIIm/eFkm0IlMIWSQTnI4A"
    "fY4kiCJ8HUoPWiXzR7wOLZthrYX+40DWQmnNg1aHVk7LIatnqwJ3kOHQdeA41EK3lkhpoazKsadDq4WDQRtNYeeZnsP6dZ9nOrRqm2eZnkUnzb"
    "NMz1qNQTpEXA92lumww0GU1LqgLkhr3U1dtUSotcexzISqRF29yuqmrn5F5harp8Q97Sk1FQcVSehpQF0m0kND6rIvW0hdffpPTF19StOlLvvK"
    "0aYuh1VQNrn26yCmrj7dKqKuPmVpUJd9tYipq1dTVKnLjfUzoS77qtWlLkc60aUux9UYpEPE9VClLtvDQZTxuqCuhczXVUuSWn0cWZZUJerqVV"
    "Y3dfUrMrdYPSXuaU+1qTioaKZPA+wyER8ZYpd92ULs6tOBYuzqU5oudtlXjjZ2OayCss21XwcxdvXpVhF29SlLA7vsq0WMXb2aoopdjsyfCXfZ"
    "160ud7lSii54ua7HIF3SURFV9LI9Ijp2tlP4wiF/3fhVS6BafSxZBlUl/OpVVjd+9Ssyt1g9Jf5pT8GpOLKKFKAG/GUiPzbkL/uyhfzVpwfF/N"
    "WnNF3+sq8cbf5yWAVly2u/DmL+6tOtIv7qU5YGf9lXi5i/ejVFlb9c2T8TALOvXF0Ac6YVXQJzXpFBOqWrJqoMZntQdGx4VmewRdfUiKVXVWKw"
    "XmV1M1i/InOL1VNioPb8nKpDi+YHNWAwE/kLQwazL1vIYH16UMxgfUrTZTD7ytFmMIdVUDa99usgZrA+3SpisD5laTCYfbWIGaxXU1QZzJX9M2"
    "Ew+8rVZTBnWtFlMOcVGaRTumqiymC2B0XHzld1Bku6ogJY7lUlButVVjeD9Ssyt1g9JQZKTDysRfJQAwYzkZ8YMph92UIG69ODYgbrU5oug9lX"
    "jjaDOayCsum1Xwcxg/XpVhGD9SlLg8Hsq0XMYL2aospgruyfCYPZV64ugznTii6DOa/IIJ3SVRNVBrM9KIRhYPebY4ajwMIqfr3aHWET5eYG3d"
    "gaILCp3sDHCFT+lucwq4U2soXYLDt3UWGCSK83N7dHRMLaS9Hb4i/Vl8NLYSJgG6Q2kbgiHL+duyoM52x2O8d1NottAN65tdfkvUdTI2b1z10l"
    "jgZtDoYSC20WyvPhufXG4aLVJpbc+CiMcidFnrsLGlD5OFTWQMzHVa2B+09WrxI/zzuaOiLjCI9ih6CUSGshE40Hn0VNaBCpQaFSIjUpO3dRYX"
    "UGbF+Y1xmaRXSAFSQ1rk5sDUldVqULSfv3eyeS9i+2F5K61F4/JB2kRnrvBZdV6kTS/oOhA0n7F6qLpC711omkBk3UQlL3VtmYSV32QS8mHUBn"
    "vaB0wHoN3IPSimlhqbsB1REsqIOlC8l8lAWSaGCpQaFSLDUpO3dRYXUObI9V0BqbNGDCCpYaV2dhDUtdVqULS/v3eyeW9i+2F5a61F4/LB2kRn"
    "ovBpdV6sTS/oOhA0v7F6qLpS711omlBk3UwlL3VtkYS132QS8sHUBnvbB0wHoN3IPSimlhqbsB1RE/qYOltcCaxsPPYms0sNSgUCmWmpSdu6iw"
    "Ogcmxo78IobECpYaVyexhqUuq9KFpf37vRNL+xfbC0tdaq8flg5SI70Xg8sqdWJp/8HQgaX9C9XFUpd668RSgyZqYal7q2yMpS77oBeWDqCzXl"
    "g6YL0G7kFpxbSw1N2AEuZzPl1f46M1cErnoHagHQSmEhk03SGcOZoej+nq0xWEAmzuTndXYAmyNQl1XRd3PlmvQTHxbImtAAb3+D9JlCutMTo6"
    "C5dzqBArOfTjQ46P1Xqxz7K/sie79dPbzXZLc7xXTuZaoR+wItoQlVUeF5eWBgwlbaQFsGqTE75IGu76+V58za/3+d3kl83xUCFXw4pzZ789Qf"
    "p8vs3ust0x3VaUXx51KNe9DytWHtE+HLEXhQ3tY1mH5tFzdsR7fpFt/wc/mvlJh/j6cXODV4BhaH20e4HGaA9mIZGHcop2jHWOT40GTfsRc4Nr"
    "T3Cs3PnqUTtEafCK8MfHmVhPdFBSQO3nEmdRFo8pdl7cMPa6cTzc4FrmAHUAM187821wEy0/523wDmg/2214zbSf53a+ejjpF42KVM9tG3hYCL"
    "ctMcaErUsSxgyjflbSn8/88BFRJorHFZifeLZ4tJQZ+uoDIwxnEX1nJAmEMnsWMFNHvh+y52LR/VyoY6ajCogx0/c0Bnw0o08iGvn+YwRNR/rT"
    "Bk3X9VC29I4q0gGaeiYUTDpZRf4hmM+CqBdoOjPaGqjpSM8qqGnP1iujpis7bcKajnpAlzWdqUYXNp1XxEnP6NREFTedjIyOfUkMOPFquwQ5Ix"
    "1HD6LhmFqvsI2Gz4ecKNZWYIbISTePEzkjT31wRMvZonBTeDG8R2ILzKlTgcCbhWR76g+xP1sEVpjTUQU6mNONY+hczOlIf9rM6boeyvbeUUU6"
    "mFPPhiYY+zBzxlh6D+Z0ZrU1mNORnlWY056xV2ZOZ4baBDoddYEudLrTjS51uq+Jk77RqooqdzoZHB0bj/S4c7HQsWCL4izNH4JwFs4fEXfiQP"
    "V2U5QAOzxW7ow1JiULgKBidIaQtmERWeBOnQqEEFVFnSaL5WxphzsdVUDMnUGsMeJh8knngcgeLB8jeDpSoDZ4uq6HssV3VJEO8NQyorCTO4yo"
    "jV/MFkkv8HRmtjXA05GeVcDTnrVXBk9nltoEPB11gS54utONLni6r4mTvtGqiip4OhkcHVuL9MATh3CrWjC6RoMtWDILH9MaeyJed6GptR4neS"
    "ITqjo6lsA+fjE+l9AXfmABPXVqEPmzuKjAHFyAnp14TmdVEOOns2XKc/GnMx1qE6j7migbf2dV6aBQLYsKPk+6cfuHRThL4l4U6syGa1CoM02r"
    "cKhF468Mou4MtwmJOusGXRZ1qB5dGB2gKk76R68uqjjqaIRgIH1zOh4xe/JA+iHfo1rgV27tqKByf5LSXgu296laTY8C+8wDXGdbnrqp9D3eVb"
    "W+vM1Xn8h7mr6S55V38gH9TixJEM2CtsWUjxmShgvK1m3MWmtlzXYhgURWvX1ELIRgtAhtNLOdYJ22UokuPYHbXdSZP3jF7pmQOGjaOlQfcntU"
    "g7pqfH+GnrvuaqijruOKMOBtfbZ6PVqR7KHikNfhgNMFYsea1sbioeqj/C5yXCEOke3Yeb9cAEikdr5k5eFfMRrQ7LgHOHQe/h2kDNKO3xAmNO"
    "24f3SZ2rWmdMF6qPq47C+dCqkittNhI9q9X2I27N1XwWw/0bSBXC0XOGzKFLXRxjMBEyxR/IV11GbbQNvNXPteUEPUttJKo235wg4NZiQ5C55p"
    "zgNbrK1dj/IphPkmCvK2xdqOKyJhbaeQoYDcFgaercwClhRuLcOA7foYb/W1VCEZcuvbfH9G1z1gmoYiFoyw2/krx0I2Aks9oYzeLt5JxkkKbL"
    "0xXGQrsNRBtrIWWFOVrfQF1ivkrsc0a2Sa0MDKyBElNijxe6Hm5cZn32nawmKuMp+FgTl+l6eENfgATYZi+/jNtsa2m7r2/bGG+G2llUbpCoQd"
    "GmHQw8yXoKjW2BaAa9fELx9EtFxqkcBd10SC4L7fHzjEM3E9DLcwAG3lXbCldWsJGKxXyHgXtK0ayUhc3/zDq4m+pOJZ7BuSuPO3j4VkDba6Qh"
    "nFXbyfjJM42Ht7uEjnYKuPbOV1sKgtWxkeHFTJXbdp18k064OdASRO/1BiOY6FVgHzWNs0BjO6nThazGLPHMzLc9KaxLBA0YLWwZztH243fO2b"
    "iA3B3EorjXI6CDs0wVvMyAZx2J4u6lN72SU6noJy31sAn4OlPTR3XxcZnLv2BirAuYVBaCtBhT29W8tV4aBKxvvF7dVJhuh9XgT0nZUs8T4iI0"
    "R3/h6ykNvCXmcoQ7qLd5Vx1gt7bxIX6S/s9ZKtTBgW9WUrJYaDKrnrOO06mSbJsDWExPky9EF9EesbSJoxNU5mC98c1MuT4xr0gA6+ieyDOttv"
    "3W782jddG4K6lVYaJcHoeA58+soLICw0CKyFi8c9Js5hkaACbRy2COru6yILGo/0Qb2IGoB05aENULcwCG0l9LCnd2u5PRxUyXh/vb06yUBd/0"
    "UQsbcWpIDzjANbnL+KLKQDsdcfyqzu4nVlnCjE3svERcYQe71kK3mIRX3ZyiLioEruOk67TqZ5RWwNIXGKEX1WT7QX4sPCl7LwZovYnNUT4TI8"
    "Wk914FRPJKuJgo3phrBupZlGaUPEUOixZN5ziCb1l7ZoXbsqEd5ChufP8Ez6/sIerbuvi4TWnS/tK9C6hVFoK/2JPb1by4PioErG+Qfs1UlG6/"
    "qvgpgdfwfpUrwoMqR15y8jC2lT7PWHMq07eWEZp1Ox+DpxkVfFXj/ZSrBiU2G2Mq24qJO7rtOvlGnuFVujiASn325ARj0Ly+95hj15XpXWn++y"
    "/c0DsRHvsv0KYz3NFHGXfsV1zPA98BZHN139iI2BD8zwt8lmh2JuDtl6Qu+dkPImpMAKmL8q7uVFlrIwLbQKxAfJFw5FsZgam/8M5b3OV6D+7B"
    "qp4FBK2qJvW0QENL6yQwRlbydlE9D9PUvv893T9ABpdEj3vttn15uvNGKiGD3ULJOugBMUgmpn4OFAh0eFo3sVP0eLTV3Fc3DsRgAjXgeq53DW"
    "QekNjHWjoSabOpbDrK8bQRxFki9/3xxviagPD/fZ5SeSQxHNd6YXZdlXX+Cuq4/5l6sDuuFANtBhbGGiqNlEt07guZtcklt5bHRrq3g8dKM9jv"
    "kcjGnGdG7MVSenuVFYA74ctawBVI7lGOpNKqgEHxfdIk4ph2EmVIcZL+mmmQhH9luiGc+TmohiPmmKM0iU6DGOizWu3kBjWroKc7BUKZWhAbvN"
    "I98G0wjKR0lQLUFNbwlSqjHTv5xrzMrXJJveatJFG3NBqkaztyR1uPEiCd3AXNW3iTc2jJc63/TWoBxwzAa3KuL0Nl8GjNNbaZqQ079tmpRjLs"
    "hQdXJJipzTs2tEKb0w5kA6L2Wfzbwbc5L6VMiIc9DBobKpUFwEqpqSjt8xYUHn6gRmqGNcvJJ/JWgdHVGAkizb8N+0l4+OcrflwOkrQco6hh0g"
    "hx1DAbp+nL6K0nbkGAtSniL2laROOyhxSyft+EA7kUXasWPCNPw5fXUo5x3D8a3s0+lrw0ycOn21puvV6d02XbeOsSBD1cklqTp2+nWNKIkSBp"
    "6Ful8H7SrvAh6YHUHogDXiKVO5iM2FHxThfsZLVVGHi9ZDOdONiAe1RWgvEoVGqBAJakPL8FjMZ8vIBvEIyoc4pii0Qzy9JUiJx7ADFJatzAaQ"
    "JvH0VpQu8ZgLUjWevSVpLF75MuKBkGGb/h07JkydeHrrUE48YdcaFmS4Xdohnt42zIB4emtNk3j6t02TeMwFGapOLkmReHp2jThDDWYeHEivSj"
    "1RLKEe2NIU26OeaC43GYsiYsqUeqIOt200x2kNTKgHZQ8QFY8a4dugHiSkZYgk6BDz2Ab2CAQg/cR2sKe3BCn2GPaAHHu6BKDXgt2And6K0sUe"
    "c0GqFrS3JHXsAZ92N/YgPo0tYo8dG6aOPb11KMeervEN5UeWsKe/ETPgnt5q0+Qeg8Zpgo8FSYbKUxCliD49e0ec80MffRYLCfosUMC0PfSR+4"
    "ch60mwsII+8VL8YC8Ws+XcDH1Q7LnwxQuBXlYilFmAezXSC/VLaCVIWSAhhrxPvh326S1Byj6GXSBnny4BIZw0bTekp7eidNnHXJCqDe0tSZ19"
    "Ek/GPgtyOo8t9okTuRFL8MZPO+zTW4dy9uka3/G8OKvYmH0MrJgB/PTWmyb8mLROk35siDJUn4osRf7p2UHiPAr6/JPIFrySeki1Ef/YMR2K/J"
    "N0LIgAxC4Nt2d1FY8aYYV/EkGkewi7UGIrS14CCUkwW1pa8uotQco/hl0g558uAehsH7tLXr0Vpcs/5oJUjWhvSRr8IwvygWNRIptLXmXquI6Q"
    "5nAWLmzxT28dyvmna3wvolliaeOWgRUz4J/eetPkH5PWafKPDVGG6lORpcg/PTtIGN28T4+32BccdGaQogBEtsVf0ki3eoYK2tgAnV/BV6W+W7"
    "5CPuWP77PD5nDkDmWMqMloyNmXd+KkGCRUA4UYwXPHZHHldeWNci02H7iZXzpyiJbresqZD2jiA28OEZhtR3FVoMmK0KDMnr5oF8cx1DACW3I9"
    "ue1EjrEGktiArmE022SwgeUyuz6M4La8TG57VpSFybpB59lsGGW2JVVyq0zGbkPa106cG0bVDbobtP0N4DuLdMs6VxRfYuEQHS0MCSeUCEHhep"
    "QYxGKjEtcXCftRYrBQfsAhyzTeAWiDEm2LzQduZgewsZho9VRdRU5bfw5GNPT7cKK2WPb8eOjQC68fLToSq8CMdrtUhRntSlRjRkf6VSRH19Il"
    "7wRH4lUo0m5fq1KkscGXUqQjlaqwpF2VSljSmRXWp0lHKldjSnd6UKNK9/Jta1+1At1k6aTTOwLwCWHidVg9xkRH9AlMDtlEY86Y8Vz5wYfcyK"
    "FniTFti80HbmYH7MWB7qBeok3n5ASHGIT7UR/G1Bc7Z8c1LGEDd1sWWhXKdCZYgTPtdqsKZ9qVqMaZzjSsSJru5UveE84qoEKbdntclTaNTb+U"
    "Np0pVYU37SpVwpvOLLI+bzpTuhpxutOEGnG6l29d/4oV6CZOR93esfOhN3MuxNNctINpboE5F77ywx/6KGrLDnPaFpsP3MwO+GNxy6rH6gbFTs"
    "gfwiiZRaKJbDdzaotFy22L4mBhGNZJ3I85nQlWYE673arCnHYlqjGnMw0rMqd7+ZI3hbMKqDCn3R5XZU5j0y9lTmdKVWFOu0qVMKczi6zPnM6U"
    "rsac7jShxpzu5dvWv2oFupnTUbd37DbpzZw47Ljd8KCN+qEF5kxC9YcfMD+xxJy2xeYDN/NL9yl3esM6wme142G9DGfRopefU1ssGtZLOqxhBh"
    "d4837M6UywAnPa7VYV5rQrUY05nWlYkTndy5e8KZxVQIU57fa4KnMam34pczpTqgpz2lWqhDmdWWR95nSmdDXmdKcJNeZ0L9+2/lUr0M2cjrpd"
    "FLv531m6xaGbYRU3y816aKcRbBbK1jRimj6MK/j66oC+L89nqobvoL+bkD/k6fLDPr1/slu/2ewyeCTyL1zRKKbgCD9fgX5Q47OrI7oDNZkXtK"
    "ifkICKnOABBX8z+UD/hpNdI83L090dbHnMj9ldrXGoBgf869UR/dxsZTO7OS5n8m4LgxkdJjo5MLGUNN8Am6CffsugXzfHB3YQBNnySH+++kx/"
    "J6L8OS+lKINv1ZdqR5HDjWutISOJnqTMNwSFgVR3xJO/ZwJKhuyQEHVIQCdqdEvgcNGZDEaGYhHoSJCWwhtHcdTL5iDw93S/2j/UlP8Ff1lVe1"
    "Q/C4j8JSu0wXnOVNNEOveimM11JosDte5no6X0uHbIXL3s5l5mO+aRJzBniuFg6/J42r3PVvBo7B+YQnDND/ATkBX5TVg2KgDb3J+hQp8mZVkV"
    "wnLWkk6Ycie1zk3uJbl/MltoyJmsEnwcvbPE8YOEcrBbTZFzvEj0JC/rldAnHZSlT4F0mkcj2EMdnCiwG3Uaac37ok4oQ53IFHVYws22YROgQA"
    "BD1EHRNuKhH9SpsBfqGMpQQR2//b3XHGk6rIO038I6TVY2YB1D3eiwji1RKhbVUJYS66DuacXbpRnr9DaRarRjqJpO2kHp2cW00yjbkHYMW9KT"
    "dkylqtOOLUnun00t2jGUpUA7Rq8tceSaPu2UzojGo4xqERviDlpGVcGdEC2eusEdnBewE3eQq9yOZyeKunEnMPbssHXptnET1XusB+6gJM7isR"
    "/P/IU57hjKUMEdFI7TpqJQpqIu3EHab8OdBi8b4I6hbnRwx5YoFZNqKEsJd1D3tPX5XObwlAJPt5UMjYnHUDudxLNYdhEPlJ3YJB7DlvQkHlOp"
    "6sRjS5L7x1OLeAxlKRCP0ZtLHDelTzyh+Fle1F30+sSTqC1loZxCniPiSaRrWWhXkB3iSXwJ8fimxJN0+gUbJ0r0IJ5OCSjz/9yceAxlqBBPIn"
    "DwSFXURTxJ+2JWE5kNiMdQNzrEY0uUikk1lKVEPKI+byRm0yaeDisZdc8L1YjHUDudxJN0rmgt64FRhsRj2JKexGMqVZ14bEly/3hqEY+hLAXi"
    "MXpzYeLhOOdZtt3sN6c7yjpxlXVwTl88fBtboYPiWcC5gT+ie664Fe+ntyg+DsUQkdFfzz5cMg/cmB9YRN3vt5tt9s8DjNsX2/TwiQlbofv4AL"
    "0fr76ge69O6Oara3r3j9EcR+vhYrlIvcn6tEcPQ7p7mOCSJ8+vr7PVsQ2B8N+Sqr6FJ/bD5i77kH7KdvXK0KDBI/rtCj3bV0e4la1A7bP1aYXs"
    "GK4LzWeO756guyfo7goLPU13u/z4c/Yu3xzyXek1RALxL1cfs6t79hu5ffIxm5R/wKHPs2yVPrzd/bI5smLWQLVX3nw+v6q04B6qfgDzBGh5ne"
    "/hBnp1uALWu8UF/P+gnAmUdYCRdb3drI4TXP50gopEil3M59WGQqETUswECp0k9OJQoafHXEkOwB5zNRnDXZ7u7/P9kR83xE6sN4f7bQqoBU9i"
    "Br9f3WR3ZYX5gXt1vdmhec/FJb1z8hLuxPWaICfjXb7PijrhIfyBDmGO9QrDBU/8anO9WRVFQUmvM6D4euXKSqWnfYpqdrVFt139iJ5mH0feom"
    "tkrMpaPYFbcdVakfAx91aTKr+J2rI332OuLse2T8GWZ8TEw3e77HBg1b1L95/o0RNXK3TfVYZvbIsdIEWgwfeAqvoG/rR6BgU8fh/hxIbK2+LN"
    "aXvc3G832Z7TEZjvu/J7Mrp/QJmr6JbG+lM14Qqp0e9j7gIeoDvhocIN9FUOddrCqSDbzTW68Ucv6uaICf6rSb6bvIbzQV6jv6qw9WPWUyeeP+"
    "qK1wn/m6jsN2FtW+YZj7m65VTl8VayOds55Nv0uMl3ONikNtt5stkiL+IzgAt0y6/58ck9MsBrmLrD99uH2tQnBQOWkr+5WtM/QhC1ub6Cl8XV"
    "LdihK0TtKSkFPLbpsfyDPSvzhxBOMawdfkSLQ5Wm1Tqgz0c4VumAXkUTVPruP46FkuBvylry06s36c1mhSc85E32a/5k/a+UnS1H3odwD5lBsT"
    "chasUuJ98eYMdI+UfP/+e0ub9HXlf0Z2QydcDVmVTXoTP66tzh+m6uJ7u8uDsFjCzqgWz78Ta7a5uJ0ZcrPQ7p1/wt3LivHaALDbjBt12t6Q+s"
    "9vQb8CKvAUUBDdAwy1ADcB9kX9FbFU6iWj9cpVgq3g4yR8fu8i0h1ZgUglFbUEUy3A5oFf0B/NBUDGp0jm6ZlNp6daS4KvF84w4pnN7FzB4/N7"
    "ss3X98QIdA3T1cne7BCX8Fk134q45gR/xAZOnqFp0LdfeAT9Pa7CbxBGgdaGI6Od0j/afl8VEwxlCh/DwyP33cZuWGIvoAFMMYD0g8wouarfAb"
    "G9UO24A1/vPi+f/bVXqTbnbI9ZdtrxFt/W2yKl/xeJ5B5BXPNr0dV38Dqi/bgwRzT0f5THAPBHRCMbDYhNNpa7xhWsPPTL+H9qgsQ+BmEX8XWg"
    "KruI9Fj0fQfDyoNwy9ZZl7uc9TEpCnhJv4FhPct7vtAzfprScb4yfhxVQXmasc/qzyI0LguH3+i2flhH6JIdqATZ0gRxh8Az+yOzdIy/ArMj/t"
    "k+XvYQC1zKq/q2ZxQPg9tIufp2/zQ/Y+3d1kgHQbzsV6v8//hSbvW2jQCv0Ej/3D1e509xGe9fwa7WHdIEKCRiHnFbT6eLVChV3tUWnoqWMlTM"
    "B/OsECJtf7/A57gUlRqNKsKPDO7m8yjJ4TXLMJrlplwn95C8/WF2jbP3dbsCm3T/MTD1PkId+j7bJXe7w8vwUEPBR/dHUgTjq6B3eV59t1/mUH"
    "H0gp79EfTrCrGv3hf01KcaDPw+RHDzu36V9N/nnIDg3vwPcwQjg3AsFBQuKH51sMN+kWTRBeXWOfQIXPaS8QmkPVJ3+Hmne92cOyI2iuue8fzC"
    "+m9Y+kvAqcQ9YpgEFUc1zmhJaI2v8CSpxCb2zX+IVS3yNNff14xJEJzTVrNq16hdo518X3AF3dPo7vYZg2nSHfRb81vSbfVbOGGoQDtYv5Yb79"
    "R6rusPkl3+/zffvi9FOwLrfY7UScxJXlWdqwFbqH+pauyv3yyOXO2oLLQVVADized/Jku4JKwQLy4SXEB54Ob3fYfQEv3brAG8wn5e1A7+h+JJ"
    "d4VU4HklDmJSKQstj/OExIwYDyGfGSwI0A8mTpu8Uf8p6sKD//CqGARO0v4OXydA8vF86zDv0FDQekwdON437zKeOXHmZkvpTtkM8K6QlUsccj"
    "Blxv+J018eZs9RoLKzoZv8ue0rIhwgWVfcAOuOdFcYiz9jfVhW00+3gJvx4PP5+ur1lVM9LTVx/h26useLdXF9bxogzvkHiXf8n2L/bZ7q+Ht/"
    "tSLJH6dvcPcuZ4QZHo3qtrfPNV3mw06iK0EIR7x4v5YYH6FPoCS5tOiLxJ3mwoGjlYKO9meMR15JwHj7iW3Ko2ncqS89+LsVd/ArsWurmpQv2x"
    "oJbib40lb2ygfgx+QktQ1eFOl6Rqk3/NtffGWFdcey/5ty2RWQEhj7hbmxP1b6GyDBgecW25SfUTNLdE05IyvRsp4mlh6As/cyUfFJ4aces0tO"
    "bl2yFBNfP8CS6dzHq4BRhaSWb8ywmzm9qEqDYL1crwE+RH3IfctPdX7M6kMPUUXH3bbP12h2eNrHqcz3OD/ST4NlSpj/RG/Jclk1HHZkAdm4w7"
    "SLmVKegjVlPnxPIx17s+XfwW6votWOqWqd0jrm05YXu0dWxMwx4Ox2y/SdsnYuWiDQrBeZ1lq9v36ZFnM/gaVjrgez5U2Ysqq8WwpQiopgiSr6"
    "zpozkHKnqCy65M0Uoeegc28EjWzJ/hSF9uzZubb5TYdc/uh6kuCQ6uLIFfIFLGL5SiaLCXQIOMwFhw8UEnuvgJNPjtdb1mJJYadyAsKqfIwy0O"
    "SkNFoG7hhejMtG724G1eE4doMdeiTgAWoIEUsM/vD5OfT3vs1HyJ/4ouO8ESNXzHgjL8CKIykD9UEJQR8pEjxUwOV5SSvYibcSU/gu6O/DQer9"
    "2RdTGfyv0Z3cNN48u5mFMp3GzKqZzeUb5VquK6vH2m4S0iZDJ8P6JoxfVpbcrzjMgr60MmaLCbsoiG3EFY3msSy6cejlxMhFpDAhXCkltjAhtT"
    "JKd91ZzkDCOOvfycyuMmGuh3ovcnh3cwCMCavr2un7F1f/twwHPu0rMIxgaG41V6wJUo/GIo3BOM2jt6e+lXPFAXVG0klvMLu5WYa1WCn1c4VT"
    "q/IIaeS9botlWwy7YZFW/uYcGrZa0Lp/+N53ieVzPnZOnqP6QLV06V0Mn9biXXyX0YacMYkBZ6diqv5F+HUuoE+2p3SHc4yK51KQGz8oec4ueb"
    "dJe+3eFqgbOf1Yxu+YSw1b8hQKPRQPD/XYoqR/Ct8PUjS8IYnJZc2Bckoe71J2qoBG/SWD4cpNSBtc14wXag9TryBOkg7NvdYZueYLH7d2hBy/"
    "rLabf5n1N2hVdF8uLeK9Rc3IFlrOzdgS464BlKWSoGxrgARqKmYm2mDJ4EBb7PYJ0lI2XhfYM4VoIHI9wze+62K8TxSEGELg7lHyyqqkHdwxc/"
    "QTMayhaFlDrIHiDDAo4srjA9i1gpEPxwv0ELNih8GGZkSPgHCBdBFMlGNNo8Ba8b8DmTm4kSymDS/w9c02hUFfFoLJal/odNEn601ayj9KOtaG"
    "8WF8Yvtrv+8RoEmspjvm2NXDRbheiCojJGplEt/LBGQk7KMCd1nrhSeYk+2m4WYPzjr2/tNf5oK8xNJN5t0BYxguseH/x3VassDdBDA/W+/Bsu"
    "0I8UNPH5oL4P5G8qk4b32fU2Q7EH9XAJ/GZHe/3wY4o/3GH9lTNUthd7XxRCX2NI+WSbIPmLyf0eFAdv2B9j8riUUrumEI+2v7g5CPYlFo7K2q"
    "IE8VQyr2Sxx29VUAJyZrV7JwtHZNe6xOPWkXyK8nir3jrHefzV/UbMs2iW9WgrXJ2mPdJq1ud5IAxYZV/M8xYwzyunU5CG7CHbvzqQnCf5ie4g"
    "SyC76j3+6WoDRp77Edt0tM0Lz4SgZh8fyoQpkxf5DRIPioKNzbh8FM92KvabXRTbVS74ZYfS9Vp+BZ/LL9Ga9wV39Bp8LtZxC1TDX5FNMTSS/K"
    "IM8YNPZNsI3nKJ/ginBbloeL/QLTSohVRzv/l4wis22ef0QHp5zXbZlVvXL9AU+AAvOGzG0eTqgqzuXFRTosAl9akd6AaeA53iI+zFu+LJB+7+"
    "2vJ+S3Qayg9xQZxauIZ46/5F9X2Da7i+gj0xe6K/NSxhkGqzI+BgVnzEHmUyNcTSsv0N0DF+wV0U4ePkVhKJt7r4r/+9mKP/fIauRrGB2wl6Ak"
    "A/cPEFte1nWAhZ48Y9TVFs37v0C1pDIUGSaA6GNk+mN9zFA2zWyU83+G9e4C0DxU8A2tDM8qq46SXMT48TmOsey0Jeno6T9+i5Qb/DVGALyimF"
    "v7q7R8t22+LmN7BYc7ObvEgRBU0vfoWBg138BzR2fs25ir7bZ7Bt6JjD41R8dXmbwqaD8o/hcv/pCPPx2/KGe/gGrwbRLz5kKHqzvLqFXkB7It"
    "l1Dq2BN/vHj7j2HzbQyrLuKAkCWMpdefuXTfn5t5S16bd8s6aV+nPqJ+iBvCNd1Ig7eQZzE9BHsdXSm/4xh//4cDBuOI3AkPwRJ9M//Pn8zz/x"
    "mxxN9dN7VCXUyZXrP5HZwQKaRym+Ap8WdMNNtmNEywmK9QXhkcVtsPZxeaicBIpGu6zRbXDkWvkZlU8+g4Acb1eFlUs8Ov+oXlMBYGWwC+XZKd"
    "3+jp4COvOjlV9gYXM1Yajy+M//4K+woNd5Gbv3If95y51yhDWUTJdTb46Oz/J8JNGgSRVJb9LNHdcaDwuRSlBtB8m+1OifsiVTL5h6oWF7nuY7"
    "mCwdiwn3h/wpeVmgLMJIHB3FoEIPD+UFtDRikqKqIBTznK4zTlTxTbuw17w3oCIxtiSxEtf5hMSSE4u6ptFLfAeWD5FifxXFkxDOen4W2l8hGR"
    "a0dJO+qkgjTXp1/Q8cnFVdpQlYaxaBBfVVJFJ3ZnPgK7SwQ5e8FYWCkVEg5sEvGwBJecu2xOVHSGNffAzZDQFrt89K8Nhg8hrK+H2DwhNKTbyA"
    "yHtMBMV1/pVd/D29OaV7dv06y+E1tea+eNhxt7/Jdzd5jpVGv3kH8HubcSW8A+0e87uLanWwatrCUbhXAH5isKoCBUsqfy/QB+MXmBoXOwMIv7"
    "26BltUHWmk/+FZXWo+OmhZ9D1QMGgGIRvkODjwsUno2WkrUfKIqKRNgpEVTv15MbYCqq+4/IhkBmxsBWxsBawiEKYAST9OpCtwVZ4A/EIW44eL"
    "4ndQKaXe+v3oi9doMeM6XbFv3sCMotQPMFa6zfglGfxQJ8UTVjwSJtaxjLB6Q5j7HVaOD0jhFxQQstEUUzHLKbyyyUfuzR1xyACHo5WfA24c+k"
    "vuMzdWvQX3mSvH4/r+v2G2tMctefI/J1TZJ3+d8FzgZ5iWEU4+ocun2R7W39IdDlJNtw8fMzLpeooGxhEz8O64wb+/Sf9KgefRX71Fyj7QVCSX"
    "sJvplkw0qFSqrQqAncdGkZ09XIc+Od2cOCtS/M6sygY2HOf3VVOzh4wiNw/cF6f7zZZdXpLJU3n1OcV6Ka6Pp3XGf/HbZn88gRDKMDADQg83IC"
    "v3on2oUwwaZUGPJ5wrnjhgWVewMhFSFv3BPsbsY8Q+huxjwD767GP1sXqffd6AJd78lXKP/q8wrdscbu9KtYCRPN1npaXG36BlP5gulpeQMv14"
    "W1z96wQe3crtu+xLui0u0JSp8mulEhXFQBAHRDZinUPQFJZwWT7XQfFctwxRv00lfiAYjG/wTBv2u+SfCvsCeAcm7UBV8AKEX7Tcit8Ep9WK5M"
    "4jvpXT3T3VxG+wcy9H2YyLJpHgTNbHCetl1LUQIIhrHFV6rj6efkvv7jd73g6+hm/2GfcIvM9gOSy9aPxJhcuL/K2lrcR0F0z98vUbU8FoSrwi"
    "/p4/uAuKwdt1oxxuuphg85kUdjf0SVdB6cu47CrPp30VsM9ByD77C/bZW3Kfub8tP6LV3D0E40I9D/R9TfcGXNR/AToASvlIPkPQb/ZX8XFzs1"
    "njD/mBrF3Ap7+wH+QlJOrfpOTLVys8TYZ8WfSBZiFHDW34DXWETB0+U4fHqYNrXsCpxo85FSTcZ+5vPV4dsAMi35Xa+BkcNkfSUBq3elG7B9SU"
    "3aX0Hoh0uCOffsmKdu9WG7LsT2Y7q3wP+yrI57v8U/nphEwdmxC2nbzOaSjuUFAgVxA3XgJPMF748cUp6Lf0Hhs9qqAn+1Whnr/+KhQCbsot+Q"
    "z0gz1pdAih1ap9vjpRZfwCxz9QBaAgCPpxB69h+hF5gMhHXmybhn55+LjHw/BdMQuqaGpO/SOgqQVDv5BxTjtOUWqixMxd4SoU89kW21BOYhel"
    "4DgqpUVhSVVhXFJVEAuIiScjjp58zt7BwNsXPbKDbTzkCcZDFnxk6wvuDngqs2KUvoRuKvqCZoGGJ7T4k/fpX/l+doD+u8feN+T9y9aFiwecLb"
    "XxyXtdvMIwRgwkWxT8oXjJszlJcakw0cZEz6a7JZJyykPUVSLpvF2pNRCBrH7H/WnFE/7upsCoyo/kdbcv0q2hq9Oefnq1p++893hhVm1WjUdP"
    "zwbN2/kZB6utNgfWGnaJEQb6kT6sKACjmGiWX6AFcHZ12q2Op315fYluZFOXIlVzM0UzfTLw9CLiX9Tv0n16g1zMqHLsolqeOPVz8cSRkuOgvV"
    "N/z8B67O4wjtBHGV5lKTjwj+iy/nt1jvRkBSsD6YpzTzScHZzqQ7UuweSRkmGFOwUc5HyvXB6zFB6vkpWwLwElC75LOc9EUUJJ6LvNfcHL4tRn"
    "5DUSF+aptRVc64KFYMD57ZO3UNjop7BK9XGfVqbOqy3xpdZ/Rl88TwvHyYv0jn56tbtO7x54vnwowRlSGFHtkdDHbjVUPFi+iQer4zRjPRkqPu"
    "jqS4emQm599yDrCySFjC+2w1wnF28en83Vw5bpuWBK/gaZhC0em9jXn69hGyhw/gN++Z/wgwn88xldc/deXML6DaWiDw+wGrejK4a/FcR88fuG"
    "hEKqtLayCpIUnsiogEfWUKRxnyk8VPaH4RqUndtaFTheq7AP7wurOWBPPINZUwrzJmrUbtHchRjTCzIp25PfKjdePEcvcvr570BVu+wBzAq+fI"
    "Oble4f8NV76ESinotLWE3fZ+aaCQrfONINfdWRWXsBZx6DMy8q4YzO99ThTDZ8fK4idOjUxk37R240tX8sx1j7RwXowWj7Huz/6cBpsfr+4VwW"
    "XiRyWUARZI36D+J4hGIvar8QY7bZlcaMrD61YB1aeyoWnszBrsR3tu2x4eRucvyCeWjRkxTqEjvyd0p9Jb62ryQU+EreA63s+Nfdx0O+v2cvOH"
    "hG4QQ87otnm+vrE6OAt4e7vPQcwei9yyq+oKLwsmntPpMmdCHnC7bYtF70oiyHD1VvqmbB0WgUtXt/+fmLl7TPWRB8bvafsQsaVwPchgXvPN/y"
    "HHC6v83xdmF89RVwO2Mut7/nlACKwnAzaPT/kawt0Cef31jg0YUGpbWT7vd/YWXwAv6TA11JrazScCupSsve8pdTTSi/ovpOtKLKzFHt6Qm15r"
    "vtIr02kZYbS8wSXU7O1rBqTUOTCtbC5jzAGEAMVWQloIEPY2jM+i+rL5NIJ7ZBhfieFAFV7zP8EsbZ28vHEs97OGnMi8AkPLk/8isH95wP/3cI"
    "+bqlbtcy3P/nB1iSyiorvUWAg4WgjXYxfi8xEv39c3ebbx/eoIEqNATFimMSWhFZUhGZVJZLuCJeZ4u4bCESvXwCNisL2OQrYK/8oJxuFauTz1"
    "C43ZHCFjr+C8Q+UC9l5TdEgCjKjVzAlOpE70JLp9wvNCVtQeQaTavAeSU6RsAK3c9/MfMnEyzqjH9Bd7kwcSGeZi0qhCIv/8//C1vZRKF4dx9P"
    "B7KGBg60BxSM9o8diVAE5/bhgMrZfSJxc0f+119yFLAKEZMQrk92IqGa7rIT8hWvuK9yiKAjAQTgAjgckI8Tx/MXv+9zvOmFXl6mKGoS5re7HS"
    "/tEu1WOB5zEh57OG3hLQh28HsMXvteQr4UYhXQAtOcvsgWSTlxDMu5SMAmjp7PW4SwEq8AYxBWHUu7gEAUvPAQxFv68Z5laCzkvOOv/nfoOwjh"
    "5j4fWNDCv0k02fnCvWgEW3EwYyWEzReHsP1bB5aJeo3qkuoQsrBCZD/LK+IRjNQOCRzD2ORhbFUHEZ0tUYKvziDY2norwKuFsw0bPTeGoI0haG"
    "cKQStHLzeFiWOBl4ZfPwzkyzktC1ffVCzaGCw2BouNwWJjsNgYLDYGi43BYmOw2Bgs9siCxeTBXcEUna1LNj4Sa88HevFwq/I5aQ1V8rs/KgSR"
    "/bqBlyE+hqUY/5BV6R/QXvLF7Qnt5oY0ovu1NObMdgDdGMM2xrCNMWxjDNsYwzbGsI0xbGMM2xjD9k3EsI1xZd97XFnNUHHLj5VcL0UMQM/wRC"
    "LkxD8LZbSVtYQyZwtVQ6eXsJSdlT6zHU72/QXIjdFq32K0mi+IVkPpzOENhJddyUURIPbz6bhCudKKa/BKf+YDyJ7mKOXb5B97/KZ+BsscOxZ0"
    "9vyv/O7hmLEvXmwgnx53CX7v22ucNJ/KfrHFaRMh3d0d+/IlvL8gLyOVAYvMrIQysdzlJ7J+Cr2c7VGy3eKP36GXKWRuLP78ff7A3V7+n2R8Lx"
    "sKQXDJGAT3DQfBFZDTHgqHUTqqBcWhj4t6eBx+1YT1SDn00fcrQXMVE4WOKoMjEY+wsHrPNaH2XaE16If0E3cJWdbTLb8qvt1wATZgnohFGiPo"
    "xgi6MYJujKAbI+i0l4SSclEIZWoVJQDAM3YWzEC9cKJPiqs9r+Ho2/wOPXx74XLOdxQRKF+Yoj1AnkUa3XKzYerjroYPMkQnnFRXjyDUg1S4Mn"
    "Z9gVdo3r585EVCr9ALvPBV1Oz5V1D/cVMuBRU/YtWDo2q/hrCQTbHIurmDzMls3QztCzluIFhuc+QcSpfoaLptVgTJfQBlFiwxxlaOsZVjbOUY"
    "WznGVo6xlWNs5RhbOcZWjrGVY2zlv2Fs5Rj3N8b9jXF/Y9zfGPc3xv2NcX9j3N8Y9zfG/Y1xf2Pc3zcc93cPvno8XmpLomyZgz4eMVkVnPr4gC"
    "qycMyWkItPcenKKl7SrR+R/yaZd3xE9qPzI3KFdX70Y8lHZIq6P3qyjx2f/mw4hYZyKbF+VZuWFwt3i1gwL+d4008E3pva7O6fsHL7iT1GT1Pk"
    "PjyyxdPimFkU/JN+zlfFEukuLTjk/alYvivLYg0jQxR4qLIgF5I3HBukyLgtMGpHSQmQIVsKDthqHQLsRVS2ZVGuXy/o4uvrzeqWWD/oxVsknp"
    "B1uaCNIPtfpwKli9vRMi258/d0j07xJJ9hnQNvW8RNIkvdpCQKp3By/eYr37CySdizV0Zo0acpYSQS42/ZkiK36uFxIRvl98VHaOL7E0zCcAvX"
    "cOQ9ruiTe1hTALBYkTa83D7Ait+KOH9hjYu2/C1QKfiv6FZNWCy7hjkeVQQtFNzDt8hDXoZ0jvHGY7zxv228cSDKjgmzbVhDWdHz0z/SWN0n4N"
    "eEtpKT6dHrA+7fpvTj8QinQpe/wJHN6/LqaXq/J+6UWoE0Orm8L98f0g13fTqiXJyoH0+HT2XIMB525U3QHzcpV6nn+IxudvORxBsXP78Abw6q"
    "aKUeEPYC68A7Vv+Xt7DUVoty3uLJL4t3Ln+AV2d2fWIi4Iv7+y05aDvPP5XfQ0AI8Fp5+Waz3uGzvIuC3p/Q8l75+2X6EXu48XHXE1QSOd16W/"
    "kjfMQ1u4AFHDQTKb8Ba08L/HMaeFzIdMUNAoP4BT5Y/WlxOjrzRS6mwVwz4G+YeGy2vAkCAC2y3Q2eNNfL9/sJ2CC4Trf4yGuCLCDmeXHcPK8o"
    "bFAXSL36caacd/Z3iDx7gYJ/riuRpYWL1iS2dDwYfDwY/LyB6C9IfFZVWMJc4994ELqzM7SxfcMPFvajVSP5w5ph4COytJU4Rmk/luO6kTO49q"
    "LBI+CShImm+wduYPd664wpTXWejDEwcgyMHAMjx8DIMTByDIwcAyPHwMgxMHI8oXg8oXiM8hyjPMcozzHK8xuN8qxN3MdAzzHQcwz0PH+gZ/4Z"
    "u1rxaxQCJA/HX3MaW1O+N/0ivGahuSz573Z0MF1zqQpNGi+q8QzfbyJAki1wn2d15mW+5tMX/Jzxyy8/70EFF7V72dV2kxZ+Z/LFHh7AlF+9+Y"
    "zu4CcYrzf82s8H8D1zl7+jzBnbMprqeCqjYQsyYG9b1hNRIp/L8nHhUe1pP+KsduyBf5b+VU5H0TrEinYdJKsrnEu1PyPXpx174aGrD7fQHIhK"
    "g8RS63J+r1dtfr4XtSSfQLErCML4Dsy/ZpUeTL9s+S/KeepFWzEsAcUNPhxhjGsb49oeT1xbKIxrO6LlRCDQe+LJe3KffWVXEM8G9eKvj0fkd4"
    "SlZ5xlpXRqFl88hSnMMTukLKjrGXYjfUSxZGUx+Dsu8KuIWKOFPIeVNhSZ+gJA5KH48hfwfD6wIv6ObEgp9u/ZlwytlBTX7zJw7af7HAe9wlLu"
    "ZwgJK/+0iCq73+ClsGImXPzt5V0KpFWEnMH6U8oVXDhey2vY8rJjRePYs/Lqd0jfk1Vb/vvD/o7/5s8pnouOMWhjDNoYgzbGoI0xaGMM2hiDNs"
    "agjTFoYwzaGIM2xqAh90tpuBbzMqbIi1lf+XMWhFZ8RkFFxWd/wT6joKLyM/e35cfHH4SWlC+9Qh8+pw+P0wfXvoDTjR9zOki4z9zferw+vrUo"
    "tKaGAgUNcSMm8AQjhh9hnIbGMLQxDG0MQxvD0MYwtDEMbQxDG8PQxjC0MQxtDEMbw9DGMLQxDG0MQxvD0MYwtDEMbQxDG8PQxjC0f/cwtEgUhr"
    "ZHz+XkyVdynDOsGXOXOHMa/UwPdyZXcFIaOr4ZnaZMv7gF8wOBXdvNkWSxfLrF0xXcMSu8cvY5o/eiXJeQQxGWXNGDTb98vrvZwx+sIfclEnTE"
    "6dJWt5UvygObyZ/8HUiS+/XvKVo6pb/9I92fNvQzrP3AmyI9or6kX707PEDuRfD/0Wsytyou8LHP9DNK1cgJoRFs7IvLDawq0puRawyAufjbD3"
    "B242365VMRncb+CGVCI/f8vk8hzKm8ALMxeXqLM9GhALXBz5V2GUM2Bl2NQVdj0JXLoKvWM6E98bnTyqcyOz4BGk52hgsi6u2uWMxqOT2bm7Ho"
    "zojGaK7HG831doeGW3VYxYJIro5x1FoymDOEhPygGsPFxnCxMVxsDBcbU5aNKcvGlGVjrNgYKzbGio2xYmOs2BgrNsaKjbFiY6zYGCs2xoqNsW"
    "JjrNi3Fys2hnON4VxjONcYzjWGc43hXKoP+Yf0tDtyy/5BGZZhK5PGGDD2LQaMxcK8ZSvkSYN4pqfb00eUtwzcSiuY0mPG+Bk87BAfRX+iJ3H+"
    "AtaCJDHLbmHRBuKdirvRyZDr8irP74rPXIBZ8Q1yThcXJLUZuwK/KLvYXB+/wNS2qAT4T3c3TApyp2bFxcuUeKPocZhlRX9FhHvH3fgW4s6O5d"
    "U7FIaGae0dUC94uFiT6UJ7ced76CawPFn6ibg+Ueaz8t5LfM5nKfRDtkMrCX+RC3jpMh2jgLHyPpTJjJTfEiLmNAsYtOPtNVktfnWNzTyckY5A"
    "vBpy4lPK1M39pVh8QIs3SgHGC6tqqn8DxgC0by8AbUzE1avnBg4aorFgz7/eb/M1RPVwE39u5udHPSKGaIrBtztkcOpz5al2DNIYGjSGBo2hQd"
    "9HaBCuj4XQoDAqzd8iKiI9wmZPse4JmCMDhQVFLMojYkFBURlNEH0TIUFUDSFTg8/UwIZx6Lc6cdjg9hKJP+dbCwVqKiaQKYZzdHmt44MbS0wx"
    "YwjQGAI0hgCNIUBjCNAYAjSGAI0hQGMI0BgC1DcEaAz+GYN/xuCfRxT8M8bG/FvGxpRt4dgt5majUSSYfwRyHGwB3zFIxlWQTFF3eHOU8TIWFz"
    "zHOJwxrdIYJWM7SmYhipL5+HA4QPzG5Sq7P+IX8ZPtEUWNIEVy3+IZGH+9z3d/ZdwX4KfeVcqhnnzum2fgW/hSLYYFwbDvXkLnIIsDXq8jeAmx"
    "2xCmD/wtr/boaMDykiRRYtevwa/BXb5dgTnhr+8r1Xp7WCHzXmvwO/zN6Y776v9ArovjX9wX7zfHU6UokpGJXV+mYDH2/BfZJ4gswr7odJ1/4X"
    "85ph83ZN2j+i1/iWe04E6alOXghE3sht/yDWv50FE3SEDNYw5SXu2OcPDiBhYiV1mLpFhfUBGIgReEmFMzgDBuz6s9hryTyWt5D/zyAAV/zOGx"
    "31JzB07n9BNzinGrTi1/0lIfvMrw6ma3OfLGHlUuZiEiNGajZx6abnl+L3mymA0qkxeEdQ7ls8IVlA7kfb1NbyoeOvRihXxl/KyFvwcDC5JbTk"
    "WK2uC2c5WJ9QYAt1RU1qX2HVF+uW4EV/9NV464c946AiiK/QWAI1RNaIJJ3DTlpxgfxFL9hCE8rH/EJ/L49Y9h28uyzN+DbPmqHN4Y3/frjKeY"
    "52C7yyX02h+VX2X7zxsus89/w/AvF5fJ+/IpdpXSB3+fXW++lhhQqCEGLYBVmvpL/A7DWQIwEAg+haVWuj9RPw4GQ9nHiDnEpB+9iLnMpB+9Zv"
    "iC+KPXsjIs/OjVltCFn7wCCXA+QPyCX8PLAHvXnkAuQzSfX2X48uX24f4W3YOwB94q1Af3FpxBMIoP5G/e7fNrMIXUj0cLhXXlW7SkXtrj7zhZ"
    "Wl1a+X5riIwtte9xh+IhpKiJbBev9UYDJOV9Ia2HZOqrsp3fi31g1O1T9TuxsJrWBirhSbcx9PgRQ9dsSns4kGtYEsM4bMhkt7p8rm+IsiKZvt"
    "Q1o+BF1lgeJsiVlJUULhaTw/Sizk+Ki8qvISkrZG+Fp3YvXGT+jkI95Wv/VO9krx0NirvZMPVxV9UpPxqA1fVrvzB2lYHuCzyWc4GDLmpdtPar"
    "pvEFXoUvDBlED8M7Z1OuSxc/Yg1BRCfQ2x0sMdDQis3dx23G5ivvkK9xs4b4uCOHz5coeHib3dBSPkDszu7YrQHmo5r6vNmP+i9d1yT4ehJU/V"
    "L00Il3zeWWkFkFGhkVL8vIKN4DHvGhBlyPB5EgeopfRl3IfdT/nV5fk8jQJ/9zQpV98teJuFUg1GCL3S0nurvoBNPRHU5cDb6ujxlZwn6KnmjE"
    "6y8R0OHf36R/odirwr+RHQp/MkxXbgkiUalUW5VZ+Zk2sma7zYn30j853Zw4V2rxO0sOutnmh/y+mjF0n8Nof+AdsPcbbuJymd5k/NXnigMXvM"
    "3VudBvm/3xBELGwO8x8PtMgd9g//MD2IPaZtf6UIv0dzH0XREvDGfr4nhtnVx7yVw9zj20lAJz4ZdwmJQZDeOwHJgJi3NPWBxzwuLcExbHnLA4"
    "96R8tyffRJw7VUPI1OAzNXhMDaxpAdOIz2KK0SJkwsx9Uj7AyTca595UTCBTDBsfgdc6PrixxBQzxrmPce5jnPsY594R5z6Gho+h4WNo+BgaPo"
    "aGj6HhY2i4HRAag7Tlp/lCOcSJVL4Ra6pZLAWecL+dvL1E6P7+dbP/jJ22NABnU2DH8y3/Oj7d30IkLvWaPP8KoJgxH9jf84eLSmFtseb86u07"
    "0ept0unZUJ7InCe8vb2hXltDnQTWU/lAhmt4srZFB102mm8p8PXcYf0Dh9ffg9OenLBY95fRRmJ/GbdCGin2cZe5ZFJrK+qS8B6yesDWEYpPce"
    "lsKl6srR85T0v7R87/0v6Rc1e1f+ScWO0feddWInN4eV1usLZPfza8OEP5gGr9KvP/FKajsvIeMB9Q2Fgu6uUDYhVq8waxx7geQmZlgKs5FMp1"
    "yljgUeBI2U8EfqfavPSfsGD/idm3pylyeB7ZmjmeZpKrX9LP+apYGd+lBUS9PxXLwWVZrGHUMO+qC6MhgYJql5KsHly8XMgiAAK2aoqmBouobM"
    "uiDFtY0DX315vV7X/QY3tXt0g8mROUcQxoevCvUzEJKG5Hq/PkTsgjiHLUkc+w8LRfV/qqI7iYjpKyWTrsWy27Gh5tVO6YMVi4GYptXEGZDmEx"
    "919g0mDGXnl1297DMvyunLbGjbuAxl1Aw+0C4srHdk5QPC2cey9oiYAku2kjF1/g19au25axtVe00bamhG1rQgvaa3z4LNQC3BZ3py3yOE1+T9"
    "F5thdPIIQKRUqVXxSrkMU1LECiY92LqxweU+4KTn3Pbvjyiu1N9PIZygIMG3PQVqXKvib6e3lsPL1+Adms2e0v8/TIrtAy5222K259BZsj2B/+"
    "A9wW6Dx4evn2jt2I9zXRz+/Sm7T8AUVxp5DBl11CCM3qobim+5roFYqXKT/naBW2FAZZgfcpp5YPUF/YxkQu/yQT2osv+Km5gpDyq32+3V4BkM"
    "Lr4OoOonQg//CegF+KT1Lm1AvxKOUXUFJt25LRrqKp+s4ivEBTO4KiMJLTuqWcqgY370EX2eWpdoBwwM67po/DtPocTDUDxxV3RU1rG2Om9VDF"
    "qcs9UtL9Q3rVG3I3kV7NBtxbVDo25njuX3qxIlRlttNoym87aruIyVxqSp3NZC/SdCG5CGLuKSs3K02re5cElx6JNZ4Gc35L07S6w0lwSeINpi"
    "HPB9NAdkU75+sBli5h0lRSRMuXeL6F4rT2t+kNW7W9hVXCHKJ1ilAV1IlZds8uIPpwW3Zij51R0yBgm6Om/K4o0UWI1FBcQOpbboPUNFS4gMne"
    "lE744pCYJX7j1LS6j6rjkntK0CXrgbj6BEkv0T6mqcd9MZ/GlT1X00j1slIU+gJhWiXccBqpXlbK8gPaQn7+NY1ULytleR5fll8V3H1VrRMrZu"
    "BNYMq7XiLhvpdpdcFLcElXu6a+yiWdpU9D+aXa1uP+u7O6+cHxPq1pfconqo0+3jw97Q8kVLXYi1Hui0umQcheRrpAI9sUNq3OsabDbw4TadXJ"
    "NivlLhxo11Wvx1PhAbSyG4vbi4V6DdeevFaRp6GU71cqR5YeppX9WOIrbmIBkVFHNC0jta7vyeJ+NdiPNa3uyZpW92VNq3uzptX9WdNHvEdran"
    "2b1rS+V2taX6ae1qPlpvUAMxHbl+Fl09pS9vQb3s41jfpZ/h77ujpFyY7d2TYTpoX8sRdT67vFptUdY9PqrrFpbefYtL59bFqPiZjWN5JN65ES"
    "0/qWsml9X9m0vow0rUVmTb+dbWYBrGXAv8UKCHeJVkG4S2zX2GVYvRmtiHCXfrVkpCf+krv6XreiTavb0abVLWnT6ra0aTWUaVrdnjatblGbVo"
    "K9pt/lVrVpdSVuWo36EqirNlv0Gvp5BFvY/LnAUBbb0f6ofaG4Hc3McWm0LW1a3Zo2rW5Pm4atly0Uylfb1na1EhitHM0yrZzOMq2ewDEN28do"
    "dVDS0zim1RNbptVTOabVk1va/A7fwAku08pZJdPqQS7T6pkl0+q5JdPqOvu0erDLtHq4i8jBU9PWN3fQi0B/gY7+qqMt8DpHW22kVvX3Le+Tm1"
    "b3yk2r++Wm1T1zIp+Grb1z0+r+uWl1D920uo9uWttL1wGrDRQNZNOkR73JrvWF1uwV6xvupvWQsml9p5p4ptrog7ZZ0ePajmfU3Lls9vN4Nusl"
    "ci/sXOaZUGovCrzKHtieC3p1vg1+waJzTuHLprShQqPLTXzNLX1sB5+zvXq9/ea9du0ZLSL02r835TeOTSt7x6bV/WPT6h6yaShyZEj9Ft/QBj"
    "+B21t/ZcnyZr9zdNs3vhuQPmpkTjut7AmcVvcFTqt7A6fV/YGq80j1jXbT6ma7Dh+M6013lsBIewNeP5dMKHHJPMKNeVPLu/M61j58GdV7icJa"
    "x2Pcu6fi9tHdx6ezo87uUq3xFjed6sgp4h0KnH6K5tfgEUQDEcilsscviISLMl0b+crg+PryHn+ATMdwrr+e/MZ6SSho7Mt0m5VnpOzZDODFlt"
    "lPFDN72h4qGxvI37GE2Pe3D/12BU7rWwOnQ+8P1B2x7rYLTvkdg1N+0+C0sm9wWt0wKLikuwWn1c2Dgku6c1Dtku4iVLv0Y41LurtQ8dLTuVS8"
    "+ub3JU6rexOn1f2J08iCz81gr6L1h63f1sUO70vDliZSh1/bzPz8GxuLWNpmyFI574mSyjSIxK2GbIrEBxnHJLy2nC/xT3xEA2fbZ08kWNQXzq"
    "U8/me/yV3Fj49yc6Vy/FbP3X7MpSkFrJ7xjer7Bbs38nFzyGEqruJg6rlFb1rdpjetbtWbVrfrTatb9gSh99/K1r2uea2jLXzTYbbxTW1u5ZtW"
    "t/MJnAP9ogLe4G1jnG8U7Hwz+M8jEWaFmcdVjFj0X3W+wAxsOOevgsqVF9VMMWd6SQI4WAaoJJGrxuY9zZFHstxpBEsO/K+VPydfwFLwDffFm/"
    "y4+cxdg7GBVyMXz0I00/bO59/1RCOLmG8MetFzSqi+c5LKlVd/XVW1gJaKNihk9I/KFbmA1xDa9HegTvgXYDlPuyLg8YS3WNF2bdYZ80nBUt1u"
    "vblHgCBsp2ANrWht0NHaUNzl1dYm9caSXe43rMfxeUgQH8NFesHWzTU3GXy1A2NWmSwWBZRLKV/S/R23Sf4WjrSjhvslOuQNHm+8MsHPF8OIDW"
    "nuQQKPQDFAuIeJ+5bslV2KjgCEAwAPYF7h/MsviO9h0Yh+fApDd51ti6scbPIBHDf89Wm3Li73EL5GP2NnXvl5tbnD9WBfnGCrLb16gYrYP9Cr"
    "lzAoil9+gYCIDVp/Kq6z9b4s5BeYGcD+wuLyFXIib9Kiqq8+52WRr0Gv9CMscKVgOYuakdWt4qJSq/fZ9Tb7WlzgU/3IZ5i/7I/FZ7waVlzkeL"
    "m6KAB2gbHPxyzb4s3A5Bo8eciA46uWM/pYOBC8sJ5lX+FxItBcf2v1O6MPb3wE78QewuwOtXXKmGWaqyUKA8QunnbykWx1Q6vxXIAJK54hEueh"
    "qiS9UHM2dWzI1T1jCMjg7TX/QuOrZCElAvg+d2suSI68fwontgUBED61++uhcL39A6xDafaLoRHMi4lmr6N/uo0tY5eYOvkEmQ4kG4aU9zKZJE"
    "WVS2G7tYxP0TrhHZ9EVHVs6Z4Szj3uZz5A+/fNbs2/79Ltin9/vci/sou/pzcnPqXM6yy/x6kYyi8edtztb8Ak5/mBe1++gzdeNZQaOgwCBy+q"
    "1SE6gh0q2/ShpGD0mkQ7tjY7fvSUeB0x+9g9YgY+9+o7OpbpDu0EaEwV6uf5GB2LVx6UXr5XyNSgfFFWF1CLZ7vHIzge+TIe+VKLl1cOlVePDV"
    "9YOsrEA4cTtUPhsjyrwvP8UuVeyGLBi88oNLf4jNfJQhaUW37m/rb8+Ogjvwt9hEwfPqcPj9MH176A040fczpIuM/c33q8Ph5lbPc5jvBQDi9v"
    "6aRAoZO4QRt4gkHLD3Kukx5LAPl4ysl4ysl4ykkzcFrheFXioI+5tiy5Ol+iIXe4zfNyC/mLbXZc3RYBg9WfVXeqN1KmvwMP0g2JafyDu9AJAm"
    "9MG/RPb3msYd51xNU+oWW4UO7Q8ZEr42Er+rHY41EnAwU32z7t5N/gyJD+m5SD1rMk1DQ7HlSiEAr9dXN3uuN94wc+GHVezRIvtexvYAEKuVl+"
    "y7YFpJWHV8TijPPSct/uDtv0dHMkjnv65PLLtsXyhpJ7Ue1QjCKbFfgRWtKwnekckKB5Doj8yBU1J+G5DwNhzsnSPuNnlqxirQV5zOpORG3fqJ"
    "JYr5Eux1pQdmPxgT8DgT8NPWxq8+yx14YnssgWI4LGYoSn1bet5UPswSc7xUPOmd2zE3mJlS72EjOZtqJEPp3kD3iq28VjenOT7dkoe5ayfMFo"
    "+WBF1XsJ7rA7bq7I/oxcn3a7WmpVGpr3z494AvOunlUfPc0BA5og0kuQ1yi9mkxf5xCI7zhjvtO89Sh0xZsLYld+To9oLohGyvU1ca3ijFTlF8"
    "9X2839ISuvXwJxowzmP8OUBLNHGUhS3FGGkhRfvAbg2hSBJMWXb/Kc/ck7WE0DP83nrPINRATxxeAs62iVglzCAs7mfk8jdMqbSKhJcfUBKnm4"
    "zoGj9uV3v8MM7PpU3PMncv1Uw0eYm7xxhkklesTvFz5imIxdO07FUiCJ8+iPIok4Xg4hDwJ09tvdz9syqTgJoATyWqDJSRB3R1Co5DDdrU9oHG"
    "eimBCSDrjuWNWZ91R2e7WHnERmISd88vVOvcVYb8ZKs5BWvUg4Jf5E3ZRKHwPOJyH76LEoAOlH1iNdn76BhOjlrCsos5+3fCLpzNG+1+5P1ezl"
    "3R+rCcq7P3rVFOTdH73m6rf4o9dyxJPwo1fJ19XxyYvOkCWczsmKiRqcVkFyRjbnhcUDZxI00pDGb+K9FO0hNpLYtl5z/Wte/R58ONsjAACoeM"
    "s7GIqVKZ0jn9T2f5H3MQmVj5xG1X1zsXuC5cJX1/gNlK1b+2mh31P2ggRlidF7woSFhOgNn5j9NOiGXiqNBceWHOLF+rzHYic8utog/jhnEQ5c"
    "9l96aGIQVb8Wfaa3V89QZgcvNhb46x+Lkxkvjyi8/xLH1VOfMwTpwIRwd6S7BavJy+v3w5o+xE+RFQzyKr9L+UTd31FUo1Yicz9qBFig3ZnFUj"
    "H7bJTanM9q3vC6zQVumUh47vZjzFNONlzV0oabHFDYlgddpXyV1d/O5OFc4nAuaXh9yT/y2o9O5w1AJbSHX6tcyNctH30O8IFOQP2u8nuPccff"
    "ddwx6lr6QgmjSs/VDeBvKAxhzzPda/hmn3FjtAhYrv+JYm7vHgdzmub05vJ515YE21YHtSIVlOOzA0vx2VFYZgf0Sg4Mk3Jgxiw4O2ZhrjFbPI"
    "tZkGvMXDxx+T6Pv4mwbKqGkKnBZ2rwmBpY0wKmERSRHbM1ppiZ+7h8gOMxGrtvNHazbwJZ37AhGnitQ5QbzqxvxiDsMQh7DMJ+vEHYgtA9w2Bl"
    "PsD4j/OFKC8WglbwjpaFoI+0A5mfZrAoUjmVuBLMXPm5Gt38Ir3LylQh6d3DGPM8xjyPMc+9Yp7HgGeDN/gYemwxC3PDV+u3I6OXCH217vIs0w"
    "jqWjBJJYja0wyi5hykuGwuiuTQyBSsUS42DGTZAQMBjcurJluJxPHZkvePq9jv/pmsO0KitbJX02X26vJd0jjNwFYMeI+c2Vajz88Q+s3HSXGx"
    "S1jmopYTWweHBotk7p07WtpzrpJFx1xy6OonmgVa/JFmfhZ/pNmexR9phmfxRz+WfKSZnDs+erKPHZ+++RzOXP7m2vpQL3eYQb5m8wHeL0Fzw4"
    "XA76tIBI6m2kT0/CmYiy4lJwhyAXYhW/AP2DJpPeDNa4lYe3wZkNWHgiA026RcFizNvXiQxgu/R/e6KkfnLOTRixtLPpdgD8AXmfJZJmH3AGyp"
    "5xNfrsGJmd+cuK/ebLabY2UlFM1uVim/cMqKZlt6oJwjpzjcNjr7K2Of+FZKc6LN2x8fr+Wd+RbM4rayugXOm/1niM7n2/F8t7lBawcr/iu8cS"
    "kjTtlCA7AAw99UlM6aXyaaZoPiTOvk+ZpfJf8549O6/bwHDrmo3cuutpv0/7H3rs1t40q38F9J5cv5oqkSSVGSzzfn4iSzk4kf20nq2X5TU7RF"
    "25xIoo8udpRf/3bj2gABkNQtTkaV7dkESJEgiGv3Wqul35dnzMA2lVFVuAe8gn7l9wap6wLbCVmdIKZkLKumMd1HTPHWvpesoB37/W3zgTp1h0"
    "1s6AIZz5x0ur0jLK0Cg6dWzMix6Xm7glcBmkuOvU7sIPPsm7a6Ek+g4ydGed7dTosFLQ80qDhtUSAYnG/G2a1hHkUU2nJu7PfpNcweis9Vm3iD"
    "N0AK029XOWSVo8pi5fHtnFryQOq/YtHDCvJpCgjn1Qfs9V5ur+Ka9Lay2ThQydajkm2onb413XSimW6NVC2RFowbF2luHGhKC34ZohMKJLopIt"
    "yPcrJaaIYa6C5rotm7GeGg/bkc3bIGpcluWT4G99n/t+x2b/oTnc0mdsK+A/s3xoJC5WOZ9RkKobhqWJnPc4QZFrzB/n2Vcfjhyww4oLAufXZW"
    "4rz5GjBDiyVgFlTOaclMeDrrayfZBvGts0/yW2cXBLjONklw2w0VthknzheEYWfcuHWjGbbkyPnC0e2UK7dZZTbkzPkZcx1KkHMlBB+uY9LjPM"
    "nEilwaTApGXCdpkjS/kD+1b9bcurypzT77JvypDZ+8VR5VZ7fsprUj9KzNc9psVN4K46mzPdpTZ4vcpw0njS1woHxT6E7YUNuNNLoeeadjEng6"
    "JomnYxJ5OiaZp/MTCD1h1kbHZG50TPZGx2JwdGwahz+8bpLWxduthtwetI7B/SvQPTqpMxyjHdvZXLj0zIsTs7vH5p2jqCby8+9HCemYtJCOSQ"
    "3pmPQQT8BsK9x43K0LN/7bUEbWiy+e1LSyp0Ml6Zh0ko5FKensn1eyWXS4jfglHZNj0kmc0cJDwcPbBottxTvpbI970jHoJx0T398xaSgdk4rS"
    "MbH+HZOS0jEx/x2TmtIx6CmdX4Wi0jGYEB2TqdIxGREdkxXRMVkrHZO50jHZKx2TwdIxWCyd34DJ0jHZLB2T0dLpbSH8cgt2i+ezJm0+q9kJki"
    "jYCawOZH7WX48E0zGJMB2TDNMxCTGdoTOSvWu1W1nLJtWwx+bk9KTZMp7op22Nia2ZM4Ew3na88aRb9w1cO/KnxavZ6HW7ddunpxn6gCuRSB0S"
    "Zjqp1Ea6eYYdcLoX7I916a8VgZCK2MhfBawApH4U63nzxbP/QA3xjDuIDArKh+9LBs9x6420DOLQ2UYkh6qtxW5XvbVa3hNjSgVez66AZFDb9e"
    "I6U0avQQ39ErSqzQO2NyNYbWQEXotq1aEso45BNOqYZKOOSTjq9HwWrlqD1i/JxfoZFfXbkLU6Bl+rY3K2OiZvq2NiuTpb5291TA5XwBa2ay7X"
    "ltaXrXld65nGejWmsSfI9+psmfTlX2hVfAOVzVE0rFtbPSlKWGeXvLDODshhASfdFmli4afshDDWxHq5K/LYdp2RG3DJdlOQtall2wVVtWKadX"
    "ZHN+vYnLPOxsSzdalCHZMu1Ok5/Ysb2RtrORasBlKTgUBdmTSttoepyUbopCYjofOLMTBS2rT7Zlq6c+kWmaYF96RDWRmpo1E9TWbGU3FpP1n2"
    "RttAMy2sepW1knOy3UUEGkxd3MF7AgMAUFMjZQfd6H0qtiLfEgV8XrCzgJ0c/eTl99z45tnjmGYoA9xz1200iOGWGebaM2/ohsxaf6izW+fbBH"
    "y0NXjbbfBvOqnHKhb5Ptxe2TjtirdPbk67kv0cps52126bEnc6JnmnYxJ4OiaJp2MSeToGmafz5Ak9nf2QejrbJPZ0THKPx2SzBuSFEX1ibxAs"
    "9H9C7cMwwm4AOfDZZkD+eQTfCQP9cfCAvmDJYmOrC14CPL0cYVwsccHL5eyBJMFONLtdkST0fjz/BprzYi5u8hrvaed9h23EHEYo/VtBRJLpEw"
    "jKDSZHVRQw5o6YCVLnQI8dQyBJ9RNofPlsioGyxBXvWQwtlWAzn7gWo3bJwnyEHyEFSiS5SZMkr5bfaCWhZw7ce/oxF4Bq1NdfPJZ/vIVi5bqe"
    "P2dwtfH+X2YZFEdc8BXtA5q0ZJhEofPTGKaGh2Egwpi2EGvjQh4KJAR3f5V/B18HN1fYJKV1Q4HtONYY3XHxQZqFtjSMUubmN1onnIb2tnyBb3"
    "WCmvU3KxpfUTpeNgmvAea56YjA4YhNKtoKKZTV0pc7jAIKzLkvRT4eKaIG+xiDxnI7DexscopnCAnDScWAEV1mwY63oQcon/SBu/kICaPb4AlN"
    "34Nb4ivfR72JNsdvEmvG5tOIyLwmlSbdUiii/YZaCsJWNI2FRSvdctCeEFGn4fMCzYSPb6xjMSeCyX7aaiBfOkT/HPmHLzBIkdKdZONrusU/Kb"
    "/rxJ/Z7ZLaF97nJeDNiHHl/WpKLv8AE3FZzokF4hS2oSaYHj4kID+fm8X5GWGC0ENmTTSsBZzz6CbZbEUa9lqzzm8UKGeCrJDKwtiOr7LR8HII"
    "jnEIjrH34BjNUfv9LSH2o+5QDly9WMGUj/rqU0WxBunLYwQny2MWbj3WsOSIkKDVNfLwyUPyZXX0dHXEujoiUh3k9RJSNYi/V1UwJMfktxGtjk"
    "P0iLb4esc3Suq/EWmySeRpsrSJk290iCJxiCJxiCLxdKNINERiNwZhN8DHC2dQ4v6odSj0EKz8EBLj9w6Jwe0Duw2L0fQZh+AYNiA78LaGeXko"
    "7TwWIk1xX93ii2ETwCE8x44R3/bGfdtBOmpaUEzKIlqP1XTch6RBuQ83V/78N8QXWZ/BnzjDIjRrFIeoJvUAd4FuZtPo/CVs6/8qhWKOmjdjKf"
    "A9aOmW/Didj7PlrR9/EUn8RbKxn8oCEAtfi4kdTncVh+LnxN34WdEvqMexsi8+N8fatI0b8mlFyDiIc28L3hnay9IgSHaMnZ+M4my6BXcocO8L"
    "rCkQk/noxQq8NLnhDpUO8y2AANyPidd6zL9X7brFqxkbHgP64Fl8NYPM7URnm6HVEg9a7fhqNZ8DTOr4Ozaa4/v8O0D42VYDK5V1VHEOrG335U"
    "ImyuUVSEnzhMSQ8dQJ7DDvZsX9PbvFm2KMkCx+CsFkaDWRSTRzksf9CWvDZy/vSvHTPzP0hJKM/2SzZUHS77MrcIugckGpCwM20zzjR6hrTW4P"
    "VTIqH8Vl5wt4uDxmygaINePpC2BayDKCI/hKVQEDlInDspBv9QU23XOwhC4wdstXTjamSti/NO7rAJQ6AKUOQKldAqVu/sOcvA6ZX1Pid6uKyZ"
    "sDsQwlYaQ+ch8UbuILqo1vbDTabmQOCKyni8D6OMXmZglxe9BXgXbkvDMMZ7iSo43qAPE6QLwOEK8DxOsA8TpAvA4QrwPE6wDxOkC8DhCvA8Tr"
    "APE6QLwOEK8DxOsA8TpAvA4QrwPE69eDeB1QWAcU1gGFdUBhHVBYBxRW005+kS2nCyucG4dlbEv94oDz+iVxXj2fKtkYGgz4q+HdcBEEcS7nrF"
    "dB/5rPYWu/HLNNDITUnC8xDU6JBVciQ80ndQG0ECZtxm/0IQOhwRtuH3wFVTqS172aFTeLR9ipygx0W9wtZIppcumH8EFK3BNCeN5nt6I3v8Ot"
    "U6Gf/yeOWeqmHA8mEupuH+Det/DhWd8B/DxzI+BwxzQrYXM8mhUcEHY6xu2xvME5nLnNYU834fZOdJ2oc9DJVyoBAr/jO3hbZqUFpTZ12QVo/0"
    "6Ka5WEKViW3YEL26lcF9TwxxvuIn53w8b2fMRW3ybOxA7+3FSkq+HtZZTJjbS66MPMmlr/BQ6os18PdXZQzFrry+0ZKSQAYBBydgwSlh+nZLdP"
    "tntxugZMSGgBfpzigGNvkDutgUcHPNABD3TAA/0eeCCpZL4pHqiXquFvkKrAtNUvpT9Poq0X8UB/tCN9qH8WU6vpU8YBiWro6WqIdTXoZtyLnZ"
    "Yb3bijYY0R54D/aY3/qX6bpO7bEANb5GyipDnr8h5wPwfczwH3c8D9HHA/B9zPAfdzwP0ccD+/fDDfA+LngPg5IH5+OuLnAIj5VwJi1LuQtVuf"
    "7EbT1LP/SOqXg46F7wEZsytkjCw7zBwKJLNFh+cBfHOQQDpAY7YOjUk90JgTEa7vrMSYcJFGaYgTL6FWX4n1k9EJrTH3ZMwXf5ckIUzu7D5vy/"
    "LbBQQODd0DTKJkvJIpepf3sLIywSKOO51A/7ud5Tl/PXFs3GU5y0VZ3HeAGloqU6c8pnc4LcuxubZy3+hlNp6o1soP6W3+ZwmjCVX4SAauqs3m"
    "YB2jJg2aQ+93ls1q7/aiBCzUSsZ65Qmz9eMnN005MYtznrAVcmSt815Kp8UlTR3cpge36c9xmx6s+Qdr/sGaf7Dmr23N/xdawA/2Z5f9+WcaSQ"
    "92xFo74h4tW2wH1feSC5hh5dkxgOEfn/3PUuDrOefAzpyV2QjR8/YJXIHdIfKhcgJeys5jvd7OJPNw5RTgLVG71cyV40QlH7AY3xYQCf2ucuYe"
    "FiF/gP2++mIYgNx54nMxtsoPu8xEbzMbAdwiHFhqAG5VtVkrhrl0NFDQW7e5z6QOQMcmRj4AIgpHLHbTxFj3ikNsh+IQQTjyUHuhIv2zWOP7CB"
    "qOYub2DpIb9PWr9vSrxvpVdW6i3zoe6kO9HYj0zyL9qgTo5gPG7QEK58ahbeH1Y9eXJkhOC0G2L/xZY8SZnmj6PeecQ0B3ZLs3rMHfpXpS2jvY"
    "DMaPgsVTHrPRam4t3rv64+BcfY/PodZ1msOrEbdBZNyRAP1hw/GGEn/Muww1HBX3FH1tcGx87wcQ8GZDBeWUJEB+j6ytSnOeEt7yHTDiFuYtYV"
    "UnBo0178marHHL/vqlrCAKTc/bEfNBq+IOqzXbhFxlaoZHrTXDA3Z+XiPgITH5X8y/1m9OwGF2hEXJbHN3GdrGufyCddeuqoK1a4NN79oDrztV"
    "0kmGslIk9IJMm33nYEpmjb7RH1/Abg8Xx5c0wY+nhrHv9UNBLDGvv8PqRB7eL8dzw4v3vpRLzZfMFVV5Ceww4i3IFnYQu3fIKV2IEg9WTJygkX"
    "8r/DbL1DJYHMuCvrsmzsx302VBzsGy8HZZkLdiE73lDz3PpfmSLXuz8WxJrAj/my+KsBb6aTst9DCEwkd9O21JfWv5FDX1Vx7V3/B96gySbLnL"
    "VxY9jwWPGleiX8gkaYAnSL/Y0IMLlpuRHiE3sE6qG7HE8t5vqeQzxpdiccdNf+g/4kYjuUBSTk71RSL3QGA48FOHGewrZ4WP5frnmqMVdN5z/s"
    "oPOYsDcq2XubDruSlV6gI2QNeool4jKE/K8BOQGrBRNrzwLPn0NOdxFHLOAXGbSaA3dFkjuGVG1VHsra+LH4u8nMuJTqVkaV/Nsm/k9aAfTzM6"
    "N8AcP6XW4dsJ8aKcZ7CLyoRygPSslOPrbFqS+rjLx/dj7cckW2wlXA9eyPzj7NMUeZtUt74r11W9bcvW4wj69ImqYfeAF2fWzFVAVn+IRcpX2t"
    "4oUj/RZ9CvETbymSXfgPl6NJE2+0vTwm+erFj3Xfh8dFKq8Vr5Jvt01u15xra+Z5LqucFYdMxL3d35BPzOPL7G8eIO1DtyZoOWuc/fZmMRNWqM"
    "RkjYvJZXS7bqOysX/JLzjK3teESnbPyYzRY8uNNywSxvM1zd/ksdzqnDtSz9xpdWhg8vTAb5fpsx/sjtCotTN8fOGuNf398V/8jWzo/VXnZcLu"
    "n0RpasqvfmY6xMMoWBVyMbk+U9tI8ZOc2sIHQ3cXHHIoIxjRcyCKOohnNb698bBjay0r9BoSEEViWdAbZRI4yiOjhNGkfU/ZyP5YJfIa/7vk1/"
    "o8p/ukKOngbaWrqx0Q4xXWOHaDEiNBJdMiKEK2RtKwzISv0DZkSYDmxcl43ONtb2dKc5cBkpCJ6WzVYCZzzT2y0JC+SLj7JiY+G/k6n/5vd3q1"
    "8dJs2chQPtLITh+O9sBp4G9nFeAJ8ftnPP3ubjCRcZA9UxmsTIjDQlHdw68zVMmChLBsZwgL7wLBGEkmS9ydH9MaY/fAPe5gX00hXEdNSZEsKs"
    "s96B7BnYmBbKO65PnZUr88nn2QRtvvqK8wLQczL5ldN5no/y76QOXqFP8xTWxkwNrfjxY7ySybdLNKI/A7QottL33CsKqMJ7kpInoWHIn33I/o"
    "E5DMTHRJrHxITFA7h9+PqoGH/Lp/Kn5wW4FGb0PDn8BGv8qSrfl3J8w4+Z3xJKD2Z++j3xe70sZtdcf+3tEsQT5iSD1aVOvi+u7/4PPf9+iTBX"
    "mvMBtpzwxmwo+FCWU4itSc7+lV/D3Iaj6ozkMr024y5Mp42ml9MbrHadcwHe7SXm8EcJvTZ9/nNB3kx+SGzM5sc8xliiOKXgUg4N9S8yjAUKfm"
    "VsA6oNzxe6iZzkrPji/AnsoeDqFwzTKtopC5t6LkXt3qLeo3nJf6ZMUk/cAmwg2E3EM3k94fkJ7ETpr8AaVCxIUU+L2z9OYIds3Fo99hyW4rJf"
    "sDpmXmzx088wZM90Ib9ygxerH7OBgOfubgTrTGgFMw43On5AVHkxJt1cTAg655Xxi1fFA/sYInmSgRnqZkluwDUF5Xme0t15cq9OwZ4fFrfo91"
    "dZpxmOAPphp7Msx9fW6fL+Ltd3P1uiNxlWN8UNb3mjgpb8v7BhKRdkAOjLAcCqFzBh0VYDCNkfYLxRjwG8NKx25/L8qxyc/aNcJk+wuz8wfUGW"
    "xnlEvz+UCTq7OPU2m40RHKIyWJcUx3/muP1Q7WEMFiX1jDMY+tSFAAI2CnB+jW1LJERXwlFaNo9Ml+0LcwyK0kGFoNHtOWzWRqQ2zpYA04JL+E"
    "pcpmSFY4q1wq8dAp3ANSGHKisInNIZUwtdvpzreP7IMi90iVhtbHRJPYflPh+PmTShmObN1dCg4es0LEgDjccKRZUwPXDNtId6XctPbLGLkn2W"
    "tEaYkxmJcMv3LRegn79KZl7SVnS1lJZEg07wP2QDXXfhVyFl+pw1NnYAZYRZfyWX4UAMkrZM3MSo3Yus1CSVNgAwYXY8f4SM7b+kUXU1dZ52PH"
    "/EqRq6RDhbQ5cIJ2zoEuGcDV0S1T3oaTlz6xuetADVX9lv3JjTxldKJ3L9ldLF3KAr9bbf6Z6I85rhRdGIDxugv+AOVytmIbJYfjg0TW3FTmmf"
    "r+vSDVRkqwWwMGd20zTMDKKBpo36URNhS3eRTAgYqRLNkE9b1EnNXNvcs/ZzemSvcT9LGvezuHk/i3fSI5+aJ7E5cwf6QiKtYTFiQKz/yWGsro"
    "egP3Gey9mXpiDAwPybye3h25njYoxjxacrQxpZk4CZ/LMWkqxZU21nbb7X5XtTbnjYxdmgG6c76MaNr4zbrDzB8drx/P0Mh6ynoUYS4Nk3FNcb"
    "NMFfsJU2kVELu4IbLNMaX9nrbX/6SLo7mGgaT3NR1LiWtj937dNt/g4MN2PwYOTG7mvQbiwbNp7AB42/Vb9xS0nTHbTTpHHri7ffplotc8SmAb"
    "h/akfJaF7LW4oyA19JQTcNp8CtKedo9pw9d9xG5czKUXG7otov9wX1tHPzkUo9GNox4DIa5TQDWt5iCY8VbQ+iqZyAPMOIizpUIJZc3KH5RJkm"
    "2x9ckjaf4vX3a6gB6i8Hy3iWQ9QdWYX0CjY5jpd6EXmWFSM9jLsrB2bTm+K7GtZ5FfUbt8HkaNsrBKSvEra6PkZD/H3Bx67TAu3xmnZ6k1etun"
    "KS6iRHUqZu62PK8KeOKc37f+OvNNjJkGLqhVx6JERW4GcFiTCyhYL0o4G8ebsaURWL98UPA7z6V/5ITSF3JQxS3+nwkc1uCrpnu5iVisNuNSLg"
    "becOrJf8jvgPoArsD/5J9KTvnGopjnPpwH+u572nGCFgDzY25GRez+9nhbL2kbMCMnOfL5YKtv4ZvGSwcyRf4X9hSr9rx+Zu2GCaz/6tmtY6VP"
    "F2wLWfZEJp3GeTxp02br64THYyEDw5oB44sXNu0ctvcMmKLd3Y58ASH0ZP5hzEuQR2xL3ImCJdnV2oyHXlOfFffc442+qc/KeaST88ePjKwc+5"
    "n9XknF0ONRA4yoHnfOXg59zPanLOLAe0sjeP2Wqa88UD0mDnXH1GZz//+Jgr9ZvK97c+vPreaUTeT/yTETRUCSv55hma7/qOOqdjfUPzTPU78D"
    "My0oyrnL3EXU6eXy2nzK9856G7nDrfLCfNp+VMUnc5Md9VTp5fLafMd7VHZzm7nnJ23eWUET/scmK+q5w8v1pOmW+XM/Z8r9jzvWLP94o93yvy"
    "fK/I870iz/eKBu5yYr6rnDy/Wk6ZXymnp39Fnv4VefpX5Olfnmrz1ZqnMJ6yeKrYU8OuCmZSFbczqavDBBxA1XICqCU2Zr1AYItOvoRt9vJKCP"
    "rcI8dGnaK3AdjTbFaIY4T46Mv+WgFHgEv4FOMHegPw88MCkh+uxuIiCH25yPU1X8DV/0f5xyO4weRIKgfQivCTOY6qRZVVh5jvqlueX/1wMt+u"
    "dJ1v1jrNp+3azHcs6azyDGJ3OQexu5yD2F3OQewu5yB2l3Pgmf/7XXc5+113Oftddzn7nvGy7xkv+57xst/1zG+e79vzfN+e5/v2PN+35/m+Pc"
    "/37Xm+b+Kpt8RTb9uaZxJPvfnmn8gz/0RHnsHoyDMaHXnG+6FnfB16RkzP/JB4s521XDNKW3XsqWJPDXsWjIAVzJlx/MUSlLHAj8Sj6t0V81yI"
    "BU2ucqQz6MGVHS6u78QBqlAxQMW76Rz4j1cs+z1ixvlRztG9eFhezeUxf65r7IQ9CILjwUQC1JPZyjeUDoaeIWroGaI8n3TgWSIMPEuEgWeJMB"
    "gehqjDEPVLDlEtloae+d8zzXtmec8k71x2MhE3HDXAFPqNw+MnYNoCqDdfGeY5BErgh+VYjS4gdcXXhwDWuuVOlNdTBs5kY9Z3QHfPC6mRMCv5"
    "mEafA0SKOVy04E/5UIqV3xnY0UrNHvxeTJYTrzlNqQ9pEBaogHU8fypmz1ZwWqJsiPiucqEUF42CvqV9wfFHyGn+SxpEugkXKTaKtCcw9AfUh5"
    "exEAjyoWeGQajBqTa4ZJBu45L+cPNL6qm2YCt2xFuS4dw5mGq/KPGaTwjF1WZLHcSiIzxgyR6JDQ0K7ABLHs8FqpT0Thw5hiRyw257JwuckguN"
    "N0mjDGq9Nfen14xV4tEo1ed8cEURbmtPbqEI24fu4/mTSJzgJe0jI6GMXSVKfVXMbmuVIQGULr0mM3AkRKbrk6giNdSGQboV9kM9mLD+BbgFSx"
    "QfIlQ0JGds7w3q2Exck9ZWuJXDLyrcYlyN+KgRlnprBa8b0EjRleatQBLaFHtd+mSfpa8JpqPKr5VsdfkJZDemLxA/veq3mAHOb9Anr9B7it/A"
    "JSdLaARPtgM4mYiJwUTcwizeNCZaMKyeE7/RC7h0A27WNIAJ6QXumST+c3GgnIarxD4Xhos8/TB/xOillx+DxliItDHKs9cYsxE3R/nuBj71sp"
    "wBbGE5QYEuhQQcIV9kgToSPNdxIZejBOa2TnKNA5pGMQadBuGb6288bUbJs3cWRGpoo60AX5xclPggNL6ygcRcfA5TP3xgEIA49If+c+mgDhrh"
    "Osc/x19LADhr1JQQMvpnScFs1jUc8QZL7IUOevUgJdVZ4LblzY0WzvSpTgZwJYNeoCIClZQGKrcXuGeS+M/FgXIa/lz7XLjelbikHryejtYlkA"
    "BntytAmeVIlXVgUZnlXjdnN6plEEDe9If+c+lgHTQPr9bj2ahUcqIQpiNbqWYpTzEmMbRQot5jCXMJpcfMlg9EW5fBGVFaYqRIetRTSxb/2f5R"
    "8Gw3dDYNPrcXh84mwVLFwVJZoA3rrAWVsM8Gyxw4CV/3v9nNDY8LdwxAOdRR+bFk8sQvYIYd84grmHwJaAIICMA0RO4gQOhVzqMevUQVO6GMtC"
    "gyrobyA2MI4K8+grZuPpfqUhAa4Y6rTounsobwBTrcqxzaVGVej45oZ6i43z0ws77Htp8O6mBVltePiRdP87kC1i9wuJZkeObmU20dXX1a4Ir5"
    "+IhEHb+NELEa+kSsQHNimgE8n6OKj1FQZqySqP8DYiwqCXP2D50EsMd8cS8TAP4HFyXM8eo0A4DopBTGkRknMBWphJau0jmwiEPVGJXBpWBk8j"
    "2ouJQkWc5GqD0lklpFSmSw/3/2WYiyMOkreQr0lNQxWweqFLQScfyVi9Ja6lfH83k2B4kpEIt5A4xrXYFC34qFuQC4DEyozy5Q+oVVywwjU5BL"
    "XsL0ewfRhBb6NqjqDaoW5KLXgDGlt1GeEnINSCVCd4AqJllYyTqpKlVnwWbv6mr17M98xhdbLGaQ8SjYskAnAp0g8iOoMpq6R+MczVmBGPc1o0"
    "LIV4IVXH6jk4DUoTf8L9BvsmuVIau7or+UTflHFBbZlxkMBODawcCecJBxjap/hIAPuZDJpJeolqavBN5Gbl5FFblQZmwu1aceUTsNAutesfEF"
    "EOcgBowATvrjc347cRGnCJH09R0KHpAMuD89hqYtqkakRFsVqS8zJpx2Xkzux6okAIkaoY6xvtPFY8Fk+shrMv0infxSjCAkivqJrOmqGpjo/B"
    "CyE1a+bL0CcRM5Fxze4gWEJMpQcT2numDkYqhxEOU3r+Okmfk1Kjy9KpdXXJzrBNcm9Kes0ZJrZdY5++GxKCHP+7KaTYyLvqxgOFe/09J5RkHe"
    "LqHnzsw8DC44XcxWZi4z3JhZwOKFuDPjyk3PrffiafkZubiW/RshigsPphWgXkrdjX4ms1PAxFigxN8STErf+ERZQDRL0CTTJdF5ahRSOaJ86h"
    "OqM3TMppkQnhu4GEaW8OU+O4PZSGSxb0GvYRnkAqb5TDPeAinP+MV7aIAFKrqRi2CYZ+OKkfkRFA1gICQ5QggNFRNVxcjTsBvNeH+9RtU3+sRz"
    "OFwYP2I5RrnoTGDpB2JgRyS3iQGB6Qmq1voyY0qPOg2C5CAVSq5/OVvdL/QFWglPjAtsdMI5TV3yEeitI/k+PCE+52mGBjvYaqDhXafFWQjfNl"
    "7Q0+dQW/Dt5QAkWLWkbKiRBm2J5uDSawqbdn0TiMjzTZZG6qjJe37ORLgnecGX7Lt8NXsMMqsVGsocjfHAsxAfCdY5sCYqoDblz7WSmqH85Pc3"
    "8F1iX8pAdbfl3dehp1zPxpgTIi686bfpb1GMqoEiWm0hqbUjElXV2CmzucdF+B292jXoMKYhOiyzoowaMAid7QfPpsPQ2V7qP0uaCkxf+ewBV7"
    "W0udBcpcGS5/fGhh46en5tXIL9bbai6kiw+kctifZybEm6A/mMHUi8/YnCvCMptctsfTLLqfp2EFk7iKwdRNa2GCFsDisOXGy9mSFBH2jKbNaQ"
    "yN9EqMALofSNIC43GOcyN6KyRiTSIoSb7nj+GgcUYBg3ag415O3pskBZRPfpGDQNtdQo9RMLddBzO+i5YcucFPkcJolxOYJVtQzEIeFwpoigT8"
    "dNoKI6nr8Go0SN4NOw8RceNhaoGDSmmx/kpp683BTGTs+bq02Jy0E7HGMJcsdDewWq21L81I7hVCsM06I9N26lB7GZnyc2g2FKhWPqmoTSonlc"
    "KeQm/+O2eCCBLZ+cIs1BpeSgUrKRSslArFDxn9zRopGpr/l6/DQ/gf81TtLTTU96lFGSJAlooxhnK1iFRmc9SijkrP+5HoxEo7Me5RNy1v9cj8"
    "JJg7MY8PYq/85XcCfZI5dIOwEvPjuQ52BWndjrOhbm0RQJFrBwue/ZHMzaTJs4bv/YEJassZjLoMpAlC27ykF0nJFjhjhT5RWSMxZZUJ6pypnI"
    "7nPku1v/yHe3/lHobu437XvftO99UweTl5zxlK3rK1s69JUtHfrKlg59ZXMI9JAz7rI5RHrEGYccT+WMXTaHJI88k/jK5pDlMc64ypZ46y3x1l"
    "virTeHEA854y5b4m29Dq5x5UylbF1f2WJvX4i9fSH29oXY+xVi71eIvV8h8n6FyPsVIu9XiLxjSOQdQxwSO/KMty9E3r4QefuCvwq8T/E+xFtn"
    "3ipz1xhuM9Gbn80nQurrSoZwBwdwdp9dCxUHpZPzGvAYY6Ek+np6nc2FoANMRuU9Oz4pGQiMHQMpGpxHBd9SKg+xoZtDn89hT0zVIYfIEPlUyN"
    "SeFVfcnyLlB015HZCz5boSWmjn03RSPhAkcDNRnb5HVKfvEdXpe0R1PCJkQ48I2dAjQuZD9T018Z+DyM9BQeNfraBxFBaNc4m3/ZoiP7AfgUDT"
    "JdfpsaR+YIsPqMoZ89YRMZ/XACxU8OZ34/FyXjJPkXErKvNDtH1gMwTovxUHdQKv4A8UTGNnPk3FDz9NwZA0BiztQQLoMIAdBrCfPoA5RTV3qP"
    "UTt1Ce/IpIWhZK+6qYjcSC16sCtES5sZvxistDSh0gjvOV2RDvdjIu+GrYurVH+Oe0+C7E96UEEGILtf5jM8d/ZPjYtyQ3UiPmIkWKbnJHgZTm"
    "TrLdAtVAA0mhwlJASUOe9zZI3HX6RFFFn2gvxPinreTka+Tb1nEKN3LNurfIo3wIGzQULNpO49aFqUYDSnR5avFM20TYhMoU7aKOGn0sU6Xgp3"
    "yrpynF5MCpxS1xapsJUJHob8OGai0N9FBqB8RtjZn1LxjzFxzK4Iu9vUwxLfSmhuBS9PxJKE7wkvZ6U60kQ4SPziMaIj2WQZ+kRzhEeh2Dd/aI"
    "h4izcbDMHgERedZ/8iAichAR2VBERE23XElRBQbc+aTbRGjEgxHQNBf/2X7wbDoMne2l/rNPU3KEDH4BMEcQcuERHiGDXwA2kYTOxsEyewRI9O"
    "DnO/mLiZAw1QWH+ogHy0LbuO9sP3g2HYbO9lL/WdF3YdAGpiqp3NfTcfGQa3jVm2z8gFQb3YbpT3g8s1slWPLfXDJr1lUjoaGVgxd4NUmo/TN4"
    "QVpXBq84icLX1RUyriukV6WEzkzhC+reInz+SSiWhALYuvFnaZcoMPnO9vuhs2kaOtsL3jlJQmfjYJmtD2af9Z/8WgkEu1mg2J2FhWWqLEdeVZ"
    "bpdQG/hJFlCfTznO1CjqHhgLvfyBOKLDRLrGPNPBjqMeKqkckWTzRDrW+NXI4gMLMg0vlyBm4nOxeJrfZj+KKM5lzcIUrevo4rr9AcJlyhM752"
    "op5DggVXTVPUCXgG4iYPDFv3KgdRDFQwUTlSPUVlvAES+h2IZ+ict9nsfmVe9NfyCtRbdPosezR/Awu5W5Blnho5Qj1FZ4E9m9wE48KP8fvIjA"
    "s4jTx5lQaYyJyF5tB5nwEMslRpWROWOkqO8/EjzDn6d0wxhTH7ZY6URyF1M7malagjkpMfvs9XY1QA0HWRfwfZGP0W0PBpaoJrdZJeGDWAaiM6"
    "VYKVaWa93UNOygiyO6jYSTLKcmy/vEOwhHUGrptB2xGETEE3avUElSOh+SeAfK/mMkR9NRu7UTX3HAOagvWgegK7QzVbK36YuUrLxOwIQS0Q/a"
    "2lfAf5rEw0SaVBymSxIuc/5HPSMoWKBukAUkKD5DzkC9pwhM6JzvgvNPdyQb6eRz3jeALUmrtnH4oFH+20tJLMEgoaKgkRZFGVSKZBvwVULWZM"
    "RErmfVjO8P1lUixRVVopG8mMC5bWP/hinJeFh+FrREp+hpoq8H1ueY2IlP6KIkdWQKLFKrQos3akS0FmnNh79ZZoNDfVXIILrLpLotpLonoDa1"
    "xvXwWJqh/5lLdVCT1gyvZ87XwC2jgFzwP+uTjLf/H83fVKk1I9tcZthrguqau2+pqNh/WX1Pt0orj+kvpqOwdoh9B6Q5DITOw9gPYz4UdAWxN2"
    "DH3l8/OJ3FfD0RLNndVIw56K7O+3HuNtNL+kvh5hPhSVKI+gNn+Ixgcu6etvY1Gf3PeMVTeFIUBCJLPZN+0tcahhsxrUfNgWxrWj7XOLmocheF"
    "uqUGNCpYdpxRVTAV0V50FcZ8zPcloDkdUmjqJBw5ge2/ETHT/A2gX3RrPZkokfQkTIcf5SBRc/b6FTAHulfZLrX4Be0oh2QS0IhE3oiNkieVCH"
    "dL9xUuqr/QU0DsBRvC0Wtu107yUN2FYbNA6pMvFUigyT4fTHSgpYoQtfyVYp51h3j44x3jg/wjr0AlbRH1D4EKQBuMgjVf9PWAAA8HT2lKBWyB"
    "faaXJJrUe108jpWt+aD8JBuxAOCjcdM/hIV7p7n1jDCTluDrpI/1ZdJGjSC7n8uyixIVDEl2jTchE4iPaATKkU6oRbkM1C8SgtP7FUlJduFq2/"
    "3/ry+hUbc/yH8Q6kNPo/VUqj8c4ijrcv+BK1DZoGHhc6nfPk0/N9HiS0DhJaz106q9L7awjSPsV9qnJTH4PwOdhIyJjZbsgcpDtovt0daJliAS"
    "A6pPtP1hxiv/KVrDWVwgQ6yAq9LEaXD+p9z+e0UYGfaELhYkytla5HpsW93KBUPkHV7BKR7XfydAwFuuRMoRbQTRJuRUvdiZW+cH3BcObd/PW2"
    "UQO7ryRukuXDQn8rdtT61VVvGxZrhMWgwvuEhe5eSeRMJqdR8yTmfKAJpgVjVQ7abcyqUa2m16hAfxUTEMTn/fDSyqj5DgQbGFMp7KdgMqrRRT"
    "zoDf4kvUEiM2hqDlakBtvLCmotwQ85mJHZ3AHcXJZw2ZMbmTibjVWLfHKCcsBnGe6fzFUMLmzZPqr5Z0/arOsg/MBI94LT8VIvw+SpUCFhXr5h"
    "MnentKhH215BoAhIMcvkp4f1472gKKpsJQP5Bjz2p6jbDvbeBR3zFceuVf3k/ywBmUjhuEaW8ViMKV4iMXKykpKu55akaoOteP2slNbPSr369W"
    "ycbGla4vMMSuF9IzKMLPgJb0knebZ47riUDbzL62u1jhPBWyTEE/X6V7qK3+f5NeFsIKNFDcndtpvds3xSop7jpZXRXE70IOi5CyOEUs68fBLC"
    "nGY7OBPxzaxOHQgLPAiEE+4PA6GGB4FQw/1w7N/XYCIcS5ccXyXO72eFcj2Qs2zQR2TVYslNd6zfPVjsgv+FSfLuIFV6kCrdilRprx9u2uFovW"
    "1Dn/oiQ3rlPLsBMc9uQKyz8bmKZM3Hx3wq1rRT2DpxyTCR2U7usufR5+l5BHp6HjmMXuKpMo96TOJRj0k86jEOKcKuR4iw65EhNPJdn3YbKig+"
    "tZPYo3bikCQ08itqKp7vFXu+V+yTL0nC6igV9RXP94o838unpuKQLOx6BAuN/Eo5I8/9I8/9I8/9I097qBGiaqDM4tI67LqVDrtuncOuW+WQjw"
    "GAo1nkcwB93/GR4MUYY5rJNCKxH6c6SdQOeVBYfeokm80K7qRjAV71GS1oCPDxB/obLUpoFgNjio7/KP94LLT6S1OhwicmADj06C4dhAEPulr/"
    "al0tn36WR9/t1xUGxOjdo4okIIDm5zlHzQNtJxcqrTwsOD+EoIDiQAkG8sjgXO+VyAIyilFFIZA/9yD9dxiiDkPUzx6iWiwCd6kI6JP+49ZRsG"
    "59C+v+lWM1uijVPxExmg1eDA0xojHtudD1rORjGn2ORwRQSv8JEbRpVmvfjp+cfXtbbtczcDNNDT0OYOrea/MYxnUEs7XOeFXc3Cw1WuHjfFKC"
    "sUxZ2ya5odwhb66q2m3njtvbuUGeZabQnSJBVe004JZAZgjcFnfpYPjy/El37HbiPEudRHx3bWZNKiqSO3sa1RdMmj4tjIk8LQsISF7xHvYIDw"
    "VQ/j0C8X8qIBOg6f8DumzgE7UDiIrS7xkW00AHTZVYggxU2BkBMpDCDvsr8Zb00XrQ4Dx/EjoQvKS9PpqI4SNBdk6SCnKqsAUDeGPQkD6zJSHR"
    "+uZb9wKyIYviA/ykEx81FP/b3ksEECjtFOq6AX26bkCdrhvQpusGlOm6AV26bkCVrhvQpOv6Fem6v4geHRE/O7UJfNsZ5JBN79JY65lMwRoy09"
    "4uGaRP5xJGT3oSl2xFwC71+6cGAR9af+g/lw7qfG+uc3uSrTODeTuQGVr3LPW74AYBN2F/6D+XDtZxPfKqOZ6NSsWrOIbxZqVeUZ5iDEF4Wy4n"
    "4NpCvAILPFjss/FmOmdhkbOwwllY3iysbRYWNgurmoUlzcJ6ZmExs7CSWVDG7NfVMAspmIX0y0LqZSHtspByWUi3LKRaFtAs+5UUy6BcIMzE9R"
    "srQrbRER3MKm4rD6ah77GJpR7HqxsbIcweYLiWlXfMAqZJRg83j6uxCk3kKsFt48QYwm/D9dnibq0+G4xrQmlLqrOpHIRBAKUaFIsuIG/E/aLF"
    "ZM5EaVXWK+SBMIk0laUU3NStuFSbShKhNpUnZdp0hhZpU3lneTG9QfkteqEQaFNpIcSm0lyGTSTdImwM0gPaaDjqP3tRlgtDhU1mSBE2mVYabD"
    "JDS7DJHKHAJpNSgE2mlf4ayRDyayqHqa+plBBf02mAEc1Q/ExlCak1mUQi3xW8vLyHR3tN6qzB45iDmyqtqQqB20wYzpRe9mo5//aYgUAayfsL"
    "MVFMyY1kMsk1I81E14wclF2jGdd3nOgsX7cwn6Ok2MjLoxIbuURqsan6QCm2c4AlNlVikz80VNh0lWgFNtUKtM6azNIaazLnPRp0oYRGpiG6Rj"
    "65FFxT76DE1nSOFlpT3zkosqZeS2qs6ZIxiTWZFAprKokCazIh9dVU85byajqDq6updxHiajIttNXMEnul1eSviLSaegsuraaSQlpN1T+RVlNv"
    "wqXV1LsIaTXSE0FMiZZdaq3JDKm1pr6BcR7eJuL1DzwhhpBFORdYdejGCZf41dj0mMfS5xnE4YRGpDMANQtNf2EpsjHFGCZIlltG5iiSVtZ6i3"
    "YFJlxj3+U6NbfTYmE+FRYUgq2/u8dCX77+Zjy1v/t3FREfkBCbLZbz42JMbIkkxIWqANwjRH0WZbXuPy22rKws2hQ7tySBwh6ZhkRb6pqpkypC"
    "/7q2WSoTWrv3rjE2vgYN/Rm+flhjKGoQVKVtDdQZmTeV4WkoxdNQjqehJE9DWZ6G0jx7lOfZkn5NS2x8S4B8Szmblpo2LYVtWqrbtEPOP0GdG2"
    "gggOM093oJ0UtrMDTUaBm0VCLYlpbGntpsr10jTNo1wrhlI4x33GafmubGB4hsXk5BdhesVoxODtvmfExdgjE605KkQdDAFs48JLbDmp0T2InS"
    "2aCBX6Uh4fvNDKmtr8ECe73g/8VwFJyWSEOEqdVTo8d2Gpeu3vNTU8JYLzQBU7CjEgZXGs6xLWozttU7RbEF8Jd/taTm/7iNq20dFYlNdABaMj"
    "bXHbyS7k7HunYDbxS1W4rsciDdj2jANkn87Zj8T4TO35LTvwaxf0uE7Jas7JbU7LV7e7seE7X7JoMdr1R+M+J2mLodJm+H6dthAvevR+He17q/"
    "XXNP2rX3uOX8k+y4N/3+VO8wqCSMq2hztjnpO0z7DpO725zdO/3bTwD3U8DdJPAwDdxPBPdTwf1kcD8d3E8Id1PCw6RwP0PGz5HxU8P95HA/Pd"
    "xNEA9TxP0kcT9N3E0UD1PF/WRxP13cTxj3U8b9pHE3bTxMHPdTx/3kcTd9PEggd7KHgiRyL43cSyT3Usm9ZPJ/EZ3cTyj3U8r9pHI/rdxPLHdT"
    "y8Pkcj+93E8w91PM/SRzP83cTTQP8zj9TE4/l9PP5vTzOf2MTjenM8zq9PM6/cxOP7fTz+508zvDDE8/x9PP8uzsYB5LvDXqn+Ei7wzn4nz6WZ"
    "9+3qef+enmfobZn16Kupek3mk46gfIpF4Oe4DF/vsS1v2UdT9p3U9b9xPX/dR1N3n9MOwdhr3ffthruXT1rk28CxDv+sO7/PAsj580CZ5RhrXH"
    "3IB4xQ1J0w2J023pzPBOiF5BqO01twIKXxVnvfZ3aunu7tJRFaVPx5X0FrkWpTDWwKYJsOi8obzJfsAp4VbSF+FUOhWbp3Mw32LcPJ4AZ5K4yI"
    "h8eYzT+fG8UVCfdKtIsjCRvQVZOYXGG/hTEXbrLmtNWpY+LGDLXaPxW3KA3+QTiVM4pYhM5SvevHpasnXDfN0wYzfM2Q2zdsO83TBzN8zdDbJ3"
    "fxn+rrm01c160M77kLYbbXvtPCdxS0/8rl1/L8sZeAuWEwwwoZifI8QWLRiZ4luhVFKMCxlXCFk4Osl5MzSNxB6dBgUT4E2wNN+dgB0JqFOko7"
    "8B+PlJiVyllS0A0QYZUgd2URTsFyuqS96W9N2G+F2Cwz7A/JbyFs0gsw0vG6TbvKyGF93qslqokKu+4n97fdXi7IIQM4vLsJ2ZcwOqe5jsHqa7"
    "hwnv9d7JPZHevTEV42CV9IJVEqywNFjZveCdkyR0Ng6W2fDWVM/WfQkVIFA37KcTr3Bz6YKweEFYviAsYFDvTH+CIgZ1MgZ1QgZ1UgZ1YgZ1cg"
    "Z1ggZ1kgZ1ogZ1sgZ1wgY10ga/srhBWN4gLHAQljgIixyEZQ7CQgdhqYOg2MHvLnfgFzzwSx74RQ/8sge7Fz6IXMIHnWd4PGczg2Z5P7soH4HF"
    "ey6ywf1zzRn4Vv7LHGi8lcwSPukcJRLsfEYNruTO4HMDRdjOx41xNfv1VTldVTK/lzgVToACbJ/5UU5Wi8r7vClmjkcCDHvxR7ZYoPPJPse4K4"
    "vqAz5kdyXYeytFOs3Q1Fa5zWkxBYbMuFIgKYJgZ2ttB+uMUkmw85Esw4zS5pmvnbhrajx0nuEx+fLw5siUXyLFe8a/40hVB82ezZa3TJiCZCrG"
    "vMp6PQV249i4Cmiq6kPp3DfFeGRcpjUkSBZcMyUZb7PJhL2lzgLDOkz8yHjXWdCaH8uSXvU+uwa5BvOXH1EJQqXkpyM5MGHQJCfgqTQT09DJL+"
    "Qk0NmPTGWJzrOb8no5p4Ij5/eA4l+Q3gZSCfNKLmotQE+v5L/+fpctGRC3cuotPpIR460Tf8LVY9cvoHZyVmH2ifPlFQjMun4CUe6QuZpXf3Nx"
    "V2IwtWo+msCcJ4BmNYfVm2p1lQsei2oBWPXbmUCBnC6rVfu/+aOV95UHaK5+IfF/fwMf7W9Edf89YdyzvycwOd0UTEgDOg0zD1kPOYHhrxiDj7"
    "z6Au8eIJxcpQRJVXGDj8t2D52VKEdzhptk0jBgRitQ6cHOR2EasG5Z2cJBZWeDU8nO+pDdjytPA2IKdg4r9/waJEXyyk3hRb85LgYjyaqaCUFb"
    "R0X1YpjOR9V7XKB6i5H3lbPOLHEPXo+Y1vV4DHE1x9Ar/sOsg/KOIPdyB7VlZr7AiLbwdDMX1ps5diyoc+vEXTa5Lyp34XgIK/M9SL1M2TBq5z"
    "NwhJ0Le7ncvi+4DLPKe4BoEIjjmHlkHjFPcHsnzZPVaCqO8MnCqka02zwTn1hXIzhKV7zlG/kvlmSYMM68LCf3/ENaJ17NipuFHI2MM3Jat/M/"
    "FLCYmDme8XGGVV3JhpHcXaazfOR88DkuGfPidlo9w9Mv4EUYpwvMSeifsq5jtauFSUajAhdr2fgF6vF8AZBi+hd4I65WKHBeSO0KtmgfSI/bXs"
    "SX4f2X0FqkU5ArMF8A2VebDIaGW9dyubD18sB/rh84lw7953qp7xxxVIMkTD57QGEb6qymuYqfnOf31s5jkV8bl5zDDD1bUW49dGaM8c4VPsZj"
    "TWGZEw4L8cRvO7TgcPsBnVuEaY7bRtM8v8+kZfIzbL1h8lkYDrGXs9V8QdUL/gPb8mJUzq/Le2rumhVzYtsCKuH0qnx8bj6GfxMw6Xy84eZj7Y"
    "KRW/YG0soovuL525b0No9FjiGCv+Vz3rv+KlnAZ2WF6ik/e5JuO5gxXrX9EJFg0rzN5UqFI/1kFp/zxZpwumqqGiSkS4hm0KBxaMu0cWDNXuPo"
    "tHGrwNZfmFoAa/nMI4iGCWlxn5cAWFc+xuJaNW72I8MxAQv/8Vg2mPnHKZsrLCGrAdZQ0m+AymiAyGiB+mlQxshTxu3MY000jFEMK1h/fVa2n1"
    "Z5gQJGrgLuo+Y20mxqoNfUQKupgU5TA42mBvpMv5Y2065CFqeNr0war0DixiuQqLeTkMVPQXOJT++AX2f9mqqyseGn18CV3cCN7X9KbDxl05VL"
    "FfEyB8iL2C9A82ZrbOVajJQmT8PwMpsPXtvSk9pZaPBfYv3esp89NZ0oDBV2zCwX725Yh8C2ia6+sYHKOpJ0kf0E3MFSwSJ/VE6kTqM91YN0Fe"
    "o0dpK0aX8Nd4Ya+aDmq+l+4xaWNr6y19t+T0i6O+gzjXts1HgnkW6/G34ubstZuayIDJ2AZvh0tB21IfkEQ3iokTLOsHFTGzSu7kHjT9hvfM80"
    "3UHzbdwsmonqNNbTaT2O46f847Z40MOJkcP3rtfL+5wCzH660M72xGR2Nuk3/q5J4w8bNx9Dkp00lt9HJKYfB0zVJhdNgf/0ORO6RE0F4dO9gP"
    "HcgH5aTzWwcu7bBk4nXf9TLVKk8VSDFum+rfc0UomzCV8VnWSPnJl0ApAtTlFip1owaFhIUm4YHIoQltAZgJbAdT/7RnM3C0W7Lj/XMyQW6n8p"
    "vmnc5X82z1DaFTbON++Pghp5dl9OJ4wzKPaA5QQU8MGZy6rxPbiPygkOf5zhhVEKYCrnJ60fm4tD7pxia1FBs86IIXpQ5e/JRmPkGD6f8GX9qN"
    "Fl5lbJe5lpH/deFjW7LG5wFXyNT9MVVpqYKAXdhGNclgJ+ioFJRjfc6PBpOgMwzFTopX2aPgJVfiYT+k4MnpaPWoou9T1hsfuesNgGLtUigHsi"
    "Y/c9kbH7RzuIxG4WKfUEh089weFTXwCiyF2kNHIXyUDfWlT0vifuet8Td90TK8mlluXTyqooZfnFrQwMsKeWEk8tuaSwfEJYFYzxfqO+x57mHf"
    "ubd+yp8NhT4bG/wiNPhUfDcAz5prHiXSpVFdC1VSRPC488LTzyt/DAe3ue4XmEp5K8UemdiNjj+3sUiVXEZzON0lI/+PBJZKRegw95LC54My4Q"
    "LsivgQSKjshE+ciPtJjUKdrwWd4ZEP8zMWafXwP8BcmeMg3cawG9hflTLG45ssuWoFpfc6rvruxh313bw773sw09Q9bQM2QNPUOWSwbLJ4JVkc"
    "Dy61n51axIkXqeSHSxu0guhauKvpVfrMovVUUCWcY7n/76nlG07xlF+55RtOf5QD3/B+p5PlDP84F6ng/U83ygxFMbSfenzSmRZ06JPOuiyLMu"
    "ijzrIkNYxRpYPRNB4s0OSKr4h/Sg+hOpOM9QDJuGcgacVub8soShwAiQYzy4sSn99BoIGopo8248XkIAw9Vz61ZUFIooQYE1GzT9VzzWGHDg/s"
    "DBlJ3BFTX7ISymy9l4NF5tWzDKJxdVEYvyKz/5dZ/IGDI8jCGHMWTnY4hvRexZ+LqL6pkGPbOgc6mIIjbLCVIJroCFI9ZzXomlJS7VbsYrrgwq"
    "RZZ4iEmZDXEBJ+OCr/SsW3tUlU6L70LjX+or4c5bL8+E0JIT2qkAMA3klYKXaJzQKwx8OWY090tHngYcALgcqmMq6auimI3gOpuWVvhQ6l+Ik0"
    "5W4lUAdguDvDAFq1Pcj3C7HLPQD+bLKJSMCyFTjzsa1OOOavQK6Jf5ADSjUmGCwG89f149p+zRYI4GJ0dIqssCIuz7dc4ZjEXY1bUADgQSveHc"
    "V8U2Hy+AbQBUL0q0JD+m74gWdhW9g+5n2KigIx309uJjV4Vq5BTa9wdQxQLuipQKQN7aSBSQ+e/BDAsSceWN4S8xf8nxs4o+wLRGSKQotqLpNq"
    "vMsOoLBtyC6jxFLiEHLcwpdDJtEFppu6BJsZCjigai0VWRnYOO0jVo8Y22U4DIUYDNsBziwdjdAg9U/W1rD0RthJoHxtt6IEORvf4OYYU5nu0E"
    "HITAYyN48B7n69kLdrKycfBLrLMWi8Q6myT+s/wVPsL+ZLa8JporMFsDPUurTqDkimZl4xIG9jOqi9PftxW3G0CD9fxJpEzwktaidkwPJ+gbQq"
    "eP01GicqTmQf1Vadrkql63yVXxsMlVUYNyYYiMGfK2hd9tnBWzh3IlPT4F54az4zGO0/mU63sCs4Vl6x+j2VCLeKmqVSg1lkWgamoo2zs6vYmi"
    "oM346gXc6AFnd5oGHOGBe1o91TgXB8pp2cnNc/UEs99WP7C5dGBz1cDmgoHNtQJbI1V+okIgEeq7mBXAhpqtETCyIWsTnMfXs5VivpHIvj+H1x"
    "JQVAvAWwaDAOAmcC4dBiAzqe/cU9JRsyuiF6iIQAWmaaAiAvdMEv+5OFBOy71ongvX+5NWTVP4mOPra2gJ1+TbyT5lI4VsgJHvbC94Ng6eZVXa"
    "F+f4//fNGmVEUjlGQEBNYBeqJstAKcXUMCwBUggi89BpRd5B7f2nxX0lJC2nrEHvlvKWDJfFZS25WFLqb0qpvyU5T/X8P/Kc4fWBoZtHHPckbV"
    "KvM9kizJOY84EmeLxnPrQy/NRLdlZQbcxApVwcGyFpHIoGxuFE2T3Y54vxf1W/aKvsHvufw1M6pNZ+98XrZUcp/6ucgOy+A6VTuX79E1XNaeUp"
    "SVxoHE90v3VORGztn7oxP/2uA/9SFble+4Tj4TqkXBR3HfiUqoj22iccT9ch25IK3sQr0r3eCcfTdUi0xBXYofoi6+W73tv1YB4WB7d1aIHL7z"
    "na4xiXOrCavM4F4GQFgOhr7uTMlOj+R5hIxotCBFgEtYkbGIfLmRTqZz84BxkaMLTKPSK1MzHdOodmZxjwOxiEQcrh0+kwDDZOw7BfHEVhQwLq"
    "LmSax13yAzGXvMnGD0ix1Wsn+hMeTfZWKXz+N5eMWjUT4bhszkPAPI2ZidfhmaxsD/4qJldjoTN8aWW01gmtPsQSCnVd4EJkOvHK3gvSujL04p"
    "oLkrpCxnWFdKHlKtu78AV1bxHVfc5fRzPU0VN74Z4a7udpGu6p4ZsnSfB0HC6567vR07WDxK8hHord38t0i6WhJdxP0037aW03dOEDXBSGmjER"
    "iNw42HE1BNDJEjX/ekw2wK+X9yjyl0n5A4j8k2udhD9L8R3kzbTVE436qCwFVkbQx+IWAznK6k4jB/FBv65W6+qkVzewxLWVFm02dvFq/QQcjG"
    "/a/fESuc0qZjpw69kGQ3rLH8prsSvJNV/6TAkTqHspTx3sUBz1SuuT70m0lG1sQu2P3Pm9yJ0fDz35nusjZz6vmVc5iliulENFpHhigaKhUyWS"
    "g3I6y6mokPdL5pFiW93yAXRDtSsVnS6j4l5hDHC/B6Y4vq+j9qheWo0rZmmKwceg1iE7l3wDQTkzOLAJHf7tahn0PJ/DU709z31iz2eNuv5q51"
    "iT+X1pOINGrLbBDWdoocnrZPojxtzN6eh7ZqunjTEk5AxWeyTzIpt/45tuWmvguFdaUE6nvahD1YTMUEapM1srM1ciATG52IcCZn2y8HsJQoQL"
    "lLAoiP8OL5zk2RXkyZ5q/Zi8himZxzyaxkwx3PZ7CCMWqD5+p04JsDVnI+qIWBp2MvkLUnJH7RuKdhJN1Pd07rTrzk8GntbqafVDf2P9AOHOJo"
    "AZvSuhhNJMe30N6H7ohHMyL4Fx/35hpP8BpjtV8CnHS33avK/Qy461XjbI/D27gpmJg9VQ/PjZ8QSWj3i3YwiBOiPJe2zgMF1ye9rx/G4OrcHK"
    "AyjrOLuiNwGvD2g5AxVhTq9kMbPBJvVYzfwC9AYrGwUrPxdMY5tkg3tiDqwEowQvYJ79Bs5mmvcSw2yDq+N/lkxWmpyAvefNIivsTIb0NfNAyg"
    "+TRmaxwLWzftWXUPFMs9y4qryaZWYG3lz/aAZCp6i+Ta6YlSAqYrwreuFhxhuZefn9s4/T3Mx7gN2k+dsTsHj+Y1Y0CzxuPPMkny4n5ksD1R1U"
    "PkXEPeMEqgeD8qd6B8AyzBeuK98ArAbmpWVm5oIK9sTOGpP7CWeicQF814XdXljmYzm+oZlv8+/XY/O6t6DMlxt193Z1NQNF3mOwfd9NC+PUnz"
    "C46KK8BxDHnCTRJXY8Rb8k/Q1k3y7K0iwyGuxpmom/PHvLBGGNbJjIr8x+BNb9b/kKTPqPjtxKX/oIM9P90syarr7rUp9my4ykclQ0Zls9klks"
    "rsALRO8Bcru3y9xdSaBZia3l/Jv1m7MceoCRcZd/N9Ol0RtAnwMaTjay8m4QI2rW8XnGhXQRNmvm/7/ssTC7AW5+btF3lxkDwTmi8q0men4NF1"
    "1Z35Mbpaq/Lyag5UwqFoqDSsGV6wD4k0NwFrNMIOKzmIIahJEJeBjj3S+y5cz8lBd3oIYPS+bpyJF9lhm3u4C9ufEiF8vZ/1uWINity/xpOsL4"
    "MqBkkc+NT/UJZGRJi/gEwWTo6c9g31uagy1TjDUf+AUWpnb3+4I99Bg4Y8b9vsB63hwsv3aGPS0hjHBZvtQg1Hjhi5DYHKLIJ00FiTrs6dykrw"
    "5xj5nqfU+qdSQ0S1ru3l+j/+xK7GmYEKSIB66yYejL8x/ysLgtRnI4zMXRDyYs/AZmtiLjme+Yu43prmldL8+bCmnQvn7Vnn7VWL+qzk30WwuU"
    "kPS7pVonSxsvtARbPhH8v0uch+eCC8jErTkBUV/BpgZ+hJEl+FuB5D83HghOIYhySxLhRDqP4WiJTn21tVPYT8/797f0+rHrSyfkS49heT+DeU"
    "1WAWimywr4IRmYMA5+E4tn2M9eI2aUp6xfS6g+G0gA+yQOp2BUk1xKcEuqOjDX1aQKtE7uQEBXqF6VrANbtIdSnSlEhYrwUOkUotnEquIEoeui"
    "EiDAbsbbvBI5f06ugGady4bwBqNziNcvOUhMapAzuumPcvbHHKrsnknc4yZDigGcFoi+M/WMBWqkmeLwWAMM57ZZMhX34c6CoTY3DrXRaqgrcK"
    "hNhkPddIbaDDJUPccCr3xA9wfbNdJtNIrFELseyFrkZJcJ3oHsOzHoQWcC58GcijcCzqKgqCtYz+d0G0ofq7am38g9P03F6Taq3pSkReUqqGIZ"
    "VRqj+ntPWyGbKGETXH4zfUjWP9EycAE7BFbxMKUbqCfWYxPotLDD68Q9CSEXzyWH+Fz7sBEQqqmALRGqJYK0RHiWCMwSIdk9Csby6qQhXqmksg"
    "32boCxDn+fSMf55l8nXefrhKSF1TsZaOJziqFgL0SmsK5zhdKrztX86SfjUo4u/JAZbJT5FN5aWAfHuRxmzqfQUdqJ9FLiuT0QpOQ4IYNCTAaF"
    "iA4K5pjwFERrTTuy3UwoDp9OtGTi7JFBMolIHZDjofneaPM1YfXHGoVknGTfNoe1hDLIATVLmuYkZ+kMm5bjZbzOBvY65JOmQ8+6gXzeuOteHz"
    "Dcv8RdXZpJ5hEBZ7U2McKnyxdqVYgZONtryb3l/WKpY1qe43VWh4beFKXGBC9DQfeI8q7swc35P4G7J8bdW6oUV28XVwvbbFlDV4SOMilka5Pi"
    "BVCatugkBbVTEHultZAVZEzuE0XeAeBJoyIFSYe7QpXc8/xlOSeYY6Gxl8QEfCwXFYHDxhBjZatWPYdVzimdwVwr5HBj11tMa8KN+YTLfTlx6p"
    "hxaxYk+s7eaS9uOO/pTdrQqLV3wEYdUw/VSwwZJQmrL8tsLB24aLAWx8x6OX9u36ClkHZoLmy3KK50hScnLD1GfIiIh7S6zyvChLYsoewAsW7q"
    "zQ6/ImQF9DQEZ/2SpipF8a3n2EQdq6V9oiOZJnpsTPQAlujxKyETMzj/lb9EOF3AtKmo3CKqMo2yPDf8K+8LiFt3k11Tj8t4YVUq88pWhR7JEM"
    "KNEN8BnyP7sE54/Lucg2zvclXndR82jFVvPyvSz6p5QMMSNBH29mPTnb3Rs3SJxF7v52PIOc9AoMiHcZsv0ggOqBdCiT6MiH1D2zSMZ78H2A9I"
    "M04yRSCCvVsOCptyHjUusFGFbPDKUADSKiqFd+o2r5CdXc+6Y+hedNONRy/2WLrI9TFZm0jqlb02SciA/Cr78WOszZ/C5KdzGwmtMUTsSKHo3G"
    "prMPGwgJACaVevvVYBy1ak1WSlDsiLDujyve+pPNpPhu6K+TSFkK0AGsiuxmzN8ipbovtrzvXXmSdpzl4dtP+BwMeuei6izRUsEBQLCcWpg1Wl"
    "I3Jz/p4PGfbGM1YfTg25jV+UthLyop+BBqFE5q9nMG4L/PMtt2kAunLGlZteaSXaE7HThlUlF4pSd2kSpCDteRbWfc+WrOf+XrRRp+4FB5HNNz"
    "X0tyCdr/Xy69DEpHBDUmZjTD/yWB6i7Q8AtII+jWGxPRFo2P1CbI1HW4BbUZ8e7I2nm6jgH1saD2g3AXzQLL+dyuHAUEnjwcefWxd59M905Fbm"
    "zQRuKeOWNwEa73nD+vTRu+8Am3qCwIIzJjtUsQAlA3vplCbuz56Yrw+41+zBoI6CVy/LQX5Uvgq9gi2oxku97wBL/Ugv7NyFtNhmvKh0/9WnLf"
    "TItcr7iqAGJLwt5/+HzVFMREtIhd/eC0Escgn4nGBnncvFNY7OGMHmFMNWghDMgpL+5GDts41Zpj4AUc/KR2U710me+mcJHh6DZzsHWCHZm8qy"
    "5CNUCMFouSsmmGXCLqWlPzUUKGy3qN5mx4nL6atYgQjb+pZrYSvY00jbLMzxi+eOS9lqeXl9rReBGBH9/k6yWhAtudKvREwOrFqHumIH2gvR7x"
    "o2ArsjfsYY1DNqOoFQ0zDSrChME9BuZCcsf9I8nIt3NeobVCL32mIQHFNUIJDLpxRnxGkiUqEkRYCJhOj+OOyQzcxc4Ueq4JBruIGsO3utUv1m"
    "RinScbrGS0oIgHxFkuZkAsQEFNqOz5z+c7nNFKoq2FVAkUzZ8x3iXhU7YKI9WWoraep1NbAHtwstEzSDkTafkEYfp26sgdUZnlyoFVy61g7Ace"
    "sBuOcZgAExh2tFos0AtMl7PUFgdG8YVxfEBHUD0DKV/DifcMgw97YgnJvOLvLm6tXcA3EsB+LqfpsX8zSTcJ5LMymUQWbStduMSOQcVGP3St63"
    "Et0plafWFxApX4DDnBMYnoSKnxnLUmmOtRvqpCIgflLYCuRkvHaM1Y4xotlY7X6MqYHYzsIo7iiIPchMIJ6yJPHZGZuLJFaqNzGqt+X7g+oQtp"
    "fP+Vj6ZZU7pk8EIF1lDbtl/oK3R0AH6B2CwXDOjqnPkBnae3KsaVoHespzQKO4bEnLhqbvWN2ZJfqGxPHVfkUgt7iyLkppNjSQGwoRl65Z5dZj"
    "6KRiza3Gs1o7XK3nnPCtvtIOZY8YMqRQ3fsEP3XwbSLf22xUc34/4nDd8YCJcAKUdvpj9XHG4gxhz5WhRP9j+iFoHFHPy4RbM3fK4HY0IEwYEX"
    "2p1k/wKAsa45DHjd9Qws77gMjQ1Fuv5BYStcdVX2wgKrUiGVggD3DkC9uxiN5yp6UjYIsuBATRGjQTuRd3GRBSABxyK0Ul1O+biPjt0zz0ZEXz"
    "lPmQa/woaIGxM7Ix11J3I9F22kSv+hNtMkq0hylRHibpWwUiEpgLFKL8JQRzG6+EN8Q49/z15B57v/Sg4NqWHaLjl5z5NAWDK0MTCxJboklsuH"
    "8Zsd0wGG4RqwioUoDDcfw21ABQUkTqZXkLu+pvOgkPn6NQnspAcpZMzFYlKJfI5KsCmHTAQZHJ5VzdBxgBYAa+19cCjXeCnhGVXt4W6A6R6Td5"
    "CX4ifT3jP51JSP0Yh1mZZCp94hiWo8UNufRDCWtSJtMnMv4C0AN9Lpqc1TFysfQjGSlIHiP7C3lqMo2AW9yiyowzxvRYMJFmkSP+b3m1klnSpK"
    "3SLMJFrkp7vgIIPLnpBWwSrtBZojIA3PNDJR7LP871u33lkJvnS2Sp/C0R6pyzIi5Am/dzPPM3uOH+RvPG3xO2wvx7ArbXm4JhQy4Zb1DV+7jM"
    "JvL3cTvySYqU1Y6G2kacEI9/xMJKs3qmViExNRiCFEfVrKiSJXgMxlVWzhNjsBj11avWV1ytr161vqpVGA+rWd1qfcXVrGp9PXUazD7rMG7S5h"
    "JHm/uJXBq2DnbWZsVqVm0ig9TVIJos8gPUnWos7WpgT7+arDtytjvysTP4Onf+Kh6Pl9PTkMlTS7jBNRTGnRV/siFZWbiisrOsnK82aaYpqcZm"
    "yCAbpgn3pRryuhqo1XbQW5/P+amj2PlNbC7Lrkgy/NWLMa78uEGE9RHaYo0NNpj5I7J7oEEsHFmWuq8zq9HmMlxCsmeGpmPsmJs8OgizDj7YsA"
    "foigkLDDcYOJrSeIxgHGklS9B6aJag99AsQfOhWZH9wz3TfsIUmbTbaJ3Uq5/kvxJmzOVO2DKWHF7synUPLakzN3EOOLFzwIncA45vvHl67BsX"
    "YYUbKPuELtF2DKqnagUpQNL0unkR6rh8EHQJzFtvi4UEBiuOAWjpKK6HjJduwqh1VmOjkcB2A658yh1caDC0BZ2kh6ZuiOODj5VVWWxK3hpIDc"
    "B2Y6S/xwvcsd8qD5J5haACLYiL6XwpeEKN2CxWp3R2k76zS6XOhZlnEedcgsXOMkRRq676xHkyN7hIry4iWk7LTSkrNcSShrNFdTsz9DRWThxp"
    "yzRpySxZf97YzZI00BifGlOlfg5JzDmkbp/nXsE15Gv5gNnSDdtTHBW7GMMtLCSDvJD1pqUm9I/N5t+GFI9GncGZG3c9DRwFzsXfz6CEiNfV7U"
    "TRQgiIYCdrjUahDSJnJxAN4dKKG9CEk5JUV09R9Y1i5wsREoqLlLIFDopnXeAcXtOj5kv4XtzC5OO8b+xcWVRDCPlXFolzMDe4J5To8pPZLfqD"
    "UfpHlffRZvJMh82/jfsrRMPm0+Qu2COsxRe5ObuRpdYwpQbhRouqGkKKZ53rXFok3RYLjmHzlpu2qHROPYH32g2LRWEcLHCVhmDveHHRkE9j1t"
    "XQWa2eSfWohb0ieqqDnbt1PFFGTy2z5bfYvP5unBmropPmI2Liq6afza2xWpS7Hx81XV7vhYMz9NWlSay5rGR5H3GqednK+rUdx0JrIo8dEMM2"
    "t1V3kL3q9BMnTdzceyT+8Cr4OGXAsrcF3RwL0ZHh1rwq/udFrudtxUxVQ25Ku0Hvn2ArXVoZzdlKnt1Km4kgau50HrSaBzSraTckp3pOE+5Mlv"
    "PjqcfQ4B6wI/eqyvuWuPths/klFwSB5z63znALCNnwtCIpNTRwOnp+19n1JeNI7Ku3RVQK8Ic2MHY622HibIhx2hwo4W20T5aP5J+1Yp+tr54s"
    "0ZLqtJ0pqtdwito3Napm6ojF1LHePFHDvfLPE4JcJYzvazGtGk0OGxtGvDiXXbK0HJ6ouL0nKtRJBBOMOWvtANTaUTtIQ/N8zTbf94io+gg0Xq"
    "v/rIPn5zqCGtG/vgkjvBarwef/Hpvc3xD5z+H+HfFHYP80K6lmCRoAzepZOV9tUL/FC1iDCUBe9RzQoTCmj3w6ayyCFOKdSEgfHhJLBY6TSa6C"
    "/jgW0ZNef4dJGiAvq+c0//n/gDVxgdInaBga03hDxMcCa8+qfwT9LaxfJ1K4SwYFkpVL01FqpmOa5I0RrMwLw5Kg03yiRM1VmUKIMj37oQRmQi"
    "XUV4UDZAZ36pvBO/tm0ftmyfsk0LX2vb1aAqVgPhcSgNkMw/mw1HMeq0okyGUw5SGaWl/4GaDD+tomgcpk4LHYikkYE6CVUfndam1bkb5qg4vV"
    "BxPzxA0TvNOKc028itUu2rajqPpmb7MZ1z4U9gAYka7KmdGSyhlYnUiO+glvWgvQOyFnP87w4y1mlebVNiRXTDxuxksOrO/XM9PD6kvuNdRWzx"
    "NqC4zMEHbqRT7mgaMwdJBMQA3LYwwIsJKJ9yImjkh+gLUkgCdmEyNjyqhDMqcAT9QfgK9HHxzYu2X+GbwG0HDOM7Z3RjspwF7lyfPF6hZDdn1G"
    "V+tXBL0qVowLQS0EZJNhmHJYL2sPtwScB6LhgDx1DI1qObsoX+SvyuUVh6urTY+UtyKK7fjgXsMFHetOrxiaDEbz+Te64lIajZ1e3J7Gysd93K"
    "d9y+d8AP2rZMgAMo5KYkDUdbMKMXgQ64HiAF4AwlcJixp+I1ZoGEFgdJithGeKOIYY6T/WJCUV/EIu5RLXYe/IdUiiqdDAKpHrMK0coVrYFCO0"
    "SR4Iq2gx1+P6XniYeYzsH4pJM1vICNrk59Aui5lGAKqK4CRhPXbwVx9quY2B5tn2tGJNQiLC9GlEGLKbIVtRHMJvpCecb2NAJnaiNv/GebbdLI"
    "msOWxToAOSJLrIwXBFcoDFJ8ktuIQv7u+rrwpt1tzo9WICLbJlSIicTc8jrHyG6yT9Smf52CyUPMuKlD3QV5IlFNiLuZa8NfvUKS1o6gpN0Uu1"
    "HgN4CoDguJKLwxJxBHPFElqoSiTX1XZpodOA6y1nnw7hhH+PYBvmW3wBT1v+aS6rio57+Fpy7Fh7JD+EmRD1ABVRPk7lQK2NBrISRGMYpG31SB"
    "D/yCfMi5KR4hjQaVIY4QsM9KOlSt9cxSK0cTT16OufVG8jo3Ctar1pMOUg3UDNxv+QqPKQ1vIJB2V5B14XY1rDaP1xCtLoeQ7LTSJkZivyhJuj"
    "707rhA1rB9wlgN12PchC0566xdQbdY/qreKwLnuDWnAPUxEZpkwkaht070EBfJsYSaFsRSsVvTYvytGK75ZI6zIq2bNF2ggoaAQh3J+K9Ul+ve"
    "SkGCphLXP3qmX9FDSrOXZtn9C2FqrUVTnqIWkQQ/KqA/rhB/WRqYxGQ6rj9RQ2LMCJHnHL8iy7z66F3MW1ANiSS8RkUnBh6uwaoC8coAtxj7mW"
    "w1lxdcUNb9xCQmEZxu67ooa39uq5mULtsMHIuTW1WnjX5b0qzmU16+kJ2Go4BQXAeRQg1l4bHyRUQ5CFahcxFTPXWl5LJUroJQriSJdu1V7oCO"
    "PYLM5n2EDYE9tkV/S5Dn23Qbp5PB7DD1Bj5ejFtlpkU2VHh6pHbEo79tYpvFIoZLZRQkGme67OcO0mYc5B1dagDa7NdqhhKMAEPoVQjPg4ZR/h"
    "k8FbT4SCBrGiOJZf4TcKPkWY25kKhv2QRt8jeHct9U3fIF2DZe5pphR9QLpQ+LNs4bmR+7mBTlqPrPAAHGiMk58jRjjGeBvr4hLUz/cFVcBdvL"
    "RsVwd1XrXSc9tmZWjFLIX1w+2twh0gWExu8ViAQFgqSg0QMHBMiAyB/hlPL6dT0gaW1s5ZFNbQuPZEWzECs/vXX+APhOl1OUHupfLvj9AIs0Dh"
    "Qp7ruJBHjAXtQJ0EKms+NtIohafTLAoLT6vXu7iDr3XHjLojFaS23VcJRJJl7WnM9sal0WTL77nRZhF1MTM0n4BhZ9A9yG00XQTYd8V88S9Qw0"
    "y1nxnMw5M5fPc/88d8zBeuNEPoJOJWF+HJ+jIrR1zHd4nkZjQtrvmwugZPEbQ8aIJsfDYz8CrqQ/aKh5nYow6J08hc8QTfIpNNhL38d6UL90sr"
    "Q4WTV0AY4XOrEqUpZlVrBl4aSeIf9uKBZGHB0kX+5J3/yxwPl+pwXVq3UVoEpnD5PFFenSEda9ewR77mXUbe/tR3ewGmEjn4zwT4VnPMX8l02m"
    "2XY77Yn8X0u3gleeh4mapm35N8GVjjyF6MBw7Nsumo4hiOOjJY6xEu5WDvGEm1FNHApPhXksoHi5SV2+Zach1tuFq38dJIcuc22PFHVKrxnCgo"
    "8sKn5LvIR6TU2QcrWtj1jotMufx0DsXXsmdV6oo/RjyDaKJRXTSYOMWa4NJISqcEjzeg2tLA15M74VyeJ2AgzMIrnqkTvNLAZWNVmCWO5+/yOH"
    "Mu6RBFMrS7uIL+U4EIIkN9SilQ4a8YU+RSHTZzoUeGYilXLRWYi5nexPBjcUdYffK1PQgqIxQQEPv5+MZwNdd9UC7RUT5ezTioiiw9jGzl0tY+"
    "VyMectSndZKKOhHPOX4AZ9lUhU2hSeO+hgDZKRXDq7n/7FpUuTgKieyd2iJ7QnAzFaKbary5kyiLS32sbgyDTdjslSrDl6j8nvijvQncgxo4KV"
    "PN0ANiMk/FZG5tEWGnM1+YOx+FgqgVDcJW2Q83mw85d5VekkQDRTneg2rufQohU6fXEnspU0F+ANZML3zXt/l38HEQ4TWSQbbNJ9zCpwdfxQ/w"
    "DljVCa/SnJwTGtbcCvGHTK700kwLdTdtAG+3+gJd61l5L+tQpkzJuAAD399kX4pdnxgy6R7Qp0Xnb6nkF5dmmpv70LeNEdiryy29SKxUQMe/dE"
    "krSruuxYp9r5ocDOgww6GA28rUsfkKjmEzqvYEXYyaHJwXma1ZzosqUX2sY1SNOr3NHn62vBcyhNgrVcJ8eMuFZascPtNCSENOrb+kKbUY0cFB"
    "troiubhDb6l4eZ0wcULGB5eDt6pzz0zPsPP3JYyfq/s5NfCRzOpjHKOsWAU1eJy409wwkoosXpEMji9W2vYnDa0uXuUwqdxrFKORViAh5IX457"
    "qYTHdkNLJXMAwre0deQWSopzhXLYA+VItEtaQgywpTwv7STBu39i5c6h9xkwPqaMxvL45Dqo+nFdVH0TN61vJFSfJfqkNa53U+O7vi4+pUAJjk"
    "5Zh6Q0lGQwyYKHviXsRw5QzyVUWGFwxMMbaeRglKKmPQ/BQ1Q1J0fYGr6HcArF3klU1SYmwtAotqJoaJeAO6pCaZ3GoxQXABU76lbFjf9vSrst"
    "ESsLJKbiNQtr2jZ4trxNQIzXx57OPdWtgQUkVmMI4c+dt8ya4TdbpAxH5lLXfMH11WssgCD+2HFyB57R00WWi1hAUkg5JTa4FtO+v4c3WeM0fq"
    "3sw5CCcju1Ark8Tpqi0/lLVbYz28Bguo5jWpJHvKf6YwUV5l198Mu7a/lZ/kVMdYpppogThaGS7Il1PDL6HTzXVx3HduJIrTWBTa06hZm5Os+0"
    "sjaaIknHNR39rhds3qFsgCteYwl3vGrb1zUc0jzpezW7WanN02Uug4tRU6SPAKWjcqdsmlOmyBHPH3+zczlHrSTUanxSZ6voBtIuyo+IbSlgXw"
    "35j+6tLKaBAW1T8M0hoHPBqEfeKTvzqm8A69MHIbAPp8RdevLOr+M+PAgksrg95cz86emVncunp3M2Q3zTGxKQ2/rXqG/RziTr2s5qlVvmOlHb"
    "GF19C7wWFMSHM0g3AwBVh5DPIwzTIe5xh8I7HaI+aCRs/9NJ1kxCisko1gPtawxNZSYvuSKmnIh2LEvVp4YESdhcYbui1tu3LzJUv+ejrG75tP"
    "+cKAJuvQKCb5z23CAIDB7F7eXCdEjMxiXrWHEPN+zyq3ZSf/nE9LaXDhx7RHi7tXHAni7uEp8a98CRTfsSLPXjoy+TvMyn/QbjvObU5z2GJyXm"
    "ZkhpQp7tRBd4JtFFPBWmoswAhsG4Ej01yuGtkG1iNg6/Fs0zhOubhWRGOVNm4cXv55diLnyI2U5k6RCEFT/NsO/YNLI9kKoCEmQTnJUrDTwjCf"
    "NcRQ+O+nL780kux+F2A5ndj+i8DWAroZYCm4NUUd6zvVEdVrdi1ny6kKJsCPzf0Ke4YbY++5KQCbHxTE+UHF5BICZ2hXgHYwN+YEcTeYadiwHK"
    "XEFJmNxkLc/NLK4BYXKshc2T9JXWbbk4kjJf7wgW1L5GETHSTHnZTskW5BOu2VyKJr5MCdqaaULTJVtY+bWhjqjmnX9vqaOeYgDzx+jClxV9zj"
    "I0lKyiPk77OVafuN9SdUs6vcpaogexO/vr7dXSN/hRD1e0sNn/cJQNUDJKh8bFhAEUHuUhw0Vo53Ow4AyI9hSci2UWdolxq5q/bUhe6MgV4Zno"
    "r7L3VKSyg5DLumk2QtAzqJiGxGN6Ysn1c5IPKq/CnH/c5hNc3FjsVRmOhWd7c7zXe6pKnKXX19L3R33DtDlEc57vBjB0HTYWcJ3fYESOvCaiMP"
    "tcnS0TDicMs4Xc1IyyApawPquHM/eGMR5lLf28xYQylFPMQCX+CPxkVuQpxERlUv57Sil+O4K5eD5a1WHQsYWl/D0LKr1Xz+9z+IE/sbgxJzYN"
    "gSHfkY8vf1KjdBZPT6GWpm8EVwnvEAquEfXCspnrer+ynCD8LXg24gWID4L96A+v5ivKr5AWKH+J71GCSfMPbEyPqFgrjVhDcRMgjSqdNJBikN"
    "B8NFqODfIDVEFe38yJVNrMg4r6xyjVipBDFRV9RGNXGgp1woEbYXlDgRfMs+LxludBl40p3F9sE6C6VKIuiWPA+OgpksQTP7Iv4h/xfrULnOTO"
    "Hf6ii/FwJ0K1d6Mys/jxwXevKs37I9Kw9mwEg7IlbE7BvfDkJPg+3BlCNeLzJUHmMBIxRdkYWuZF/lfHnDOU/n1a+C7wztDdscbXtIOIf2g22I"
    "NjFkcFayxZJeYZGhYDkIIeVK6BZLqkRvFZTYbD014bUZO9D+3HvNRN6LaFcDkjkcsLzhgGgPWK1qn5mV9sczraKnR9o8rLVa95kJTUeOUjTT7n"
    "sDx8/3mlkpJ8+0ypkMHT/fa2alnMnQPRhVfr2nvEoBnQOeEZ3eG5M+GIqeBKHnIyCMLJUBkIwsOGcoj1RHa1ymBtBCtV1DP5R1Kcl1SH1nzGg5"
    "+oww3fOy6/3VybgUYyU9FQxV6xhQtdu8MqByRx6joVYGun1mVkfUXmVEHbgm2r1mVjrRIHYUvR87mv1eMysdrO8qfOrqnnvNrI78kWvk77oG5H"
    "1mVkf+7q84or6c5RPlVtdcFJqvITIolMFHURPyA5Ik5YzglNnAiiOMZ2AV8dj77pG15x5ZY+/I2vOOrGloZD0GOpSysvPjUARXGeaVY0kmJfV3"
    "mWOr5QmuDLB9pWtdGfb2mVkdX+Pq+Np1DXv7zKyOr13X+OrqpnvNrI6vrsL3XAu0vWZWxy3XSjBxLXj3mlldsQ5+yRUrt9JdLxfK7H6t9CmvUY"
    "pU0DjN6zQS5LlmQz1ngVbMUVaNNZ6htv8kRlrxzpc0weNv8DqQqpSVyDK+aDLmgGs60Q3zktJySF2j4D4zK4YnninGsYEyUFVHwX1mKiSGmRmJ"
    "zCg1Wo45Cu4zszrc+oxz1VFwn5nV4Tb+FYex4+vlBKGWXD1MJ3BtqDTtcrlMBK074XN7zrR/lFOFDVmytzrMjrK39iPnyBTYQ/dC4w/q0lMXJU"
    "nbYg5fchaOS9LEQ8xzCydigDg2Y59bfEnFmWzEQNe87nc3JsvsFcrcAfYBnEPjVYX0HROLBh8DmK1XUCvvIc4w4C40B4nmNGeWoyajx0BcSy2H"
    "OEDTkY0B506nfqrxlPivp400KkNmJiR6OFvo6myVYYSlB823McWiiCT3bmdLFMUJlal5iZqV5xWLF3FNmhfNIeL4F+XxQ1mMJGHagE9IBjMupn"
    "Fst/6kfKYFj6YQaSbTAiD3aQE6eAub5+y6pFo0ZrVjzJY7rlBq83HXLx7uVCmHUe5UsYtnBPnAysE5DC7uwvoFwO3v/awsbwj028hikLdyeoPq"
    "MdkVuFhlRzKqiMPsnPC69csG21falXWSQWXANTPT44mkeuAqtMLT6m+lGak17LOzcmRxZGhbMq/Tn0/I+hIxnbWLg9WdK2H1sQ7GyE/w7yN998"
    "3GV+XUj1MTEG8MsMdAqc8Vomg51066Avt1puh55wY9j0ocMMyXvuObpUHjVUmjjSEQ49MU1HpWH7ByP05By3l8jG5so0KHPc+uV0235oTLb/ns"
    "Aw9teVnJWpfp34Ttvxbp3CfjsBnxvEf4Zj0TkVhHPq+qLJ/qr0G2c7JiYi1M5jyFW9HvIGNayFGRpoC7eI0DEKHSONnvN3+VjVYUfQf9w2ibgB"
    "GDrSz1atCctvR77NNH8Aj5x/67NgP/3Q2LawmqXsW08mqSKxrsy4yIOp9n83lBIfkqq50AQPDtAhoAfDMcfhvHKFJ5k3NbHU5kOLhiLFLEK9AC"
    "/aKkSCieVgwYslF2VKsl/JJ+14j4laNm86woOexL8/wRJ2qc9ZXmbckKcmyJiv+08siauXgs36Lwt9AWcxRMzFvcZqMZcxI2bjaFtQoG4StyjL"
    "SVz12QMeztgbajxM6imp7wDmKEw2bLlGsjmVRVlJfrTZnPL0q3iraQhGbfTH4jMvY5TyEETYSs42MfTYEpaUnCBDVUfbC4GIZezlrKD4Eb1qg/"
    "GIBr1sZA/tVY7xPQNaV6WOsFqO8cqH6ENkFz1uChB+bVRlz0luzrwOO2w8Cumc2DLOy1FdATz3KVN/e+GKHIn3RFek5FnjNfiei5TwvdrX/eKo"
    "TDHl/HCJpwaQdasEIqeEIoNEcW97sVtqvyZvhPRZ4zKNXPFKUWivMGi0PwDdwsmU6/cQ6+1r0az6yvQceGKgtjn5/jRX4tUYqwrbnlkahIJlgS"
    "c4YF/wzz4UzNVA59+9OKvj0NSWx0fzOcuHUq8pzhZEBYEYvJlBOlBHpS5T//X4gAcYffoyHHny3NTd0UimbwnIo8Z3gDLzUlnjXVYk7D4GV85/"
    "jcuJToKVgx14b23oIsPOi+QmUjNSWbSteOOnx+/i1/JLOGNgwyVYSadYUtseBdl/INrUF6VVkNFBICE24jlQS2SWZYbjcZaxh7nuEKXm0FoeaV"
    "zWrZ/o9ennpOf6VxSi6rEU5c8UysF/KsvBL/C6XhF+p1w+ej0OmvJJoIFtOKWaKCkpghR/TbEPk/h4UxMaOZm9QmKm1Hk9YTwozS4BOCUpf22I"
    "eREVwLPJva7DEIqcGLsPfMvHZaA4H1UI3egD1Yhl7MpY9ivdjpDHjac2VIYIlqHITgTjjuOxbIlSHnLCtMmXyR4XrYX6XYzYyaPcxejZd4r6US"
    "vJNJB2mcOdWO56+/w14OF7INzZIMHjBk+i2pjCrOzEapdPfGsbWRQ92l0tjF8RzNemNWSkP6wrRXOr9ip6YuzjQV5dJMN+VaBwb7rfCtA/dfk3"
    "Ptu1uId82NZAtm1D0FjhJ0JW7QNW25XYNz2km7dnx7YdSlBl1xO9nHRKoxOVMG4ZauP+L2q2VosnblJasIqopmVg6O+KM4QEzCw4aalaaxriIS"
    "OPd/G2goKzNJKpk2qQV8cHfllAdVE0HOFbmlAdtFsFwAfzkPyOnqtxyKqOUA4sX/aHR0XdZAOCA5FkXyohpnSv8lHx5JJNtmmWlvo8xevFFmtH"
    "beV06nUlsCL+FKbg7qyFekUVf5B1JfS7fpgatN911tOnW16cTVprueNr01wgFt01X6VuUlh3G1/TbKGnRdrbdxZjp0Nb/Gmb3NMpOjjTI3atLb"
    "ZdPoJu1Afkvc909q01uEepNW7eDQVN/z0Kz33ax3QmnQrduHuJXicT+phW8dYksauo/QUHnlQ2Pf+xi+O3y5bvIexKbcPqoGP3Q1+NTV4PuuBu"
    "/qBRIGV2nwNZhO8FXIxcnb/GYRBnqSpu6BktuvOkyqrbpR1iB2tenGmf3EtdRunPkLr78V0Bia+HQKJg3hNAjDj8+yH+XsjzkK41XAyG/Z7G+C"
    "N+EDa/SmhGnWozclTLMevckfSpCJhaFQSrBlXGcFt+9OE5LYWcsJoWIpOMvBuluYUq46x1JyCXlYEunesh7TcT1bfTxLvOb78gpBhQuOPFKJ5y"
    "fLXFhYwe4IkZZXtGR60+/ZDvOyyV0uH3jEsDNQn4o4U/T3w+Fk0DVaupHZix2ZUSVv6/tC+uL+PVOS0MnWfO+u473lpGe+oitTTlD1773dzQN5"
    "79Cq+im8+E6Wl+T96xZbT+Lj727VQWoiPBeLekhc9RC7On+y/c6//UlJvL6mUCDexhf/z5Tcqsw1IL1XECiSSmr3lXiajO371hGKw4oIV5kPyE"
    "zYNDMoL8uLFMIGW/plldc+Ywq7pp/LzCMPkihJnoJIpuMxBDceOYCfVl3bbgQAA5QEpKXT6yuzVd4M5MHGBQ4yhm6unVtVaTv3qbRVnsAgPoul"
    "Cpqs09ZdTUXOJrf+jHFnZjqGk06HFyPNn/AeQlSA7LX6BjpNnmC46eh6KnzvjzBa50izIRVv5nFBu+RIC9odf8+fAebo2fljORs9k6MYzpbMw/"
    "F/nzkvkCFSAX7FTy6ymxvXr91XiJ+/YlGI2WnY1zy6fu+5RNzgRen8EckWF37BGziupPmqUJh69lgs7p4BAPYZR8A+49uvuVW44KXihnycVBej"
    "C/kZ4o+ffSGxEHV1114duO0dBxI/y55JcFvNnSs/cN3cfxd5OduFu642ToiL1QDj+kHlpPiRnGZdv7HPiZ/gGs11Oc0Xl2rSjuP6ykkVQ3jsbF"
    "M0X16KM4XzWnpCdio2BDg7k3HGDEB8A4Q/htLkaI9JNh6fIpL/IZ+/wX0MxzU5wJs9J7yu7Z90YDrwFm3/LNjbBn8cgVZcXXFAn4aD6lwU6sZl"
    "nFhvmLXI2/rHmWttI0PRRlptlWz1HDjfyp/1j/pCzX+Vi/2XVi4OXWpdHL7UuLjuUnJx/aVGXIW6S5UKc5NLDVVBB0Kx8ueo5/7Q9ZQkbXxp5e"
    "LQpdbF4UuNi+suJRfXX6oubnKpiqbX5NIazGiTLxI1/iBR4+8RNf4cUeOvETX+GFHjbxE1/hRRwy8htiPZD4Kcgf1FdqucM2fZg5H6obdntZOO"
    "T5ngt591pPgwUJoMThEzvj2vnFe0tW+rhlUrN59VRuq/oW5fPxRUXOBFNgVo04TzJIzTipZdStZqfc1y5pCDLftvabXAuUP4tQGiXBaL59ULVL"
    "vNZbSr2up1BTH57Sv2FZMcl8RHnXiOGDzOl3mbYagExSmpr8f8+790UD0pabgyllLdfDUlqQ9gWylLJVNQV6Ovzx1ksN+9TiEc5aOY+sH6q0Jj"
    "6HyTbFZficR8WJEN+re00P+Akb0YlfPr8p4GfoYYLGBQHT/3XKdGV21wrK9uTp5z0OZ+96qGeKfAqhGB2klC8fZeoel69n+ajqeCXuvi1f5bmu"
    "0rDCxpkoO/kXZ5DlozEzRxkgXrF5AbuR83Hx7e0XhN/6pZC6IEjorbFQ20KXNUxvK+IKMDmqZwSdusZj0Mv9+9djVVMMQjbF6FzLFTZa39a9ZW"
    "ACN+ZGHhLqtZWuMKl6o6/Vf+2LyVauKeg7H3b6lmFozTbxY4/3/g8TFGAry8WQ17iLG//XKAU2693NvmlVcdAeJ/jVnFECBRKR7KHuDYuTax/F"
    "k2tVQB/+9fOuWDHMbMlE4jK6cXs+WCLK6+zMBLr0Lzhir1bfaQa/EMUx5hy7W7xSo5LUFugVk6MOjzQoRrlJnWSwMvOYNYdMe3t1Ar+NKv8htB"
    "TlSq2QIIQdiaIWM3K4O4LRZBHrofDAzhcjQ3Y0pKeYzeoMas3vJZL3FVDSJTzBx0angXlcInE4QUAc56XYD5QPyDXhd21V0A3EUxV5GCgOUbFe"
    "RVDntJIFqUM6c4uXh3+B8EOwFoHjpowOV5hP+NBxs+egbfGHrBK0SqLK9N9RpEVRLxAPmxh91hZwAqFcPuAPRbAHQI0BvUcukl8WaFOQFHL5Tl"
    "ZEkUDVUhiETwzj8I4o6xIFygUsfnwBmpo/j5O68PWE4/rAB1tyC6f6L/bVINjFkMmrYgkE+Uoo0sd3kgoOMCglbC7ukxn88Nae6NK2XtQkEUbA"
    "wgvLy9c3YenKaiXrTdkeMchg3sNYA3+mZ/mZ9RB585glwr6+ia0GLOsibYX4r/n/L/R/BmNGD/P4w2q5gvKOSBk0f2kFXGEvlJRA1t9YuAXmk2"
    "xfnqg9Vne/LVu53aZtDukSjcOC5nI/thnFtQN1m1rFdGRzoePWRSOIOESB0oZGJttbacHEDUGJY6n2GdQ6amHgH89qh8A45DW3v2STYtbwA/P8"
    "rn7gru4my4vQoGos3y3qxX2BqnuvV0WWfZ2gM5JB5w7gvrobRGu2xc39bSalZmo3kxys2VlUauD3rbepQErR/PYKq4Az2WufmS0c5eEsaBcYnj"
    "gGT4GcNPwlh6PfpRaz5syyFBRj0A1sf1yRIiY2ej3PF9CUQE54btzEloqZgjELYaUUwNvbrOu2y5sJ2GlS1g/3TDYsuXLPSHuZC13rjL5sKtNO"
    "gl+HRAZSibrOzn0RftslXRNsYk2EbOQWoJQgSAWu7MPcuoRhUl23gmbOSvc9iovf6eI0/GmFJhhIJ5O+7vqoLFeo8HZadVrJ66k2o+BzPSTQk7"
    "1RFXqJoFR8gtPvgCNM6nxfU5ul/ne2lRL4EXly3O7laLuwntto537LJ1/eZzOozG49UZyqkvcnNsGlRHJ05PTjZ/7Fus2tHZchocGLb0MNC3hN"
    "UnHjF+7MyoWfh0O6vcD7A2A0SUXa3mMkIPEIPtdVGlB0e3zbtrRf+zLK6/wQflrcnx1J28LFv/XudMx7PBm2o90k3GX5jCC5zR5oT85DKQVBG4"
    "zhmg3dMh7sE1LMINtrZehu/urbmDFPeUzP43t1q0o+NKLfyNHntWlIv/Qc436bMDuuQnLzncfMGEk8t7aMHWDLOz1/uMMvvZlFUpfWiCE2p0ZN"
    "P7tvjkY+QSAhVtTKR/tatq6G6/DMZvWwRa73JgODwe5fcLq8NqsYwdPvgtgP0YpZAY6XfyuBdLCDEzhV7zT35t9VL6qtW+KmUPN1pDTP+BFdPo"
    "C3dcyucOdvzY1/M5OgbOlvM7wxII7Vi+skDytXn8BrbJ2/wtRFvLZ9U68EzAW/nypyy02jXXtzQeTj+8kxMQpd3NBrDs/nS+ApIplbs8klZq8g"
    "HavPjaHwCByB/Mcc09crPAJL2N1ul32XJS3t9RCVn+6vtudS9LsHCguUGAL+emHoO/AkQVJBitpcPNwa1tc0Agz5loABzfQ9SdavAVdx3IWojR"
    "i9RH2n6yeU28Kmcr5AK8B88AJWZzbQ7/Iom2xSGYqpN+5yjdvDh8nstHYJFhjkw63bEiRcKdU/uJ1v5CDEyK6mkscon1eM9UbwwMPSjXABx8aT"
    "ddZ3AYFfNFtTm2/QItLKhgqoXKzkamL7EaD6jlK6/dBrhdCnD+IyG1IwIZdBhUV7BwfV0Eu0e8tqEIjY/OoF0uQ1zdY9euAHCk4hIeI4stx4tK"
    "KN2a6Yl9j35vW4V5MysmHzMiaB2yyJr/lHn4aLDxuDArpxgf5ZsxVRPPVNN6aLFDx3UBc2tPRxlH6FvThFCsGe6sPb7AKKvT2xczwzkmdZPCj+"
    "XzxHorU6Z5RAylO38ir+zy5oSFg6hdhsj98rpe4PIbw1NOQDlnvr+XRMfj/I7H+zy1wkmEHthls/06a1yI9zQGpQf7Hfs7e+L5NcohjXmI13ej"
    "PKuKisrJezfPn5aPc44UtcTVGr4zXVO1c+EAImdKRyf5wooYFeQXDyQgaI0nz4pR5bksFGoaHp7Z/L3mquHibslElnHB8K36zrtrYeBahmpGHw"
    "N8avul69+3u9bbMj04Hta6Us8apLHtpyKtluHq8pFlD1cq63J9Hq7q7nrNGp+/KGEGhN1Svq+qfpXn9zJuuKuia1j6a625UdURByvbTpvUrnC6"
    "9gKn1WQALvYx6sip2BF11q7NHglB26/vSggjgyi5letFayUQUhjNWj6VR4hm7lDT3sRDX/QbrGarT197HfkJ9pewimQL2+JmMbcjjtStOcTYFW"
    "9ejseMx+Acr4B7P97X1/gC/h+QYDRNjuqJdcMIDiRHa8B1x2wYgRhNS9Trm1kIRGnsSxq9tBnBZs0NVs71PU/AEEMwLhKx2r4kbYwLkxKj2Y1f"
    "lNMRaX2GLG8DUZhoONwQf5n9yMETyKVL8srGhstDpkQbskWhmjuOYIf/mI09X6C+OWq0fPNHloDLRVXwx7kBt9zhIwHfOUZP4DGIpt7frcwNrN"
    "hJ77KWBcz0RbEw7K5SHLF+vANfVtK8taFgYq+rBROJfNwzDHv/7ILFlXELzJErHFJwnt97LnEr4Xnu4b+qql7nK4bzClMl0f1L3484WeUZ1PFf"
    "5fQPdhXK6glpV1Nbse5aKVS4nGXPJAmGyhSSfPnGy9k8d11rnLBUIJlK4qpcPruDCQ5kEsGXl1m6ijWXulT9Gt232S9k1X4H6w5oT/qFG91XyL"
    "oRwfieSWldWj3WOfOFOO24WmyWLz8SmLqcWpIkX7Zu4bwcO6Ubq2fFz0A2+J6JhMLTnb90XiB/DCCvifNH9ISUHJ15pESNE7qzg+IyE49/xmR7"
    "PRqQ7oukjiVs1+B7LbWsqx5pzFNKzfKGa64im/EZYDewI66e3czKCf/F3NK3rL38SUlN7pAGuDta4LalKfevtfb7VPuvr832W32LX1rL7bfrFb"
    "+q9tvv8yF2oRXH6h2NdHytLndNIbniWg6XX1a3wU+jNX/5VcaLw7A0t4bS/ascQgxMBaX+lanPX/3NTxbZ++3GjV9QlO/3+Qa/oojfb9cDfh/R"
    "v9/n0/x6IoG/Xbf4lUUFf7/V/a8sQvj7fI1fS7Tw91ur/hYih7/dZ/lVRRF/o+XSLyKi+HvZP38p0cXfbtT5pUUadyfauDURR8B8Pl5lFVitqW"
    "3Y73e6zf61FWeBLzO6KWestNcrC5oTIzqnF0s5MIht2j/qd/pDRBEjc36Y1gCmBkdryMXM7zBiJIgWLO4obO1IoIU0WzJKgJANvIAI8GTRAGBl"
    "cbzl6mnEyNjZ13lZzNBke/vxalw8WGjVaN2PsgYwuAQQ4TEUIfe1UfkxdlMLdfyUndU/yFSVc5joL+7AUn6/qoauH+7tI7xe5eUNoirddAcG3+"
    "t76mQYUR5vLx1sQfUNmVJgmCCyb8memsMJjJfljbGRtqirOx8W3mY5wDpnd2ZAc/YJaP0noAKb9BJGl0yPTJWRLXyFIIuqt6Mu0ZBNtbMuKcwt"
    "5Q14szJfj7Q/QLdS/ZuLhBQIZy2mD8VtOatQCSi7va4lbC6KyNHNOr8yTeylU3yBIfI+h2jJbFxwtoydjgvNaB3R/9/ele22jWTRXwn87AeT1D"
    "pvctpLA3HisdI2GoN+oCTaIkKJGopMogD973NuFUlVkSyKS5V6HgzEQLjp1l637nKOY2anCFaIAlyuq4BbeBm4NiXE3dOYMFESrAlbN5gn0Kkl"
    "kNlS4L+hAnwKf3wNA0LQWXpqNFKjvTEHkA0A4ohbe19dhAq8F0PNMY+Ra3/4il1bQksXou5ZkQr51dlM1V6cxpkopM4YaI4mGSmGeoIl182ADi"
    "YALhxxl7OweCOtDgDBHWEu/04YQIdK3OcsFYHvV7rXRgGGhIE/7yvLkObAkBarvQiP68BbhDGQR0vNX0ggNdICSD1Znb/dn3FsW90nXrm5y8mc"
    "RgrQFOnbWLe3yaUltYSsNEOtU4+ySzHsgdG3lygynLwEx4wYSneD1cLWO/c75PU6U/1rQNNU2ymLM7NGth5s9FMhNGnGyjF+XwhFFSg+ZDZ7e9"
    "gw/K6GAf0kd7ozbB5uFyfRQsiRku7Qja/JhoO7sP9HiyTw1Ml6M4AaUJBvvVYvlVVbdwmjFpB1qwLZSNYp5eQ1zdO2BzKU5vnbHMdDtrPogQpv"
    "g/agqwtUCRSYoZSR9OU1t9enM9UuT9CTU7Q8QU9OuNIEbfAFn6B3ib8SZufxkq4ATR4kXn75JYlRyeVaZX7yAYMx2yBI84b8rfvCfpIe9By7Iq"
    "d4OtI4Ou4i2toBaBhu8vCgR6E7StC+E43CM9NTKlz2HF+eoQAp4m658ucrAezCs10Ranh8hHasBnXUXoaK/k+3zXO2BGZUIDVDvjYbF12gkjmj"
    "aDgHCPMfaQcLn7IQKgdhMd16xDGnSfee6DnY7KBKcGWhrONWYi8NJlptLQGWgS1y3YNyAIlZyVAefwCzsWoG5OOfwk/PUJQEHroNAQpuhEKkw2"
    "ByBvEU0l5uh9zu6GTFMDol/tguYeeI6IgvGh7PMxqekXZFs7F+SzC5I79Q+kykkk+UBgZXJVV+H6XuVyptNnkkqvS2E5pbld52Qg+r0NtOfpGi"
    "TySC+s9UN4p5S49RnMUm19vEd1W2CP8XxSwSRI04S5gp2FFA4jhDR6eHAgfDZUidIuC6n0V26K3QOrOdGwuQJLnsCloEx9Ys+y5IYpxrpRgTDg"
    "Vkvvpk6oYLXSG6NDjHVyOtVFd+TByEW07HKMKZnq8F7pnZF0Qk3/6BRvgEECS4bBn/Y3zmkc/PKl9eEcTx4HoBMAzDTUFTOE85cF6J4HMBHSF3"
    "2J65HYjtLS5HkJxr8Xumq82DBOlrXjjbFjmiy5eIsP/hFPRWAiJZWgSneies3QtJVNUnNR+pP1H+SPV+W7t/qj6p+Uj9ifJHKnf1k+WyWhfLal"
    "kqrjlAFQf1a7reMM1hRkBgx9BhnFmIv1rMgBa/URFup7EnZRpmKRTLVuFUA8zL1qdMPHjE7iGePJW4ftOBJvLEG3gyfxASy832e3iQBRut8M12"
    "tYj8cm2rJwfF2mhh1+MwUoLTVoWhpvFM/4lvEL9vSrbvc9SYTvS3SfCa+c0AYudJkcHWqK4UetwPcJYUOJ8GdUCN9tAeaXKUL8EG4O1lhpg6tD"
    "5Nrf57HkqGNgeHmURTIhSiGrLQskeONqvmm6ykm6y84tgK6s5ldCi5BFWbdM2eW7exOcO2m47yC77pXCPgKAcakK/ZCRV7S5xf/ckhzZRBz4eX"
    "MHitJy8VIWrHOsJaExYhwsoprXcqnMzJWAfpJACDX0SGbucELL8WqbS6XB9ufrqbnWS5rmM/GQ+GGs4B4eKBOb79WKZkdIj1MXXsqUA6raupDu"
    "dJ+D1curGXRA14Co9triFm+YnIXiijgs0MFUG6qabHskLpHB/F6LMcfc/M1FLZ5VLMSM5uWMlBw/tDfVqoXPDq9Xhn2FbHVnzBl7unFKmRlOtU"
    "LyN3apQa5NhjFecPwFf34euj65epMpWFmVb511tTvxJ2rRe1lWpNh9O+UQSdAOCtsfWP0JNqTFQgtxSl0TyGvqzUnEE2o8C9Q81/uAeZk5ud/E"
    "2Ptzni7t4IEWUXivSsZ6n6/FsSBIsSi5Jae+8/4FQJzwzyVgHEUGN8qVnqThksnGFbY0LlF3yheyA8+2iNGL50ubsNyaaYq3Lic7r+nESI/lIr"
    "d9cBHdwBvLjwIyHHsSkovD2a9gzKDFeHN6Jn3lfKrkNFH1ujnics4p6DGXq5LropHX7IqSfdYyN04Dg9c8h6MgL0L8F9ElAeFbhWdnvvH+gGmo"
    "yEYCxn2Z5NfHcmgO6ilWjMFd7RUytSxZp02oTqDNuaNx0VD+o9wvl/hdt9uh4dL7nitX3LdLCaSDYQDgLxXPSiNiWkcUbjni4xd0sdUAjduRwY"
    "F53l4h/JFk/YTQVtYNLP/eLHAO5dzskcsC/W2axkqjOkfl1jpMdl9CmjDf6MhZY1+jmaWjHDj6j4svfHHp2e5qWJ3sRT4gzbejFKX/BpTsbXJB"
    "DCH2D1P1qQboN0/shvKmY74jVXh627wcFLsis24SFx5O2udep6HErO9ybUK5PJtMf+HpJ5AQOenDmnjefaqopgPEwxMbbkshXplTUeT3oo/Gvk"
    "eJFWcR0G4jnLeHPPKWJ6Q+DCq9LQMlNjxUwnFovZdkUcFl2memGyN3OKOsO2DsvCF2kOCeI4wwNPEuUmFWzPm0VwuCg9ZjkkjH5SfcSYReDn8R"
    "4PEXBdluutNOmbMQ9JC39bDrCIB8ZuV4GcgpyByhgvAnQMqPbuwpfMrGcRG8VzF5mOEs3WqBnblLTxtcwHAD0GkXt9dXG3Yok/OSplC1dblyGU"
    "mxX8529e3G7d6VXnOWKwAQvsldubpwgZbHXVAkSMOI8B2A9pqnZbg6RVqGlghjNsGzQhfcHXoK8E4eVm6Kf5VYbuNcMpgeh29yJWc5T4qiWIvQ"
    "7v+Q14KIUd8bThTTxoj8fdxkYuXUj2aTcZcdbsyv2cC6/Cg7AnTanf7N6Vl09Yg/NVnKUiRMWk48zQ45yxCfgRuPVy2GfszQOPsjL2+zlFGPmC"
    "fcd4tedbl7SCOUad31YH7NbzipWQ0X2xyDvGVZPZJObCFGgWCZcvhs1j1Jxh2/gx4Qu+FH5ygeZy9OSjSpjI2cHrLvJ3x6v8VRWgHRriU3hwZR"
    "be5jy4nIU+i99qnf2+m4muj3zxbTIYKKhpbHXLTkSlESYHqsiy6GadOHCmXaMJENsHtjABZ+JMtSZUrOgbf/eslZ57Hk4DT8lWDlzKhphR2YjL"
    "Y76O23CZiNIdqynbKG9yp0ts3s/rgn8rj+gdGJeeulWL9bZGzQcadE8eZN82imLnA0vmNZHz4kfN+5rgRrqlpPvLYoXHjVcxCge1rD6gRUXZyt"
    "wyre39DNttUCXaMVd1FcEGEU6CPw8nrf2dm1pc0pARu/mmmm2s+GsT+p0TUbUIzBa+4VsrhUK8ynFyoMne5Pup9Jw7MdJYVHXQZkzIKqtHfOgV"
    "wrJLKLbNysyga8k41RYZs5DaMUoFNx2fwKDBMgxrXFt33n8TWhIqThs8+3GYlqN5T9tXduvoGo8SH/cvhLu2i4o5oE6nIsAe264Qn5MNpWPfBP"
    "5PX9gX0jSf85ThEZvSM8J5k6iyBdqNwrZr9A7bEmOmwvmrhJF6pnmA88c3wqZARvCygDvF92fts4LRkFtHGvIS77JIuHwD6ru3AwJyfa9AKi0/"
    "yaicGTuCyOFMN3LyZs7mK/E2s1uZsIyNShST3hN4kJfehzj8AKQokE+rWapPvKl+kaEhHpmTbcacTETsGChYP0us1sVnIi264pPis5xuOWX7UH"
    "1X+YJEB68SWHxYas4sKViufnWDVr+b8Z17PyniJz7I1ObHu8ebYFui0O63FIkhv09eku0boi3+uiS94eLpaCEhcnV/6XMEduH3Fa+0JmzXw01t"
    "XdF60PqPVgg4ef5jX9Fq2vqPfe50ZgPoyb/QjzCAkwKAsYKzWMNAHlP0KelsIqN19oYRauv3XuvDfgHaqe9eHmdTwboDvAdPYP/N3zfNkv3erZ"
    "35ZH76gdeITDt9k/83D8TQTrP93pV9ZuiLG0TJvi0fd+nz7PpPL/Z7snW/92c3Xm8EBgeHIql3dvciT7pmh5oeXN+VlNXvfdaLNpMRgog0Ubdu"
    "sBQXyyaE16Wf68eA/d6l3dRV2udqubLzNy6e3JXvxkYYtN97r8+EfIJpeEEJlmxCPsMn7L0JSBetebdLP6yBiPu9hzv18HWQRBE/T1YRduePj9"
    "Tdlxe3CEiI9VB4v/daL2ZdEMq5yxq67/yFfFb6wfYcbODv/dpLAQKwfrgnpBRRCZolb4nQUdJL5vjFa8iu3zu5ly3osIrcWk7s9I1aimyhZ93o"
    "FdaH3tTx773ajWQ+ZjAndQzz9BIHGb7I3tfGcP7ea33mIqEZsgivdmzo5e/zG2uC04/WMDfoofF+79/OBtpkt0ZCa7bUArZ3nxroZPLv/LV+VO"
    "Dcu1sEq37vws5d+NGLQG/jMo/37FfC8GCugX1Ks/H4DK7khctScOcgjlwTiWkf6vb3vuqznN6FLHmoKc97/vpR0xFNC/8XNPA6TGEd6NxngLoG"
    "/ybXHioyra3BSB+3GoMRKcP9SxkWXKA1HlYH+xrlZ4doazLVBAnZOKmwusZ9oEJAsoy2XotRTIb69NYDQFrF0GGcztMzcmjrq9JdwKzEyBtj8Q"
    "8yYc6lObnQ5yP03O+RaIAU0d4yWfbI0oJiSGGoS36KKMWfGhmbn13ADLlBIdKQGVllUsEjneCoCqG2dXDj0ptt/NWehyiIjZuuAFZZ8JUGsSdi"
    "KscTfXShWO2J3vs1jJaexNw7zlLYrKoha5VhltsChr15EpNTYUXPqzmV+BnAqm31JK9Brtq+kK4nr+hZfw7VNHOt03ffsJKz6HoxS1uMrNfYp0"
    "1wUDQuPwC89+GVvkvcSGSeHV+qqjce9oa3BOrF60OyX5a5uAxsIh8J0i6NTgxfeeCsNHYmEgeaNkWAS7oFeNVnV+KTyL2/PKxY2zh9OOwZWOeL"
    "2JOM6Y2LY8HU1pVl6epIoAZimYMm/RDKrOEqieY5vFSNyTic2saG0yy8dgVGTVMVe/YDtoxn0Noy8qWh4fKCo9F87e68qFw/npAGrG49QPEfA5"
    "eijwGkytnoyr2XBvpPVWw+rUkHCJd+BZ24oAtL4fyDkRYw9hvg7vvIra1Ka+Gk8XxvHBiQfQdOPSHdS6QVzJIK9XQhgfyH34mfvapFszwVTQpj"
    "6zQhTXIByLPC2U0iQDI1ar4A+KVakN65MF8CzZasIHE6JQroIyNj8wIuwcUijLaZa7Cgr9kFQGvqQy1HnBfmzhKoMI76qQzoII8ae9gZTuea4M"
    "KBSx+hnoKhAwccdsYZFEiYR9ORjgMOOOuX3/YbXzjGOUfzBouGKGGGZw1sD8b90FFdsC/cJ9tYprOcSmLlGlce67rlcCOYHdsIt9jmYwqg9Kra"
    "9lwUoPW7aXiR8gQp17MnDjVkYbouYUpyd67Ik0otnDfvMWt8wjsTFDaTEf3rrF8hFnI1/yaAnY+P4zfPxbOcqaVDfWzOw1nVrB00urxhf5OAdp"
    "x0mvLFQczFZ5xAfVsVwC4rX1rpLXDqTYl/KY8zE/IcLcca9l551/4rZ8hwVyJ9wfgoUUxp1LAWtWOWLQvs0Jt/gOIqQSaZCGPRoEGPcDnd1p7C"
    "6cqpIGXobV0B3nN0mHlv/v4E2UjvOQh78U+fTX0cqw7itLfK0hzMDeq6ESbDqPuEALkBdsytbF0dp4wimluSZBW2KZKVEkqakPgFiNHYkonBME"
    "3bFZdSydwpt+yVDsDg4ug0UUMeCkZGo9+8V0/kC2AdWcrb7j1In/ww/nfiSWy44zJuymDcV19thBrS32zCyFQKtGGGmo6iZJF2CcQdyULjKNn/"
    "yttPW9qgAA5ITAKZw9URtdIqZIOeCunncIswN1Bai7tBWksFtXlPXTRXJpj/pnCoquQGYE3LLOB9zOBEfVYAJB+XD+LVzWq132VnwXLtQUMT8c"
    "8pLTCFL5qogBrkKrZHxUMCcuR5v8TOHFJ3Ogp8LGk/au0U8xce4pnjMCqIMyCL+g9Yj2XTtwLwQzyWdug/zvaOJftH4Mm1s0dKfENbZnVp6wDH"
    "mcWX23KkbMurPpoELERJlpMuilKOkl7SGOngrugZzrd1W3IjqBq0yxTcUjLhVqCDpqMDFrdBTT1FdLj2vCsRPCUFp2k9GmbnOA0kLLOTPFBccd"
    "g9FAyngzqWlSPYYAe3aYbGEYs1zHuS+TFr+rNHhVNrGLHzLl1VfXX3KFD1gbUjreLjOuC5qd3R7E6nzofwO9M29gXINxVnXtcDWYBcMeQBiUdO"
    "yzIg6J4oMVZALSzSYWiWA11tH882SDO9oaDgfXHrS0/Tp4CRpqMOMJghRRUDCGmTZ+2kok/CUHVY0DjVPVYYLq5o3DchMgVBLFfQpEwsaxUtml"
    "JvG5VLTjYWhBYtZCpqUWwd6uSoC6dE4BFKBSNjBiCQZGI7CaPVxUGb5jxUtXHewqT+GxGeUMpxWXTu7nPsBvDRHXr3mZjU0bf1Q1nv+sCVSJVE"
    "UiRNjGME1P8iTw7xoIotLACn1gOzgea7PVk9UWuHBEwlAKEbkhZ6CMLdz3YuT+cpSKvH/rPQ5F2k3QVJHMvE2akxzEQVgVMTSJQ6krBadL/x1a"
    "i1JhmEfvyC+DvJ2j64JMJ7k7W8p91TtneYrOgnkFBDfWSkQbHxUco36y+vUNAfXC8AuEm4KSy0piRjw44ON4BZDYpwpYYkUrZVTJbbWFQqbXML"
    "zjNdbR4kaGhN4v76G0iT4NFCYh/AJq8u/nWBKJwfNC2APomk+zeoBXRl44oQuT8cbzm4BQveB4ph/zBH6ijjnhzgLmISE9YVH8rPh+JXs58soX"
    "Ak3nuAK5NujnFzvvR2wBmkywkuX1zObznF/69DXkoqMrb47+wly2JvQUHOblC5v/4IC4WwHPF2WgprIN7MimFRgW+5wvLhKeSfU4HBxfudN4RF"
    "Rb0HG7LHDjPWhBVvdUiRM9k9KjIwR3ip7Cv2Rshet6nM3AnALqnEsw3SivhTKulTyrJnUwlBNs6fUMFYDgq7oiLNFgcAPub3HBL6icCVkU6Y0P"
    "w8PhtQER68lZ9sKh6yIlFmS/HZ33//D34dDEs="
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
            messagebox.showerror("PoE Roller",
                                 f"The program hit an error and had to close.\n\nDetails were saved to:\n{CRASH_FILE}")
        except Exception:
            pass
        raise
