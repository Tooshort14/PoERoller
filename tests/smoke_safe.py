# The Safe version: it never clicks, types, moves the mouse or takes a picture of the screen, and it looks at the clipboard only when you
# press a key or a button for it. Stubbed window, game and internet. Run: python tests/smoke_safe.py
import os

os.environ["POEROLLER_EDITION"] = "safe"
HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins for tkinter come from smoke_app.py
exec(open(os.path.join(HERE, "smoke_app.py"), encoding="utf-8").read().split("\nimport chaos_map_ui as m\n")[0])

BUTTONS, PAGES, AFTER = [], [], []


def made(self, *a, **k):
    if callable(k.get("command")):
        BUTTONS.append((str(k.get("text", "")), k["command"]))


for cls_ in {W, Text, Box, ttk.Button, ttk.Checkbutton, ttk.Radiobutton, tk.Button}:
    if cls_ in (W,):
        cls_.__init__ = made
W.add = lambda self, *a, text="", **k: PAGES.append(text.strip()) if text else None
W.insert = lambda self, *a, text="", **k: PAGES.insert(0, text.strip()) if text and a and a[0] == 0 else None
W.after = lambda self, ms, call=None, *a: AFTER.append((ms, call, a)) or "after#1"


class Plant:
    """Stands where pyautogui is installed. The Safe version may not even look at it."""
    def __getattr__(self, name):
        if name.startswith("__"):
            raise AttributeError(name)
        USED.append(name)
        return lambda *a, **k: USED.append(name + "()")


USED, READS, WRITES, CLIP = [], [], [], [""]
sys.modules["pyautogui"] = Plant()
clip_ = sys.modules["pyperclip"]
clip_.paste = lambda: READS.append(1) or CLIP[0]
clip_.copy = lambda text: WRITES.append(text)
import threading
import ctypes
SHARP, no_win = [], not hasattr(ctypes, "windll")
if no_win:                                    # only what the start asks for
    ctypes.windll = type("Dll", (), {"user32": type("User", (), {"SetProcessDPIAware": staticmethod(lambda: SHARP.append(1))})})
import chaos_map_ui as m
if no_win:
    del ctypes.windll

ok = 0


def check(good, what):
    global ok
    if not good:
        raise SystemExit(f"FAIL {what}")
    ok += 1


check(m.SAFE and m.EDITION == "safe", "this is the Safe version")
check(USED == [], f"the library that clicks isn't touched by starting ({USED[:5]})")
check(SHARP == [1] or not no_win, "Windows is told to leave the letters sharp at 125% and more, as the full version's library does")
home = tempfile.mkdtemp(prefix="poeroller-safe-")
for name in [n for n in dir(m) if n.endswith(("_FILE", "_CACHE", "_DIR")) and isinstance(getattr(m, n), str)]:
    setattr(m, name, os.path.join(home, os.path.basename(getattr(m, name))))
# the settings of a player who used the full version before, with everything on
FULL = {"unsafe_on": True, "phone_control": True, "watch_clip": True, "mouse_autopause": True, "notify_url": "https://ntfy.sh/x", "dry_run": False,
        "m_pre": "2", "m_suf": "1", "m_wp": "3", "m_ws": "2", "xkey_price": "f7", "xkey_regex": "f4", "xkey_device": "f3", "chat1_cmd": "/hideout",
        "xkey_chat1": "f5", "c_regex": '"maximum life"', "h_regex": '"fire res"', "e_regex": '"fire res"', "regex": '"pack size"', "max_rolls": 321, "chaos_x": 1234}
FULL = {k: v for k, v in FULL.items() if k in m.DEFAULTS}
check(len(FULL) >= 18, f"the settings are known ({sorted(set(FULL))})")
FULL["whats_new_seen"] = "2026-12-20"
import json
json.dump(FULL, open(m.CONFIG_FILE, "w", encoding="utf-8"))
m.game_in_focus = m.game_open = lambda: True
THREADS, real_thread = [], threading.Thread


class Quick(real_thread):
    """Remembers what runs beside the window."""
    def __init__(self, *a, target=None, **k):
        THREADS.append(getattr(target, "__name__", str(target)))
        super().__init__(*a, target=target, **k)


m.threading.Thread = Quick
a = m.App()
check(READS == [] and WRITES == [], "starting doesn't look at the clipboard")
check("_phone_watch" not in THREADS and "_mouse_watch" not in THREADS, f"nobody can start or stop a run from outside ({THREADS})")
check(not [c for ms, c, a_ in AFTER if getattr(c, "__name__", "") == "_clip_watch"], "nothing watches the clipboard")

# ----- the pages
WANT = ["Home", "Map regex", "Alteration odds", "Horticrafting odds", "Essence odds", "Build crafter", "Damage check", "Craft planner", "Recombinator", "Map odds",
        "Map tracker", "Price check", "Profit finder", "Flip finder", "Search regex", "Stash sweep", "Is it safe?", "Settings"]
check(PAGES == WANT, f"the pages of the Safe version: {PAGES}")
check(all(p in m.NAV_PAGES and p in m.NAV_ICONS for p in WANT), "every page has its place and icon in the menu")
check([n for n, _d in a.home.TILES] == [n for n in ("Map regex", "Map odds", "Map tracker", "Alteration odds", "Horticrafting odds", "Essence odds", "Build crafter",
      "Damage check", "Craft planner", "Recombinator", "Price check", "Profit finder", "Flip finder", "Search regex", "Stash sweep", "Settings")], "a tile on Home for each of them")
check("Safe" in m.APP_NAME, "it says which version it is")
check("0 clicks" in a.trust.as_text() and "own risk" not in a.trust.as_text(), "Is it safe? says what this version is")

# ----- nothing sends input, whoever asks
tried = m.pyautogui.tried
for name, call in (("a click", lambda: m.pyautogui.click(5, 5)), ("a mouse move", lambda: m.pyautogui.moveTo(5, 5)), ("keys", lambda: m.press_keys("ctrl", "c")),
                   ("a copy", lambda: m.press_copy(True)), ("chat", lambda: m.send_chat("/hideout")), ("search", lambda: m.paste_search("x")),
                   ("a picture of the screen", lambda: m.pyautogui.screenshot()), ("the Alt trick", m.mask_alt), ("typing", lambda: m.pyautogui.write("x")),
                   ("a scroll", lambda: m.pyautogui.scroll(1)), ("a drag", lambda: m.pyautogui.dragTo(1, 1))):
    try:
        call()
        stopped = False
    except RuntimeError as e:
        stopped = "never clicks" in str(e)
    check(stopped, f"the Safe version refuses {name}")
check(len(m.pyautogui.position()) == 2 and len(m.pyautogui.size()) == 2, "it may know where the mouse is (pop-ups open next to it)")
tried.clear()
READS.clear(), WRITES.clear()

# every other way for a program to press keys, click or look at the screen: none in the source but the one tried above ("the Alt trick")
import ast
ROOT = os.path.join(HERE, "..")
RAW = re.compile(r"keybd_event|mouse_event|SendInput|SetCursorPos|PostMessage|SendMessage|Controller\(|ImageGrab\.grab\(|BitBlt|import (?:keyboard|mouse|pydirectinput)\b|SendKeys")
raw = []
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_exe
check(build_exe.FULL_ONLY == ("poe1_fast",) and "poe1_fast" not in sys.modules and not hasattr(m, "FM"), "Fast mode isn't even in the Safe version")
for f in ["chaos_map_ui.py"] + sorted(n for n in os.listdir(ROOT) if n.startswith("poe1_") and n.endswith(".py") and n[:-3] not in build_exe.FULL_ONLY):
    code = open(os.path.join(ROOT, f), encoding="utf-8").read()
    spots = [(n.lineno, n.end_lineno, n.name) for n in ast.walk(ast.parse(code)) if isinstance(n, ast.FunctionDef)]
    for i, line in enumerate(code.splitlines(), 1):
        if RAW.search(line) and "from pynput import keyboard " not in line and not line.lstrip().startswith("#"):
            raw.append(max((x for x in spots if x[0] <= i <= x[1]), default=(0, 0, f"{f}:{i}"))[2])
check(raw == ["mask_alt"], f"no other way to send input or read the screen ({raw})")

# ----- the keys: only the price check key does something, and it reads the clipboard once
ITEM = "Item Class: Map Fragments\nRarity: Normal\nLegion Thread\n--------\nStack Size: 31/100\n--------\nThreads Legion Encounters into an Area\n"


def polled():
    """What the window does with the messages of the other threads."""
    end = m.time.time() + 5
    while m.time.time() < end and any(t.name.startswith("work") or "(work)" in t.name for t in threading.enumerate()):
        m.time.sleep(0.02)
    out = []
    while not a.q.empty():
        out.append(a.q.get())
    return out


class Key:
    def __init__(self, name):
        self.name = name


m.hk_of_key = lambda key: key.name
prices = []
a.overlay.popup = lambda title, rows, *a_, **k: prices.append((title, rows))
a._currency_rates = lambda league: {"Divine Orb": 200.0}
a._bulk_price = lambda item, league: 5.5
a._league = lambda: "Standard"
CLIP[0], got = ITEM, []
for name in [f"f{i}" for i in range(1, 13)] + ["insert", "home", "end", "page up", "a", "]"]:
    a._on_key(Key(name))
    for msg in polled():
        if msg[0] == "xhk":
            a.xhk_fire(msg[1])
        elif msg[0] in ("hotkey_start", "hotkey_pause"):
            check(False, f"{name} is a key for runs")
        else:
            got.append(msg)
got += polled()
check([g[0] for g in got] == ["price_result"] and got[0][1].get("bulk") == (5.5, 31), f"the price check key prices the copied item ({got})")
check(len(READS) == 1 and WRITES == [], f"one look at the clipboard for one key press ({len(READS)}, {WRITES})")
check(not a.stop_event.is_set() and tried == [] and USED == [], f"no key did anything else ({tried}, {USED})")
a._price_result(got[0][1])
check(prices and prices[-1][0] == "Legion Thread", f"the price shows ({prices})")
CLIP[0] = "just a word"
a.price_check()
got = polled()
check("Ctrl+Alt+C" in got[0][1]["error"], f"no item on the clipboard: it says how to copy one ({got[0][1]})")
for name in ("regex", "device", "chat1"):
    a.xhk_fire(name)
polled()
check(tried == [] and USED == [], f"the other keys of the full version do nothing ({tried})")

# ----- the full version gets its settings back as they were
a.vars["trade_league"].set("Standard")
a._save_config(quiet=True)
saved = json.load(open(m.CONFIG_FILE, encoding="utf-8"))
lost = {k: (v, saved.get(k)) for k, v in FULL.items() if saved.get(k) != v}
check(not lost and saved["trade_league"] == "Standard", f"settings that Safe doesn't use stay as they are ({lost})")

# ----- what the pages of the full version start is refused before anything happens, and every button is tried once
READS.clear(), WRITES.clear()
m.messagebox.askyesno = lambda *a_, **k: True
m.messagebox.showinfo = m.messagebox.showwarning = m.messagebox.showerror = lambda *a_, **k: None
m.simpledialog.askstring = lambda *a_, **k: None
m.filedialog.asksaveasfilename = m.filedialog.askopenfilename = lambda *a_, **k: ""
m.webbrowser.open = lambda *a_, **k: None
a.destroy = lambda: None
THREADS.clear()
for what in ("start", "test_positions", "test_read"):
    for page in (a, a.craft, a.horti, a.essence):
        getattr(page, what)()
a.pick_position("Chaos orb", "chaos_x", "chaos_y")
a.stash.load_device()
check(not a.run_active and not a.any_busy() and THREADS == [], f"no run starts, no thread either ({THREADS})")
pressed = 0
for text, command in list(BUTTONS):
    before = len(READS)
    try:
        command()
        pressed += 1
    except (TypeError, IndexError, KeyError, AttributeError, ValueError, OSError, ZeroDivisionError):
        pass                                  # the pretend widgets have nothing selected or typed in
    check(len(READS) - before <= 1, f"{text!r} looks at the clipboard {len(READS) - before} times")
end_ = m.time.time() + 3
while m.time.time() < end_ and len(threading.enumerate()) > 6:
    m.time.sleep(0.05)
check(pressed > 150, f"the buttons were pressed ({pressed} of {len(BUTTONS)})")
check(tried == [] and USED == [], f"no button of any page asks for a click, a key or a picture of the screen ({sorted(set(tried))}, {USED})")
check(m.pyautogui.screenshot not in (None,) and not a.run_active, "nothing runs afterwards")

# ----- the odds: what only the roller of the full version can count has no say here
cond = a.map_conditions()
check((cond["mwp"], cond["mws"], cond["opre"], cond["osuf"]) == (0, 0, 0, 0), f"counts you can't see don't change the odds ({cond})")

# ----- does the copied item match? One look, and it says what is missing
HEAD = "Item Class: Rings\nRarity: {}\nHearty Ruby Ring\n--------\nItem Level: 84\n--------\n"
MODS = {"life": '{ Prefix Modifier "Virile" (Tier: 1) — Life }\n+100(100-114) to maximum Life\n', "mana": '{ Prefix Modifier "Zaffre" (Tier: 3) — Mana }\n+66(65-68) to maximum Mana\n',
        "fire": '{ Suffix Modifier "of Tzteosh" (Tier: 1) — Elemental, Fire, Resistance }\n+46(46-48)% to Fire Resistance\n',
        "str": '{ Suffix Modifier "of the Titan" (Tier: 1) — Attribute }\n+55(51-55) to Strength\n'}
ring = lambda *mods: HEAD.format("Rare") + "".join(MODS[x] for x in mods)
RING = ring("life")
CLIP[0] = RING
for page, rx, want in ((a.safe_craft, '"maximum life"', "matches"), (a.safe_craft, '"maximum life" "fire res"', "fire res"), (a.safe_horti, '"maximum life"', "matches"),
                       (a.safe_essence, '"!maximum life"', "maximum life"), (a.safe_craft, "", "regex")):
    READS.clear()
    a.vars[page.var].set(rx)
    said, _color = page.check_item()
    check(want in said and len(READS) <= 1, f"{page.var} {rx!r}: {said!r}")
# the same rule as the runs: every stat to avoid stays off, and "Need at least" counts only the wanted ones (numbers review 2026-12-23: an
# avoided stat that wasn't there counted as a hit, so an unfinished item "matched")
AVOID = '"maximum life" "fire res" "!strength"'
for mods, need, rx, good, words in (
        (("mana",), 1, AVOID, False, ("Missing: maximum life, fire res",)), (("life", "fire", "str"), 2, AVOID, False, ("avoid", "strength")),
        (("life", "str"), 1, AVOID, False, ("avoid", "strength")), (("life",), 1, AVOID, True, ("Not on it: fire res",)), (("life", "fire"), 0, AVOID, True, ()),
        (("life",), 0, AVOID, False, ("Missing: fire res",)), (("life", "fire"), 9, AVOID, True, ()), (("mana",), 1, '"!strength"', True, ()),
        (("str",), 1, '"!strength"', False, ("avoid",)), (("life",), 0, '""', False, ())):
    CLIP[0] = ring(*mods)
    for page in (a.safe_horti, a.safe_essence):
        a.vars[page.var].set(rx)
        a.vars[page.need].set(need)
        said, color = page.check_item()
        check((color == m.GREEN) == good and ("it matches" in said) == good and all(w_ in said for w_ in words), f"{page.var} {rx} on {mods}, need {need}: {said!r}")
# a plain Ctrl+C copy has no modifier names in it, and the terms are often names: no verdict
a.vars["c_regex"].set('"iri|rot"')
CLIP[0] = ring("life")
check("it matches" in a.safe_craft.check_item()[0], "a name from Ctrl+Alt+C is found")
for rx in ('"iri|rot"', '"!iri|rot"'):
    a.vars["c_regex"].set(rx)
    CLIP[0] = HEAD.format("Rare") + "+100 to maximum Life\n"
    said, color = a.safe_craft.check_item()
    check("Ctrl+Alt+C" in said and color == m.ORANGE, f"a plain copy: it asks for the other one ({rx}: {said!r})")
CLIP[0] = HEAD.format("Rare") + "Unidentified\n"
said, color = a.safe_craft.check_item()
check("Identify it" in said and color == m.ORANGE, f"an unidentified item has no names to copy either ({said!r})")
CLIP[0] = HEAD.format("Normal")
check("no match" in (a.vars["c_regex"].set('"iri|rot"'), a.safe_craft.check_item())[1][0], "a normal item has no modifiers, however it is copied")
CLIP[0] = "no item"
a.vars["c_regex"].set('"maximum life"')
check("Ctrl+Alt+C" in a.safe_craft.check_item()[0], "nothing copied: it says how")

# ----- Map odds: Safe saves no maps, so the tier that comes with real ones can be picked on the page itself
check(m.few_maps("T16", 0).count("T16 Originator") == 1 and "this page" in m.few_maps("T16", 0), f"too few maps: it says what to pick ({m.few_maps('T16', 0)})")
own_ = [{"t": "orig", "st": {"Pack Size": i}} for i in range(100)]
load_real, m.samples_load = m.samples_load, lambda: own_
check(f"{len(m.baseline_rows()):,} real ones come" in m.few_maps("T16", 0), f"maps of your own aren't counted as built in ({m.few_maps('T16', 0)})")
m.samples_load = load_real
asked = []
a.dashboard.refresh_whatif, whatif_real = lambda: asked.append(a.vars["m_odds_tier"].get()), a.dashboard.refresh_whatif
a.vars["m_odds_tier"].set(m.ODDS_ORIG)
a.dashboard.tier_picked()
a.dashboard.refresh_whatif = whatif_real
check(asked == [m.ODDS_ORIG] and a.map_conditions()["tier"] == m.ODDS_ORIG, f"picking a tier there counts again ({asked})")

# ----- a regex for the game: one that the item regex editor made up to 1.5.0 has (?m) in it, with which the game's search finds nothing
OLD_RX, NEW_RX = '"(?m)^hellion\'s$" "life"', '"^hellion\'s$" "life"'
for name, copy in (("Alteration odds", a.safe_craft._copy), ("Search regex", a.library._copy), ("Map regex", a._copy_regex)):
    copied, rx_real, lib_real, a.lib_regex = [], a.vars["c_regex"].get(), getattr(a, "lib_regex", ""), OLD_RX
    a.vars["c_regex"].set(OLD_RX)
    typed_real, a.regex_text.typed = a.regex_text.typed, OLD_RX
    add_real, a.clipboard_append = a.clipboard_append, copied.append
    copy()
    a.clipboard_append, a.regex_text.typed, a.lib_regex = add_real, typed_real, lib_real
    a.vars["c_regex"].set(rx_real)
    check(copied == [NEW_RX], f"{name}: copied for the game: {copied}")

# ----- the loot filter: the full version puts the copy into the game's folder. This one asks where to save it and puts nothing there by itself: Grinding Gear
# Games is against programs that touch the game's files (owner, 2026-12-25)
import tempfile
game_, other_, pl, said_, asked_, to_ = tempfile.mkdtemp(), tempfile.mkdtemp(), a.planner, {}, [], [""]
sv_folder, m.FL.filter_folder = m.FL.filter_folder, lambda: game_
open(os.path.join(game_, "Mine.filter"), "w").write("Hide\n")
pl.fl_note.config = lambda **k: said_.update(k)
m.filedialog.asksaveasfilename = lambda **k: asked_.append(k) or to_[0]
check(any(t_ == "Save filter..." for t_, _c in BUTTONS) and not any(t_ == "Write filter" for t_, _c in BUTTONS), "its button says that it saves a file")
pl.fl_var.set(""), pl.write_filter()
check(not asked_ and said_["foreground"] == m.RED, "none picked yet: it says so, and asks nothing")
pl.cls_var.set("Rings"), pl._class_changed(), pl.base_cb.choose("Opal Ring"), pl._base_picked(), a.vars["pl_ilvl"].set(83)
said_.clear(), pl.fl_var.set("Mine"), pl.write_filter()
check(len(asked_) == 1 and asked_[0]["initialfile"] == "Mine + RollsOfExile1.filter" and "initialdir" not in asked_[0] and os.listdir(game_) == ["Mine.filter"] and not said_,
      f"it asks where, and saves nothing when he cancels ({asked_}, {os.listdir(game_)}, {said_})")
to_[0] = os.path.join(other_, "Mine + RollsOfExile1.filter")
pl.write_filter()
made_ = open(to_[0], encoding="utf-8").read()
check('"Opal Ring"' in made_ and "ItemLevel >= 83" in made_ and made_.endswith("Hide\n") and os.listdir(game_) == ["Mine.filter"], f"saved where he says, and nothing in the game's folder ({os.listdir(game_)})")
check(said_["foreground"] == m.GREEN and "My Games" in said_["text"] and "Item Filter" in said_["text"], f"... and it says where the game looks for it ({said_})")
to_[0] = os.path.join(game_, "Craft.filter")
pl.write_filter()
check(sorted(os.listdir(game_)) == ["Craft.filter", "Mine.filter"] and "My Games" not in said_["text"] and '"Craft"' in said_["text"], f"the game's folder, when he picks it himself ({said_})")
to_[0] = os.path.join(game_, "Mine.filter")
pl.write_filter()
check(said_["foreground"] == m.RED and open(to_[0]).read() == "Hide\n", f"his own filter is never written over, not even when he picks it ({said_})")
m.FL.filter_folder, to_[0] = lambda: None, os.path.join(other_, "alone.filter")
pl.fl_var.set(pl.NO_FILTER), pl.write_filter()
check(open(to_[0], encoding="utf-8").read().startswith(m.FL.MARK) and said_["foreground"] == m.GREEN, "a PC without the game's folder: only his base")
m.FL.filter_folder = sv_folder
m.filedialog.asksaveasfilename = lambda *a_, **k: ""

# ----- updates: only its own file
import io
for names, want in ((("MapChaosRoller.exe", "RollsOfExile1.exe", "RollsOfExile1.exe.sha256"), None),
                    (("MapChaosRoller.exe", "RollsOfExile1.exe", "RollsOfExile1-Safe.exe", "RollsOfExile1-Safe.exe.sha256"), "RollsOfExile1-Safe.exe")):
    data = json.dumps({"tag_name": "v9.9.9", "assets": [{"name": n, "browser_download_url": "url/" + n} for n in names]}).encode()
    m._http_get = lambda url, timeout=10: io.BytesIO(data)
    got = m.fetch_latest_release()
    check((got and got["exe_url"]) == (want and "url/" + want), f"the Safe version never turns into the full one ({names}: {got})")
check(m.APP_NAME == "Rolls of Exile 1 Safe", m.APP_NAME)
news = " ".join(x for _t, items in m.WHATS_NEW for x in items)
check("clipboard" in news and "never clicks" in news and not re.search(r"\bF9\b|Start asks|factory|holds Shift", news), "What's new is about this version")
check(m.APP_VERSION in m.WHATS_NEW[0][0], f"What's new starts with this version ({m.WHATS_NEW[0][0]!r})")
full_seen = a.whats_new_seen
a.show_whats_new()
check(a.whats_new_seen == m.WHATS_NEW_ID and json.load(open(m.CONFIG_FILE, encoding="utf-8")).get("whats_new_seen") == "2026-12-20", "seen here, the full version still shows its own")
run_words = [c["text"] for c in m.HORTI_CRAFTS if "Start" in (c["note"] or "")]
check(not run_words, f"the station crafts' notes don't speak of a run in Safe: {run_words[:2]}")
print(f"{ok} checks passed")
os._exit(0)
