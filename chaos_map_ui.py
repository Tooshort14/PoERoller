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

# Dry run: the program moves the mouse and reads items as normal, but every click is swallowed.
DRY = {"on": False, "clicks": 0, "limit": 12, "stop": None, "hit": False}
_real_click = pyautogui.click


def _guarded_click(*a, **k):
    if DRY["on"]:
        DRY["clicks"] += 1
        if DRY["clicks"] >= DRY["limit"] and DRY["stop"]:
            DRY["hit"] = True
            DRY["stop"]()
        return None
    return _real_click(*a, **k)


pyautogui.click = _guarded_click

APP_VERSION = "1.1.3"
# Bump WHATS_NEW_ID when the notes change; the popup shows once per id.
WHATS_NEW_ID = "2026-12-04f"
WHATS_NEW = [
    ("Safety and testing (Settings)", [
        "Dry run: the program moves the mouse and reads items but never clicks. Use it to check a setup first.",
        "First-run checklist, Stop when spent (a chaos or divine budget), and Copy bug report.",
        "Test positions now also reads the item back, and every run ends with a session summary and its cost.",
    ]),
    ("Fractured items and best base", [
        "Horticrafting and Essence odds windows: pick the Fractured mod on your item. It stays through every craft, "
        "takes up one prefix or suffix slot and blocks its own group, so the odds, the per-stat Odds column and Compare "
        "crafts all change to match. It counts as met if it is one of your Want stats.",
        "Best base... ranks every base of the item type for your stats (and the fractured mod), best first.",
        "Fracture cost... shows what your stats cost by plain crafting, against fracturing one of them first "
        "(Fracturing Orb price fetched from poe.ninja) or buying a base that is already fractured, with chaos and "
        "divine totals for every stat you want.",
        "Fracture cost... also has Price check on trade site: opens the official trade search with your wanted "
        "stats as fractured, matching at least 1 (or the number you set), cheapest first.",
    ]),
    ("Odds windows", [
        "Click the Odds or Modifier header to sort. Save and load Want / Avoid / Have presets per item type.",
        "Compare crafts ranks every craft (Horticrafting) or every matching essence for your stats, cheapest first.",
        "Prices refresh when the window opens, and the League box lists poe.ninja's leagues.",
    ]),
    ("Map chaos and Alteration tabs", [
        "Map chaos: Chaos in stash, and a Matched maps list (click one to find its slot).",
        "Alteration: fewer boxes on screen (Show all positions brings them back), a Limits card with In stash, "
        "Quick recipes, a Finished items list, and a worst-case cost line.",
    ]),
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
    "h_have_W": "", "h_have_V": "", "h_have_P": "", "h_have_R": "", "h_have_S": "",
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
    "dry_run": False, "c_adv_open": False, "c_show_all": False, "c_class_mem": "", "c_have_trans": "", "c_have_alt": "", "c_have_aug": "", "c_have_regal": "", "c_have_scour": "", "c_have_exalt": "", "c_have_annul": "", "c_recipe": "", "chaos_have": "", "chk_pos": False, "chk_read": False, "chk_dry": False, "chk_set": False, "auto_prices": True, "h_presets": "", "budget_val": "", "budget_unit": "chaos", "focus_guard": True, "alert_on": True, "c_price_league": "", "c_price_alt": "", "c_price_regal": "", "c_price_exalt": "", "c_price_scour": "", "c_price_trans": "", "c_price_aug": "", "c_price_mode": "per",
}
for _p in ("h", "e"):
    DEFAULTS.update({_p + "_fix": False, _p + "_fix_keep": 0, _p + "_fix_pre": 0, _p + "_fix_suf": 0,
                     _p + "_fix_ann": 6, _p + "_fix_exa": 1, _p + "_fix_annx": True, _p + "_fix_miss": 1,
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


def mod_blocks(text):
    """[(side, text)] for each prefix / suffix on an item copied with Ctrl+Alt+C: its header and stat lines."""
    out, cur = [], None
    for line in (text or "").splitlines():
        t = line.strip()
        if t.startswith("{"):
            if cur:
                out.append((cur[0], "\n".join(cur[1])))
            m = _MOD_HDR.search(t)
            cur = (m.group(1).lower(), [line]) if m else None
            continue
        if t.startswith("--------"):
            if cur:
                out.append((cur[0], "\n".join(cur[1])))
            cur = None
            continue
        if cur is not None:
            cur[1].append(line)
    if cur:
        out.append((cur[0], "\n".join(cur[1])))
    return out


def count_wanted_mods(text, pos_terms):
    """How many prefixes / suffixes on the item match any of the wanted terms (each mod counted once, so a
    regex written as one term with | still counts every wanted mod)."""
    return sum(1 for _side, bt in mod_blocks(text) if any(t.search(bt) for t in pos_terms))


def annul_keep_chance(total, keep):
    """Chance that Annulling down from `total` mods to `keep` mods never removes one of the `keep`
    wanted mods: each Annul removes one mod at random, so this is 1 / C(total, keep)."""
    if total <= keep or keep < 0:
        return 1.0
    return 1.0 / math.comb(total, keep)


def fixup_preview(keep, wanted, top=6):
    """One line of odds for the fix-up card: the chance an Annul run keeps every wanted mod."""
    k = keep or wanted
    if k <= 0:
        return "Put your wanted stats in the regex to see the odds."
    parts = [f"{t} mods {annul_keep_chance(t, k) * 100:.1f}%" for t in range(k + 1, top + 1)]
    if not parts:
        return f"The item already cannot have more than {k} mods, so nothing is annulled."
    return (f"Chance that annulling down to {k} mod(s) never removes a wanted one, by mods on the item: "
            + ", ".join(parts) + ". If it does, the item is started over.")


def run_fixup(app, cfg, text, pos_terms, matches, read, use_orb, log, paused):
    """Annul / Exalt fix-up for an item that has (nearly) the wanted mods. Returns
    (result, text, annuls, exalts); result is "match", "lost" (an Annul removed a wanted mod),
    "unfixable" or "stop"."""
    ann = exa = 0
    if not pos_terms:
        return ("match" if matches(text) else "unfixable"), text, ann, exa    # nothing to protect: never annul
    keep0 = cfg["fx_keep"] or len(pos_terms)
    wp, ws = cfg["fx_pre"], cfg["fx_suf"]
    prev_have, last = None, None
    while True:
        if app.stop_event.is_set():
            return "stop", text, ann, exa
        paused()
        p, s_ = mod_counts(text)
        total = p + s_
        if total == 0 and last == "annul":
            log(f"The Annulments removed every mod (after {ann} annul(s)). Starting over.")
            return "lost", text, ann, exa
        if total == 0:
            if not cfg.get("_warned"):
                cfg["_warned"] = True
                log("Fix-up needs the Ctrl+Alt+C copy so mods can be counted (turn it on).")
            return ("match" if matches(text) else "unfixable"), text, ann, exa
        ok = matches(text)
        have = count_wanted_mods(text, pos_terms)        # mods on the item that match what you want
        keep = max(keep0, have)                          # never annul away a mod that matches
        if last == "annul" and prev_have is not None and have < prev_have:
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
                log(f"The item has {total} mods and {have} match your regex. Annulling down to {keep}: chance to "
                    f"keep every wanted mod {annul_keep_chance(total, keep) * 100:.1f}%.")
            action, orb = "annul", cfg["fx_ann_pos"]
        else:
            miss = len(pos_terms) - sum(1 for t in pos_terms if t.search(text))
            if not ok and (miss > max(1, cfg.get("fx_miss", 1)) or have < 1):
                return "unfixable", text, ann, exa
            if exa >= cfg["fx_exa"]:
                return "unfixable", text, ann, exa
            useless = max(0, total - have)
            if cfg.get("fx_annx") and useless > 0 and ann < cfg["fx_ann"]:
                # make room: an Annulment removes one mod at random, so it may take a wanted one
                if last != "annul":
                    log(f"Annulling to remove a useless mod ({useless} of {total} mods): "
                        f"{useless / total * 100:.0f}% chance it is the useless one, otherwise the item is started over.")
                action, orb = "annul", cfg["fx_ann_pos"]
            elif p >= pmax and s_ >= pmax:
                return "unfixable", text, ann, exa
            else:
                action, orb = "exalt", cfg["fx_exa_pos"]
        prev_have, last = have, action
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


def has_adv_text(text):
    """True when the text came from Ctrl+Alt+C (it has { Prefix Modifier ... } header lines)."""
    return bool(re.search(r"^\{[^}\n]*Modifier", text or "", re.M))


def press_copy(adv):
    """Ctrl+C, or Ctrl+Alt+C when adv. The keys are held one after another with short gaps: the game
    can miss Alt when a combination is sent in a single instant."""
    keys = ("ctrl", "alt", "c") if adv else ("ctrl", "c")
    try:
        for k in keys:
            pyautogui.keyDown(k)
            time.sleep(0.025)
        time.sleep(0.05)
    finally:
        for k in reversed(keys):
            try:
                pyautogui.keyUp(k)
            except Exception:
                pass
            time.sleep(0.015)


def position_read_check(app, adv):
    """With the cursor on the item spot, copy and say whether item text came back."""
    try:
        pyperclip.copy("")
        time.sleep(0.2)
        press_copy(adv)
        time.sleep(0.5)
        text = pyperclip.paste() or ""
    except Exception as e:
        return f"Read check failed: {e}"
    if not text.strip():
        return "Read check: NOTHING was copied. The Item position is not over an item, or the copy key is not working."
    first = [ln for ln in text.splitlines() if ln.strip() and not ln.startswith("Item Class")]
    name = first[1] if len(first) > 1 and first[0].startswith("Rarity") else (first[0] if first else "?")
    extra = ""
    if adv and "{ " not in text:
        extra = " (no affix headers: Ctrl+Alt+C may not be on in the game options)"
    return f"Read check: OK, read '{name.strip()[:40]}'{extra}"


def read_clip(app, adv):
    """Press the copy keys and wait for the item text. With Ctrl+Alt+C, if the text comes back
    without affix headers the copy is tried once more; app.adv_missing says whether it still lacked them."""
    text = ""
    for attempt in (0, 1):
        if attempt:
            pyperclip.copy("")
            app._sleep(0.2)
        press_copy(adv)
        end = time.time() + (0.6 if not attempt else 0.9)
        text = ""
        while time.time() < end and not app.stop_event.is_set():
            app._sleep(0.03)
            text = pyperclip.paste()
            if text:
                break
        if not adv or not text or has_adv_text(text) or app.stop_event.is_set():
            break
    app.adv_missing = bool(adv and text and not has_adv_text(text))
    return text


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


_league_cache = {}


def fetch_leagues(get=None):
    """League names poe.ninja lists, current first. Cached for 15 minutes."""
    now = time.time()
    if _league_cache.get("t") and now - _league_cache["t"] < 900 and _league_cache.get("v"):
        return _league_cache["v"]
    data = _ninja_json(f"{PRICE_API}/leagues", get)
    names = []
    for it in data if isinstance(data, list) else []:
        n = str((it or {}).get("id") or (it or {}).get("name") or "").strip()
        if n and n not in names:
            names.append(n)
    if not names:
        raise RuntimeError("poe.ninja returned no leagues.")
    _league_cache.update(t=now, v=names)
    return names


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


TRADE_CATEGORY = {
    "Amulets": "accessory.amulet", "Belts": "accessory.belt", "Rings": "accessory.ring",
    "Body Armours": "armour.chest", "Boots": "armour.boots", "Gloves": "armour.gloves",
    "Helmets": "armour.helmet", "Quivers": "armour.quiver", "Shields": "armour.shield",
    "Bows": "weapon.bow", "Claws": "weapon.claw", "Daggers": "weapon.dagger", "Rune Daggers": "weapon.runedagger",
    "One Hand Axes": "weapon.oneaxe", "One Hand Maces": "weapon.onemace", "One Hand Swords": "weapon.onesword",
    "Thrusting One Hand Swords": "weapon.onesword", "Sceptres": "weapon.sceptre", "Staves": "weapon.staff",
    "Warstaves": "weapon.warstaff", "Two Hand Axes": "weapon.twoaxe", "Two Hand Maces": "weapon.twomace",
    "Two Hand Swords": "weapon.twosword", "Wands": "weapon.wand", "Fishing Rods": "weapon.rod",
    "Jewels": "jewel.base", "Abyss Jewels": "jewel.abyss", "Small Cluster Jewels": "jewel.cluster",
    "Medium Cluster Jewels": "jewel.cluster", "Large Cluster Jewels": "jewel.cluster"}
_trade_cache = {}


def trade_norm(text):
    """Stat text with every number or range replaced by #, the way the trade site writes it."""
    t = re.sub(r"\(?\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?)?\)?", "#", str(text).split("\n")[0])
    return re.sub(r"\s+", " ", t).strip().lower().lstrip("+")


def fetch_trade_fractured(get=None):
    """{normalised stat text -> trade id} for the trade site's Fractured stats. Cached for an hour."""
    now = time.time()
    if _trade_cache.get("t") and now - _trade_cache["t"] < 3600:
        return _trade_cache["v"]
    req = urllib.request.Request("https://www.pathofexile.com/api/trade/data/stats",
                                 headers={"User-Agent": PRICE_UA, "Accept": "application/json"})
    with (get or urllib.request.urlopen)(req, timeout=15) as r:
        data = json.loads(r.read().decode("utf-8"))
    out = {}
    for grp in data.get("result", []):
        if str(grp.get("label", "")).lower() != "fractured":
            continue
        for e in grp.get("entries", []):
            out.setdefault(trade_norm(e.get("text", "")), e.get("id"))
    if not out:
        raise RuntimeError("The trade site returned no Fractured stats.")
    _trade_cache.update(t=now, v=out)
    return out


def trade_url(league, stat_ids, min_count=1, category=None):
    """Trade search link: Instant Buyout items where at least min_count of these stats are FRACTURED, cheapest first."""
    q = {"query": {"status": {"option": "securable"},
                   "stats": [{"type": "count", "value": {"min": max(1, int(min_count))},
                              "filters": [{"id": i, "disabled": False} for i in stat_ids]}]},
         "sort": {"price": "asc"}}
    if category:
        q["query"]["filters"] = {"type_filters": {"filters": {"category": {"option": category}}}}
    return ("https://www.pathofexile.com/trade/search/" + urllib.parse.quote(str(league), safe="")
            + "?q=" + urllib.parse.quote(json.dumps(q, separators=(",", ":"))))


_frac_price_cache = {}


def fetch_fracturing_price(league="", get=None):
    """(league used, chaos value of ONE Fracturing Orb) from poe.ninja. Cached for 15 minutes."""
    now = time.time()
    hit = _frac_price_cache.get(league)
    if hit and now - hit[0] < 900:
        return hit[1], hit[2]
    league = _ninja_league(league, get)
    err = None
    for kind in ("Currency", "Fragments", "Scarab"):
        try:
            v = _ninja_exchange(league, kind, get).get("Fracturing Orb", 0)
        except Exception as e:
            err = e
            continue
        if v > 0:
            _frac_price_cache[""] = _frac_price_cache[league] = (now, league, v)
            return league, v
    raise RuntimeError(str(err) if err else f"poe.ninja has no Fracturing Orb price for '{league}'.")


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
def follow_topmost(win, app):
    """A window opened from the app has to sit above it when the app is kept on top, or it opens hidden behind."""
    try:
        win.attributes("-topmost", bool(app.vars["on_top"].get()))
    except Exception:
        pass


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


CRAFT_ACTION_TITLE = {
    "stop": "Stop (leave the item as it is)",
    "augment": "Augment, then check",
    "regal": "Regal, then stop",
    "regal_exalt": "Regal + Exalt, then stop",
    "annul": "Annul, then check",
    "annul_to": "Annul until the final regex matches",
    "scour": "Scour and start over",
    "regal_check": "Regal, check final regex (miss = restart)",
    "regal_exalt_check": "Regal + Exalt, check final regex (miss = restart)",
}
# what to do next, by the status the run ended with
CRAFT_WHY = {
    "STALLED": "Nothing changed on the item several times in a row. Usual causes: out of that orb, a click that "
               "missed, or the game window lost focus. Check the orb stack, run Test positions, and keep the "
               "game window in front.",
    "LIMIT": "The item used up its Max for an orb without matching. Raise that Max (or the odds are low for the "
             "chosen stats) and start again.",
    "EMPTY": "Nothing was copied from the item spot. Check the position and that the item is there, then run "
             "Test read.",
    "ENDED": "The item changed into something the run can't continue on (no longer magic). Reset it and start "
             "again.",
    "WRONG ITEM": "The item at that spot isn't what the run expects (for example not magic or not the item type). "
                  "Check what is in the slot.",
    "ORB CHECK": "An orb position isn't on the right orb. Re-pick it with the Pick button, then Test positions.",
    "OUT OF ORBS": "You ran out of an orb you entered under In stash. Restock and update the box, or clear it for "
                   "no limit.",
    "ABORTED": "The mouse was moved into a screen corner, which aborts the run on purpose.",
    "ERROR": "Something unexpected stopped the run. Use Copy bug report in Settings and send it.",
}

CRAFT_MEM_KEYS = ("c_action", "c_smart", "c_smart_pair", "c_smart_open", "c_prep", "c_orb_check", "c_settle",
                  "c_settle_p", "c_settle_s", "c_max", "c_max_aug", "c_max_regal", "c_max_scour", "c_max_exalt",
                  "c_max_annul", "c_max_trans")

CRAFT_RECIPES = {
    "Alteration spam, then Regal": {"c_action": "regal", "c_smart": False, "c_prep": True},
    "Alteration + Augment, then Regal": {"c_action": "regal", "c_smart": True, "c_prep": True, "c_adv": True},
    "Alteration + Augment, Regal + Exalt, check": {"c_action": "regal_exalt_check", "c_smart": True,
                                                    "c_prep": True, "c_adv": True},
    "Alteration spam, then stop": {"c_action": "stop", "c_smart": False},
    "Alteration, then Annul to the final regex": {"c_action": "annul_to", "c_smart": False, "c_adv": True},
}


class OutOfOrbs(Exception):
    """An orb you typed under In stash ran out."""


def craft_positions_needed(action, smart, prep, mode):
    """Position keys a run uses: orb keys (trans, alt, ...), 'item' for single mode, 'grid' for inventory mode."""
    need = craft_orbs_needed(action, smart, prep)
    return need + (["grid"] if mode == "inventory" else ["item"])


def validate_craft_setup(cfg, terms, final, screen=None):
    """(errors, warnings) found before a run starts. cfg has orbs, max, action, mode positions."""
    errs, warns = [], []
    need = craft_orbs_needed(cfg["action"], cfg.get("smart"), cfg.get("prep"))
    pos = {k: tuple(cfg["orbs"][k]) for k in need if k in cfg["orbs"]}
    if cfg.get("slots") and cfg["slots"][0][2] is None:
        pos["item"] = tuple(cfg["slots"][0][1])
    names = dict(CRAFT_ORB_LABEL, item="Item")
    keys = list(pos)
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            if abs(pos[a][0] - pos[b][0]) < 6 and abs(pos[a][1] - pos[b][1]) < 6:
                errs.append(f"The {names[a]} and {names[b]} positions are the same spot. Re-pick one of them.")
    if screen:
        sw, sh = screen
        for k, (x, y) in pos.items():
            if not (0 <= x < sw and 0 <= y < sh):
                errs.append(f"The {names[k]} position ({x}, {y}) is outside the screen ({sw}x{sh}). "
                            "Re-pick it (the resolution may have changed).")
    for k in need:
        if cfg["max"].get(k, 1) < 1:
            errs.append(f"Max for the {names[k]} orb is below 1.")
    pos_t = [t for t in terms if not t.neg]
    if not pos_t and cfg["action"] != "stop":
        warns.append("The target regex has only 'avoid' terms, so any item without them matches at once.")
    if final:
        neg_final = {t.raw[1:] for t in final if t.neg}
        clash = [t.raw for t in pos_t if t.raw in neg_final]
        if clash:
            errs.append("A stat you want in the target regex is excluded by the final regex: " + clash[0])
    if cfg["action"] in CRAFT_FINAL_ACTIONS and not final:
        warns.append("This action has no final regex, so it will not check the result after the follow-up orb.")
    return errs, warns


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


def horti_chaos(v, cost, times):
    """Chaos value of `times` crafts of lifeforce `cost`, from the lifeforce price boxes (None if not all priced)."""
    div = str(v["h_price_unit"].get()) == "div"
    d = div_chaos(v) if div else None
    tot, any_, missing = 0.0, False, False
    for k, amt in cost.items():
        pr = _num(v["h_price_" + k])
        if pr is None or (div and (not d or pr <= 0)):
            missing = True
            continue
        any_ = True
        tot += amt * times * (d / pr if div else (pr / 1000 if k in "WVP" else pr))
    return tot if any_ and not missing else None


def run_cost(v, mode, counts, cost=None):
    """(chaos spent, [what had no price]) for a run, from the price boxes. Annulment orbs have no price box
    and are listed as unpriced."""
    spent, miss = 0.0, []

    def add(n, price, label):
        nonlocal spent
        if not n:
            return
        if price is None:
            miss.append(label)
        else:
            spent += n * price

    if mode == "craft":
        for k in CRAFT_COUNT_KEYS:
            key = "c_price_" + ("aug" if k == "augment" else k)
            add(counts.get(k, 0), price_chaos(v, key) if key in v else None, CRAFT_ORB_LABEL.get(k, k))
    elif mode == "essence":
        add(counts.get("essence", 0), essence_price_chaos(v), "essences")
        add(counts.get("scour", 0), price_chaos(v, "c_price_scour"), "scours")
        add(counts.get("exalt", 0), price_chaos(v, "c_price_exalt"), "exalts")
        add(counts.get("annul", 0), None, "annuls")
    else:
        hc = horti_chaos(v, cost or {}, counts.get("crafts", 0)) if counts.get("crafts") else 0.0
        if hc is None:
            miss.append("lifeforce")
        else:
            spent += hc
        add(counts.get("exalt", 0), price_chaos(v, "c_price_exalt"), "exalts")
        add(counts.get("annul", 0), None, "annuls")
    return spent, miss


def budget_chaos(v):
    """The spend budget in chaos (None when off or when it is in divines and the Divine price is unknown)."""
    b = _num(v["budget_val"])
    if not b or b <= 0:
        return None
    if str(v["budget_unit"].get()) == "div":
        d = div_chaos(v)
        return b * d if d else None
    return b


def session_lines(v, mode, counts, cost, secs, fx):
    """The summary printed when a run ends."""
    if v is None:
        return []
    try:
        return _session_lines(v, mode, counts, cost, secs, fx)
    except Exception:
        return []


def _session_lines(v, mode, counts, cost, secs, fx):
    names = {"alt": "Alterations", "trans": "Transmutes", "augment": "Augments", "regal": "Regals",
             "annul": "Annuls", "scour": "Scours", "exalt": "Exalts", "crafts": "Crafts",
             "essence": "Essences"}
    parts = [f"{n:,} {names.get(k, k)}" for k, n in counts.items() if n]
    out = ["Session: " + (", ".join(parts) if parts else "nothing used") + f" in {secs / 60:.1f} min."]
    if mode == "horti" and cost and counts.get("crafts"):
        out.append("Lifeforce used: " + horti_cost_text(cost, counts["crafts"]) + ".")
    spent, miss = run_cost(v, mode, counts, cost)
    if spent:
        out.append(f"Cost: {spent:,.1f} chaos{with_divine(v, spent)}"
                   + (f" (no price for {', '.join(miss)})." if miss else "."))
    elif miss:
        out.append("Cost: not worked out (no price for " + ", ".join(miss) + ").")
    if fx and fx.get("tried"):
        out.append(f"Fix-ups: {fx['tried']} tried, {fx['fixed']} reached a match, {fx['lost']} lost a wanted mod "
                   f"to an Annul, {fx['tried'] - fx['fixed'] - fx['lost']} gave up.")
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
        follow_topmost(self, app)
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
        self._pos_widgets = {}
        keys = ("trans", "alt", "augment", "regal", "scour", "exalt", "annul", "item", "grid", "grid")
        for i, (label, xk, yk, mx) in enumerate(rows, start=1):
            self._pos_row(f1, i, label, xk, yk)
            self._pos_widgets.setdefault(keys[i - 1], []).extend(f1.grid_slaves(row=i))
        tipped(f1, ttk.Checkbutton, "Shows every position row, including the ones this setup does not use.",
               text="Show all positions", variable=self.vars["c_show_all"]).grid(
            row=len(rows) + 2, column=0, columnspan=6, sticky="w", pady=(6, 0))
        self.pos_hint = ttk.Label(
            f1, style="Muted.TLabel", wraplength=270, justify="left",
            text="Click Pick, then hover the target in-game. Only the orbs you use need to be set. "
                 "Max = the most of that orb used on each item. First/Last slot are the same "
                 "ones as on the Map chaos tab.")
        self.pos_hint.grid(row=len(rows) + 1, column=0, columnspan=7, sticky="w", pady=(8, 0))

        # limits: the most of each orb per item, and how many you have
        cl, fl = app._card(left, "LIMITS")
        cl.pack(fill="x", pady=(0, 12))
        h1 = ttk.Label(fl, text="Max per item", style="Muted.TLabel")
        h1.grid(row=0, column=1, padx=(10, 0))
        Tooltip(h1, "The most of that orb used on ONE item. When reached, that item is given up on and the run "
                    "moves on. For Scouring with \"Scour and start over\", it is how many hits to collect before "
                    "moving on.")
        h2 = ttk.Label(fl, text="In stash", style="Muted.TLabel")
        h2.grid(row=0, column=2, padx=(10, 0))
        Tooltip(h2, "Optional: how many of that orb you have. The run stops before it runs out and the number "
                    "is reduced by what a run used. Blank = no limit. 'Check my orbs' fills it in for you.")
        self._lim_widgets = {}
        for i, (k, lab, mx) in enumerate((("trans", "Transmutation", "c_max_trans"), ("alt", "Alteration", "c_max"),
                                          ("augment", "Augmentation", "c_max_aug"), ("regal", "Regal", "c_max_regal"),
                                          ("scour", "Scouring", "c_max_scour"), ("exalt", "Exalted", "c_max_exalt"),
                                          ("annul", "Annulment", "c_max_annul")), start=1):
            w = [ttk.Label(fl, text=lab)]
            w[0].grid(row=i, column=0, sticky="w", pady=2)
            sp = ttk.Spinbox(fl, textvariable=self.vars[mx], from_=1, to=100000, increment=5, width=7)
            sp.grid(row=i, column=1, padx=(10, 0))
            hv = ttk.Entry(fl, textvariable=self.vars["c_have_" + ("aug" if k == "augment" else k)], width=8)
            hv.grid(row=i, column=2, padx=(10, 0))
            self._lim_widgets[k] = w + [sp, hv]

        # settings
        c2, f2 = app._card(left, "SETTINGS")
        c2.pack(fill="x", pady=(0, 12))
        app._spin_row(f2, 1, "Stall limit", "stall_limit", 2, 20, 1)
        ttk.Label(f2, style="Muted.TLabel", wraplength=270, justify="left",
                  text="The stall limit is shared with the Map chaos tab. Delays and countdown are in "
                       "the Settings tab."
                  ).grid(row=5, column=0, columnspan=6, sticky="w", pady=(6, 0))
        r = 6
        tipped(f2, ttk.Checkbutton, EXTRA_TIPS["c_prep"], text="Prepare the item",
               variable=self.vars["c_prep"]).grid(row=r, column=0, columnspan=6, sticky="w", pady=(10, 0))
        ttk.Label(f2, style="Muted.TLabel", wraplength=270, justify="left",
                  text="A Normal item gets a Transmutation orb. A Rare item is Scoured first, then Transmuted. "
                       "Off = only Magic items are crafted.").grid(row=r + 1, column=0, columnspan=6, sticky="w")
        self._adv_btn = ttk.Button(f2, command=self._toggle_adv)
        self._adv_btn.grid(row=r + 2, column=0, columnspan=6, sticky="w", pady=(10, 0))
        self._adv_frame = ttk.Frame(f2, style="Card.TFrame")
        self._adv_frame.grid(row=r + 3, column=0, columnspan=6, sticky="w")
        rr = 0
        for var, text, note in (
                ("c_smart", "Smart augment",
                 "Uses an Augmentation orb on a one-mod item when the open slot could finish it. "
                 "Needs Ctrl+Alt+C copy. Choose when:"),
                ("c_smart_pair", "   When one of my prefix + suffix stats is showing", ""),
                ("c_smart_open", "   When my one wanted stat is on the open side", ""),
                ("c_orb_check", "Check my orbs before starting",
                 "Reads each orb's stack size and checks the position is on the right orb.")):
            tipped(self._adv_frame, ttk.Checkbutton, EXTRA_TIPS[var], text=text.strip(), variable=self.vars[var]
                   ).grid(row=rr, column=0, sticky="w", padx=(22, 0) if text.startswith(" ") else 0,
                          pady=(2, 0) if text.startswith(" ") else (8, 0))
            rr += 1
            if note:
                ttk.Label(self._adv_frame, style="Muted.TLabel", wraplength=270, justify="left",
                          text=note).grid(row=rr, column=0, sticky="w")
                rr += 1
        if self.vars["c_smart"].get():
            self.vars["c_adv_open"].set(True)
        self._toggle_adv(keep=True)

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
        self.cost_lbl = ttk.Label(left, text="", style="Muted.TLabel", wraplength=300, justify="left")
        self.cost_lbl.pack(fill="x", pady=(6, 0))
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
        pbar = ttk.Frame(prow, style="Card.TFrame")
        pbar.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        for _c in range(3):
            pbar.columnconfigure(_c, weight=1, uniform="pb")
        for i, (text, cmd) in enumerate((("Save", self._save_preset), ("Save as...", self._save_preset_as),
                          ("Rename", self._rename_preset), ("Delete", self._delete_preset),
                          ("Export...", self._export_preset), ("Import...", self._import_preset))):
            tipped(pbar, ttk.Button, PRESET_TIPS[text], text=text, command=cmd
                   ).grid(row=i // 3, column=i % 3, sticky="ew", padx=(0, 4), pady=(0, 4))
        ttk.Label(prow, text="Quick recipe", style="Muted.TLabel").grid(row=2, column=0, padx=(0, 8), pady=(6, 0))
        rbar = ttk.Frame(prow, style="Card.TFrame")
        rbar.grid(row=2, column=1, sticky="ew", pady=(6, 0))
        rbar.columnconfigure(0, weight=1)
        ttk.Combobox(rbar, textvariable=self.vars["c_recipe"], state="readonly",
                     values=list(CRAFT_RECIPES)).grid(row=0, column=0, sticky="ew", padx=(0, 8))
        tipped(rbar, ttk.Button, "Sets how the item is finished (the 'Then' choice, Smart augment, Prepare the "
               "item) in one click. It does not touch your regexes or limits.", text="Apply",
               command=self._apply_recipe).grid(row=0, column=1)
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
                tipped(f3, ttk.Radiobutton, CRAFT_ACTION_TIPS.get(val, texts[val]),
                       text=CRAFT_ACTION_TITLE.get(val, texts[val]),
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
        for k in ("c_action", "c_smart", "c_prep", "c_mode", "c_show_all"):
            self.vars[k].trace_add("write", self._update_rows)
        self._update_rows()
        for k in ("c_action", "c_smart", "c_prep", "c_mode", "c_max", "c_max_aug", "c_max_regal", "c_max_scour",
                  "c_max_exalt", "c_max_annul", "c_max_trans", "c_price_mode", "c_price_alt", "c_price_regal",
                  "c_price_exalt", "c_price_scour", "c_price_trans", "c_price_aug"):
            self.vars[k].trace_add("write", lambda *a: self.after_idle(self._update_cost))
        self.vars["dry_run"].trace_add("write", lambda *a: self.after_idle(self._update_dry))
        self._update_dry()

        # status
        c4, f4 = app._card(right, "LIVE STATUS")
        c4.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for i in range(4):
            f4.columnconfigure(i, weight=1)
        self.status_lbl = tk.Label(f4, text="IDLE", bg=CARD, fg=MUTED,
                                   font=("Segoe UI Semibold", 20), anchor="w")
        self.status_lbl.grid(row=1, column=0, columnspan=4, sticky="w")
        self.dry_lbl = tk.Label(f4, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 11))
        self.dry_lbl.grid(row=1, column=3, sticky="e")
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
        c6, f6 = app._card(right, "FINISHED ITEMS  (click one to see it and find its slot)")
        c6.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        f6.columnconfigure(0, weight=1)
        self.hit_list = tk.Listbox(f6, height=5, bg=FIELD, fg=TEXT, relief="flat", highlightthickness=0,
                                   selectbackground=ACCENT, selectforeground=BG, font=("Consolas", 9),
                                   activestyle="none", exportselection=False)
        self.hit_list.grid(row=1, column=0, sticky="ew")
        hsb = ttk.Scrollbar(f6, orient="vertical", command=self.hit_list.yview)
        hsb.grid(row=1, column=1, sticky="ns")
        self.hit_list.configure(yscrollcommand=hsb.set)
        self.hit_list.bind("<<ListboxSelect>>", self._hit_pick)
        tipped(f6, ttk.Button, "Copies every finished item's slot and result to the clipboard.", text="Copy list",
               command=self._hits_copy).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.hits, self._hit_cell, self._pos_txt = [], None, ""
        self._mem_busy = False
        for k in CRAFT_MEM_KEYS:
            self.vars[k].trace_add("write", lambda *a: self.after_idle(self._mem_save))
        self.vars["c_target_class"].trace_add("write", lambda *a: self.after_idle(self._mem_restore))
        self._update_cost()

    # ---------- finished items list ----------
    def _hits_clear(self):
        if self.__dict__.get("_hit_cell") is not None:
            self._outline(self._hit_cell, False)
        self.hits, self._hit_cell = [], None
        try:
            self.hit_list.delete(0, "end")
        except Exception:
            pass

    def _hit_add(self, cell, label, detail, text):
        self.hits.append((cell, label, detail, text))
        self.hit_list.insert("end", detail)

    def _outline(self, cell, on):
        item = self.cells.get(cell) if cell is not None else None
        if item:
            self.canvas.itemconfig(item, outline=TEXT if on else "", width=3 if on else 1)

    def _hit_pick(self, _e=None):
        sel = self.hit_list.curselection()
        if not sel:
            return
        cell, _label, _detail, text = self.hits[sel[0]]
        self._set_item(text)
        if self._hit_cell is not None:
            self._outline(self._hit_cell, False)
        self._hit_cell = cell
        self._outline(cell, True)

    def _hits_copy(self):
        if not self.hits:
            return
        try:
            self.clipboard_clear()
            self.clipboard_append("\n".join(d for _c, _l, d, _t in self.hits))
        except Exception:
            pass

    # ---------- recipes ----------
    def _apply_recipe(self):
        rec = CRAFT_RECIPES.get(self.vars["c_recipe"].get())
        if not rec:
            return
        for k, val in rec.items():
            self.vars[k].set(val)
        self._sync_final()
        self._log(f"Recipe applied: {self.vars['c_recipe'].get()}.", BLUE)

    # ---------- per item type memory ----------
    def _mem_all(self):
        try:
            d = json.loads(self.vars["c_class_mem"].get() or "{}")
            return d if isinstance(d, dict) else {}
        except (ValueError, tk.TclError):
            return {}

    def _mem_save(self):
        cls = self.vars["c_target_class"].get()
        if self.__dict__.get("_mem_busy") or not cls:
            return
        d = self._mem_all()
        try:
            d[cls] = {k: self.vars[k].get() for k in CRAFT_MEM_KEYS}
            self.vars["c_class_mem"].set(json.dumps(d))
        except Exception:
            pass

    def _mem_restore(self):
        cls = self.vars["c_target_class"].get()
        saved = self._mem_all().get(cls)
        if self.__dict__.get("_mem_busy") or not cls or not isinstance(saved, dict):
            return
        self._mem_busy = True
        try:
            for k in CRAFT_MEM_KEYS:
                if k in saved:
                    self.vars[k].set(saved[k])
        except Exception:
            pass
        self._mem_busy = False
        self._sync_final()
        self._log(f"Restored your last settings for {cls}.", MUTED)

    def _spend_stash(self):
        """Take what a finished run used off the In stash boxes (not after a dry run)."""
        if DRY.get("on"):
            return
        for k, n in self.counts.items():
            var = self.vars.get("c_have_" + ("aug" if k == "augment" else k))
            if var is None or not n:
                continue
            raw = str(var.get()).replace(",", "").strip()
            if raw:
                try:
                    var.set(str(max(0, int(float(raw)) - int(n))))
                except ValueError:
                    pass

    def _update_dry(self):
        try:
            self.dry_lbl.config(text="DRY RUN: no clicks" if self.vars["dry_run"].get() else "")
        except Exception:
            pass

    def _update_cost(self):
        """Worst-case chaos one item can cost with the Max boxes and the prices typed in the odds window."""
        try:
            need = craft_orbs_needed(self.vars["c_action"].get(), bool(self.vars["c_smart"].get()),
                                     bool(self.vars["c_prep"].get()))
            counts = {k: int(self.vars[CRAFT_MAX_VARS[k]].get() or 0) for k in need}
            spent, miss = run_cost(self.vars, "craft", counts)
            n = len(self.selected) if self.vars["c_mode"].get() == "inventory" else 1
            if spent:
                txt = f"Most one item can cost: {spent:,.0f} chaos{with_divine(self.vars, spent)}"
                if n > 1:
                    txt += f"  ({n} items: {spent * n:,.0f})"
                if miss:
                    txt += f". No price for {', '.join(miss)}."
            else:
                txt = ("Worst-case cost shows here once prices are filled in (Item regex editor > odds / prices)."
                       if miss else "")
            self.cost_lbl.config(text=txt)
        except Exception:
            pass

    def _toggle_adv(self, keep=False):
        """Show or hide the advanced settings (Smart augment, Check my orbs)."""
        if not keep:
            self.vars["c_adv_open"].set(not self.vars["c_adv_open"].get())
        on = bool(self.vars["c_adv_open"].get())
        self._adv_btn.config(text=("\u25be  Advanced options" if on else "\u25b8  Advanced options"))
        if on:
            self._adv_frame.grid()
        else:
            self._adv_frame.grid_remove()

    def _update_rows(self, *_):
        """Show only the position and limit rows the current setup uses."""
        try:
            show_all = bool(self.vars["c_show_all"].get())
            need = craft_positions_needed(self.vars["c_action"].get(), bool(self.vars["c_smart"].get()),
                                          bool(self.vars["c_prep"].get()), self.vars["c_mode"].get())
        except Exception:
            return
        for k, ws in self._pos_widgets.items():
            on = show_all or k in need
            for w in ws:
                w.grid() if on else w.grid_remove()
        for k, ws in self._lim_widgets.items():
            on = show_all or k in need
            for w in ws:
                w.grid() if on else w.grid_remove()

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
        self._mem_busy = True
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
        self._mem_busy = False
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
                    if "item" in name.lower() and "inventory" not in name.lower():
                        q.put(("craft", "log", position_read_check(app, bool(self.vars["c_adv"].get())), MUTED))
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
            press_copy(adv)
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
        try:
            screen = tuple(pyautogui.size())
            screen = screen if len(screen) == 2 and all(isinstance(x, int) for x in screen) else None
        except Exception:
            screen = None
        errs, warns = validate_craft_setup(cfg, terms, final, screen)
        if errs:
            messagebox.showerror("Check your setup", "\n\n".join(errs))
            return
        if warns and not messagebox.askyesno("Check your setup", "\n\n".join(warns) + "\n\nStart anyway?"):
            return
        cfg["have"] = {}
        for k in CRAFT_COUNT_KEYS:
            raw = str(self.vars["c_have_" + ("aug" if k == "augment" else k)].get()).replace(",", "").strip()
            if raw:
                try:
                    cfg["have"][k] = max(0, int(float(raw)))
                except ValueError:
                    pass
        app.stop_event.clear()
        app.pause_event.clear()
        app.dry_begin(self._log)
        cfg["budget"] = app.budget_start(self._log)
        self._hits_clear()
        self._pos_txt = ""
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
            self._set_status(msg[1], msg[2], msg[3] + self.__dict__.get("_pos_txt", ""))
        elif kind == "pos":
            self._pos_txt = f"   (item {msg[1]} of {msg[2]})" if msg[2] > 1 else ""
        elif kind == "have":
            if msg[1] in CRAFT_COUNT_KEYS:
                self.vars["c_have_" + ("aug" if msg[1] == "augment" else msg[1])].set(str(msg[2]))
        elif kind == "hit":
            self._hit_add(msg[1], msg[2], msg[3], msg[4])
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
            if bool(self.vars["c_adv"].get()):
                if has_adv_text(text):
                    self._log("Ctrl+Alt+C copy works: affix details were received.", GREEN)
                else:
                    self._log("Ctrl+Alt+C did not return affix details: this looks like a plain copy. Affix-name "
                              "matching and the fix-up's mod counting will not work.", RED)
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
            hint = CRAFT_WHY.get(msg[2], "")
            self._set_status(msg[2], msg[3], msg[1] + (("\n" + hint) if hint else ""))
            self._log(msg[1], msg[3])
            if hint:
                self._log("Next step: " + hint, MUTED)
            self._spend_stash()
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
            return read_clip(app, cfg.get("adv"))

        budget = {"hit": False, "chaos": cfg.get("budget")}

        class LimitHit(Exception):
            pass

        def use(orb):
            wait_game()
            if cur["ic"][orb] >= cfg["max"][orb]:
                raise LimitHit(orb)
            if orb in cfg.get("have", {}) and counts[orb] >= cfg["have"][orb]:
                raise OutOfOrbs(orb)
            move(cfg["orbs"][orb]); wait()
            pyautogui.click(button="right"); wait()
            move(cur["pos"]); wait()
            pyautogui.click(button="left"); wait()
            cur["ic"][orb] += 1
            counts[orb] += 1
            put("counts", dict(counts))
            if budget["chaos"] and not budget["hit"]:
                spent, _m = run_cost(app.vars, "craft", counts)
                if spent >= budget["chaos"]:
                    budget["hit"] = True
                    put("log", f"Budget reached: {spent:,.1f} of {budget['chaos']:,.1f} chaos spent.", ACCENT)
                    app.stop_event.set()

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
            for ln in session_lines(getattr(app, "vars", None), "craft", dict(counts), None, time.time() - started, None):
                put("log", ln, MUTED)
            put("done", detail + (" Budget reached." if budget["hit"] else ""), label, color)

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
                    if n is not None:
                        put("have", orb, n)
                        cfg.setdefault("have", {})[orb] = n
                    if n is None:
                        put("log", f"{CRAFT_ORB_LABEL[orb]}: could not read the stack size.", ACCENT)
                    elif n < cfg["max"][orb]:
                        put("log", f"Only {n:,} {CRAFT_ORB_LABEL[orb]} in the stack, less than your max "
                                   f"of {cfg['max'][orb]:,} per item. It may run out.", ACCENT)
                    else:
                        put("log", f"{CRAFT_ORB_LABEL[orb]}: {n:,} in the stack.", GREEN)
            results = {"match": 0, "other": 0}
            for n, (label, pos, cell) in enumerate(slots, start=1):
                put("pos", n, len(slots))
                if cell:
                    put("cell", cell, "rolling")
                    put("log", f"Item {n} of {len(slots)}: {label}", BLUE)
                code, detail = craft_one(pos, label, cell, single)
                status, color, cell_state = CRAFT_OUTCOME[code]
                if code in ("match", "done"):
                    txt = next((t for lb, t in reversed(matched) if lb == label), "")
                    put("hit", cell, label, detail, txt)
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
        except OutOfOrbs as e:
            o = str(e)
            finish("OUT OF ORBS", ACCENT, f"Out of {CRAFT_ORB_LABEL[o]} orbs: the {cfg['have'][o]:,} you entered "
                                          f"under In stash are used up.")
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
        for g, side, infl, tg, tiers, nm, _names, *_x in e["m"]:
            excl = _x[0] if _x else g      # mods of one group exclude each other, whatever their stat
            txt = _x[2] if len(_x) > 2 else ""   # the mod's text, only where its tier name is shared by several mods
            if infl and infl not in influences:
                continue
            tl = [(lvl, ws[variant]) for lvl, ws in tiers if ws[variant] > 0]
            # tier number among all tiers this base has (T1 = highest required level)
            ok = [(lvl, w, n + 1) for n, (lvl, w) in enumerate(tl) if lvl <= ilvl]
            wt = sum(w for _, w, _ in ok)
            if wt > 0:
                self.entries.append((g, side, frozenset(tagn[i] for i in tg), wt, ok, infl, nm, excl, txt))
        self.n = len(self.entries)
        self.by_group = {x[0]: i for i, x in enumerate(self.entries)}
        ids = {}
        self.excl = [ids.setdefault(x[7], len(ids)) for x in self.entries]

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
                   seed=12345, min_trials=20000, rel_err=0.02, time_cap=10.0, progress=None, tally=None, fracture=None):
    """Monte Carlo of one station craft. Returns a dict with p (chance one craft gives a result that
    satisfies the wanted stats), se (standard error), trials, and notes.

    craft: 'essence' (fixed = (group, side, tier): that mod is guaranteed, the rest random),
           'reforge' (guaranteed tagged mod), 'more' / 'less' (re-weight mods the item has),
           'augment' (add a tagged mod, remove another), 'influence' (guaranteed influence mod).
    want:  {group: set of accepted tier numbers or None for any tier}
    avoid: groups that must not be on the item.   need: how many wanted stats are enough (None = all)
    have:  groups on the item before the craft (needed by more / less / augment).
    tally: optional list (one slot per pool entry) that counts how often each modifier ends up on the item.
    fracture: group of a modifier that is fractured on the item: it cannot be rerolled or removed, so it stays through
           the craft, takes up one prefix or suffix slot, blocks its own group, and counts as a met stat if it is wanted."""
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
    frac_i = None
    if fracture:
        frac_i = pool.by_group.get(fracture)
        if frac_i is None:
            return {"p": 0.0, "se": 0.0, "trials": 0, "notes": notes + ["The fractured modifier cannot roll on this base."]}
    if craft == "essence":
        if not fixed:
            return {"p": 0.0, "se": 0.0, "trials": 0, "notes": notes + ["This essence does nothing on this item type."]}
        fixed_i = pool.by_group.get(fixed[0])
        ts = want_i.get(fixed_i)
        fixed_bad = fixed_i is not None and ts is not None and fixed[2] not in ts
        if frac_i is not None and fixed_i is not None and fixed_i != frac_i and pool.excl[fixed_i] == pool.excl[frac_i]:
            return {"p": 0.0, "se": 0.0, "trials": 0, "notes": notes + ["The essence's modifier cannot sit next to the fractured one."]}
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

    ex = pool.excl

    def pick(cur_groups, cnt):
        """Draw one new mod respecting side caps and groups already on the item."""
        used = {ex[j] for j in cur_groups if j >= 0}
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
            if ex[i] not in used:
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
                if frac_i is not None and frac_i not in cur:
                    cur.append(frac_i)
                curset = set(cur)
                for i in cur:
                    cnt[sides[i]] += 1
                used_ex = {ex[j] for j in cur}
                sub = [i for i in pool.tagged(tag) if ex[i] not in used_ex and cnt[sides[i]] < (max_p if sides[i] == "P" else max_s)]
                if not sub:
                    continue
                c = _Cum(sub, w)
                new = c.draw(rnd)
                rem_pool = [j for j in cur if j != frac_i]
                rem = rng.choice(rem_pool) if rem_pool else None
                mods = {i for i in cur if i != rem} | {new}
                if tally is not None:
                    for j in mods:
                        tally[j] += 1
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
            if frac_i is not None:
                mods.add(frac_i)
                cnt[sides[frac_i]] += 1
                k -= 1
            if craft == "essence":
                if fixed_i is None or fixed_i not in mods:
                    cnt[fixed[1]] += 1
                    k -= 1
                    if cnt[fixed[1]] > (max_p if fixed[1] == "P" else max_s):
                        continue            # no room for the essence's modifier next to the fractured one
                mods.add(fixed_i if fixed_i is not None else -2)
                if fixed_bad:
                    ok_tiers[fixed_i] = False
            if first is not None:
                i = first.draw(rnd)
                if frac_i is not None:
                    for _t2 in range(60):
                        if i == frac_i or ex[i] != ex[frac_i]:
                            break
                        i = first.draw(rnd)
                if i != frac_i:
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
            if tally is not None:
                for j in mods:
                    if j >= 0:
                        tally[j] += 1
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


def horti_affordable(cost, vars_):
    """How many crafts the lifeforce typed into the 'you have' boxes pays for (None = no limit typed in).
    Types left blank are not limited."""
    n = None
    for k, amt in cost.items():
        if not amt:
            continue
        try:
            have = float(str(vars_["h_have_" + k].get()).replace(",", "").replace(" ", "").strip())
        except (ValueError, TypeError, tk.TclError, KeyError):
            continue
        c = int(have // amt) if have >= 0 else 0
        n = c if n is None else min(n, c)
    return n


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
        ttk.Label(f0, text="Lifeforce you have (blank = no limit)", style="Muted.TLabel").grid(
            row=4, column=0, sticky="w", pady=(10, 2))
        hv = ttk.Frame(f0, style="Card.TFrame")
        hv.grid(row=5, column=0, sticky="w")
        for i_, (k_, lab_) in enumerate((("W", "Wild"), ("V", "Vivid"), ("P", "Primal"), ("R", "Rancour"), ("S", "Sacred"))):
            ttk.Label(hv, text=lab_).grid(row=0, column=i_, sticky="w", padx=(0 if i_ == 0 else 6, 0))
            ttk.Entry(hv, textvariable=self.vars["h_have_" + k_], width=8).grid(row=1, column=i_, padx=(0 if i_ == 0 else 6, 0))
        self.have_note = ttk.Label(f0, text="", style="Muted.TLabel", wraplength=300, justify="left")
        self.have_note.grid(row=6, column=0, sticky="w", pady=(4, 0))
        for k_ in "WVPRS":
            self.vars["h_have_" + k_].trace_add("write", lambda *a: self.after_idle(self._have_changed))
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
                 "Exalted orbs to try when a wanted mod is missing and a slot is open. 0 = never Exalt."),
                ("Wanted mods missing", "_fix_miss", 1, 5, 1,
                 "Fix up an item that is up to this many wanted mods short (it must still have at least one). "
                 "1 = only one missing. Use 2 or more for three or four wanted stats. Each Exalt adds a random "
                 "mod, so more missing means more Exalts and lower odds."))
        for i, (lab, key, lo, hi, st, tp) in enumerate(rows, start=4):
            ttk.Label(f, text=lab).grid(row=i, column=0, sticky="w", pady=3)
            InfoIcon(f, tp).grid(row=i, column=1, padx=(6, 0))
            ttk.Spinbox(f, textvariable=self.vars[p + key], from_=lo, to=hi, increment=st,
                        width=8).grid(row=i, column=2, sticky="e", padx=(30, 0))
        tipped(f, ttk.Checkbutton,
               "When one wanted mod is missing and the item has a useless mod: Annul first (it removes a random "
               "mod, so it may remove the wanted one, and then the item is started over), and when a useless mod "
               "goes, Exalt to try to add the missing wanted mod. Repeats until the annul / exalt limits above. "
               "Example: you want two suffixes, the item has one of them plus a useless suffix.",
               text="Annul a useless mod first, then Exalt for the missing one",
               variable=self.vars[p + "_fix_annx"]).grid(row=10, column=0, columnspan=6, sticky="w", pady=(6, 0))
        prev = ttk.Label(f, style="Muted.TLabel", wraplength=300, justify="left")
        prev.grid(row=11, column=0, columnspan=6, sticky="w", pady=(6, 0))

        def upd(*_):
            try:
                n = sum(1 for t in parse_terms(self.vars[p + "_regex"].get(), craft_match_text)[0] if not t.neg)
                prev.config(text=fixup_preview(int(self.vars[p + "_fix_keep"].get() or 0), n))
            except Exception:
                prev.config(text="")
        for key in (p + "_regex", p + "_fix_keep"):
            try:
                self.vars[key].trace_add("write", upd)
            except Exception:
                pass
        upd()
        return c

    def _fix_cfg(self, p):
        v = self.vars
        return {"fx_on": bool(v[p + "_fix"].get()),
                "fx_ann_pos": self._pos(p + "_ann"), "fx_exa_pos": self._pos(p + "_exa"),
                "fx_keep": max(0, int(v[p + "_fix_keep"].get() or 0)),
                "fx_pre": max(0, int(v[p + "_fix_pre"].get() or 0)),
                "fx_suf": max(0, int(v[p + "_fix_suf"].get() or 0)),
                "fx_ann": max(1, int(v[p + "_fix_ann"].get() or 1)),
                "fx_exa": max(0, int(v[p + "_fix_exa"].get() or 0)),
                "fx_miss": max(1, int(v[p + "_fix_miss"].get() or 1)),
                "fx_annx": bool(v[p + "_fix_annx"].get())}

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
        adv = bool(self.vars[("h" if kind == "horti" else "e") + "_adv"].get())

        def work():
            try:
                for _ in range(3):
                    time.sleep(1)
                for name, (x, y) in stops:
                    app.q.put((kind, "log", f"Cursor to {name} ({x}, {y})", MUTED))
                    pyautogui.moveTo(x, y, duration=0.3)
                    time.sleep(1.2)
                    if "item" in name.lower() and "inventory" not in name.lower():
                        app.q.put((kind, "log", position_read_check(self.app, adv), MUTED))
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
            press_copy(adv)
            time.sleep(0.4)
            self.app.q.put((kind, "testread", pyperclip.paste(), terms, raw))
        threading.Thread(target=work, daemon=True).start()

    def _spend_life(self):
        """Take the lifeforce a finished run used off the 'you have' boxes (only the ones with a number in)."""
        try:
            cost = HORTI_CRAFTS[max(0, min(self.craft_cb.current(), len(HORTI_CRAFTS) - 1))]["cost"]
            for k, amt in cost.items():
                var = self.vars["h_have_" + k]
                try:
                    have = float(str(var.get()).replace(",", "").replace(" ", "").strip())
                except ValueError:
                    continue
                left = max(0.0, have - amt * self.crafts)
                var.set(str(int(left)) if left == int(left) else f"{left:g}")
        except (tk.TclError, KeyError):
            pass

    def _have_changed(self):
        try:
            c = HORTI_CRAFTS[max(0, min(self.craft_cb.current(), len(HORTI_CRAFTS) - 1))]
            n = horti_affordable(c["cost"], self.vars)
            self.have_note.config(text="" if n is None else (
                f"Enough lifeforce for {n:,} craft{'s' if n != 1 else ''}; the run stops there."
                if n else "Not enough lifeforce for even one craft."))
        except (tk.TclError, AttributeError):
            pass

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
        self._have_changed()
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
                    if name.startswith("Station item"):
                        self.app.q.put(("horti", "log", position_read_check(
                            self.app, bool(self.vars["h_adv"].get())), MUTED))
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
            press_copy(adv)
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
        afford = horti_affordable(cfg["cost"], self.vars)
        if afford is not None:
            if afford < 1:
                messagebox.showinfo("Lifeforce", "The lifeforce you typed in is not enough for one craft of this "
                                    "kind. Fix the amounts, or clear the boxes for no limit.")
                return
            if afford < cfg["max"]:
                self._log(f"Lifeforce for {afford:,} crafts: the run will stop after {afford:,}.", BLUE)
                cfg["max"] = afford
        terms, _ = parse_terms(cfg["regex"], craft_match_text)
        app.stop_event.clear()
        app.pause_event.clear()
        app.dry_begin(self._log)
        cfg["budget"] = app.budget_start(self._log)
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
            if bool(self.vars["e_adv" if self.q_kind == "essence" else "h_adv"].get()):
                if has_adv_text(text):
                    self._log("Ctrl+Alt+C copy works: affix details were received.", GREEN)
                else:
                    self._log("Ctrl+Alt+C did not return affix details: this looks like a plain copy. Affix-name "
                              "matching and the fix-up's mod counting will not work.", RED)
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
            if self.q_kind == "horti":
                self._spend_life()
            self.app.alert(msg[2] == "MATCH")

    # ---------- worker ----------
    def _run(self, terms, cfg):
        app, q = self.app, self.app.q
        started = time.time()
        state = {"n": 0, "item": "", "ann": 0, "exa": 0, "fxt": 0, "fxm": 0, "fxl": 0}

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
            for ln in session_lines(getattr(app, "vars", None), "horti", {"crafts": state["n"], "annul": state["ann"],
                                                       "exalt": state["exa"]}, cfg.get("cost", {}),
                                    time.time() - started,
                                    {"tried": state["fxt"], "fixed": state["fxm"], "lost": state["fxl"]}):
                put("log", ln, MUTED)
            put("done", detail + (" Budget reached." if budget["hit"] else ""), label, color)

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

        budget = {"hit": False, "chaos": cfg.get("budget")}

        def budget_check():
            if budget["chaos"] and not budget["hit"]:
                spent, _m = run_cost(app.vars, "horti", {"crafts": state["n"], "annul": state["ann"],
                                                         "exalt": state["exa"]}, cfg.get("cost", {}))
                if spent >= budget["chaos"]:
                    budget["hit"] = True
                    put("log", f"Budget reached: {spent:,.1f} of {budget['chaos']:,.1f} chaos spent.", ACCENT)
                    app.stop_event.set()

        def paused():
            wait_game()
            budget_check()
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
            return read_clip(app, cfg.get("adv"))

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
                if getattr(app, "adv_missing", False) and not state.get("adv_warned"):
                    state["adv_warned"] = True
                    put("log", "Ctrl+Alt+C copy did not give affix details (the game sent a plain copy), so "
                               "affix names cannot be matched and the Annul / Exalt fix-up cannot count mods. "
                               "Try Test read. Check the game's Ctrl+Alt+C option and that no other program "
                               "uses that shortcut.", RED)
                state["item"] = text
                if cfg.get("fx_on"):
                    pos_t = [t for t in terms if not t.neg]
                    put("status", "FIXING", GREEN, "Annul / Exalt fix-up")
                    res, text, na, ne = run_fixup(app, cfg, text, pos_t, matches, read, use_orb,
                                                  lambda m: put("log", m, BLUE), paused)
                    state["ann"] += na
                    state["exa"] += ne
                    if na or ne:
                        state["fxt"] += 1
                        state["fxm"] += res == "match"
                        state["fxl"] += res == "lost"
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
        app.dry_begin(self._log)
        cfg["budget"] = app.budget_start(self._log)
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
        st = {"ess": 0, "scour": 0, "item": "", "ann": 0, "exa": 0, "fxt": 0, "fxm": 0, "fxl": 0}

        def put(*m):
            q.put(("essence",) + m)

        def finish(label, color, detail):
            history_add({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "mode": "essence", "result": label,
                         "detail": detail, "counts": {"essence": st["ess"], "scour": st["scour"], "annul": st["ann"],
                                    "exalt": st["exa"]},
                         "hits": 1 if label == "MATCH" else 0, "secs": round(time.time() - started, 1),
                         "regex": cfg.get("regex", ""), "items": st["item"] if label == "MATCH" else ""})
            for ln in session_lines(getattr(app, "vars", None), "essence", {"essence": st["ess"], "scour": st["scour"],
                                                         "annul": st["ann"], "exalt": st["exa"]}, None,
                                    time.time() - started,
                                    {"tried": st["fxt"], "fixed": st["fxm"], "lost": st["fxl"]}):
                put("log", ln, MUTED)
            put("done", detail + (" Budget reached." if budget["hit"] else ""), label, color)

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

        budget = {"hit": False, "chaos": cfg.get("budget")}

        def budget_check():
            if budget["chaos"] and not budget["hit"]:
                spent, _m = run_cost(app.vars, "essence", {"essence": st["ess"], "scour": st["scour"],
                                                           "annul": st["ann"], "exalt": st["exa"]})
                if spent >= budget["chaos"]:
                    budget["hit"] = True
                    put("log", f"Budget reached: {spent:,.1f} of {budget['chaos']:,.1f} chaos spent.", ACCENT)
                    app.stop_event.set()

        def paused():
            wait_game()
            budget_check()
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
            return read_clip(app, cfg.get("adv"))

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
                        st["fxt"] += 1
                        st["fxm"] += res == "match"
                        st["fxl"] += res == "lost"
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
        fit_window(self, 1100, 900, 820, 560)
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
        self.frac_var = tk.StringVar(value="None")
        self._frac_map = {}
        frow = ttk.Frame(f1, style="Card.TFrame")
        frow.grid(row=5, column=0, columnspan=9, sticky="ew", pady=(6, 0))
        ttk.Label(frow, text="Fractured mod on your item").pack(side="left")
        self.frac_cb = SearchCombo(frow, textvariable=self.frac_var, values=["None"], width=64)
        self.frac_cb.pack(side="left", padx=(8, 6))
        self.frac_cb.bind("<<ComboboxSelected>>", lambda e: self._frac_changed())
        InfoIcon(frow, "If your item has a fractured modifier, pick it. A fractured mod cannot be rerolled or "
                       "removed, so it stays through every craft, takes up one prefix or suffix slot (the craft "
                       "can no longer roll that slot) and blocks the other mods of its group. All odds here, "
                       "Compare crafts and Best base then use it. It counts as met if it is one of your Want stats. "
                       "Leave on None for an item with no fractured mod.").pack(side="left")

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
        cols = ("want", "avoid", "have", "side", "odds", "stat")
        self.tree = ttk.Treeview(f2, columns=cols, show="headings", selectmode="browse")
        for col, text, w, anc in (("want", "Want", 60, "center"), ("avoid", "Avoid", 52, "center"),
                                  ("have", "Have", 48, "center"), ("side", "P/S", 36, "center"),
                                  ("odds", "Odds", 60, "e"),
                                  ("stat", "Modifier (best tier)", 400, "w")):
            self.tree.heading(col, text=text,
                              command=(lambda c_=col: self._sort_by(c_)) if col in ("odds", "stat") else "")
            self.tree.column(col, width=w, anchor=anc, stretch=(col == "stat"))
        self._sort = None
        sb = ttk.Scrollbar(f2, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.grid(row=2, column=0, sticky="nsew")
        sb.grid(row=2, column=1, sticky="ns")
        self.tree.bind("<Button-1>", self._click)
        ttk.Label(f2, style="Muted.TLabel", wraplength=560, justify="left",
                  text="Want: cycles any tier, T1, T1-2, T1-3. Avoid: must not be on the result. Have: the item "
                       "already has it (needed by the more / less likely and add-and-remove crafts). Odds: the "
                       "chance one craft leaves that modifier on the item (any tier).").grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        pbar = ttk.Frame(f2, style="Card.TFrame")
        pbar.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        ttk.Label(pbar, text="Preset").pack(side="left")
        self.preset_var = tk.StringVar()
        self.preset_cb = ttk.Combobox(pbar, textvariable=self.preset_var, width=24, values=[],
                                      postcommand=self._preset_fill)
        self.preset_cb.pack(side="left", padx=(6, 6))
        tipped(pbar, ttk.Button, "Saves the current Want / Avoid / Have marks under a name, for this item type.",
               text="Save", command=self._preset_save).pack(side="left", padx=(0, 4))
        tipped(pbar, ttk.Button, "Loads the marks saved under the chosen name (replaces the current ones).",
               text="Load", command=self._preset_load).pack(side="left", padx=(0, 4))
        tipped(pbar, ttk.Button, "Deletes the chosen preset.", text="Delete",
               command=self._preset_delete).pack(side="left")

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
        if self.CAN_COMPARE:
            tipped(btns, ttk.Button, "Works out every craft for the same Want / Avoid stats and lists them by "
                   "expected cost, cheapest first. Crafts that need a Have mark use the marks you set.",
                   text="Compare crafts", command=self._compare).pack(side="left", padx=(8, 0))
        row4 = ttk.Frame(f3, style="Card.TFrame")
        row4.grid(row=4, column=0, sticky="w", pady=(6, 0))
        tipped(row4, ttk.Checkbutton, "Every click on a stat also updates the tab's target regex.",
               text="Auto-update regex", variable=v["h_o_auto"]).pack(side="left")
        if self.CAN_COMPARE:
            tipped(row4, ttk.Button, "Works out the odds on every base of this item type (with the fractured mod "
                   "picked above, if any) and tells you which base is best.",
                   text="Best base...", command=self._open_fracture).pack(side="left", padx=(14, 0))
            tipped(row4, ttk.Button, "Compares what it costs to land your stats by plain crafting with fracturing "
                   "one of them first (Fracturing Orb price fetched), or buying a base that is already fractured.",
                   text="Fracture cost...", command=self._open_fracture_cost).pack(side="left", padx=(8, 0))
        self._price_card(right, v)
        self._init_values()
        self.protocol("WM_DELETE_WINDOW", self._close)
        self.after(600, self._auto_prices)

    # ---------- setup ----------
    CAN_COMPARE = True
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
        self._league_box(frow, v)
        self.fetch_msg = ttk.Label(f4, text="", style="Muted.TLabel", wraplength=380, justify="left")
        self.fetch_msg.grid(row=7, column=0, columnspan=4, sticky="w", pady=(4, 0))
        ttk.Label(f4, style="Muted.TLabel", wraplength=380, justify="left",
                  text="Type what you pay, or press Fetch prices. Leave blank to see only the lifeforce amounts. "
                       "Per divine needs the Divine price too.").grid(row=8, column=0, columnspan=4, sticky="w",
                                                                      pady=(4, 0))
        v["h_price_unit"].trace_add("write", lambda *a: self.after_idle(self._relabel_life))
        self._watch_prices(["h_price_" + k for k in "WVPRS"] + ["h_price_unit", "c_price_div"])

    # ---------- league list, auto refresh ----------
    def _league_box(self, frow, v):
        self.league_cb = ttk.Combobox(frow, textvariable=v["c_price_league"], width=22, values=[],
                                      postcommand=self._load_leagues)
        self.league_cb.pack(side="left")
        tipped(frow, ttk.Checkbutton, "Fetches prices from poe.ninja each time this window opens (the answer is "
               "kept for 15 minutes, so reopening does not ask again). Blank league = the current one.",
               text="Refresh on open", variable=v["auto_prices"]).pack(side="left", padx=(10, 0))

    def _load_leagues(self):
        if getattr(self, "_leagues_busy", False):
            return
        self._leagues_busy = True
        box = {}

        def work():
            try:
                box["v"] = fetch_leagues()
            except Exception as e:
                box["e"] = e
        threading.Thread(target=work, daemon=True).start()
        self.after(250, lambda: self._leagues_done(box))

    def _leagues_done(self, box):
        if not box:
            try:
                if self.winfo_exists():
                    self.after(250, lambda: self._leagues_done(box))
            except Exception:
                pass
            return
        self._leagues_busy = False
        try:
            if "v" in box:
                self.league_cb.config(values=box["v"])
            else:
                self.fetch_msg.config(text=f"Could not load the league list: {box['e']}", foreground=RED)
        except Exception:
            pass

    def _auto_prices(self):
        try:
            if self.winfo_exists() and self.app.vars["auto_prices"].get():
                self._fetch_prices()
        except Exception:
            pass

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

    def _fixed(self, model, vi=None):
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
                for k_ in (key, (r[6][2], r[3], self._ntext(r[6][0]))):
                    if k_ not in self._rowmap or (r[2] in ("Regular", "Cluster") and self._rowmap[k_][2] not in ("Regular", "Cluster")):
                        self._rowmap[k_] = r
                        self._text[k_] = r[6][0]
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

    def _frac(self):
        """Group of the fractured mod picked on the item, or None."""
        try:
            g = self._frac_map.get(self.frac_var.get())
        except Exception:
            return None
        return g if g in self.pool.by_group else None

    def _frac_note(self):
        g = self._frac()
        if not g:
            return ""
        return f"With \"{self._label(self.pool.by_group[g])}\" fractured on the item."

    def _fill_frac_list(self):
        keep = self._frac()
        labels, mp = [], {}
        for i, e in enumerate(self.pool.entries):
            lab = f"{self._label(i)}   [{'prefix' if e[1] == 'P' else 'suffix'}]"
            if lab in mp:
                lab += f" #{i}"
            mp[lab] = e[0]
        labels = ["None"] + sorted(mp, key=str.lower)
        self._frac_map = mp
        self.frac_cb.config(values=labels)
        self.frac_var.set(next((l for l, gg in mp.items() if keep and gg == keep), "None"))

    def _frac_changed(self):
        self._odds = {}
        self._fill()
        self._start_odds()
        self._show("", [("Fractured mod changed. Press Work out the odds.", "m")])

    def _refresh(self):
        self.app.vars["h_o_base"].set(str(max(0, self.base_cb.current())))
        self._fill_note_bases()
        self.pool = self._pool()
        self._fill_frac_list()
        self._odds = {}
        self._fill()
        self._start_odds()

    # ---------- per-stat odds ----------
    def _start_odds(self, delay=300):
        """Work out, in the background, how often each modifier ends up on the item after one craft."""
        job = self.__dict__.get("_odds_job")
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass
        self._odds_job = self.after(delay, self._run_odds)

    def _run_odds(self):
        self._odds_job = None
        try:
            if not self.winfo_exists():
                return
        except Exception:
            return
        c, model, _want, _avoid, have = self._inputs()
        if not model or model[0] == "swap":
            return
        kind = model[0]
        if kind in ("more", "less", "augment") and not have:
            self._odds = {}
            self._paint_odds()
            return
        cn = self.cls_var.get()
        mp, ms = horti_max_affixes(cn)
        pool = self.pool
        tally = [0] * pool.n
        tok = self._odds_tok = self.__dict__.get("_odds_tok", 0) + 1
        res = {}
        try:
            args = dict(craft=kind, want={}, have=have, tag=model[1], fixed=self._fixed(model),
                        k_dist=horti_k_dist(cn) if kind != "essence" else {4: 1.0}, max_p=mp, max_s=ms,
                        infl_item=self._influences(), trials=20000, min_trials=20000, time_cap=4.0, tally=tally,
                        fracture=self._frac())
        except Exception:
            return

        def work():
            try:
                r = horti_simulate(pool, **args)
                res["n"] = max(1, r.get("trials", 0))
            except Exception:
                res["n"] = 0
        threading.Thread(target=work, daemon=True).start()
        self.after(250, lambda: self._poll_odds(tok, pool, tally, res))

    def _poll_odds(self, tok, pool, tally, res):
        try:
            if not self.winfo_exists() or tok != self._odds_tok or pool is not self.pool:
                return
        except Exception:
            return
        if not res:
            self.after(250, lambda: self._poll_odds(tok, pool, tally, res))
            return
        n = res["n"]
        self._odds = {i: tally[i] / n for i in range(pool.n)} if n else {}
        self._paint_odds()

    def _paint_odds(self):
        if self._sort == "odds":
            self._fill()
            return
        for iid in self.tree.get_children():
            try:
                self.tree.item(iid, values=self._vals(int(iid)))
            except tk.TclError:
                pass

    def _sort_by(self, col):
        """Click Odds to list the likeliest modifiers first, Modifier to list A-Z; click again for the P/S order."""
        self._sort = None if self._sort == col else col
        for c_, t_ in (("odds", "Odds"), ("stat", "Modifier (best tier)")):
            self.tree.heading(c_, text=t_ + (" \u25bc" if self._sort == c_ else ""))
        self._fill()

    # ---------- presets ----------
    def _preset_key(self):
        return f"{self.CRAFT_VAR}:{self.cls_var.get()}"

    def _preset_all(self):
        try:
            d = json.loads(self.app.vars["h_presets"].get() or "{}")
            return d if isinstance(d, dict) else {}
        except (ValueError, tk.TclError):
            return {}

    def _preset_fill(self):
        self.preset_cb.config(values=sorted(self._preset_all().get(self._preset_key(), {})))

    def _preset_save(self):
        name = (self.preset_var.get() or "").strip()
        if not name:
            name = (simpledialog.askstring("Save preset", "Name for this preset:", parent=self) or "").strip()
        if not name:
            return
        if not self.states:
            messagebox.showinfo("Preset", "Mark at least one stat first.", parent=self)
            return
        d = self._preset_all()
        d.setdefault(self._preset_key(), {})[name] = {g: dict(st) for g, st in self.states.items()}
        self.app.vars["h_presets"].set(json.dumps(d))
        self.preset_var.set(name)
        self._preset_fill()

    def _preset_load(self):
        name = (self.preset_var.get() or "").strip()
        pr = self._preset_all().get(self._preset_key(), {}).get(name)
        if pr is None:
            messagebox.showinfo("Preset", "Pick a saved preset first.", parent=self)
            return
        self.states.clear()
        for g, st in pr.items():
            if g in self.pool.by_group:
                self.states[g] = dict(st)
        self._fill()
        self._start_odds()
        if self.app.vars["h_o_auto"].get():
            self._send(quiet=True)

    def _preset_delete(self):
        name = (self.preset_var.get() or "").strip()
        d = self._preset_all()
        if name in d.get(self._preset_key(), {}):
            del d[self._preset_key()][name]
            self.app.vars["h_presets"].set(json.dumps(d))
            self.preset_var.set("")
            self._preset_fill()

    # ---------- compare crafts ----------
    COMPARE_NOTE = ""

    def _open_fracture(self):
        w = getattr(self, "_frac_win", None)
        try:
            if w is not None and w.winfo_exists():
                w.deiconify()
                w.lift()
                return
        except Exception:
            pass
        self._frac_win = BestBaseWindow(self)

    def _open_fracture_cost(self):
        w = getattr(self, "_fcost_win", None)
        try:
            if w is not None and w.winfo_exists():
                w.deiconify()
                w.lift()
                return
        except Exception:
            pass
        self._fcost_win = FractureCostWindow(self)

    def _compare_crafts(self, want):
        return list(self._crafts())

    def _compare_cost(self, c, exp):
        return self._chaos(c["cost"], exp)

    def _compare(self):
        c0, _model, want, avoid, have = self._inputs()
        if not want:
            self._show("", [("Tick at least one stat under Want first.", "h")])
            return
        try:
            need = int(self.app.vars[self.SETTLE_VAR].get() or 0)
        except (ValueError, tk.TclError):
            need = 0
        need = len(want) if need <= 0 else min(need, len(want))
        cn = self.cls_var.get()
        mp, ms = horti_max_affixes(cn)
        pool, infl, frac = self.pool, self._influences(), self._frac()
        crafts = [(c, self._fixed(c["model"]) if c.get("model") else None)
                  for c in self._compare_crafts(want)]     # fixed mods are looked up here, on the main thread
        self.calc_btn.config(state="disabled")
        self.big.config(text="Comparing...")
        box = {}

        def work():
            rows, skipped = [], 0
            for c, fixed in crafts:
                model = c.get("model")
                if not model or model[0] == "swap":
                    continue
                kind = model[0]
                if kind in ("more", "less", "augment") and (not have or len(have) > mp + ms):
                    skipped += 1
                    continue
                try:
                    r = horti_simulate(pool, craft=kind, want=want, avoid=avoid, need=need, have=have,
                                       tag=model[1], fixed=fixed,
                                       k_dist=horti_k_dist(cn) if kind != "essence" else {4: 1.0},
                                       max_p=mp, max_s=ms, infl_item=infl, trials=400000, time_cap=0.6,
                                       fracture=frac)
                except Exception:
                    continue
                pr = r.get("p", 0)
                if pr and pr > 0:
                    rows.append((c, pr))
            box["rows"], box["skipped"] = rows, skipped
        threading.Thread(target=work, daemon=True).start()
        self.after(200, lambda: self._compare_done(box))

    def _compare_done(self, box):
        if not box:
            try:
                if self.winfo_exists():
                    self.after(200, lambda: self._compare_done(box))
            except Exception:
                pass
            return
        self.calc_btn.config(state="normal")
        rows = box["rows"]
        if not rows:
            self._show("No craft", [("None of the crafts can make that result (or they need a Have mark).", "h")]
                       + ([("", ""), (self.COMPARE_NOTE, "m")] if self.COMPARE_NOTE else []))
            return
        v = self.app.vars
        scored = []
        for c, pr in rows:
            exp = 1 / pr
            ch = self._compare_cost(c, exp)
            scored.append((ch if ch is not None else float("inf"), exp, c, pr))
        priced = any(x[0] != float("inf") for x in scored)
        scored.sort(key=lambda x: (x[0], x[1]) if priced else (x[1], x[0]))
        lines = ([(self._frac_note(), "g")] if self._frac_note() else []) + [
            ("Cheapest first (cost per success). Odds are estimates from short simulations.", "m"), ("", "")]
        for ch, exp, c, pr in scored[:12]:
            cost = (f"{ch:,.1f} chaos{with_divine(v, ch)}" if ch != float("inf")
                    else (horti_cost_text(c["cost"], exp) or f"{exp:,.1f} crafts"))
            lines.append((c["text"], "h"))
            lines.append((f"   {pr * 100:.3g}% per craft, 1 in {exp:,.1f}   ->   {cost}", ""))
        if box.get("skipped"):
            lines.append(("", ""))
            lines.append((f"{box['skipped']} craft(s) skipped: they need the item's current mods under Have.", "m"))
        if not priced:
            lines.append(("Fetch or type your prices to rank by chaos instead of crafts.", "m"))
        if self.COMPARE_NOTE:
            lines.append(("", ""))
            lines.append((self.COMPARE_NOTE, "m"))
        self._show(scored[0][2]["text"][:40], lines)

    # ---------- the list ----------
    @staticmethod
    def _ntext(t):
        """A mod's text with the numbers taken out, so the game data and the sheet can be matched."""
        t = re.sub(r"\[([^\]|]*\|)?([^\]]*)\]", r"\2", (t or "").replace("\n", " / "))
        return re.sub(r"\s+", " ", re.sub(r"[+-]?\(?\d+(?:\.\d+)?(?:-\d+(?:\.\d+)?)?\)?", "#", t)).lower().strip()

    @staticmethod
    def _key(e):
        """Notables all share the name "Notable", so they are matched by group instead. Mods that share a tier
        name (influence mods, "of Sin" on attacks and on spells) are told apart by their text."""
        if e[0].startswith("AfflictionNotable"):
            return (e[0], e[1])
        if len(e) > 8 and e[8]:
            return (e[6], e[1], HortiOddsWindow._ntext(e[8]))
        return (e[6], e[1])

    def _label(self, i):
        e = self.pool.entries[i]
        t = self._text.get(self._key(e))
        if not t and len(e) > 8 and e[8]:
            t = e[8]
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
        return self._rowmap.get(self._key(e)) or self._rowmap.get((e[6], e[1]))

    def _fill(self):
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        q = self.search.get().strip().lower()
        sd = self.side_var.get()
        od = self.__dict__.get("_odds") or {}
        if self._sort == "odds":
            order = sorted(range(self.pool.n), key=lambda i: (-(od.get(i) or 0.0), self._label(i).lower()))
        elif self._sort == "stat":
            order = sorted(range(self.pool.n), key=lambda i: self._label(i).lower())
        else:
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
        od = self.__dict__.get("_odds") or {}
        p_ = od.get(i)
        otxt = "" if p_ is None else ("<0.1%" if 0 < p_ < 0.001 else f"{p_ * 100:.1f}%")
        return (self.WANT_TEXT.get(st.get("w")), "x" if st.get("a") else "", "x" if st.get("h") else "", side, otxt,
                (lab or self._label(i)) + (f"  [{HORTI_INFL[infl]}]" if infl else "")
                + ("  [FRACTURED]" if g == self._frac() else ""))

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
        if col == "#3":
            self._start_odds()          # Have changes the odds of the more / less / add-and-remove crafts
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
                    trials=4000000, time_cap=9.0, fracture=self._frac())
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
        lines = [(self._frac_note(), "g")] if self._frac_note() else []
        if p <= 0:
            self._show("0%", lines + [("This result cannot happen with the stats and item picked.", "h")] +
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
        return horti_chaos(self.app.vars, cost, times)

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
    COMPARE_NOTE = ("Only essences that guarantee one of your Want stats are compared. Every essence is priced with "
                    "the one essence price in the box on the right, so the chaos figures are only a guide.")

    def _compare_crafts(self, want):
        cn = self.cls_var.get()
        out = []
        for i, c in enumerate(self._crafts()):
            ent = self._ess_entry(i, cn)
            if not ent:
                continue
            fx = self._fixed(c["model"])
            if fx and fx[0] in want:
                out.append(c)
        return out

    def _compare_cost(self, c, exp):
        v = self.app.vars
        pe = essence_price_chaos(v)
        if pe is None:
            return None
        direct = c["text"].startswith("Deafening")
        ps = price_chaos(v, "c_price_scour")
        if not direct and ps is None:
            return None
        return exp * pe + (0.0 if direct else max(exp - 1, 0) * ps)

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

    def _fixed(self, model, vi=None):
        e = horti_data()["ess"][model[1]]
        ent = e[3].get(self.cls_var.get())
        if not ent:
            return None
        g, side, req = ent[0], ent[1], ent[2]
        sid = ent[3] if len(ent) > 3 else ""
        tiers = None
        if vi is None:
            vi = max(0, self.base_cb.current())
        cand = []
        for gg, sd, infl, tg, tl, _nm, _nms, *x in horti_data()["c"][str(self._ci())]["m"]:
            if (x[0] if x else gg) == g and sd == side and not infl:
                cand.append((gg, tl, (x[1] if len(x) > 1 else [])))
        # a group can hold several different stats (e.g. damage with maces / axes): take the essence's own
        pick = next((c for c in cand if sid and sid in c[2]), cand[0] if cand else None)
        if pick:
            g = pick[0]
            tiers = [lvl for lvl, ws in pick[1] if ws[vi] > 0]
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
        self._league_box(frow, v)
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
        c0, f0 = app._card(root, "FIRST-RUN CHECKLIST")
        c0.pack(fill="x", pady=(0, 12))
        ttk.Label(f0, style="Muted.TLabel", wraplength=520, justify="left",
                  text="Do these once before spending currency. The first three tick themselves when the test "
                       "finishes; tick them by hand if you like.").grid(row=1, column=0, sticky="w", pady=(0, 6))
        for i, (var, text, tp) in enumerate((
                ("chk_set", "1. Set every position on the tab you will use (orbs, item, buttons)",
                 "Pick each spot with the position buttons on the tab. Use your real stash and inventory layout."),
                ("chk_pos", "2. Press Test positions and watch the cursor land on each spot",
                 "Moves the cursor to every saved position. No clicks. Also reads the item back at the item spot."),
                ("chk_read", "3. Press Test read on an item and check the regex matches it",
                 "Copies the item under the item position and shows whether your regex matches it."),
                ("chk_dry", "4. Do a Dry run (Settings > Every tab) and watch the log",
                 "Runs the real loop with every click swallowed, so you see what it would do without spending anything.")),
                start=2):
            tipped(f0, ttk.Checkbutton, tp, text=text, variable=self.vars[var]).grid(
                row=i, column=0, sticky="w", pady=2)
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
        ttk.Label(f2, text="Stop when spent").grid(row=4, column=0, sticky="w", pady=3)
        InfoIcon(f2, "Stops a Horticrafting, Essence or Alteration run once this much has been spent, worked out "
                     "from the price boxes in the odds windows (Annulment orbs are not priced). 0 = no budget. "
                     "Crafts per item are still limited by each tab's own Max boxes.").grid(row=4, column=1,
                                                                                         padx=(6, 12))
        brow = ttk.Frame(f2, style="Card.TFrame")
        brow.grid(row=4, column=2, columnspan=2, sticky="w")
        ttk.Spinbox(brow, textvariable=self.vars["budget_val"], from_=0, to=100000, increment=1,
                    width=8).pack(side="left")
        ttk.Radiobutton(brow, text="chaos", value="chaos", variable=self.vars["budget_unit"]).pack(
            side="left", padx=(8, 0))
        ttk.Radiobutton(brow, text="divine", value="div", variable=self.vars["budget_unit"]).pack(
            side="left", padx=(8, 0))
        for i, (var, text, tp) in enumerate((
                ("focus_guard", "Only run while Path of Exile is the active window", EXTRA_TIPS["focus_guard"]),
                ("alert_on", "Sound and taskbar flash when a run finishes", EXTRA_TIPS["alert_on"]),
                ("on_top", "Keep this window on top",
                 "Keeps the program above other windows, including a windowed-fullscreen game."),
                ("debug_log", "Write debug log file",
                 "Writes a detailed log file next to the program. Only needed if you are troubleshooting."),
                ("dry_run", "Dry run: move and read, but never click",
                 "Every run moves the mouse and reads the item as normal, but all clicks are swallowed, so no "
                 "currency is spent. The run stops after a few would-be clicks. Use it to check your positions "
                 "and regex before a real run. The item never changes, so it will not match.")),
                start=5):
            tipped(f2, ttk.Checkbutton, tp, text=text, variable=self.vars[var],
                   command=self._apply).grid(row=i, column=0, columnspan=4, sticky="w",
                                             pady=(8 if i == 5 else 3, 0))
        c3, f3 = app._card(root, "SETTINGS FILE")
        c3.pack(fill="x")
        row = ttk.Frame(f3, style="Card.TFrame")
        row.grid(row=1, column=0, sticky="w")
        tipped(row, ttk.Button, "Saves your options and presets to a file you can share.",
               text="Export settings", command=app._export_settings).pack(side="left", padx=(0, 6))
        tipped(row, ttk.Button, "Loads settings and presets from a file made by Export settings.",
               text="Import settings", command=app._import_settings).pack(side="left", padx=(0, 6))
        ttk.Button(row, text="What's new", command=app.show_whats_new).pack(side="left", padx=(0, 6))
        tipped(row, ttk.Button, "Copies your version, settings (without screen positions), the last log lines and "
               "the last item read, ready to paste into a bug report.",
               text="Copy bug report", command=app.copy_bug_report).pack(side="left")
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
        ttk.Label(f2, text="Chaos in stash").grid(row=5, column=0, sticky="w", pady=3)
        InfoIcon(f2, "How many Chaos orbs you have. The run never uses more than this (it lowers 'Rolls per "
                     "activation' to fit) and the number is reduced by what a run used. Blank = no limit.").grid(
            row=5, column=1, padx=(6, 0))
        ttk.Entry(f2, textvariable=self.vars["chaos_have"], width=9).grid(row=5, column=2, sticky="e",
                                                                         padx=(30, 0))
        ttk.Label(f2, style="Muted.TLabel", wraplength=270, justify="left",
                  text="Delays, start countdown, always-on-top and the debug log are in the Settings tab."
                  ).grid(row=6, column=0, columnspan=5, sticky="w", pady=(8, 0))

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
        self.regex_status = ttk.Label(f3, text="", style="Muted.TLabel", wraplength=560, justify="left")
        self.regex_status.grid(row=4, column=0, columnspan=6, sticky="w", pady=(4, 0))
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
        self.sel_label = ttk.Label(f4b, text="", style="Muted.TLabel")
        self.sel_label.grid(row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))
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

        c6, f6 = self._card(right, "MATCHED MAPS  (click one to see it and find its slot)")
        c6.grid(row=4, column=0, sticky="ew", pady=(12, 0))
        f6.columnconfigure(0, weight=1)
        self.hit_list = tk.Listbox(f6, height=5, bg=FIELD, fg=TEXT, relief="flat", highlightthickness=0,
                                   selectbackground=ACCENT, selectforeground=BG, font=("Consolas", 9),
                                   activestyle="none", exportselection=False)
        self.hit_list.grid(row=1, column=0, sticky="ew")
        hsb = ttk.Scrollbar(f6, orient="vertical", command=self.hit_list.yview)
        hsb.grid(row=1, column=1, sticky="ns")
        self.hit_list.configure(yscrollcommand=hsb.set)
        self.hit_list.bind("<<ListboxSelect>>", self._hit_pick)
        tipped(f6, ttk.Button, "Copies every matched slot and map name to the clipboard.", text="Copy list",
               command=self._hits_copy).grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.hits, self._hit_cell = [], None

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

    def _chk_auto(self, msg):
        """Tick the first-run checklist when the matching test or dry run finishes."""
        try:
            if msg[0] not in ("craft", "horti", "essence") or len(msg) < 3:
                return
            what = msg[2] if msg[1] in ("diag_done", "testread", "done") else None
            if msg[1] == "diag_done" and "finished" in str(what):
                self.vars["chk_pos"].set(True)
            elif msg[1] == "testread" and str(what).strip():
                self.vars["chk_read"].set(True)
            elif msg[1] == "done" and DRY.get("on"):
                self.vars["chk_dry"].set(True)
        except Exception:
            pass

    def dry_begin(self, log=None):
        """Called when a run starts. In dry-run mode clicks are swallowed and the run stops after a few."""
        on = bool(self.vars["dry_run"].get())
        DRY.update(on=on, clicks=0, hit=False, stop=self.stop_event.set if on else None)
        if on and log:
            log("DRY RUN: the mouse moves and items are read, but nothing is clicked. "
                f"Stops after {DRY['limit']} would-be clicks.", ACCENT)
        return on

    def budget_start(self, log):
        """Chaos budget for the run, or None. Warns when it is set in divines but the Divine price is unknown."""
        raw = _num(self.vars["budget_val"])
        if not raw or raw <= 0:
            return None
        b = budget_chaos(self.vars)
        if b is None:
            log("Budget ignored: it is in divines but the Divine price is not filled in.", ACCENT)
            return None
        log(f"Budget: the run stops once {b:,.1f} chaos is spent (worked out from your price boxes; "
            "Annulment orbs have no price box and are not counted).", BLUE)
        return b

    def bug_report_text(self):
        """Text a tester can paste into a bug report: version, settings without screen positions,
        the last log lines and the last item text. No prices, no positions."""
        self._save_config(quiet=True)
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            data = {}
        keep = {}
        for k, v in sorted(data.items()):
            if k.endswith(("_x", "_y")) or k in ("whats_new_seen",) or k.startswith("key_") \
                    or k.startswith("pos_") or k.endswith("_pos"):
                continue
            keep[k] = v
        out = [f"PoE Roller {APP_VERSION}", f"Python {sys.version.split()[0]} on {sys.platform}", ""]
        out.append("== Settings (positions left out) ==")
        out.append(json.dumps(keep, indent=1, ensure_ascii=False)[:6000])
        for name, tab in (("Map", self), ("Alteration", self.craft), ("Horticrafting", self.horti),
                          ("Essence", self.essence)):
            for attr, label in (("log_box", "log"), ("item_box", "item")):
                box = getattr(tab, attr, None)
                if box is None:
                    continue
                try:
                    txt = box.get("1.0", "end").strip().splitlines()
                except Exception:
                    continue
                if not txt:
                    continue
                if label == "log":
                    txt = txt[-25:]
                else:
                    txt = txt[:40]
                out += ["", f"== {name} {label} ==", *txt]
        return "\n".join(out)

    def copy_bug_report(self):
        text = self.bug_report_text()
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
        except Exception:
            pass
        messagebox.showinfo("Bug report", "Copied. Paste it into your message. It holds your version, "
                            "settings (without screen positions), the last log lines and the last item read.",
                            parent=self)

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
        self._have_run = None
        try:
            have = float(str(self.vars["chaos_have"].get()).replace(",", "").strip() or "nan")
        except ValueError:
            have = float("nan")
        if have == have:
            have = int(have)
            if have <= 0:
                messagebox.showinfo("Chaos in stash", "The Chaos in stash box says 0. Fill in how many you have, "
                                    "or clear the box for no limit.")
                return
            self._have_run = have
            if have < cfg["max_rolls"]:
                cfg["max_rolls"] = have
                self._log(f"Limited to {have} rolls: that is all the Chaos orbs you have.", ACCENT)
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
        self.dry_begin(self._log)
        self.pause_started = None
        self.paused_total = 0.0
        self.run_active = True
        self.rolls = 0
        self.started_at = None
        self._hits_clear()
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
                        q.put(("hit", r, c, note, text))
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
                self._chk_auto(msg)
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
                elif kind == "hit":
                    self._hit_add(msg[1], msg[2], msg[3], msg[4])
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

    def _hits_clear(self):
        if self.__dict__.get("_hit_cell"):
            self._outline_cell(self._hit_cell, False)
        self.hits, self._hit_cell = [], None
        try:
            self.hit_list.delete(0, "end")
        except Exception:
            pass

    def _hit_add(self, r, c, note, text):
        self.hits.append((r, c, note, text))
        self.hit_list.insert("end", f"Slot {r + 1},{c + 1}   {note}")

    def _hit_pick(self, _e=None):
        sel = self.hit_list.curselection()
        if not sel:
            return
        r, c, _note, text = self.hits[sel[0]]
        self._set_item(text)
        if self._hit_cell:
            self._outline_cell(self._hit_cell, False)
        self._hit_cell = (r, c)
        self._outline_cell((r, c), True)

    def _hits_copy(self):
        if not self.hits:
            return
        txt = "\n".join(f"Slot {r + 1},{c + 1}   {note}" for r, c, note, _t in self.hits)
        try:
            self.clipboard_clear()
            self.clipboard_append(txt)
        except Exception:
            pass

    def _spend_chaos(self):
        """Take the Chaos orbs a finished run used off the 'Chaos in stash' box (not after a dry run)."""
        have = self.__dict__.get("_have_run")
        self._have_run = None
        if have is None or DRY.get("on"):
            return
        try:
            self.vars["chaos_have"].set(str(max(0, have - int(self.rolls))))
        except Exception:
            pass

    def _finish(self):
        self._spend_chaos()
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
        follow_topmost(win, self)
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
        fit_window(self, 1140, 990, 960, 560)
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
                                 selectmode="extended", height=12)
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
        self.detail = self._textbox(df, 1, 0, height=5)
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
        self.breakdown = self._textbox(bf, 1, 0, height=5)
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
        follow_topmost(win, self.app)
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
        follow_topmost(win, self.app)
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


# modifiers the game has but the weight sheet lacks (class index in the sheet, '', pool, side, group, tier count,
# [text, level, name])
CRAFT_EXTRA_ROWS = [
    [26, "", "Regular", "S", "AbyssSpellDodgeAndDodgeChanceIfHitRecentlyJewel", "1",
     ["+2% Chance to Block Spell Damage if you were Damaged by a Hit Recently", 1, "of Readiness"]],
]
_jewel_names = {}


def jewel_row_alive(cn, r, sub=""):
    """For Jewels / Abyss Jewels, whether the current game data lets this sheet row roll (on the chosen base
    when one is picked). None when the game data does not cover the class."""
    if cn not in _jewel_names:
        d = horti_data()
        idx = next((i for i, n in d["names"].items() if n == cn), None)
        _jewel_names[cn] = d["c"][idx] if idx is not None else None
    c = _jewel_names[cn]
    if c is None or not r[6] or len(r[6]) < 3:
        return None
    vi = None
    if sub:
        for i, v in enumerate(c["v"]):
            if sub in v[1]:
                vi = i
                break
    hit = False
    for e in c["m"]:
        if e[2] or e[1] != r[3] or r[6][2] not in (e[6] if len(e) > 6 else [e[5]]):
            continue
        hit = True
        for lvl, ws in e[4]:
            if (ws[vi] if vi is not None else max(ws)) > 0:
                return True
    return False


def craft_data():
    """Decompress the embedded modifier sheet once. Returns (by_class, enchants)."""
    if not _craft_cache:
        import base64
        import zlib
        data = json.loads(zlib.decompress(base64.b64decode("".join(_CRAFT_DATA_B64))))
        by_class = {}
        for r in list(data["f"]) + CRAFT_EXTRA_ROWS:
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
    cn = _craft_cache["classes"][int(r[0])] if _craft_cache.get("classes") else ""
    if cn in ("Jewels", "Abyss Jewels") and r[2] == "Regular":
        alive = jewel_row_alive(cn, r, sub if sub not in ("", "All base types") else "")
        if alive is False:
            return 0, 0.0           # the game data says this cannot roll on these jewels
        if alive:
            return None if (o is None or o[0] == 0) else o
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


class BestBaseWindow(tk.Toplevel):
    """Ranks every base of the item type for the stats ticked in an odds window, using the craft, item level,
    Want / Avoid stats and the fractured mod (if one is picked) from that window."""

    def __init__(self, odds):
        super().__init__(odds)
        self.odds = odds
        self.title("Best base")
        self.configure(bg=BG)
        follow_topmost(self, odds.app)
        fit_window(self, 980, 720, 780, 480)
        self._res = None
        self._prog = [0, 1]
        root = tk.Frame(self, bg=BG)
        root.pack(fill="both", expand=True, padx=12, pady=12)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        c1, f1 = builder_card(root, "WHAT THIS DOES")
        c1.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        f1.columnconfigure(0, weight=1)
        ttk.Label(f1, style="Muted.TLabel", wraplength=900, justify="left",
                  text="Uses the craft, item type, item level, Want / Avoid stats and the fractured mod from the odds "
                       "window, works out the odds on every base of that item type, and lists them best first. A "
                       "fractured mod takes up one prefix or suffix slot on every base it can roll on, so the "
                       "base that suits your stats can change.").grid(row=1, column=0, sticky="w")
        bar = ttk.Frame(f1, style="Card.TFrame")
        bar.grid(row=2, column=0, sticky="w", pady=(8, 0))
        self.go = ttk.Button(bar, text="Find the best base", style="Accent.TButton", command=self._start)
        self.go.pack(side="left")
        self.status = ttk.Label(bar, text="", style="Muted.TLabel")
        self.status.pack(side="left", padx=(12, 0))
        c2, f2 = builder_card(root, "RESULT")
        c2.grid(row=1, column=0, sticky="nsew")
        f2.columnconfigure(0, weight=1)
        f2.rowconfigure(2, weight=1)
        self.big = tk.Label(f2, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 15), anchor="w",
                            justify="left", wraplength=900)
        self.big.grid(row=1, column=0, sticky="w")
        self.out = tk.Text(f2, wrap="word", bg=FIELD, fg=TEXT, relief="flat", font=("Segoe UI", 10), padx=8,
                           pady=6, highlightthickness=0, state="disabled")
        self.out.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        sb = ttk.Scrollbar(f2, orient="vertical", command=self.out.yview)
        sb.grid(row=2, column=1, sticky="ns", pady=(6, 0))
        self.out.configure(yscrollcommand=sb.set)
        for tag, col in (("h", ACCENT), ("m", MUTED), ("g", GREEN), ("r", RED)):
            self.out.tag_configure(tag, foreground=col)
        self._put([("Press Find the best base.", "m")])

    def _put(self, lines):
        self.out.config(state="normal")
        self.out.delete("1.0", "end")
        for text, tag in lines:
            self.out.insert("end", text + "\n", tag or None)
        self.out.config(state="disabled")

    def _start(self):
        o = self.odds
        c, model, want, avoid, have = o._inputs()
        kind = model[0] if model else None
        if not model or kind == "swap":
            self.big.config(text="")
            self._put([("This craft has no odds to compare.", "h")])
            return
        if not want:
            self.big.config(text="")
            self._put([("Tick at least one stat under Want in the odds window first.", "h")])
            return
        if kind in ("more", "less", "augment") and not have:
            self.big.config(text="")
            self._put([("Tick the modifiers the item has now under Have in the odds window first.", "h")])
            return
        try:
            need = int(o.app.vars[o.SETTLE_VAR].get() or 0)
        except (ValueError, tk.TclError):
            need = 0
        need = len(want) if need <= 0 else min(need, len(want))
        try:
            ilvl = max(1, min(100, int(o.app.vars["h_o_ilvl"].get())))
        except (ValueError, tk.TclError):
            ilvl = 84
        cn = o.cls_var.get()
        d = horti_data()["c"][str(o._ci())]
        variants = [(lab, names, n) for lab, names, n in d["v"]]
        frac = o._frac()
        fixed = {}
        if kind == "essence":
            for vi in range(len(variants)):
                fixed[vi] = o._fixed(model, vi)
        job = dict(kind=kind, tag=model[1], want=want, avoid=avoid, have=have, need=need, ilvl=ilvl, cn=cn,
                   ci=o._ci(), variants=variants, fixed=fixed, infl=o._influences(), frac=frac,
                   frac_label=(o._label(o.pool.by_group[frac]) if frac else ""),
                   mp_ms=horti_max_affixes(cn), kd=horti_k_dist(cn) if kind != "essence" else {4: 1.0}, craft=c)
        self.go.config(state="disabled")
        self.big.config(text="Working it out...")
        self._put([("Trying every base. This takes up to a minute for item types with many bases.", "m")])
        self._res = None
        self._prog = [0, len(variants)]
        threading.Thread(target=self._work, args=(job,), daemon=True).start()
        self.after(300, lambda: self._poll(job))

    def _work(self, j):
        try:
            self._res = self.compute(j, self._prog)
        except Exception as ex:
            self._res = {"error": str(ex)}

    @staticmethod
    def compute(j, prog=None, trials=300000, cap=0.6):
        """Odds on every base: p with the fractured mod (if any) and p0 without it."""
        mp, ms = j["mp_ms"]
        rows = []
        for vi, (lab, names, n) in enumerate(j["variants"]):
            pool = HortiPool(j["ci"], vi, j["ilvl"], j["infl"] if j["kind"] == "influence" else set())
            have = [g for g in j.get("have", ()) if g in pool.by_group]
            base = dict(craft=j["kind"], want=j["want"], avoid=j["avoid"], need=j["need"], have=have, tag=j["tag"],
                        fixed=j["fixed"].get(vi), k_dist=j["kd"], max_p=mp, max_s=ms, infl_item=j["infl"],
                        trials=trials, time_cap=cap, min_trials=20000, rel_err=0.03)
            frac = j.get("frac")
            r0 = horti_simulate(pool, **base)
            row = {"vi": vi, "label": lab, "n": n, "names": names, "p0": r0.get("p", 0.0), "p": r0.get("p", 0.0),
                   "note": (r0.get("notes") or [""])[0], "frac_ok": True}
            if frac:
                if frac not in pool.by_group:
                    row["p"], row["frac_ok"] = 0.0, False
                    row["note"] = "The fractured mod cannot roll on this base."
                else:
                    r1 = horti_simulate(pool, fracture=frac, **base)
                    row["p"] = r1.get("p", 0.0)
                    row["note"] = (r1.get("notes") or [""])[0]
            rows.append(row)
            if prog is not None:
                prog[0] = vi + 1
        return {"rows": rows}

    def _poll(self, job):
        if self._res is None:
            try:
                self.status.config(text=f"base {self._prog[0] + 1} of {self._prog[1]}")
                self.after(300, lambda: self._poll(job))
            except tk.TclError:
                pass
            return
        self.go.config(state="normal")
        self.status.config(text="")
        if "error" in self._res:
            self.big.config(text="Error")
            self._put([(self._res["error"], "r")])
            return
        self._render(job, self._res)

    @staticmethod
    def pct(p):
        if p <= 0:
            return "0%"
        return f"{p * 100:.3g}%" + (f" (1 in {1 / p:,.1f})" if p < 0.5 else "")

    def _cost(self, c, t):
        ch = self.odds._compare_cost(c, t)
        if ch is not None:
            return f"{ch:,.1f} chaos" + with_divine(self.odds.app.vars, ch)
        return horti_cost_text(c["cost"], t) or f"{t:,.1f} crafts"

    def _render(self, job, res):
        c, fl = job["craft"], job["frac_label"]
        rows = sorted(res["rows"], key=lambda r: -r["p"])
        best = rows[0] if rows else None
        if not best or best["p"] <= 0:
            self.big.config(text="No base works")
            self._put([("None of the bases can make this result at this item level.", "h")]
                      + [(r["note"], "m") for r in rows if r["note"]][:3])
            return
        self.big.config(text=f"Best base: {best['label']}")
        lines = []
        if fl:
            lines.append((f"With \"{fl}\" fractured on the item.", "g"))
        lines.append((f"{best['label']}: {self.pct(best['p'])} per craft, about {1 / best['p']:,.1f} crafts "
                      f"({self._cost(c, 1 / best['p'])}).", "g"))
        second = next((r for r in rows[1:] if r["p"] > 0), None)
        if second and best["p"] > second["p"] * 1.05:
            lines.append((f"That is {best['p'] / second['p']:.2g}x the odds of the next base ({second['label']}).", ""))
        elif second:
            lines.append(("The next bases are within a few percent, so treat the top ones as a tie.", "m"))
        names = best["names"]
        lines.append((f"Bases in this group ({best['n']}): " + ", ".join(names[:14]) + (" ..." if len(names) > 14 else ""), "m"))
        lines.append(("", ""))
        lines.append(("All bases, best first:", "h"))
        for r in rows:
            if r["p"] <= 0:
                why = r["note"] or "cannot make this result"
                lines.append((f"  {r['label']}: 0%   ({why})", "m"))
                continue
            extra = ""
            if fl and r["p0"] > 0:
                extra = f"   [without the fractured mod: {self.pct(r['p0'])}, x{r['p'] / r['p0']:.3g}]"
            elif fl:
                extra = "   [without the fractured mod: 0%]"
            lines.append((f"  {r['label']}: {self.pct(r['p'])}{extra}", "g" if r is best else ""))
        lines.append(("", ""))
        lines.append(("Odds come from short simulations, so results that are close are a tie. Bases with identical "
                      "modifiers are grouped together.", "m"))
        self._put(lines)


class FractureCostWindow(tk.Toplevel):
    """Cost of landing the ticked stats by plain crafting, against fracturing one of them first (you land the
    stat on an item with 4+ mods, a Fracturing Orb locks it with a 1 in k chance, then you craft the rest), or
    buying a base that is already fractured."""

    def __init__(self, odds):
        super().__init__(odds)
        self.odds = odds
        self.title("Fracture cost")
        self.configure(bg=BG)
        follow_topmost(self, odds.app)
        fit_window(self, 1000, 760, 800, 500)
        self._res = None
        self._fetching = False
        v = odds.app.vars
        self.f_price = tk.StringVar(value="")
        self.base_cost = tk.StringVar(value="0")
        self.buy_price = tk.StringVar(value="")
        root = tk.Frame(self, bg=BG)
        root.pack(fill="both", expand=True, padx=12, pady=12)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(1, weight=1)
        c1, f1 = builder_card(root, "PRICES (CHAOS)")
        c1.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        ttk.Label(f1, style="Muted.TLabel", wraplength=920, justify="left",
                  text="Uses the craft, item level, Want / Avoid stats and base from the odds window. A Fracturing "
                       "Orb needs an item with 4 or more modifiers and locks one at random, so it lands on your "
                       "stat 1 time in the number of mods. A miss spoils that item.").grid(
            row=1, column=0, columnspan=8, sticky="w")
        ttk.Label(f1, text="Fracturing Orb").grid(row=2, column=0, sticky="w", pady=(8, 0))
        ttk.Entry(f1, textvariable=self.f_price, width=8).grid(row=2, column=1, padx=(6, 6), pady=(8, 0))
        self.fetch_btn = ttk.Button(f1, text="Fetch price", command=self._fetch)
        self.fetch_btn.grid(row=2, column=2, pady=(8, 0))
        ttk.Label(f1, text="League").grid(row=2, column=3, padx=(12, 4), pady=(8, 0))
        ttk.Entry(f1, textvariable=v["c_price_league"], width=14).grid(row=2, column=4, pady=(8, 0))
        ttk.Label(f1, text="One base to craft on").grid(row=3, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(f1, textvariable=self.base_cost, width=8).grid(row=3, column=1, padx=(6, 6), pady=(6, 0))
        ttk.Label(f1, text="Base already fractured (optional)").grid(row=3, column=3, columnspan=2, sticky="w",
                                                                      padx=(12, 0), pady=(6, 0))
        ttk.Entry(f1, textvariable=self.buy_price, width=8).grid(row=3, column=5, padx=(6, 0), pady=(6, 0))
        bar = ttk.Frame(f1, style="Card.TFrame")
        bar.grid(row=4, column=0, columnspan=8, sticky="w", pady=(8, 0))
        self.go = ttk.Button(bar, text="Work out the cost", style="Accent.TButton", command=self._start)
        self.go.pack(side="left")
        self.status = ttk.Label(bar, text="", style="Muted.TLabel")
        self.status.pack(side="left", padx=(12, 0))
        trow = ttk.Frame(f1, style="Card.TFrame")
        trow.grid(row=5, column=0, columnspan=8, sticky="w", pady=(8, 0))
        self.min_count = tk.StringVar(value="1")
        self.trade_btn = tipped(
            trow, ttk.Button, "Opens the official trade site in your browser with every stat you want searched as "
            "FRACTURED, set to match at least the number shown, cheapest first. Use it to price a base that is "
            "already fractured. Needs internet.", text="Price check on trade site", command=self._trade)
        self.trade_btn.pack(side="left")
        ttk.Label(trow, text="items with at least").pack(side="left", padx=(10, 4))
        ttk.Entry(trow, textvariable=self.min_count, width=3).pack(side="left")
        ttk.Label(trow, text="of the wanted stats fractured", style="Muted.TLabel").pack(side="left", padx=(4, 0))
        c2, f2 = builder_card(root, "RESULT")
        c2.grid(row=1, column=0, sticky="nsew")
        f2.columnconfigure(0, weight=1)
        f2.rowconfigure(2, weight=1)
        self.big = tk.Label(f2, text="", bg=CARD, fg=ACCENT, font=("Segoe UI Semibold", 14), anchor="w",
                            justify="left", wraplength=920)
        self.big.grid(row=1, column=0, sticky="w")
        self.out = tk.Text(f2, wrap="word", bg=FIELD, fg=TEXT, relief="flat", font=("Segoe UI", 10), padx=8,
                           pady=6, highlightthickness=0, state="disabled")
        self.out.grid(row=2, column=0, sticky="nsew", pady=(6, 0))
        sb = ttk.Scrollbar(f2, orient="vertical", command=self.out.yview)
        sb.grid(row=2, column=1, sticky="ns", pady=(6, 0))
        self.out.configure(yscrollcommand=sb.set)
        for tag, col in (("h", ACCENT), ("m", MUTED), ("g", GREEN), ("r", RED)):
            self.out.tag_configure(tag, foreground=col)
        self._put([("Press Work out the cost. The Fracturing Orb price is fetched when this window opens.", "m")])
        self.after(200, self._fetch)

    def _put(self, lines):
        self.out.config(state="normal")
        self.out.delete("1.0", "end")
        for text, tag in lines:
            self.out.insert("end", text + "\n", tag or None)
        self.out.config(state="disabled")

    def _fetch(self):
        if self._fetching:
            return
        self._fetching = True
        self.fetch_btn.config(state="disabled")
        self.status.config(text="Fetching the Fracturing Orb price...")
        league = str(self.odds.app.vars["c_price_league"].get()).strip()
        box = {}

        def work():
            try:
                box["ok"] = fetch_fracturing_price(league)
            except Exception as e:
                box["err"] = e
        threading.Thread(target=work, daemon=True).start()
        self.after(200, lambda: self._fetched(box))

    def _fetched(self, box):
        if not box:
            try:
                self.after(200, lambda: self._fetched(box))
            except tk.TclError:
                pass
            return
        self._fetching = False
        try:
            self.fetch_btn.config(state="normal")
            if "ok" in box:
                lg, val = box["ok"]
                self.f_price.set(f"{val:.4g}")
                self._league = lg
                self.status.config(text=f"Fracturing Orb: {val:,.1f} chaos each ({lg}, poe.ninja).")
            else:
                self.status.config(text=f"Could not fetch the price ({box['err']}). Type it in.")
        except tk.TclError:
            pass

    @staticmethod
    def _num(s):
        try:
            x = float(str(s).replace(",", "").strip())
            return x if x >= 0 else None
        except ValueError:
            return None

    def _start(self):
        o = self.odds
        c, model, want, avoid, have = o._inputs()
        kind = model[0] if model else None
        if not model or kind == "swap":
            self._put([("This craft has no odds to compare.", "h")])
            return
        if not want:
            self._put([("Tick at least one stat under Want in the odds window first.", "h")])
            return
        if kind in ("more", "less", "augment") and not have:
            self._put([("Tick the modifiers the item has now under Have in the odds window first.", "h")])
            return
        fp = self._num(self.f_price.get())
        base = self._num(self.base_cost.get() or "0")
        buy = self._num(self.buy_price.get()) if str(self.buy_price.get()).strip() else None
        if base is None:
            base = 0.0
        try:
            need = int(o.app.vars[o.SETTLE_VAR].get() or 0)
        except (ValueError, tk.TclError):
            need = 0
        need = len(want) if need <= 0 else min(need, len(want))
        try:
            ilvl = max(1, min(100, int(o.app.vars["h_o_ilvl"].get())))
        except (ValueError, tk.TclError):
            ilvl = 84
        cn = o.cls_var.get()
        a1 = o._compare_cost(c, 1)
        a2 = o._compare_cost(c, 2)
        lin = (a2 - a1, 2 * a1 - a2) if a1 is not None and a2 is not None else None
        pool = o.pool
        job = dict(kind=kind, tag=model[1], want=want, avoid=avoid, have=have, need=need, pool=pool,
                   fixed=o._fixed(model), infl=o._influences(), mp_ms=horti_max_affixes(cn),
                   kd=horti_k_dist(cn) if kind != "essence" else {4: 1.0}, lin=lin, fprice=fp, base=base, buy=buy,
                   labels={g: o._label(pool.by_group[g]) for g in want if g in pool.by_group},
                   craft=c, ilvl=ilvl)
        self.go.config(state="disabled")
        self.big.config(text="Working it out...")
        self._put([("Running the numbers for every stat you want. This takes a few seconds.", "m")])
        self._res = None
        threading.Thread(target=self._work, args=(job,), daemon=True).start()
        self.after(300, lambda: self._poll(job))

    def _work(self, j):
        try:
            self._res = self.compute(j)
        except Exception as ex:
            self._res = {"error": str(ex)}

    @staticmethod
    def compute(j, trials=300000, cap=0.6):
        """Per stat S wanted: crafts and Fracturing Orbs to land S on a 4+ mod item and fracture it, then the crafts
        to land the rest with S fractured; plus plain crafting for comparison."""
        mp, ms = j["mp_ms"]
        pool, kd = j["pool"], j["kd"]
        kd1 = {k: w for k, w in kd.items() if k >= 4}
        pk = sum(kd1.values()) / (sum(kd.values()) or 1)
        px = (sum(w / k for k, w in kd1.items()) / sum(kd1.values())) if kd1 else 0.0
        if pk > 0:
            kd1 = {k: w / sum(kd1.values()) for k, w in kd1.items()}
        common = dict(craft=j["kind"], tag=j["tag"], fixed=j["fixed"], max_p=mp, max_s=ms, infl_item=j["infl"],
                      trials=trials, time_cap=cap, min_trials=20000, rel_err=0.03)
        have = [g for g in j["have"] if g in pool.by_group]
        r0 = horti_simulate(pool, want=j["want"], avoid=j["avoid"], need=j["need"], have=have, k_dist=kd, **common)
        p0 = r0.get("p", 0.0)
        rows = []
        for g in j["want"]:
            if g not in pool.by_group:
                continue
            row = {"g": g, "label": j["labels"].get(g, g), "ok": True, "pS": 0.0, "pf": 0.0, "note": ""}
            if pk <= 0 or px <= 0:
                row["ok"], row["note"] = False, "This item type cannot reach 4 modifiers, so it cannot be fractured."
                rows.append(row)
                continue
            r1 = horti_simulate(pool, want={g: j["want"][g]}, avoid=[], need=1, have=have, k_dist=kd1, **common)
            row["pS"] = r1.get("p", 0.0)
            r2 = horti_simulate(pool, want=j["want"], avoid=j["avoid"], need=j["need"], have=have, k_dist=kd,
                                fracture=g, **common)
            row["pf"] = r2.get("p", 0.0)
            row["note"] = (r2.get("notes") or [""])[0]
            if row["pS"] <= 0:
                row["ok"], row["note"] = False, row["note"] or "This stat cannot be rolled by the craft."
            elif row["pf"] <= 0:
                row["ok"], row["note"] = False, row["note"] or "With this stat fractured the result cannot be made."
            rows.append(row)
        return {"p0": p0, "pk": pk, "px": px, "rows": rows, "note0": (r0.get("notes") or [""])[0]}

    def _trade(self):
        o = self.odds
        c, model, want, avoid, have = o._inputs()
        if not want:
            self._put([("Tick at least one stat under Want in the odds window first.", "h")])
            return
        labels = {g: o._label(o.pool.by_group[g]) for g in want if g in o.pool.by_group}
        try:
            n = int(str(self.min_count.get()).strip() or "1")
        except ValueError:
            n = 1
        n = max(1, min(n, len(labels) or 1))
        league = str(o.app.vars["c_price_league"].get()).strip() or getattr(self, "_league", "")
        cat = TRADE_CATEGORY.get(o.cls_var.get())
        self.trade_btn.w.config(state="disabled")
        self.status.config(text="Asking the trade site for its stat list...")
        box = {}

        def work():
            try:
                ids = fetch_trade_fractured()
                found, missing = [], []
                for g, lab in labels.items():
                    i = ids.get(trade_norm(lab))
                    (found if i else missing).append((lab, i))
                if not league:
                    box["league"] = fetch_fracturing_price("")[0]
                box["found"], box["missing"] = found, missing
            except Exception as e:
                box["err"] = e
        threading.Thread(target=work, daemon=True).start()
        self.after(200, lambda: self._trade_done(box, league, n, cat))

    def _trade_done(self, box, league, n, cat):
        if not box:
            try:
                self.after(200, lambda: self._trade_done(box, league, n, cat))
            except tk.TclError:
                pass
            return
        try:
            self.trade_btn.w.config(state="normal")
            self.status.config(text="")
            if "err" in box:
                self._put([(f"Could not reach the trade site: {box['err']}", "r")])
                return
            found, missing = box["found"], box["missing"]
            lines = []
            if not found:
                lines.append(("The trade site has no fractured version of any wanted stat, so no search was opened.",
                              "r"))
            else:
                lg = league or box.get("league", "")
                n = min(n, len(found))
                url = trade_url(lg, [i for _l, i in found], n, cat)
                import webbrowser
                webbrowser.open(url)
                lines.append((f"Opened the trade site ({lg}): items with at least {n} of these fractured, "
                              f"cheapest first" + (f", item type {self.odds.cls_var.get()}" if cat else "")
                              + ".", "g"))
                for lab, _i in found:
                    lines.append(("  " + lab, ""))
            if missing:
                lines.append(("Not found as a fractured stat on the trade site (left out): "
                              + "; ".join(l for l, _i in missing), "m"))
            lines.append(("The price you see there can go in 'Base already fractured' above to compare it.", "m"))
            self._put(lines)
        except tk.TclError:
            pass

    def _poll(self, job):
        if self._res is None:
            try:
                self.after(300, lambda: self._poll(job))
            except tk.TclError:
                pass
            return
        self.go.config(state="normal")
        if "error" in self._res:
            self.big.config(text="Error")
            self._put([(self._res["error"], "r")])
            return
        self._render(job, self._res)

    def _money(self, ch):
        return f"{ch:,.1f} chaos" + with_divine(self.odds.app.vars, ch)

    @staticmethod
    def totals(j, res, row):
        """(plain, fractured route, stage one, stage two, orbs, crafts one, crafts two) for one stat row.
        Costs are None when the craft has no price. Plain / fractured include the base cost."""
        lin, F, B = j["lin"], j["fprice"], j["base"]
        px, pk = res["px"], res["pk"]
        n1 = 1 / (row["pS"] * pk * px)
        orbs = 1 / px
        n2 = 1 / row["pf"]
        cost = (lambda t: lin[0] * t + lin[1]) if lin else None
        out = dict(n1=n1, orbs=orbs, n2=n2, bases=1 / px)
        if cost and F is not None:
            out["s1"] = cost(n1) + orbs * F + B / px
            out["s2"] = cost(n2)
            out["frac"] = out["s1"] + out["s2"]
        return out

    def _render(self, job, res):
        p0 = res["p0"]
        rows = [r for r in res["rows"]]
        lin, F, B, buy = job["lin"], job["fprice"], job["base"], job["buy"]
        n_w = len(job["want"])
        need = job["need"]
        what = f"all {n_w} stats" if need >= n_w else f"{need} of the {n_w} stats"
        lines = []
        plain = None
        if p0 > 0:
            crafts0 = 1 / p0
            plain = (lin[0] * crafts0 + lin[1] + B) if lin else None
            lines.append((f"Plain crafting for {what}: {p0 * 100:.3g}% per craft, about {crafts0:,.1f} crafts"
                          + (f" = {self._money(plain)} (including one base)." if plain is not None else "."), "h"))
        else:
            lines.append((f"Plain crafting cannot make this result. {res['note0']}".strip(), "r"))
        if lin is None:
            lines.append(("Fill in the craft prices in the odds window to get chaos / divine totals. "
                          "Crafts and Fracturing Orbs are listed below.", "m"))
        if F is None:
            lines.append(("Type a Fracturing Orb price (or press Fetch price) to get chaos / divine totals.", "m"))
        lines.append(("", ""))
        good = [r for r in rows if r["ok"]]
        for r in good:
            r["t"] = self.totals(job, res, r)
        have_cost = lin is not None and F is not None
        if have_cost:
            good.sort(key=lambda r: r["t"]["frac"])
        else:
            good.sort(key=lambda r: r["t"]["n1"] + r["t"]["n2"])
        rarest = min(good, key=lambda r: r["pS"]) if good else None
        px = res["px"]
        lines.append((f"If one stat is fractured first (a Fracturing Orb lands on it 1 time in about {1 / px:.1f}, "
                      f"so about {1 / px:.1f} items are used up):", "h"))
        for r in good:
            t = r["t"]
            tag = "  (the rarest stat)" if r is rarest and len(good) > 1 else ""
            lines.append((f"{r['label']}{tag}", "g" if r is good[0] else ""))
            if have_cost:
                tot = f"  total {self._money(t['frac'])}"
                if plain is not None and plain > 0:
                    d = (1 - t["frac"] / plain) * 100
                    tot += f"  ({abs(d):.0f}% {'cheaper' if d >= 0 else 'dearer'} than plain crafting)"
                lines.append(("  " + tot.strip(), "g" if plain is not None and t["frac"] < plain else "r"))
                lines.append((f"    get it on a 4+ mod item and fracture it: {t['n1']:,.0f} crafts + "
                              f"{t['orbs']:,.1f} Fracturing Orbs = {self._money(t['s1'])}", ""))
                lines.append((f"    then craft the rest with it locked: {t['n2']:,.1f} crafts = "
                              f"{self._money(t['s2'])}", ""))
                if buy is not None:
                    tb = buy + t["s2"] + B
                    lines.append((f"    buy a base already fractured at {self._money(buy)}: total {self._money(tb)}"
                                  + (f" ({'cheaper' if tb < t['frac'] else 'dearer'} than fracturing it yourself)"
                                     ), "g" if tb < t["frac"] else "r"))
                lines.append((f"    buying one that is already fractured beats doing it yourself when it costs "
                              f"under {self._money(t['s1'])}"
                              + (f", and beats plain crafting under {self._money(plain - t['s2'] - B)}"
                                 if plain is not None and plain - t["s2"] - B > 0 else "") + ".", "m"))
            else:
                lines.append((f"    {t['n1']:,.0f} crafts + {t['orbs']:,.1f} Fracturing Orbs to land and fracture "
                              f"it, then {t['n2']:,.1f} crafts for the rest.", ""))
        for r in rows:
            if not r["ok"]:
                lines.append((f"{r['label']}: cannot be used. {r['note']}", "m"))
        lines.append(("", ""))
        if have_cost and good and plain is not None:
            b = good[0]
            if b["t"]["frac"] < plain:
                self.big.config(text=f"Fracture {b['label']}: about {self._money(b['t']['frac'])} against "
                                     f"{self._money(plain)} by plain crafting")
            else:
                self.big.config(text=f"Plain crafting is cheaper: {self._money(plain)} against "
                                     f"{self._money(b['t']['frac'])} with {b['label']} fractured")
        elif good:
            self.big.config(text="Fracture costs worked out")
        else:
            self.big.config(text="No stat can be fractured for this result")
        lines.append(("Assumes the fractured stat counts as landed at your wanted tier, a Fracturing Orb needs 4 or "
                      "more modifiers, and a miss ruins that item. A Fracturing Orb hits each modifier equally, so "
                      "item types that can carry more mods have worse odds. Odds come from short simulations, so "
                      "close totals are a tie.", "m"))
        self._put(lines)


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
            w = max(self.winfo_reqwidth(), 340)
            h = max(self.winfo_reqheight(), 440, ed.winfo_height())
            h = min(h, self.winfo_screenheight() - 100)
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
        fit_window(self, 1180, 920, 960, 600)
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
                        command=self._regen).pack(side="left", padx=(8, 8))
        tipped(opts, ttk.Checkbutton, 'Uses the shortest unique piece of each mod name, keeping the regex short.', text="Shorten names", variable=self.short,
                        command=self._regen).pack(side="left")
        self.count_lbl = ttk.Label(opts, text="0 / 250", style="Muted.TLabel")
        self.count_lbl.pack(side="left", padx=(8, 0))
        tipped(opts, ttk.Button, 'Clears the selected stats and the regex.', text="Clear", command=self._clear, width=6).pack(side="left", padx=(8, 0))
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
    "fr3Qba1DqCI+hZNghny+wsTqA7RAplFP8Gku4rfRRHMC3ZcjBL5mezRWZLjyMZFqmLXVVe7NtHszqI4ddlLfBsdjajC/aDJD1LYYprQwtKm8Pe"
    "DFlqki7PZilNGC/PktSSMIMl4W2Bg664DJGwXu3prIrmOLAb5xVbJiHhal1s2bSJUlxQW9LhxHh7V+WbDf5sFfMcN/VqtcMPznfV6mPxar/erW"
    "7Xq6LiW9LDB3F6Fi+gLGgR0EveQxE8zYQmmsipsFgYjk+K7a7aX+xW5YbtobCFxol3NumSZPMM5vUFKCRO8Z8U/4EpgV+w3n9I9lDagdIfcWRC"
    "frvrYvJutblkMtEtUvsUByH79PV1jiu/s3RaEdriuGe+Xd2oTZhSkWbJ2SyjdWfrGuh31QQ/V2rNpHyy2m7L9V5qvBnsGbFHBvOMZABrgHP2nB"
    "OlZFes16sPxeaisDWc+nep7Z4Xm9V+a7Se+r3UgL+tqt2+3JZOSVA5fZ6vNsXls6q8ebopbu6eFPnumg8//Bvsn7AH4pZJVFmYdhPy4eS/QWOB"
    "GUhUFqw1WR5h3JUfqeJGE4MmMp8502YZG2j5rlVImL9vUVndkbnNp/FzmGM7XHHmZ7Ep44sVzPfFlBTypvi0QhXkr1x0rUgc4wixJp7zxBd7+A"
    "tL2iDpT0VxcU1Xn6K6uatWOVTzm5isOPGj9Cx5lMJIghzFksE0QDaySHpYUfItEUcIQPozv7ldMbX4wewRbASPZmGZJanI7CfIrCrcc5vUwVBI"
    "2JRKoFuzmUspqAt5k2/g3MjXoFkGK3pqT5TV1XyVVx+3N/mmRbQdrFvv97viTfF/99AqqFtv+c4ez/5rAtvD/gIqLz6cqF9KJT6+3REZo0V7sj"
    "ir17Ky2l23tKC6woMOTic9PXDwxb3eSPRVmSdgCzuoNbC3s9ErFvX25GxBf11sil2VN65OqqZKx9P5bYGzlS5VD6AbZ3OlWH6IoZ/hzg6F/Qiq"
    "0PuqnmxklqUN6ViHvNxc5TctrUqUlzc5nFG3ktpc7/B0vkV4xFQKJOkmNCFot3BgAZVZ+YLtjsb4jNk6AElJk9IaRbjoNBYw00VwFRDRWUMycF"
    "Yej73tC3a8IFsDMTY41+s3oK9u6pWQJISejefOhGyxxnWtaF4IMQP7Qhh902Htoof9lPbA2+sV7DLuIwAvH36B0c7GH59w2fRM09xIXeVvsUNw"
    "wtEZ8/Oq+oSlk+6Gk1Dqlzqlnfl0f3tdQs2lhjq/zm8LrqWCzltc1idraChZo5LO89EZOyXHZ4lyQiZrKWm3LbUn7K5X2wk9sJAujKaydpUt0F"
    "5XTKgU5knKlE47mICImvpSS0mORA/SM8vhwkdMNd8gSYVpRSxwpM/JKsAE4H8ptpPsvyRbzJtiC2YxnNJbqu1rhdoySJ0Z4NanZmAX2Msudb6/"
    "vYUdhqy8M7pfxDg/g41KplRkEi7O4ll4ZmbH2KvoPoGRcaVYa9hyDTpcFCctB7KprS4RLOQRUfKbzmSencMTEjkfb3G2cRnpMhkt6K4hL16sxW"
    "C1evofGCaaBcwmNMuLHM0D8upYCzEjw6tisTQcVh+L6cGzUtzOwtYSmvzZapMLM5KwxNDxOrksQIBk+l+TmxKMdsoWY53v9kUGN5Uf1pD1u2uw"
    "BDzZ5+t3eCUgNefDB2DKhHpTjQvXO/K9tqn9icknmH5SZ8DOJ1gYN4bAcfBs3i03pn2L3OyVoRm/LV/lqxtjnZlBc12IkvGTCSzT9DiUGrJGqf"
    "NrXCs8ZGFKK5Xp8QcYR9vdD2swFBSXqIGsyF0G1RzAfBtNpx467ySn+Ux+Jzn9zfL7YyJy1IVr6HqbEm+uzqgXL/20ebMVicks9Urt16qsni/g"
    "5uwNPdI8hSsK2BhfXkHfwHkWVuK1UDPY15Nr+HyC/c+PQSzRZHU1uSv39O+QHs8/N5M6l4DGdB4wnhELApvadauiwb7ptGFpywg2kmXTScOrBX"
    "/ZbNf5/sPulw1qwGzzEic4umfB1QKOxnr846ib/M6SXu/+mFyV1SSZbIuLEq43cWZgZnTp0cWeny065eU35cWA/eGOWKnPb+Ga8Vrbg00N4zH8"
    "V1n4jYFr6BFKEqdwT9eXqrLwAwh12WDOi2tD2bLVGkfaiuSI+8wVnJZw2JraZ70JEHn+oZrXjlcK3+FEKe52sCpNP1R7NF6Rg0EHdUmuXJi21F"
    "VgMsaMO4JRiP5mv7sm9v4ByluutuXmqJOEZgnyXcFtMGpOn2GKeJTR3gi4iLHdgezmv2xgrrWtx3T7F9s+U03kk81WmER2vHj7cuyVlWT8ZFlZ"
    "68H1L7J2GKqEqlJd5PttUa8ymiqmCh1NPVKy7c9XRtp5LVoi6+Fm4dKGFL5COW7MDPEeCn3M8+rMJvFDoZb5ZeJZCfkA4VgizY3YYSdrOlJoA9"
    "rcqUPy9BzZeAx8k1fFq3KD6twrcLuiCpSYqUThfHddbIhGiX+agBENkkxYmu/ojbdFsSrBfwxkwC0WMl5dQaNvyQID9iOmFtk6QdVGZWmlyyXp"
    "xHFHRiQVlJlUU2JSFTdEtlPFXb0cKCtbkDwu5ZiMsi0ZcaGqsTYKPJXjtn5Wx+2P5QbWfph+b0viZyTGMZjIZ6ndHiDSYPdq3kl2yTOnsaIhL8"
    "9xK6nH53DLttrR6Y26bK0HxLo1n6i6aOm9ugLHCdfEQwekxmSeMv66uS7Xd6/QfBJ+KKGJJyQ1mTOx5VSS+GyE3tk1VOtHcBrNNeWm1T8Kl15R"
    "1/Qb5sSUtflGgWkmmnodrbH7uGRchQN3jyw5Wgl4OSaX0NgghvFdWLep6yhvBXpJEEM3ERM8OLwtlxYj/D/dNnhh3Z4wy1OduDZwW9uHOfyg1R"
    "/LBqea+ecpu1vLWW4EfAThM90hysJsBp9MI7oOODKN/er3OQ27loodZNb1qBJR6ujqzXOGPYTa3Nk2N6e3rK3LvmImr1V6Vlh9CZ2FZiZtiSIz"
    "77rIHRRWIUuDHlgrM8egqlnMoC+v6PWwZFCklUwi3QHaYaiVLYs0L8muyPwejArH0VlyeO4hlX95c5uvC75hc+3GMNrSz2wbuyI/KGGa6qYnjB"
    "pEA4NuAVd1fEV4VhWbv+7wgQAYBVRdm/bF3KoQwEsEknBCU0pawLQugu+CyVkWkAM2rJyDS3LNtbxlg4NRHrN78GRBvOXkm/CQHYak0zc2rcqm"
    "Q+riLEmOWCZuaEGNdOBeZgqwMCsdsI2Z+cV+FTr+BaulJl2vV33rgA80Okw5ku6QGWfPwGfC+djPuI9WqNUrZj5Fl+CYXXt84eSZdchtauTmqs"
    "9nu5S11+iQe1n/SolzELvfhmuFx+AsJm5ByT/obQPsbRW/6v6A3qyTmbyp1N43uAmSZ3LgYkNcXWZm/TSPKkUmn8swc/B432D5jh/vDBta+8Ue"
    "PI16dcGiEpj+BqZkfbpfeUkpPUHj9xGvq+Jq9R/4W0KtEdOzpealKtln6jsDuopLhdLr/sXSL20qp7XLqr+Za1E3cBfStn65cL+9n67iNKGucC"
    "h1rV/6TFmZ4N2bHrVMVDj826irtjFl2oFZvN69PtmJBVzPLPasS5NvYEh9XB5/3SvlyrGlZrgaU1cJ+TKQKx6/0x//pv/Z/kEWfnbvRp2h2FAS"
    "auHvbJchWf5N//OHcvLCoknd/DNf0EZz5C2du2je9lpSP3/yLlvtPFJT60U7Peg9yOD9q6p+rT5s0AGM2ul1VZA4yNC8pXOXqHZTSeATnKWdSg"
    "ppBH4VB4v06mZ1CYOIKG9C2+Ru5rUU9ZdC1zK2Svo6xlJh1F6jbtnN/WrVenswO+D2wNaHHS8P3J0EYQnWEIPA/gK57SCbkaWd7NfxWRYpT4qD"
    "DpUknb6vMNFUAy20JDMPJ7OzZHnEInFbkYpsa6EDT7Fm8QujxgGHWDO72Ls2XvcV5OIu6LrioXi44nfpbHa5151FaDHt3dx0P//yiiyI52u8Ht"
    "ZshQ/RnBczSdwiMFveP9rshOXm/+6L7Y5f4GfU2No5a9lIKLJ21P6zX+y76nno3f7Uv47tF/wzjwt+bsDtcsHvaoSWIvlrrQN9ClobyPOW1nFa"
    "9rpXdY0Cx4HZK8/GIfCkWKO286zcblfrb/nZDw7B9dKpruuR/e2NyxYa4QX8e+gnsGEUuWGMsBbvjOZCz50QYCZpjuZCT41auWyKtqXE12hqym"
    "ZhcZ/p1lbGDtWlrYRFoJsM9hvLToKwt7uwIlG3dLItiPaVs2e2DY/NfNl4ROssJp2wz8qKe9DR9oEHCOTJyUvuzfgORINniVvu8EMFz2r/OMVL"
    "2O0EifOVnKKgBPZghQ+3w+sgHxa71YCd+u6vAq9Wm5Vwdt0I2cj0pn9j73swQs5CvQ5snOFqYngUqsXB6TrJj/w8qUub8QLAmQvyD5aAJOsswD"
    "mPf0YCg9GSeLkvcjRRkr+iBsb+Vp/UfgVHuupDVe5JfJD2cviRGNURYQ+m+y0vUnWG9TUdHyASxI+jB3MIwHKbryouCPmDODiTWcO+EOfm7qXy"
    "+fEMvqRRHrhRYIqmK9u0ACWwIJ63mIaFhnAJQN89Zwdm01IF/FHYyH0jQ4kELN7SAU2IP8oGcF8R5DTHkQKOJsXmw+7aVwL+/cGlw+isPtzRUI"
    "fyi3Z80A6qFSyZEAvj5dX/lHt8UgZj9vGGbN36SzKRtphMH6XE3kKzntC8yX0DnXTSqQsvAfMNM5rVWR5QHfpujUZX8BD7YTqdYgvz9240IUp4"
    "dNHu43qvu3Qt9sbIfJ/gbRvsLpQS0KG4JP1JerNx9CVk9IloFp9/0P2Wg+Gj3IOzxla01c/l5gx7dIJ/5H1Z0ZAyyktLTLjF6BqTX7eFpxS/FS"
    "sSmkO/ikPbE/6LFPdkr2r5ligY2iUT/SeTldq5Tddn8mfmrzSpy8AoLj9el9ti0yysuHIFWX+ADPmQA4+i4i+h/TN/UkVWxf+GGDZj5cjLc/CU"
    "pLba0lajA//DZrVrkkK1nlqk4Dl4SqFd9EqinF/DWt8gicXV1iIOy8VXms9xSosgjljmPqaFiGa5oAwWw7xTDJHAYfvFwYwHPfWxC9zP0BC2LV"
    "7k/Lqj/QXXkSRdbY4mqd2z51iiUu/IY8nKfS2bnJCOIzc9Mx9Lbv3JnJ+I8jEaRKL/fEUDKbMDQ2QeqeNEj00mJOMf0p3B/JAHaaaZe0pJTp61"
    "kFoEJxpWybkGysdWEnZrocf1ckVq6iTdz6RL+Wb7toQrNnBjNIMxW3ZaTVLipUi1ZFQUlH0YlMCCOiiqV5LtEteefuRNF7OMvrxCg/gv1a+bFZ"
    "h3yYr+M4QGf38nDUzjfZP0NIxdHTC7Omh4NCOmP63oqgvVySYQV70q1BB7v1SWl2+KwD+CdwApBxoYm+VxdQFWh/O96WHJhF1QW7ekGUAOTNR/"
    "TlQdlRz+aY4TkiU9u9aXBUwNDJWZ7dEQhG39pNy/XzNNgngkPoMwutviUhFYvX+gLhMknXo9I5KGSqP7Yilvw6M6HioLKWv3plKftAZJILQ6Xw"
    "EkZe4Y5TtvH1uGPlxBZvRCquGS8POOf3GL8XRzCdo0DBHq5CvGT3qW2dZjGqiPJZnwNN2Kll8S+JSruP+HFirNF21qZ+TSoWmeBJZV6/ie41JW"
    "748wLrUj/2v03RL+4z4NLXt9B5ZtCeTKjUaGqyvexONVvDWKPPEZmKXcj0RYntDuIDu4hgtXb1Ww9pOfIAgzhKe5A9YFgkeI2SsCV+vy8k3uvR"
    "0oe5e+IbCcmUUtmvz+r/2G/QZPgHlJ338f/U3+McF//XGcTUOvs2g7m2tve73kPqlNotgpmktvsIzWsFes162ymk4IjldZDSPpAKGpXkqbBw/Q"
    "XKGQ7o4URZdZNgxdUWvgts9rtSNQXvW04Lky6QeFbqvTUwD+0J57Xf8LtdDHGLB58gAUmqsCjQrf8tipjKWB8deWnPYxo7QPg6XB8tuGlnp+Xa"
    "2Kj3WpmPgIKI6mYveAB9Kqm9TVhRouElYk9EGUZKrfHA5ectFmFO5fcSqBUvVEqzpewDAxluBZG8VOKbIZvonJt74tAK4eO3whoTXBXPJVnJLY"
    "6MRxEDwq5hYiQ6cur0tWqj7Xqo5um6zT4xkeNM3iU2j5N/lfZXW2hf3x1qfaTzef7rQqxxI9JyZv2Ck9B/wE48ig53SpMS1UqW2s1RZCKmVz8Y"
    "ifdLTm2prIBbeXCZH1rbNZPesvYv2JxkEVpYU6JrN29w6xJWb2i/vAmr7IYRe5dI/jeUwiR9JeBQgK4D8snKLguvJiGwdxZ8yRs9g3xMteqWtq"
    "9+BZ2JyEu9SUFqnUMxX1NMud23xrA/v0vKyq8k/b+LXW03zV26WevFDH+LXW1HwKG1rT29WusO1D1oo6gnN0qi0t2LH9WCvrCF8RWuM93Bwh/c"
    "c2jNk6PEPrGVuHYfpGC+Phnbz7ShPIt/K1DI5xzZZliGUQs/gmEFsldoqB2+/rEgPRe7TA27LCexC3sgWcIeayP8NtEKAL1pd9Shuo/CbPdhCS"
    "NCpgIA7XhbIlQSc1ioNtAce4Czyzeq5q78rCtoBb9ifVT6nTyCeFOZZty76klhg62t/B7Ll2j3S8XWUjfQZvl2KK27EBvsKrSUtuHN+H88Hq4s"
    "/V4uGeHIJpwWXAA/bjt/xU8z/o20CeVvEXZE+Ki/zuO6IZYLlz8MhQDJTSJT46GCwk9+zaIZpL4mwfQ0CgPdEbAUPEqMVYy2NMy24PRX4BV493"
    "t1S9X63JxBIhSGrfSfSWhBjKh8kO0uxso+ohnFzAc3fhogFy1gj4vt8FF+cYSuFUII8SYfJd2hT19sgrEjcruFlpqQ5N3SN2S2IW3V7q86qw66"
    "8PkkfwWOJREoZ6OqD+TBLX2hg/mp8FCtOtRV6gJlZZpmXmiovxHbdIl6ZNXAqW0X3GvbjDxySr3BSKWIGoNXE2nfyOuu8P4Pa5I45T338/m/5N"
    "1GHy2x/1FW53UV5utvkGTX2GKMyOuZXEgd0L1m0w5ZHQhlsiD/9twn5k5s2n4Jp0e0tNi7HM3N3sb97DCkyURjXlQfX4qcx316YemBxMyAot3q"
    "EDHwuz5ZTg1WpbVHf2VW5pGFQlYyOLIQ/u3RCs2r/BeXmu9Y0aZl2Fzum6AqckoFXDfbpPDc8vympjrWCEbxAj2xW5M0Rj93WNieGq95LaNv1F"
    "YbzHXwEN+9Gzr/9NrB6WgY6m82lDVNYDqk3LdI3uLjQ3KDPqlfUdnSzrO7o/1nc0eNZ3NHjWd/Qls74jX/o2GY6+9G06dhn2G4bE401eXYAr56"
    "4FvS2ng376eQXeGixVkKwwJL1FxeFbSwpsY1AO3+NcbgWFS0lnGMERPMbRV/VTEdy4OEJ9BSajuRb4p/wTeJfl8OC9TVwp4Yxwu2/wrdhqswmX"
    "9yjgd+/ShBnDt4lqu0fdTgQ3Dh303/BzS0PpyWdItdijBz9omiJyQjQybn00Pm59NHhufTQObn1k49a3eBoyIxR3DfbzNGShg57gKNgVH6paw3"
    "pIDkKxv88iNTc8hhFxe33nGhFNDoNcT3woTqCeQVLokQyMiruKBXpi8Gt2iPTLhh0kn8Fme4FOVS7xZQcugyMv/VE6PcAmdWkg5KVPJVPNazjn"
    "gDrmLJ1WpH0YoPdK1goKElLCAACT7F5qPPRBiD0yYAcyWMx2TZ2u+S4ZDaf+XWq753Bo22+N1lO/lxrwt1W125fb0ikJx48085wXoJhGJtxeAz"
    "q/Ius8jLvyYyFFwIXjwXzmTMuYznBjv2sVEhait2hI25FFiq9Hz/FZIi6dJKi5Xg4NMcaDcX5a4bngr5oJLhKT+OXWxCKS58X+tmg4gHJJ7dxp"
    "FnvnUQqG1DTQdlm7Uv2W34DBi8dcD4NY08yS2gr+E2RWFe65bfHbrKdUqKmdrkFw1k/YGDcSSR5jr/Lq4/Ym37SItoN16z08Cn5DHzPigVdEbo"
    "tn9cNG8eFE/VIq8fEtDWATLdqTxVm9loER6rqlBW1OjMIKcIh58RiWQafUNgQQX6o6mWzkiENO8s+U1fEqv2lpVaKFUcy9dJatVRVm3Zvq70lI"
    "uglNSB7qZLo3JdsdjfEZs3UAkubU+kXjA2pWM6MA40mLq4CIX4pBBs7Koy2qfcGGcLG4NYiXx9b1+g0o3pt6JSQJMVjZ3JmQLda4rhXNCyFmYF"
    "8ImaNu2NpFLXAp7QGIE1OReFOOo5jxXpu+z8wcD6JcD7PmdMb8vKo+Yek8EEXqlzqlnfl0f3tdQs2lhjIR9/cd/dlOnHZJ12cEaG9J7cZWHt9f"
    "DulJxzklSmEH6YbSOiq/AQRzEMfpq4mAvKyw8aZKWSJWmo5RmfNhs4UybssgdUcE9hTYywJucqvNiIRe5uu5rUssTwC8MjNHm72K7vMxGWyKXb"
    "gDu1WtSxC8tU3y40MvrEJ3xV50q8VR4VMH1sdiGPKs1JHDdlnmu33llF+QvspXNy2IVfxEB6zKJG71gZPytQV4Ho0Qc98qc20MeExds5hnlhId"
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
    "hu/exL5tbPRkbfno2Pvj0bPH17Ng76tk1MsttpcePUljzAQn+gbb1ZXmX9Wx7lPv8Id/HNMpuTbHnUq4AjmvFtFWEIg9pPuh7KU9fBSoxjvMHf"
    "w2BkwfBSDOvu/hyx68/Xd7fXmMBXHOZUXhvVEj08hOaa/ZDED0ptWtkU9c2La755xGAPi5uzwrh6kSWrFJZhcEu+xg8dq7CPZy8z+nJXfD/PXh"
    "bB6gmux7viQ1WP9IfE8BD7+whT895jGG6313euUeLhIGypR6uDMKvGC3A62G135e2tvRbtjsaJxF9fry7ddXA4GXPd+aGwWnnGG6JmHLiI2FUs"
    "ZhrjaDPDk182zPj0DBSQC3TEdIkvO30aSHrpj5LF4d2KPQWXafTSp5J59zWcBmGRd5ZOK9I+BDjwrZmMJKSEQQzXOHup8dBvKfbIgBlxQDXaNQ"
    "1coa8Kr0KxkgQa6bpZ2OwyKT6YRmeqf5f68zkYn/Zbo0fV76VO/W1V7fbltnRKglb+dlz1AnZcerN5Vbh51a+IJgtzofxYyPhdcAqfOdMyZDV4"
    "Hu1ahQRV6y1eCOyIGsa3qef4vBqVQ8Is0MuhEQR5rN1PKzy//VUjz0VigiewJhaBei/2t0WDIY1LasdqswBSj1K4EEoD72Bql9Df8hsw3PPBGM"
    "boppkl9W3eT5BZVbjXG4v/eT3NQ68M6boINsuEjXEjkeT5+iqvPm5v8k2LaDtYS99DcIM39FE2GiZEYMZ4Vj/QFh9O1C+lEh/f0lhc0aI9WZzV"
    "6ytM9euWFrQ5YwtrzSHXJMe44XBKbWOL8aWqk+lZDr/tRIpNWR2v8puWViWa75v8EpZDyeZQH8ZigeFKzUfXE5qQPDjMdK9wtmMb4zNm6wAkza"
    "kVn4b/1Kz/RgHG0zxXARG/3IcMnJVH7bN9wQatFbcGEUHBul6/AdPCpl4JSUKMuDd3JmSLNa5rRfNCiBnYF0L24CBs7WI6N+0BiHdVkdB5DnOf"
    "EXeCvjPPHA87XQ9M53TG/LyqPmHpPKBO6pc6pZ35dH97XULNnQ1FDhyNS8Tht1v2OOXNmbD14s1+JXeyQsXuJTC9nZvtkq7P4PTekkpNSOLSO0"
    "AqD9K5Hs2pnfaOLvFp5k5kJaBbZLRfOnA8ihwRma4j4IVH57ZxYVBDTQySo4PtTl/XBeQVXClLa5sOtJkzAIaF527LIHUHVPcU2OsmyIRRmmFL"
    "va5x5rYusTwV88rMnBH2KuozlsyIJlaeZVpYbNiec8NivfbsGrdl2LRrdgArq4IHkZXbJD8+68gqdFfaUbdaHJU5eGB9ug+qI4eltKxT7l3pqP"
    "Eog0o2LMD44qwqUQWVTW3u+a+V7Tn3NT9xjy6SA0m8ylc3xso7U+JY4ic6iRvz4jqa+s5Z+ZrFsRZfO2SxPfsl3WfuCRh4dRaiVJryWuKvNudx"
    "QC0M+Tma2+PgbJHcdEI+psxeMeXZA2EeovOYwd7rqtonmd0sStknP7JrLxGLtPHVtK1t4VY5mrvfWXu1p9MEQYUUsZ7CAOeqmH548xZB5eDMLh"
    "Y4t4ibUVhRT6I5OGRcUlN4c0o/SSXMNvEmOIcwDdvrThhwdSp5QcD9haMH4nx7AUDRbgxwRTxfArgpIGeUC+2OBHNruACJazP+svX+Qg0tTmKG"
    "WiE+9d5J5PmHavw/Xil8vxOluNvBquX+UO3RtE6O/h30W7lyYeptV4HJJHBwHgYu+pv97po4jgxQXmk9PNIkYbHz3MHrjzBFPMrwawTJ80Zxa4"
    "wVt8Y5d2vE1o+1WAGyD8ciNSvGvG+WSPWi3iyQCSxyzkxCJbdPCrfw+sFHlj8JkL8hn4AqiJkSZYY5MnK6ehArXmYzNtaiK8pUU7k2G2Nr0XYD"
    "okfpxnEJdjZoxou74BOSsjL4HpDcXSIfj8geZKhG6onHETJVukykOf9hEAJcwVYXekq7jJYDB1Pc6bpQXDK9W1xfkGg6XnR3rrnznCYiK1M6ex"
    "83nS+MFn0oDkaeLiy2xn0ozkd+mXi2s3nkICPq6cV1GXbcUKX1O3C0Cec8cZCKbkmlQ88bupx+J442SVvBhPEBYMKFXfJOZEKzFez1oSoDi0Pu"
    "OkThTa6m4NA9uw5gbm/17GzZnMyz2aUjSj1M4D+/XNGTRKeTlCar31kqQFL6zJNO2W6HKU1C3+OUTcYfq/02vzQt/S6yVRwYRgX9CXkZzksYdx"
    "iUWE3tFNubqyjucf3BikilnXrZpbB7tMp6MRX9S0AnDu8GMS5aG+mi8dlCxMpa2tyYQ2ifjpg6ZvuwNwRnLCgaDUb9Ocru1nIHUke950QIe/Sw"
    "qfI572QsFTvoRsazSk6v/9YRz19bkHfTWZPrPoxAc91Kggd6Pcnm5H3asQr0Gd3UY5xoBrwTQD+hN4tMhZpTx6lWlUK5DKzZKqyw2q8sC81MZo"
    "PyzLzrIo/lsApZxt6BtTJzDKqa5fTz8op6fOmwV4GmbT32UFYPDZ3TCHyVKwwk2eTw3EMqT+O/cN3FN0KNpOMo8rfHl4kCRGuJPE07xNjNnaGn"
    "XY1ONzKf2NUB7SqG5NP/3JbbfaXD4DM9oD6PJFWPZZ6yxsBPHa0e6WR5j8xsXeiqDAnEhSQoMU5ILWh8rut8S0ga2sAl4CiLKi1LLmWAin/szi"
    "BEWgwaUe6qO1Ng/pdDZFbzOERswBMV4DdUeSCJY//AkagW8JybzgBmwlhN6JJTDrSvhTNnF+t0RhphjpSI+3VII2xnTeAHCXF4880hW/hJrr2A"
    "b1FYYPOJmddmsiDvUlR8l7+ObAb3NKtsvtKFZ3fJEctEpSWokQ7Uxn0GZogi3nm8Ht+7y1KTrr5dvnWoN76gKSfvX51mnD0D3wlne4XdNuvAK5"
    "7NALghy6aON9Uuhd1/qqF1kN3jgE6XLA4tyGd+1XCjLUGOEZ1AdCXTvWI/PJnG/GLKDRYGkcnFexNcUGYdcpsaubnqA4yJi48EGvRkn6/fISdV"
    "OuA+BP1sSYl1rHzyvfbOgdJpMP2kzsBeo4d8feuQoX+lhH3+5RV5/+E4DKC667LVS7BOl/pvdFZM8X6h2TG91KtiMGxDNVIy1F3KqFEHpy5qz4"
    "ZpSD6yu1A/7ecAjfXjaP6Gc4AOC/JvcBpk3VRFWfD1AEVUE1fOwE8L9RH3PgC/7DWvUh/tIZMiE+OeM0I6szC3rpq+zHTvhdM7Q/9lhnkW22hS"
    "ZJCwLYic8iFupw9byj5YtIySs7Q1o6ZB82IPV/W9PoKiEphuAaZkfT6A8pLSEiCDvvkQARbh/ZsWQ9we2IJqplKh1ldvzrSpnNYu67HeCxlyBr"
    "0VitsF1eOqtWideATQzl0qVtrnpEJVaJPNi1NSqWwde4pBPfARc3rUMlEb9W+jrke9KTuamcXr/euTndAU9cx8+7tpdIbUx3fQ+lfqgJF8dJcu"
    "r0XpMzl0tZYte0wBhhze0RD9+3F1A9qG0J3QgZcRfMnMUdRNkoo929ZP4YQIznwlaks0lk51qjpjjHOy7JSxZCWmGTfX8tcNvJv+pCvjM12LZp"
    "8p8foV5YMq5ZZKoXEg6pDX3K8e9D2C7PXKa/E7/fFv+h+I0Y2KID8NUJWDNp6wGf3OtE6S5d/0P38ohntRK//MF3RSO/L27C0aboOMQnVxqQek"
    "sQrQgQRMjMX0uCPUURI+pEk/55DlGwadnRA44WZ1CYtc29CtvzzK6PXOznMAQ/jU4lO5xkXKPKZJfwy9NBBVMPLwvzRokrvVC252gBecbex1dI"
    "JzD653ebWGwNj8XgEeCIfff5igroXIuOn6w0wXK+kcQmohagOMmYDHi9R4iyHmfJODNtWrWZs1mdcDxgBcHrFI1CkDWujA+wOPjg25Pjikv718"
    "3YiXbJCr20MRnMfPydjsci9/t9Bi/LrZFrC0zQMIxiOzAECAaYxFbI0+6rK4+0+BDJdXOutItJoDy2lvEGLXxyhf5gZC8bCh983lBujsW7rsSj"
    "kE3DaLHBzi/gDJLSGCiMzit2IyfZSQ9V6EQ6KbrOpMIUurpI3taWU/ijY5O7wrnokHVsd7V+yq7kPhEHTM58sHtQy7sjhfQ4n6jQVC0umBqVnc"
    "9rsLS0vgvJseknVI7eXLJscbRtMB3RFmq+n6yainxUU9KNupfx1xJQq9rCGrV6PnkFIZ93WNPaPmJQaIeXgQeVZut6v1tx5+LZFdr3P5METo2v"
    "8eVGC4bihy497AWrwTFkFtqwiGboZF0Epr5bLh1ZYS47WpKZuFbdKBm9vK2LW6tFXrg4RmGezesp0EYdEtYTaRYyq1Aon2lbNn9nsPVXDZaN3r"
    "LCY9ED8rK/76jrYPvI4jwWJe8he170A0CNy35c9pqeBZ/YxPeanufogrLmygBBZqhg+3w+sg23G61YAZZO6vApTKzS5QNkK2xGSFY8SXqZ3YbZ"
    "vhGu7bCPXSdZIfOaZRlzY7amijUAGItvz+brv9V/FnsaYl8XJf5HgNR/6K2gP7W22M+BWpTR+qck+iereXw61V6J8lrm7pRbIwY0+73PIeIBJg"
    "FOl2DrGcbvNVJTCM+AehIZJZw74Q22/3Uvn80PVkijiYWV0nCFNRVVBdAtDIoNmB2bRUAX8UlxktyCsxgEUCBo85oAnxR/lOw1cEOc1xpAC1ut"
    "h82F37SsC/P7h0GJ3Vh7vza9Rn5aMjhnwF1QqWTIgW/fIKAMkvwCYNY/bxhmzd0kEkMo6YKY1tSbKe0LxlYHJ9YkBHtXzD7Nl1lgdUB3BfVHrY"
    "cz3EfpgC2BlamKVjgYtRwqOLdh+eON2la7kKiMzYBt5m++5CKfYM9N2D/iS92Tj6rAaOzznofsvh0F7uwcl6K9rq53JzRmw5+EfelxUNuj7BIH"
    "o8JDsm3GL86cmv28JTit+KFQlerbuboOWSkC6xuPo5OIvwYMaJ1vwTGPOSykqvoMxH1RQ4SC1U8pNzfLN3XQLos1lY4VYEsv5AyZxkyIFDXvGX"
    "0P7ZS1ZHjF9884tm8Vg55/IcPCWprZy01fgN9WrXJIVqe7dIwXPwlEJzZpJEOb+Gtb5BEssjX4s4LBdfaT7HKS1KqBOs45gWIprFtyVYDNMdJU"
    "QCx80BDmY86Alvv4hdnVJCZsv7dX6j1x795UiSrjZHk9TufX4sUeljw2PJyp8uNjnKH0duemY+ltwsvkdg08rHaASOkX++osQvOWCneirmuCtD"
    "2/jnhH/IHHWMDzlNjFm+/aQ0qWi6FtqwBmpoM0uoHRfLoJN0P5Mu5Zvt2xJup1ikeJX1atlpNUnJ6yKqJaOioOzDoAQWlgjwHhLXr1HICwNmGX"
    "159QbuJX6pft2swLxLVvSfgU/2/k4amEbkFCmKDzN7QzOS6w3QU0hGTH9a0VUXqpNNbmCtLVQIzS+VJQyUIrB4mQENjM0CBDqwOpzvzZdRkQin"
    "5CJcQcuqOio5/NMcJyRLenZFtRmzFmpgqMxsjwZMyVp29iavZp4B5nBbXCoCT1u8s1kbi6Sh0jQC+aKaYuYP5AuToJmkZxGgnYAXVL7z5qxl6M"
    "P1WUbvcBsuuD7v+Be3GE83l6BNwxAR72Do+KGsCOsrFpGkfsjSqWjt/U1rufrrmaBCbY8j2LLp8RwiqKxax/ccl7J6f4Rx2RbwoLWhtXAFIWVb"
    "UGfcaGR4HOMtMl4jWyHVxOOEUgLJiYJbntDuIHsihwtXb1Ww9pOfAJ0IMZzv3larD+AjQcxeETwHLC/f5N7bgbJ36RsCy5lZ1KLJ7//ab9hvEF"
    "yMl/T999Hf5B8T/Ncfx9k09DqLtrO5YrfXS+6T2iSKnaJ5aQfLaI1Wz3rdKqt5ge4IctIwkg4QmuqltHnwAM0VCunuSFF0mWXD0BW1Bm77XInI"
    "GCKvelrwXJn0g0Lo6hRbuMRe7B0B7eLxjQMpOYsMrWZgXt3VTF8Rxzg0L7COYXvd4rLIQ5vHLqi5RTMXEX8XPOLvFBHl02/1mJExcSNeXazK/b"
    "a5EbUYFBqPfgHuGFHEEddgTIO3WxpZZob6y90WQ41rMPpsQaJckbSgp0Tp/FuTJCNxzJskVGg9ioR4i84lXGAU0KniX8ckBK2p3OgCzsGmMuVp"
    "U4TEp1pajVzeJGGrU6bB7Vxw7MfcwzNzjq+zpnZOJ3b3E7jbzneleGcHDp9zD09MUmsXMxSyfXoD+3jJnwO1Vp5f8PjeA9HrH7ywfp1X+Ydy8w"
    "+f4aqXRgLHS0VS17KZvUjyMSs4i3mw5hvy/oIHKo/ak2KwOxi4ORjhdm2tY+Lo5RGM7+7YIJxB4O0YX/tZiEczNNTfws2KPoppkA+aPoEAAIvM"
    "lt6CsW8S2XBhW0pe5DN8ikRdutOz1IwTTl1Un0GWmqRSNJkl4cEbCTOMYV3goCsuQySsV/sFi4SAA3vZEn8fl0lIuCKh+1nkYlxQW9LhxHh7By"
    "eXDf5sFXNkcPO4V7h5PFK4eTwGfHc8Gnx3fEr47ni4+O54HPjueJT47njg+O74S8Z3x+PAd8c947tt5XNrh00ZqP8m6QLPy8utoQvUX0qqwFvY"
    "Q9wVP9/tBYqAz6F6VNLXbfwRiXRhBamEewdePQrIR8rYbLscrWY1NC3Tx507i4TKDi9abm6a5j3m8PYabOrX5MmBeN7MpMYrfZSaL490aJBiRS"
    "ohL2nSNU4VOOQxXRUmQtyaPkmkFxLswCJJPFR+uEs6+XVfJQ1Kp3DaW7s24eosg2QbNrg6Pn1wdTxaAHR8EgDo9lpge4fXQjXlHVYL1bTnWYt7"
    "Iz7HJoRTPStoN52/vq9t7amiAmoXYMaVJ3HTmVoD1OkxjcXVEYlq6ebZWoT/bIE4LVDRQ6JwmrTReEBQ6XiEOGaLzOxm9BXYVnCBpzMFHY5/Lq"
    "kqqk0l/iGfU/jpZFMyvTVgFA6TW2wR1Ceq5NIaVtnjddAiNsWeny26xZP0mjDDgRvHX9nBTe0wXHZwPF52cDwydnD8lR2sN8I5PXGu8CSHqwXs"
    "THQ1Nn3dZE3sYdSmhdg835o0so35tUMrs4BLLXVqifdu7DFeAdqlUGkSm1DfYvxivdt4hfEIOLZuGemAbNEbNTd5u3Bpk2O9p1DjI9ealfjs4V"
    "Z8caBBsVb8RjYeaLUVhhyjznfErJRXwhj33LVAgOsCEIFq5Y2KI2cQsmQMlcQbnxiJNx4BODbuTmAl1w9BEemmj7Kgu9iuCNbQcizAxfgriLUj"
    "iDU+cRBrbGPCSYsoRrGBSDe71ZUEcok9njTRRKvi0o0S5BHEffNxEAXjE6KJ+tWFGavD6qLalw+si5JZSF2kt1xk4ZKMrqImlpgoOBLq710Dik"
    "vfnsHUX+JhMD9jGzFM08NCYGcWtawD8awpFwv2LB4tITH+SkhsJ7jFp0ZIjE+AkBifGFYvPkWsXjxAulh8snSxeLBYLpdk9+tX5CXXYEFc8Ve+"
    "VSvfKj4hvlV8snyr2MUPkm6HuZYsLgF0ss/2EG6QR67hwKD4i8AixV+xSO5GGDcWKT4tvFD8ldzTQjCJT4rcE3cm96iPg/xvSohO6r4+64jqac"
    "nVrxuP7wZs9l9XH+A4pAKBqrgz5IWtAhZ1vCl92ib3KSJJbHVU9jr0pbVX1OmhSx6UzfUXa9YX37aaOn15Sb4sZGdTvgFVJS5udFkib0BfXtFX"
    "ZAZTBzhHLJYXEYoELWCeFiQhiyVM1RF/ns700eyAbF0snbhfUEs8JlBL3C+oJR4KqCUeB6glPgFQSzx2UEs8NlBL3D+oJe4b1BLfE6glHh6oJe"
    "4F1BKPH9QS9wxqiQcBaol7BbXEwyWbxIMmm8RDJJvE4yCbNIipHgaFJTV4EFKL8ueU9B4ZLPGYGCzxYBgs8SAYLPGgGCzxcBksce8Mlng0DJZ4"
    "PAyWeKQMlnj4DJZ4FAyWeNAMlnh0DJZ4bAyWeIQMlnhQDJa4dwZL3DODJR4xgyXuj8ES98Fgie+RwRL3zGCJe2SwxENmsMRfIIMlHgGDJR4jgy"
    "UeGYMlHhSD5el2y3rudf0v1EIfY1zqyQNQaK4KNCp8yyPoMlAHnFymS44SmVGUiAHqYPltQ0s9v65Wxce6VEx8BM5HU7H71fZaq25SVxdquEhY"
    "kdAHUZIZTwboHZpRuH/FqQRK1ROt6ni3wsRYgoctxIt1SZHN8JEPDEjPFgAvjh0++dCaYC75LE5JCHjiQAjOEnML7qFTl9clK1Wfa1VH903W6f"
    "EMD5pm8Sm0/Jv8r7I628L+eOtT7aebT3dalWMJzROTh/MUzQP+gnFkoHm61JgWqtQ21moL4ZGyuYgcQDpac3FN5ILbywSAgHU2q2f9Ray7vR1U"
    "UVqoYzJr1+oQXGhmv5MPrOmLHHaRS/c4noMBm6F3wAQIjs7zqQWCFFxXXmzjIO7MUHIW+4Z42yt1Te3OOQubs3CXmtIilXqmop5muXObj21gn5"
    "6XVVX+aRu/1nqa73271JMX6hi/1pqaj2RDa3q72hW2fchaUUdEkE61pQU7th9rZR0xM0JrvIebI4zcbhvGbB2eofWMrcMwfaOF8ZJQ3n2lCeRb"
    "+VoGx7hmyzJExotZUBUI6BI7xcDt93WJseM9WuBtWZHgqE5lCyBGzHV/htsgsCXMyx69DVQ4lGc7CEkaFTAQh+tC2ZJwmRrFwbaAY9wFnlk9V7"
    "V3ZWFbwC37k+qC1Gnkk8Icy7ZlX1JLDB3t72D2XLtHOt6uspE+gzdMMaUK2ehh4dWkJTeO78PhY3Xx52rxcE8OEa/gMuAB+/Fbfqr5H7yMJ0+s"
    "+EuyJ8VFfvcd0Qyw3Dlc2ysGSsndAF0hFtwVgiLgeJArJomzfQwBASVFbwQMEaMWY22OZmU4/MkOGkV+AVePd7dUvV+tycQSHtW1WyQ6Ql4XN4"
    "fJDtLsbKPqIZxcwCl34UINcqRKuSnugotzDKVw+JFHiTD5Lm2KentgGQliEtystFSHpu4RmiYxi24v9XlV2PXXB8mjCPBYSRjR6oD6M0lca2P8"
    "aH4WKEy3FnmBmlhlmZaZJUYNsZB+xy3SZdUUcaf7jHtxh09ZV7kpFLECUWvibDr5HXXfH8Cjc0dcvL7/fjb9m6jD5Lc/6ivc7qK83GzzDZr6DF"
    "GYHXMriQO7F6zbYMoj8Qe3RB7+24T9yMybT8E16faWmhZjbGB+nbvZ30CIXKo0qikPqsdPZY7XJh9s2u9BILDQ4h068LFoYk4JXq22GOfTusot"
    "DYOqZGxk8eDBcxsCT/s3OC/Ptb5Rw6yr0DldV84x3Nwa7tN9anh+UVYbawUjjB4Q2a7IXW18wLrGxHDVe0ltm/6iMJjkr8Cd/ejZ1/8mVg/LQE"
    "fT+bTp7Wf3atMyXaO7C7QOykxOFuWd3B/KOxk8yjsZPMo7+ZJR3sm9oryTkaG8k/GhvJPBo7yTcaC8k3GjvJNeUd7JSFHeyRhQ3sloUN7JKaG8"
    "k+GivJNxoLyTUaK8k4GjvJMvGeWdjAPlnfSM8k76Qnkn40V5J6NDeSeDRnknA0Z5J2NDeSenj/JORovyTk4C5Z2cBMo76RHlnYwZ5Z2cEso7GR"
    "DKOxkhyjvpC+WdjAXlnZwWyjsZMso7+YrybmqH4aK8k/GivJORobyTryhvvRFOA+WdnAjKOxkByjsZIso7OQWUd3LCKO9kaCjvZDQo7+TEUN7J"
    "CFDeyVeUtxVInXxFeXdEeScnjvJOxo/yTk4I5Z2cEMo7GR3KOxkuyjs5BZR3MlqUd/IV5d2O8k5ODeWdnADKOzkxlHdyiijvZIAo7+RkUd7JYF"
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
    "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"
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
