# The whole program starts, every page is built, and the ways to stop it work. Stubbed window, game and internet:
# nothing is clicked. Run: python tests/smoke_app.py
import json
import os
import re
import tempfile
import urllib.request

from PIL import Image, ImageDraw
# the stand-ins for tkinter and the game come from test_recomb.py; the widgets below act a bit more like real ones
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_recomb.py"), encoding="utf-8").read()
     .split("import chaos_map_ui as m")[0])


Var.trace_add = lambda self, mode, call: self.__dict__.setdefault("listeners", []).append(call)      # a test calls them itself


ANSWERS = {"winfo_screenwidth": 1920, "winfo_screenheight": 1080, "winfo_width": 1000, "winfo_height": 900,
           "winfo_reqwidth": 400, "winfo_reqheight": 300, "winfo_rootx": 0, "winfo_rooty": 0, "winfo_exists": 1,
           "winfo_ismapped": 1, "winfo_children": (), "grid_slaves": (), "pack_slaves": (), "winfo_fpixels": 96.0,
           "winfo_id": 1, "get_children": (), "winfo_viewable": 0,
           "selection": (), "curselection": (), "cget": "", "bbox": (0, 0, 100, 20), "after": "after#1",
           "after_idle": "after#1", "geometry": "1020x940+0+0", "state": "normal", "index": 0, "size": 0,
           "yview": (0.0, 1.0), "xview": (0.0, 1.0), "tabs": (), "measure": 60, "bindtags": ()}
METHODS = set("""after_cancel attributes bind bind_all bind_class unbind unbind_all unbind_class columnconfigure
    grid_columnconfigure rowconfigure grid_rowconfigure config configure pack pack_forget pack_propagate grid
    grid_remove grid_forget grid_propagate place place_forget title protocol option_add update update_idletasks
    destroy withdraw deiconify lift lower focus focus_set focus_force focus_get grab_set grab_release resizable
    minsize maxsize transient overrideredirect iconbitmap iconphoto clipboard_clear clipboard_append event_generate
    set get insert delete add add_command add_separator add_cascade post tk_popup theme_use layout map lookup
    yview_moveto yview_scroll xview_moveto xview_scroll itemconfig itemconfigure itemcget coords create_line
    create_rectangle create_text create_window create_oval create_polygon create_arc create_image create_round
    delete move tag_configure tag_config tag_add tag_remove tag_bind tag_raise tag_lower see heading column item
    selection_set selection_remove selection_clear select forget tab wait_window invoke instate detach reattach
    exists identify_row identify_column activate nearest mark_set edit_modified edit_reset start stop step
    scan_mark scan_dragto mainloop quit bell winfo_containing winfo_pointerx winfo_pointery""".split())


class W:
    """A widget that accepts what a real one accepts. Anything else is an AttributeError, as in the real program."""
    def __init__(self, *a, **k):
        pass

    def winfo_toplevel(self):
        return self

    def __setitem__(self, key, value):
        pass

    def __getitem__(self, key):
        return ""


for name in METHODS | set(ANSWERS):
    setattr(W, name, lambda self, *a, _answer=ANSWERS.get(name), **k: _answer)
for module in (tk, ttk, sys.modules["tkinter.font"]):
    for name in dir(module):
        if isinstance(getattr(module, name), type) and name not in ("TclError",) and not name.endswith("Var"):
            setattr(module, name, W)
kb.Listener = type("Listener", (), {"__init__": lambda s, **k: None, "start": lambda s: None, "stop": lambda s: None})


class Text(W):
    """Keeps what is typed into it, so the program can read its own boxes back."""
    def __init__(self, *a, **k):
        super().__init__()
        self.typed = ""

    def insert(self, where, text="", *tags):
        self.typed += str(text)

    def delete(self, *a):
        self.typed = ""

    def get(self, *a):
        return self.typed


class Box(W):
    """An entry, spinbox or dropdown: shows its variable."""
    def __init__(self, *a, textvariable=None, **k):
        super().__init__()
        self.var = textvariable or Var()

    def get(self):
        return str(self.var.get())

    def set(self, value):
        self.var.set(value)


ttk.Menubutton = W
tk.Text = Text
ttk.Entry = ttk.Spinbox = ttk.Combobox = tk.Entry = Box
clicks = []
pg.click = lambda *a, **k: clicks.append(a)
pg.moveTo = lambda *a, **k: None
pg.position = lambda: (5, 5)


def offline(*a, **k):
    raise OSError("no internet in tests")


urllib.request.urlopen = offline
import time
import chaos_map_ui as m
SHIPPED = m.Slot.AGAIN                        # what players get: smoke_fast.py runs with it, on a pretend clock
m.Slot.AGAIN = 0.021                          # the waits for a late answer are real ones here
# the program's own clock runs 40 times as fast in this file: nearly all of its time is waiting for the pretend game
FAST, clock0 = 40, time.time()
m.time = types.SimpleNamespace(**{k: getattr(time, k) for k in dir(time) if not k.startswith("__")})
m.time.time = lambda: clock0 + (time.time() - clock0) * FAST
m.time.sleep = lambda secs: time.sleep(secs / FAST)
# the pretend game is the window in front, also on a Windows PC without the game (the release build: every run waited for it forever)
m.game_in_focus = m.game_open = lambda: True

home = tempfile.mkdtemp(prefix="poeroller-")          # never the real settings, logs or samples
for name in [n for n in dir(m) if n.endswith(("_FILE", "_CACHE", "_DIR")) and isinstance(getattr(m, n), str)]:
    setattr(m, name, os.path.join(home, os.path.basename(getattr(m, name))))
a = m.App()
print("started", m.APP_VERSION)

ok = 0


def check(good, what):
    global ok
    if not good:
        raise SystemExit(f"FAIL {what}")
    ok += 1


# every page exists, and the settings survive being saved
for page in ("craft", "horti", "essence", "planner", "recomb", "dashboard", "settings"):
    check(hasattr(a, page), f"page {page} was built")
a.vars["max_rolls"].set(321)
a._save_config(quiet=True)
check(json.load(open(m.CONFIG_FILE, encoding="utf-8"))["max_rolls"] == 321, "settings are saved")
check(m.CONFIG_FILE.startswith(home), "the test never writes to the real settings")

# what counts as a match: every quoted term, | is or, a leading ! means "must not"
ITEM = "Item Class: Maps\nRarity: Rare\nDread Instigation\nCrypt Map\n--------\n{}\n"
for regex, line, want in (('"pack size"', "12% increased Pack Size", True), ('"!reflect"', "Monsters reflect damage", False),
                          ('"pack size" "!reflect"', "12% increased Pack Size\nMonsters reflect damage", False),
                          ('"rarity|quantity"', "9% increased Quantity of Items", True)):
    terms, _raw = m.parse_terms(regex)
    check(all(t.search(ITEM.format(line)) for t in terms) == want, f"{regex} on {line!r}")


# a run on a pretend map: each Chaos Orb gives the next line. The mouse position matters, as in the game: a
# right-click on an empty orb cell holds nothing, and a left-click on the item with nothing held picks the item up.
# With Shift down the orb stays on the cursor, letting go of Shift drops it, a click with an empty hand does nothing, and
# a right-click on the stack drops it too (all tried in PoE1 3.30.0f, 2026-12-22).
ORB, MAP = (10, 10), (50, 50)
keys_down, events, hotkeys_sent = set(), [], []
GAME, HOLD = [None], [False]          # HOLD: runs keep the orb in hand (Shift), see "the orb stays in hand"


def currency(name, n):
    return f"Item Class: Stackable Currency\nRarity: Currency\n{name}\n--------\nStack Size: {n}/20\n"


class Game:
    def __init__(self, *lines, stack=999, name="Chaos Orb", text=None, item=None, orb=None):
        self.lines, self.at, self.held, self.orbs, self.on_click = lines, 0, False, 0, None
        self.stack, self.name, self.mouse, self.lifted = stack, name, (0, 0), False
        self.item_at, self.orb_at, self.item = item or MAP, orb or ORB, text

    def near(self, p):
        return abs(self.mouse[0] - p[0]) <= 4 and abs(self.mouse[1] - p[1]) <= 4

    def click(self, *args, button="left", **k):
        if self.on_click:
            self.on_click()
        events.append((button, frozenset(keys_down)))
        shift = "shift" in keys_down
        if button == "right":
            self.held = self.near(self.orb_at) and self.stack > 0 and not shift
        elif self.near(self.item_at):
            if self.held:
                self.held, self.orbs, self.stack = shift and self.stack > 1, self.orbs + 1, self.stack - 1
                self.at = min(self.at + 1, len(self.lines) - 1)
            elif not shift:
                self.lifted = True                       # nothing held: the click picks the item up

    def copy(self):
        if self.near(self.orb_at):
            if self.stack > 0:
                clip["text"] = currency(self.name, self.stack)
        elif self.near(self.item_at) and not self.lifted:
            clip["text"] = (self.item or ITEM).format(self.lines[self.at])
        # an empty spot: the game copies nothing


def key_down(k):
    keys_down.add(k)
    if k == "c" and "ctrl" in keys_down and GAME[0]:
        GAME[0].copy()


def key_up(k):
    if pg.FAILSAFE and GAME[0] and GAME[0].mouse == (0, 0):       # as the real pyautogui: no key goes up from the corner
        raise pg.FailSafeException("corner")
    keys_down.discard(k)
    if k == "shift" and GAME[0]:
        GAME[0].held = False


pg.keyDown, pg.keyUp = key_down, key_up
pg.hotkey = lambda *keys: hotkeys_sent.append(keys)
pg.moveTo = lambda x=None, y=None, *a, **k: GAME[0] and setattr(GAME[0], "mouse", (x, y))
pg.press = lambda *a, **k: None
pg.FailSafeException = type("FailSafeException", (Exception,), {})   # as in the real pyautogui
clip = {"text": ""}
pc.copy = lambda t: clip.update(text=t)
pc.paste = lambda: clip["text"]


def drain(kind="done"):
    """The run's messages of one kind, oldest first."""
    out = []
    while True:
        try:
            msg = a.q.get_nowait()
        except Exception:
            return out
        if msg[0] == kind or (len(msg) > 1 and msg[1] == kind):
            out.append(msg)


def roll(game, terms='"pack size"', **more):
    GAME[0] = game
    m._real_click = game.click
    a.stop_event.clear()
    a.vars["focus_guard"].set(False)
    drain()
    cfg = {"hold": HOLD[0], "chaos": ORB, "map": MAP, "max_rolls": 20, "stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0,
           "mode": "single", "inv1": (0, 0), "inv2": (110, 40), "cols": 12, "rows": 5, "per_map": 20, "slots": set(),
           "debug": False, "pre": "Any", "suf": "Any", "wp": "Off", "ws": "Off", "wmode": "Either", "wpieces": []}
    a._run(m.parse_terms(terms)[0], dict(cfg, **more))
    return game.orbs


HIT = "12% increased Pack Size"
check(roll(Game("bad 1", "bad 2", "bad 3", HIT, "ruined")) == 3, "stops on the map that matches, not one orb later")
check(roll(Game(HIT, "ruined")) == 0, "a map that already matches costs nothing")
check(roll(Game(*[f"bad {i}" for i in range(30)]), max_rolls=5) == 5, "the orb limit is kept")
# prefixes and suffixes are counted, but no copy names them: a map that fits the regex can be the finished one. It was rolled over, up to the limit (found 2026-12-25)
for more_ in ({}, {"mode": "inventory", "inv1": MAP, "inv2": (MAP[0] + 110, MAP[1] + 40), "slots": {(0, 0)}}):
    drain()
    g = Game("bad 1", "bad 2", HIT, "ruined")
    n_ = roll(g, pre="1", **more_)
    end_ = str(drain("done")[-1:])
    check(n_ == 2 and "can't be counted" in end_ and "No orb" not in end_, f"a map that may be finished gets no more orbs ({n_}, {end_!r})")

# gear left in a selected slot is not a map: no orb is spent on it (live 2026-12-21: a rare jewel in the first slot
# would have been rerolled). Logbooks and heist contracts are rolled like maps, so they stay allowed
RARE_ = "Item Class: {}\nRarity: Rare\nX\nY\n--------\n{{}}\n"
for cls_, spent in (("Jewels", 0), ("Rings", 0), ("Body Armours", 0), ("Utility Flasks", 0), ("Expedition Logbooks", 5), ("Contracts", 5)):
    check(roll(Game(*[f"bad {i}" for i in range(30)], text=RARE_.format(cls_)), max_rolls=5) == spent, f"Map chaos on {cls_}")

# the stop key ends the run at once
a.hk_capture = None
g = Game(*[f"bad {i}" for i in range(30)])
g.on_click = lambda: g.orbs >= 2 and a._on_key(type("Key", (), {"name": a.hk["stop"], "char": None})())
check(roll(g) <= 3, "the stop key stops the run")
check(a.stop_event.is_set(), "the stop key was seen")

# dry run: nothing reaches the game, and it ends by itself
a.vars["dry_run"].set(True)
a.dry_begin()
g = Game(*[f"bad {i}" for i in range(30)])
check(roll(g) == 0 and not g.held and m.DRY["clicks"] > 0, "a dry run never clicks")
m.DRY["on"] = False
a.vars["dry_run"].set(False)
NEVER = [f"bad {i}" for i in range(40)]


def done_text():
    d = drain()
    return str(d[-1][1] if d[-1][0] == "done" else d[-1][2]) if d else ""


# ---- every orb stack is read before its orb is clicked (from the PoE2 app, seen in the game 2026-12-21) ----
g = Game(*NEVER, stack=2)
n = roll(g)
msg = done_text()
check(n == 2 and not g.lifted, f"map: out of Chaos Orbs after 2, the map stays in its slot ({n} used, lifted={g.lifted})")
check("still in place" in msg, f"map: the run says the map is still in place ({msg!r})")
events.clear()
g = Game(*NEVER, stack=0)
roll(g)
msg = done_text()
check(not events and not g.lifted, "map: no Chaos Orb at the start, so nothing is clicked")
check("Nothing was clicked" in msg, f"map: ... and the run says so ({msg!r})")
events.clear()
g = Game(*NEVER, stack=5, name="Orb of Transmutation")
roll(g)
msg = done_text()
check(not events and not g.lifted and "Orb of Transmutation" in msg, f"map: the wrong orb, nothing is clicked ({msg!r})")
g = Game(*NEVER, stack=3, name="Fine Delirium Orb")
check(roll(g) == 3 and not g.lifted, "map: Delirium Orbs reroll rare maps too, so they are accepted")
# a key the game still thinks is down is let go before every orb click (else a click is an Alt- or Ctrl-click)
events.clear()
keys_down.add("alt")
roll(Game(*NEVER, stack=4))
check(events and all(not k for b, k in events if b == "right"), "Ctrl, Alt and Shift are let go before each orb click")
# copying holds the keys one by one; pyautogui.hotkey sends them in one instant and the game can miss one going up
hotkeys_sent.clear()
roll(Game(*NEVER, stack=4))
check(not hotkeys_sent, f"map: no copy keys sent all at once ({hotkeys_sent[:2]})")

# a dry run checks the orb position too, and adds nothing to the history or the map samples
a.vars["dry_run"].set(True)
a.dry_begin()
events.clear()
g = Game(*NEVER, stack=0)
roll(g)
check(not events and "Nothing was clicked" in done_text(), "dry run: the orb position is checked too")
a.dry_begin()
g = Game(*NEVER, stack=5)
roll(g)
a.q.put(("done", "Stopped by user.", m.MUTED))
a._poll()
hist = m.history_load()
check(not any(h.get("mode") == "map" and (h.get("counts") or {}).get("chaos") for h in hist),
      f"dry run: no Chaos Orbs written to the history ({[h.get('counts') for h in hist][-2:]})")
check(not os.path.exists(m.SAMPLES_FILE) or not open(m.SAMPLES_FILE, encoding="utf-8").read().strip(),
      "dry run: nothing added to the map samples")
m.DRY["on"] = False
a.vars["dry_run"].set(False)

# Essence / Orb spam: same checks
RARE = ITEM


def ess_run(game, **more):
    GAME[0] = game
    m._real_click = game.click
    a.stop_event.clear()
    a.pause_event.clear()
    drain()
    cfg = {"hold": HOLD[0], "ess": ORB, "scour": (30, 30), "item": MAP, "max": 20, "stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0,
           "adv": False, "focus": False, "regex": '"pack size"', "settle": 0, "mode": "direct", "chaos": True,
           "fx_on": False, "budget": None}
    cfg.update(more)
    a.essence._run(m.parse_terms(cfg["regex"])[0], cfg)
    return game.orbs


g = Game(*NEVER, stack=2)
n = ess_run(g)
msg = done_text()
check(n == 2 and not g.lifted and "still in place" in msg, f"orb spam: runs out after 2, item stays ({n}, {msg!r})")
events.clear()
g = Game(*NEVER, stack=0)
ess_run(g)
check(not events and not g.lifted and "Nothing was clicked" in done_text(), "orb spam: no orb, nothing is clicked")
hotkeys_sent.clear()
ess_run(Game(*NEVER, stack=3, name="Deafening Essence of Greed"), chaos=False, mode="auto")
check(not hotkeys_sent, f"essence auto mode reads the essence with held keys ({hotkeys_sent[:2]})")

# Screaming, Shrieking and Deafening essences reforge a Rare (poedb 3.30 game text), so Auto mode never Scours for
# them; Whispering to Wailing only work on Normal items
def ess_log(name):
    GAME[0] = Game(*NEVER, stack=2, name=name)
    m._real_click = GAME[0].click
    a.stop_event.clear()
    a.pause_event.clear()
    a.q.queue.clear() if hasattr(a.q, "queue") else None
    cfg = {"ess": ORB, "scour": (30, 30), "item": MAP, "max": 20, "stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0,
           "adv": False, "focus": False, "regex": '"pack size"', "settle": 0, "mode": "auto", "chaos": False,
           "fx_on": False, "budget": None}
    a.essence._run(m.parse_terms(cfg["regex"])[0], cfg)
    return " ".join(str(x) for x in drain("log"))
for nm in ("Screaming Essence of Greed", "Shrieking Essence of Zeal", "Essence of Hysteria"):
    check("no Scouring" in ess_log(nm), f"{nm}: rerolls the Rare directly")
check("Scouring between tries" in ess_log("Wailing Essence of Greed"), "Wailing essence: Scoured back to Normal")
check(m.essence_reforges_rare("Shrieking Essence of Woe") and not m.essence_reforges_rare("Weeping Essence of Woe"),
      "essence tiers that reforge a Rare")

# essence money checks (numbers review 2026-12-21): the budget stops on time, a Magic item is Scoured even for an
# essence that reforges Rares, and Orb spam counts orbs as orbs (only Chaos Orbs have a known price: 1 chaos)
for k_, v_ in (("c_price_mode", "each"), ("e_price_unit", "chaos"), ("e_price_ess", "2"), ("c_price_scour", "0.5")):
    a.vars[k_].set(v_)


def ess_go(name="Shrieking Essence of Greed", text=None, stack=50, **more):
    g = Game(*NEVER, stack=stack, name=name, text=text)
    GAME[0] = g
    m._real_click = g.click
    a.stop_event.clear()
    a.pause_event.clear()
    while not a.q.empty():
        a.q.get_nowait()
    cfg = {"ess": ORB, "scour": (30, 30), "item": MAP, "max": 20, "stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0,
           "adv": False, "focus": False, "regex": '"pack size"', "settle": 0, "mode": "auto", "chaos": False,
           "fx_on": False, "budget": None}
    cfg.update(more)
    a.essence._run(m.parse_terms(cfg["regex"])[0], cfg)
    msgs = []
    while not a.q.empty():
        msgs.append(a.q.get_nowait())
    return g, " | ".join(" ".join(str(x) for x in mm) for mm in msgs)


g, txt = ess_go(budget=8.0)
check(g.orbs == 4 and "Budget reached" in txt, f"essence budget 8 chaos at 2 each: 4 essences, not 5 ({g.orbs})")
g, txt = ess_go(text="Item Class: Boots\nRarity: Magic\nBoots\n--------\n{}\n", mode="direct")
check(g.orbs == 0 and "Orb of Scouring" in txt, "a Magic item is Scoured before a Rare-reforging essence")
g, txt = ess_go(name="Eldritch Exalted Orb", chaos=True, max=8)
check(g.orbs == 8 and "8 Eldritch Exalted Orbs" in txt and "no price for Eldritch Exalted Orbs" in txt
      and "Essence" not in txt.split("Session:")[-1].split("|")[0], f"orb spam: counted as orbs, price unknown ({txt[-300:]})")
check("Matched after" not in txt and "Chaos Orb" not in txt.replace("Chaos Orbs need", ""),
      f"orb spam with another orb never says Chaos Orb ({txt[-300:]})")
# a budget can't count an orb with no price, so the run stops before using one (it used to run on to Max)
g, txt = ess_go(name="Eldritch Exalted Orb", chaos=True, budget=5.0, max=8)
check(g.orbs == 0 and "can't count Eldritch Exalted Orbs" in txt, f"orb spam: no price, budget on: nothing used ({g.orbs}, {txt[-300:]})")
a.vars["budget_val"].set("10")
a.vars["budget_unit"].set("chaos") if "budget_unit" in a.vars else None
check(a.budget_start(lambda *x: None, [("essences", None)]) is False, "a budget with an unpriced essence is refused")
check(a.budget_start(lambda *x: None, [("essences", 2.0)]) == 10.0, "a budget with every price known runs")
a.vars["budget_val"].set("")
check(a.budget_start(lambda *x: None, [("essences", None)]) is None, "no budget: nothing to refuse")
g, txt = ess_go(name="Chaos Orb", chaos=True, budget=5.0, max=20)
check(g.orbs == 5 and "5 Chaos Orbs" in txt and "Cost: 5.0 chaos" in txt, f"Chaos Orb spam: 1 chaos each, budget 5 ({g.orbs})")
# reading the orb's name before the first orb (budget on) is not a use: 2 orbs in the stack, 2 used
g, txt = ess_go(name="Chaos Orb", chaos=True, budget=50.0, max=20, stack=2)
check(g.orbs == 2 and "after 2 use" in txt, f"orb spam: the name read isn't counted as a use ({g.orbs}, {txt[-200:]})")
# an essence that needs Scouring each try can't run on a budget with no Scouring price (it would count scours as 0)
a.vars["c_price_scour"].set("")
g, txt = ess_go(name="Wailing Essence of Greed", budget=8.0)
check(g.orbs == 0 and "can't count Orbs of Scouring" in txt, f"essence + scours, no Scouring price: nothing used ({g.orbs}, {txt[-200:]})")
a.vars["c_price_scour"].set("0.5")
check(m.run_cost(a.vars, "essence", {"orb": 2}, {"orb_name": "Orb of Annulment"})[1] == ["Orbs of Annulment"],
      "an unpriced orb is named in the plural the right way")
# a budget in divines with no Divine price can't be counted either: refused, not ignored
a.vars["budget_val"].set("10")
a.vars["budget_unit"].set("div")
for k_ in [k for k in a.vars if k.startswith("c_price_div")]:
    a.vars[k_].set("")
check(a.budget_start(lambda *x: None, []) is False, "a budget in divines with no Divine price is refused")
a.vars["budget_unit"].set("chaos")
a.vars["budget_val"].set("")
# the Alteration run asks for prices only of the orbs it will click
check([n for n, _p in m.craft_budget_main(a.vars, "alt", False, False)] == ["Orbs of Alteration"],
      "alterations only: the budget needs only their price")
check([n for n, _p in m.craft_budget_main(a.vars, "augment", True, False)] == ["Orbs of Alteration", "Orbs of Augmentation"],
      "alt + aug: both prices")
check("Orbs of Annulment" not in [n for n, _p in m.craft_budget_main(a.vars, "annul", False, False)],
      "Annulment orbs have no price box: never asked for")
# Horticrafting: a fix-up that ends right after an orb is followed by a budget check before the next craft, and an
# item the fix-up couldn't read is never crafted on
class HortiGame(Game):
    def __init__(self, *lines, btn=(80, 80), **k):
        super().__init__(*lines, **k)
        self.btn, self.crafts = btn, 0

    def click(self, *args, button="left", **k):
        if button == "left" and self.near(self.btn):
            self.crafts += 1
            self.at = min(self.at + 1, len(self.lines) - 1)
            return
        super().click(*args, button=button, **k)


def horti_go(game, fixup=None, **more):
    GAME[0] = game
    m._real_click = game.click
    a.stop_event.clear()
    a.pause_event.clear()
    while not a.q.empty():
        a.q.get_nowait()
    cfg = {"item": MAP, "btn": game.btn, "max": 10, "stall": 3, "delay": 0.0, "countdown": 0, "adv": False,
           "focus": False, "regex": '"pack size"', "settle": 0, "cost": {"W": 100}, "fx_on": fixup is not None,
           "fx_ann_pos": [(1, 1)], "fx_exa_pos": [(3, 3)], "fx_keep": 0, "fx_pre": 0, "fx_suf": 0, "fx_ann": 5,
           "fx_exa": 5, "fx_miss": 1, "fx_annx": False, "budget": None}
    cfg.update(more)
    real = m.run_fixup
    if fixup:
        m.run_fixup = fixup
    try:
        a.horti._run(m.parse_terms(cfg["regex"])[0], cfg)
    finally:
        m.run_fixup = real
    msgs = []
    while not a.q.empty():
        msgs.append(a.q.get_nowait())
    return game, " | ".join(" ".join(str(x) for x in mm) for mm in msgs)


def one_exalt(result):
    def fx_(app, cfg, text, pos_t, matches, read, use_orb, log, paused, live=None, enough=None):
        live["exalt"] = 1
        return result, text, 0, 1
    return fx_


for k_, v_ in (("h_price_unit", "chaos"), ("h_price_W", "10"), ("c_price_exalt", "10")):
    a.vars[k_].set(v_)
hg, txt = horti_go(HortiGame(*NEVER, item=MAP), one_exalt("unfixable"), budget=10.0)
check(hg.crafts == 0 and "Budget reached" in txt, f"horti: the fix-up's exalt reaches the budget, no craft after it ({hg.crafts}, {txt[-200:]})")
# a swap of a stack costs its price for each one in it ("Cost is proportional to stack size", poedb and the PoE wiki): the app counted it once, so with nine essences
# and 3,000 lifeforce it said enough for 100 swaps instead of 11 (numbers review 2026-12-25)
ESS_ = "Item Class: Stackable Currency\nRarity: Currency\n{}\n"
stacks_ = lambda *x: [f"Deafening Essence of {n_}\n--------\nStack Size: {k_}/5,000" for n_, k_ in x]
class DeadButton(HortiGame):
    """The craft button does nothing at some clicks (or "all"). A swap always gives another kind, so a stack that is still the same took no lifeforce."""
    def __init__(self, *lines, dead=(), **k):
        super().__init__(*lines, **k)
        self.dead, self.clicks = dead, 0

    def click(self, *args, button="left", **k):
        if button == "left" and self.near(self.btn):
            self.clicks += 1
            if self.dead == "all" or self.clicks in self.dead:
                return
        super().click(*args, button=button, **k)


def stack_run(*x, dead=(), **more):
    n_hist = len(m.history_load())
    g_, t_ = horti_go(DeadButton(*stacks_(*x), text=ESS_, dead=dead), regex='"essence of wrath"', craft="Change a stack of Essences into a different type of the same tier", cost={"P": 30}, **dict(dict(each=True, have={}), **more))
    return g_.crafts, m.history_load()[n_hist:][-1]["life"], t_
n_, life_, txt = stack_run(("Greed", 9), ("Hatred", 9), ("Wrath", 9))
check((n_, life_) == (2, {"P": 540}) and "Lifeforce used: 540 Primal" in txt, f"two swaps of nine essences: 540 lifeforce ({n_}, {life_}, {txt[-300:]})")
n_, life_, txt = stack_run(("Greed", 9), ("Hatred", 5), ("Wrath", 5))
check((n_, life_) == (2, {"P": 420}), f"a stack that got smaller costs less ({n_}, {life_})")
n_, life_, txt = stack_run(("Greed", 9), ("Hatred", 9), ("Anger", 9), ("Wrath", 9), have={"P": 500.0})
check((n_, life_) == (1, {"P": 270}) and "enough for another swap" in txt, f"it stops when the lifeforce he typed in is used up ({n_}, {life_}, {txt[-300:]})")
n_, life_, txt = stack_run(("Greed", 9), dead="all", have={"P": 540.0})
check((n_, life_) == (0, {"P": 0}) and "STALLED" in txt and "enough for another swap" not in txt, f"a button that does nothing uses no lifeforce ({n_}, {life_}, {txt[-300:]})")
n_, life_, txt = stack_run(("Greed", 9), ("Hatred", 9), ("Wrath", 9), dead=(1,))
check((n_, life_) == (2, {"P": 540}) and "after 2 crafts" in txt, f"one click of three that did nothing isn't counted ({n_}, {life_}, {txt[-300:]})")
n_, life_, txt = stack_run(("Greed", 20), ("Hatred", 5), dead=(1, 3, 4, 5, 6, 7, 8))
check((n_, life_) == (1, {"P": 600}) and "STALLED" in txt, f"... whatever the stack's size was then ({n_}, {life_}, {txt[-300:]})")
n_, life_, txt = stack_run(("Greed", 9), ("Hatred", 9), ("Wrath", 9), each=False)
check((n_, life_) == (2, {"P": 60}), f"other crafts cost what they cost ({n_}, {life_})")
sv_price, m.horti_chaos = m.horti_chaos, lambda v, cost, times=1: sum(cost.values()) * times / 30
n_, life_, txt = stack_run(("Greed", 9), ("Hatred", 9), ("Anger", 9), ("Wrath", 9), budget=18)
check(n_ == 2 and "Budget reached: 18.0 of 18.0" in txt, f"the budget counts the whole stack ({n_}, {txt[-300:]})")
# one swap can cost more than all others together: it isn't clicked when it would pass the budget (numbers review 2026-12-25, second look)
for budget_, stop_ in ((17, 1), (8, 0)):
    n_, life_, txt = stack_run(("Greed", 9), ("Hatred", 9), ("Anger", 9), ("Wrath", 9), budget=budget_)
    check(n_ == stop_ and "budget" in txt and "9.0 chaos" in txt, f"a budget of {budget_} chaos at 9 for a swap ({n_}, {txt[-300:]})")
m.horti_chaos = sv_price
sv_P, _ = a.vars["h_price_P"].get(), a.vars["h_price_P"].set("35")
n_, life_, txt = stack_run(("Greed", 10), ("Hatred", 10), ("Anger", 10), ("Wrath", 10), budget=21)
check(n_ == 2 and "21.0 of 21.0" in txt, f"two swaps at 10.5 chaos fit into a budget of 21 ({n_}, {txt[-300:]})")
a.vars["h_price_P"].set(sv_P)
hg, txt = horti_go(HortiGame(*NEVER, item=MAP), cost={"W": 50000}, budget=600.0)
check(hg.crafts == 1 and "Another craft would pass your budget: about 500.0 chaos, with 500.0 of 600.0 spent." in txt, f"no craft is dearer than what is left of the budget ({hg.crafts}, {txt[-300:]})")
check(sorted(c_["text"].split(" into ")[0] for c_ in m.HORTI_CRAFTS if c_.get("each")) == sorted(["Change a stack of " + x_ for x_ in ("Fossils", "Oils", "Catalysts", "Essences", "Timeless Splinters or a Timeless Emblem",
      "Delirium Orbs", "League-Specific Astrolabes", "Shaper Fragments", "Elder Fragments", "Conqueror Fragments")] + ["Change Fragments of Terror / Emptiness / Shape / Knowledge"]), "the eleven crafts that cost by the stack")
hg, txt = horti_go(HortiGame(*NEVER, item=MAP), one_exalt("unread"))
check(hg.crafts == 0 and "ERROR" in txt, f"horti: an item the fix-up couldn't read is not crafted on ({hg.crafts}, {txt[-200:]})")
check(not m.essence_reforges_rare("Item Class: Stackable Currency\nRarity: Currency\nWailing Essence of Greed\n"),
      "a whole copied Wailing stack text is not read as a Rare-reforging essence")

# Alteration crafting: with or without "Check my orbs before starting"
MAGIC = "Item Class: Boots\nRarity: Magic\nBoots\n--------\n{}\n"
for check_first in (True, False):
    g = Game(*NEVER, stack=2, name="Orb of Alteration", text=MAGIC)
    GAME[0] = g
    m._real_click = g.click
    a.stop_event.clear()
    drain()
    a.craft.counts = {k: 0 for k in m.CRAFT_COUNT_KEYS}
    orbs = {k: (200 + 10 * i, 200) for i, k in enumerate(("trans", "augment", "regal", "annul", "scour", "exalt"))}
    orbs["alt"] = ORB
    cfg = {"slots": [("Item", MAP, None)], "orbs": orbs, "max": {k: 50 for k in m.CRAFT_MAX_VARS}, "action": "stop",
           "stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0, "adv": False, "smart": False, "smart_pair": False,
           "smart_open": False, "prep": False, "orb_check": check_first, "focus": False, "target_class": "",
           "regex": '"pack size"', "final_regex": "", "settle": 0, "settle_p": 0, "settle_s": 0, "sides": ""}
    a.craft._run(m.parse_terms('"pack size"')[0], [], cfg)
    msg = " ".join(str(x) for x in (drain() or [("", "")])[-1])
    check(g.orbs == 2 and not g.lifted, f"alteration (check first={check_first}): 2 used, item stays ({g.orbs}, {msg!r})")

# Annul / Exalt fix-up: an empty first stack moves on to the backup stack; with no backup the run stops
LIFE = '{ Prefix Modifier "Hale" (Tier: 3) }\n+40 to maximum Life\n'
STR = '{ Suffix Modifier "of the Bear" (Tier: 2) }\n+30 to Strength\n'
RING = "Item Class: Rings\nRarity: Rare\nX\nRuby Ring\n--------\n{}"
want_t = m.parse_terms('"maximum life"')[0]
state = {"text": RING.format(LIFE + STR), "logs": []}


def use_orb(pos):
    if pos == (1, 1):
        raise m.NoOrb("Orb of Annulment")
    state["text"] = RING.format(LIFE)


fx = {"fx_keep": 1, "fx_pre": 0, "fx_suf": 0, "fx_ann": 5, "fx_exa": 5, "fx_miss": 1, "fx_annx": False,
      "fx_ann_pos": [(1, 1), (2, 2)], "fx_exa_pos": [(3, 3)]}
a.stop_event.clear()
res = m.run_fixup(a, fx, state["text"], want_t, lambda t: all(x.search(t) for x in want_t), lambda: state["text"],
                  use_orb, state["logs"].append, lambda: None)
check(res[0] == "match" and any("stack 2" in x for x in state["logs"]), f"fix-up: switches to the backup stack ({res[0]}, {state['logs']})")
fx2 = dict(fx, fx_ann_pos=[(1, 1)])
state["text"] = RING.format(LIFE + STR)
try:
    m.run_fixup(a, fx2, state["text"], want_t, lambda t: all(x.search(t) for x in want_t), lambda: state["text"],
                use_orb, state["logs"].append, lambda: None)
    check(False, "fix-up: no orb and no backup stack must stop the run")
except m.NoOrb:
    check(True, "fix-up: no orb and no backup stack stops the run")

# a stop (the budget's) that comes in while the fix-up waits uses no more orbs, and each orb counts as it's used,
# so a budget can stop partway through a fix-up (numbers review 2026-12-21)
fx3 = dict(fx, fx_ann_pos=[(2, 2)])
state["text"] = RING.format(LIFE + STR)
used_, live_ = [], {}
res = m.run_fixup(a, fx3, state["text"], want_t, lambda t: False, lambda: state["text"],
                  lambda p: used_.append(p), state["logs"].append, lambda: a.stop_event.set(), live_)
a.stop_event.clear()
check(res[0] == "stop" and not used_, f"fix-up: a stop while waiting uses no orb ({res[0]}, {used_})")
state["text"] = RING.format(LIFE + STR)
seen_ = []
res = m.run_fixup(a, fx, state["text"], want_t, lambda t: all(x.search(t) for x in want_t), lambda: state["text"],
                  use_orb, state["logs"].append, lambda: seen_.append(dict(live_)), live_)
check(res[0] == "match" and res[2] == 1 and live_ == {"annul": 1, "exalt": 0},
      f"fix-up: each orb counted as it's used ({res}, {live_}, {seen_})")

def blank_after(p):
    state["text"] = ""
state["text"] = RING.format(LIFE + STR)
res = m.run_fixup(a, fx, state["text"], want_t, lambda t: all(x.search(t) for x in want_t), lambda: state["text"],
                  blank_after, state["logs"].append, lambda: None, {})
check(res[0] == "unread", f"fix-up: an item that can't be read after an orb stops the fix-up as unread ({res[0]})")

# what a copied orb stack says
check(m.orb_stack(currency("Chaos Orb", "1,234").replace("/20", "/5,000")) == (1234, "Chaos Orb"), "stack size with a comma")
check(m.orb_stack(ITEM.format("x"))[0] == 0 and m.orb_stack("") == (0, ""), "an item or nothing is not an orb stack")
check(m.orb_stack("Rarity: Currency\nOrbe du chaos\n--------\n") == (1, "Orbe du chaos"), "no size line counts as 1")
# an error in a background thread is written to the crash log, which never grows past about 200 KB
import threading
t = threading.Thread(target=lambda: 1 / 0, name="price-check")
t.start()
t.join()
log_text = open(m.CRASH_FILE, encoding="utf-8").read() if os.path.exists(m.CRASH_FILE) else ""
check("ZeroDivisionError" in log_text and "price-check" in log_text, "a background thread's error reaches the crash log")
with open(m.CRASH_FILE, "w", encoding="utf-8") as f:
    f.write("x" * 250_000)
m.log_error("test", ValueError, ValueError("small"), None)
check(os.path.getsize(m.CRASH_FILE) < 120_000, "the crash log drops its oldest half past 200 KB")

# a dry run's session summary says nothing was used, and it never reaches the history or own hit rates
m.DRY["on"] = True
before = len(m.history_load())
m.history_add({"mode": "craft", "counts": {"alt": 12}})
m.results_add("alt", "x", 12, 0)
lines = m.session_lines(a.vars, "craft", {"alt": 12}, None, 30, None)
m.DRY["on"] = False
check(len(m.history_load()) == before, "dry run: nothing added to the run history")
check(m.results_get("alt", "x") == (0, 0), "dry run: nothing added to your own hit rates")
check(lines and "dry run" in lines[0].lower() and "12" not in lines[0], f"dry run: the summary says no orbs were used ({lines})")
# the Craft planner's tier floors: a floor saved for a wanted stat reaches the plan as the tiers it accepts
import time
pl = a.planner
pl.cls_var.set("Rings")
pl._load_class()
a.vars["pl_regex"].set('"maximum life"')
pl._set_floor("maximum life", 1)
check(m.plan_floors(a.vars["pl_floors"].get()) == {"maximum life": 1}, "a tier floor is saved")
seen_jobs = []
real_run_plan = m.run_plan
m.run_plan = lambda job, prog=None: seen_jobs.append(job) or []
pl._busy = False
pl._plan()
pool_, label_, _cn, _vi = pl._state()
raws_ = []
sets_, avoid_, details_, _un = m.plan_wants(a.vars["pl_regex"].get(), pool_, label_, raws_)
pl._busy = False
pl._prices_done({"err": OSError("offline")}, sets_, avoid_, 1, details_)
for _i in range(100):
    if seen_jobs:
        break
    time.sleep(0.05)
m.run_plan = real_run_plan
job_ = seen_jobs[0] if seen_jobs else {}
check(job_.get("want", {}).get("IncreasedLife") == {1} and all(v == {1} for v in job_["want"].values()),
      f"the plan wants T1 life only ({job_.get('want')})")
check(job_.get("floors") == {"maximum life": 1}, "the plan knows the floor by its term")
# the tiers of the mods on the player's item go with the plan, so one below its floor isn't counted as met
seen_jobs.clear()
m.run_plan = lambda job, prog=None: seen_jobs.append(job) or []
pl.have, pl.frac_group, pl.have_tiers = ["IncreasedLife"], "IncreasedLife", {"IncreasedLife": 4, "Gone": 1}
sig_ = pl._plan_sig()
pl.have_tiers["IncreasedLife"] = 3
check(pl._plan_sig() != sig_, "an item with other tiers is another item")
pl.have_tiers["IncreasedLife"] = 4
pl._run_sig = sig_
pl._busy = False
pl._prices_done({"err": OSError("offline")}, sets_, avoid_, 1, details_)
for _i in range(100):
    if seen_jobs:
        break
    time.sleep(0.05)
m.run_plan = real_run_plan
check(seen_jobs and seen_jobs[0].get("have_tiers") == {"IncreasedLife": 4},
      f"the plan gets the item's mod tiers ({seen_jobs[0].get('have_tiers') if seen_jobs else None})")
pl.have, pl.frac_group, pl.have_tiers = [], None, {}
# a floor is a value: "maximum life" T1 only on body armour means flat life's T1, which no defence/life hybrid's
# small life can meet (numbers review 2026-12-21: it counted the hybrid's T1)
pl.cls_var.set("Body Armours")
pl._load_class()
a.vars["pl_regex"].set('"maximum life"')
pl._set_floor("maximum life", 1)
seen_jobs.clear()
m.run_plan = lambda job, prog=None: seen_jobs.append(job) or []
pl._busy = False
pl._plan()
pool_b2, label_b2, _cn, _vi = pl._state()
raws_b2 = []
sets_b2, avoid_b2, details_b2, _un = m.plan_wants(a.vars["pl_regex"].get(), pool_b2, label_b2, raws_b2)
pl._busy = False
pl._prices_done({"err": OSError("offline")}, sets_b2, avoid_b2, 1, details_b2)
for _i in range(100):
    if seen_jobs:
        break
    time.sleep(0.05)
m.run_plan = real_run_plan
w_b2 = seen_jobs[0]["want"] if seen_jobs else {}
hyb_b2 = [g for g in w_b2 if pool_b2.data_group[pool_b2.by_group[g]].startswith("BaseLocalDefencesAndLife")]
check(w_b2.get("IncreasedLife") == {1} and hyb_b2 and all(w_b2[g] == set() for g in hyb_b2),
      f"T1 life is flat life's T1; the hybrids' life can't meet it ({w_b2})")
# an item read into an empty wanted-stats box wants its own mods: a hybrid's two-line label still makes a term
# that finds it (numbers review 2026-12-21: "to armour / to maximum life" found nothing)
i_h2 = next(i for i in range(pool_b2.n) if " / " in label_b2(i))
rx_h2 = m.plan_terms_from_labels([label_b2(i_h2), "+(100-114) to maximum Life"])
sets_h2 = m.plan_wants(rx_h2, pool_b2, label_b2)[0]
check(len(sets_h2) == 2 and pool_b2.entries[i_h2][0] in sets_h2[0], f"a hybrid's label makes a term ({rx_h2}, {sets_h2})")
# every page in the side menu has its card on the Home page (Build crafter had none, live 2026-12-21)
pages_ = set(m.NAV_PAGES) - {"Home", "Is it safe?", "Settings"}          # those two are in the menu only, like in the PoE2 app
check(pages_ == {n for n, _d in m.HomeTab.TILES}, f"Home cards match the pages ({pages_ ^ {n for n, _d in m.HomeTab.TILES}})")
# the Originator maps are mostly the ones that come with the program: not "your own" (2026-12-23)
check("your own" not in m.maps_counted(4932, m.ODDS_ORIG) and "come with the program" in m.maps_counted(4932, m.ODDS_ORIG)
      and m.maps_counted(75, "T16") == "75 of your own T16 maps", "the odds say whose maps were counted")
# the new name (2026-12-23) and the updater: this version takes its own file, or the one under the old name from an older release
import io
check((m.APP_NAME, m.TAGLINE, m.FORMERLY) == ("Rolls of Exile 1", "Your crafting buddy for PoE1.", "Formerly PoE Roller"), f"the name ({m.APP_NAME})")
hero_said, hero_text = [], a.home.hero.create_text
a.home.hero.create_text = lambda *x, text="", **k: hero_said.append(text)
a.home.hero.cget = lambda key: "168"
a.home._draw_hero()
a.home.hero.create_text = hero_text
check(m.APP_NAME in hero_said and any(m.TAGLINE in t for t in hero_said) and any(m.FORMERLY in t for t in hero_said), f"Home says it ({hero_said})")


def release(*names):
    data = json.dumps({"tag_name": "v9.9.9", "body": "", "assets": [{"name": n, "browser_download_url": "url/" + n} for n in names]}).encode()
    return lambda url, timeout=10: io.BytesIO(data)


get_real, NEW, SAFE_EXE, OLD = m._http_get, "RollsOfExile1.exe", "RollsOfExile1-Safe.exe", "MapChaosRoller.exe"
for names, want in (((OLD, OLD + ".sha256", SAFE_EXE, NEW, NEW + ".sha256"), NEW), ((SAFE_EXE, OLD, OLD + ".sha256"), OLD), ((SAFE_EXE, SAFE_EXE + ".sha256"), None), ((), None)):
    m._http_get = release(*names)
    got = m.fetch_latest_release()
    check((got and (got["exe_url"], got["sha_url"])) == (want and ("url/" + want, "url/" + want + ".sha256")), f"the full version's update from {names}: {got}")
m._http_get = get_real
said_ = lambda title: m.ntfy_commands([json.dumps({"event": "message", "time": 9, "message": "stop", "title": title})], 0)
check(said_(m.APP_NAME) == [] and said_("PoE Roller") == [] and said_("") == [(9, "stop")], "messages of the app itself are no phone commands, under the old name either")
check(m._data_dir.__code__ and "MapChaosRoller" in m._data_dir.__code__.co_consts, "the settings folder keeps its old name")
check(m.APP_VERSION in m.WHATS_NEW[0][0], f"What's new starts with this version ({m.WHATS_NEW[0][0]!r})")
check(any("PoE Roller" in x for _t, items in m.WHATS_NEW for x in items), "What's new still tells players of 1.4.0 about the name")
log_ = open(os.path.join(os.path.dirname(m.__file__), "CHANGELOG.md"), encoding="utf-8").read()
check(re.search(r"^## (.+)$", log_, re.M).group(1).strip() == m.APP_VERSION, "the changelog starts with this version")
# the window's icon and the picture on Home come from the program itself, so the exe has them
import base64
for size in (64, 256):
    pic = Image.open(io.BytesIO(base64.b64decode(getattr(m.ICON, f"PNG_{size}"))))
    check(pic.size == (size, size) and pic.getpixel((0, 0))[3] == 0, f"the icon in {size} pixels")
# the update bar sits over every page: in 1.4.0 it was on the Map chaos page only, and the program opens on Home
bar_calls, side_, slaves_real, pack_real = [], W(), a.pack_slaves, a.update_bar.pack
a.pack_slaves, a.update_bar.pack = lambda: [side_, a.tabs], lambda **k: bar_calls.append(k)
a._show_update({"version": "99.0.0"})
a.pack_slaves = lambda: [a.update_bar, side_, a.tabs]        # found again while the bar is still there
a._show_update({"version": "99.0.1"})
a.pack_slaves, a.update_bar.pack = slaves_real, pack_real
check([(k.get("side"), k.get("before") is side_) for k in bar_calls] == [("top", True)] * 2, f"the update bar is over every page ({bar_calls})")
# the sell price belongs to the plan on screen: nothing to price before a plan or while a new one runs, and editing
# the boxes afterwards doesn't change what is priced (numbers review 2026-12-21)
pl._priced = None
check(pl.craft_spec()["wanted"] == [], "no plan, nothing to price")
pl._priced = {"cls": "Rings", "base": "Ruby Ring", "ilvl": 84, "wanted": [["x"]], "need": 1, "cost": 5, "how": "h", "regex": "r", "v": 2}
a.vars["pl_ilvl"].set(86)
check(pl.craft_spec()["ilvl"] == 84, "the priced craft is the planned one")
# a stat the trade site can't search gives no sell price, and rows priced at top rolls (older versions) no profit
check(a.profit.profit({"v": 2, "value": 50, "cost": 5}) == 45 and a.profit.profit({"value": 50, "cost": 5}) is None
      and a.profit.profit({"v": 2, "value": 50, "cost": 5, "missing": ["x"]}) is None, "no profit figure from a wrong search")
# copied text decides the fracture: a plain item read after a fractured one has none
sv_get = pl.item_box.get
pl.item_box.get = lambda *x: "Item Class: Rings\nRarity: Normal\nTwo-Stone Ring\n--------\nItem Level: 84\n"
pl.frac_group = "IncreasedLife"
pl._read_box()
check(pl.frac_group is None, f"the last item's fracture is gone ({pl.frac_group})")
pl.item_box.get = sv_get
# an item pasted while a plan runs gets its own plan; the old one is not left on screen as its answer (live
# 2026-12-21: a Two-Stone Ring showed, and priced, the Opal Ring's plan)
sv_ = pl._plan, pl._render, pl._auto_plan_later
calls_ = []
pl._plan, pl._render = (lambda: calls_.append("plan")), (lambda *x: calls_.append("render"))
pl._auto_plan_later = lambda ms=0: calls_.append("later")
pl._run_sig, pl._busy = ("another item",), True
pl._prices_done({"prices": {}}, [], [], 1, [])
check(calls_ == ["plan"], f"changed while the prices load: planned again ({calls_})")
calls_.clear()
pl._busy, pl._res, pl._priced = True, {"opts": [], "job": {}}, {"wanted": [["x"]]}
pl._poll()
check(calls_ == ["render", "later"] and pl.craft_spec()["wanted"] == [], f"changed while it was worked out ({calls_})")
calls_.clear()
pl._run_sig, pl._busy, pl._res, pl._priced = pl._plan_sig(), True, {"opts": [], "job": {}}, {"wanted": [["x"]]}
pl._poll()
check(calls_ == ["render"] and pl.craft_spec()["wanted"] == [["x"]], f"nothing changed: the plan stays ({calls_})")
pl._plan, pl._render, pl._auto_plan_later = sv_
# bases with rules of their own (Simplex Amulet: 1 prefix, 2 suffixes, raised rolls): the Recombinator's table was measured
# on items with room for 3 and 3, and a finished craft is priced at the plain rolls. Both say so
SIMPLEX_ = ("Item Class: Amulets\nRarity: Rare\nX\n{}\n--------\nItem Level: 84\n--------\n{{ Prefix Modifier \"Virile\" (Tier: 1) }}\n"
            "+100(90-100) to maximum Life\n{{ Suffix Modifier \"of Magma\" (Tier: 1) }}\n+47(46-48)% to Fire Resistance\n")
pl, rt, put_ = a.planner, a.recomb, []
sv_put, rt._put = rt._put, put_.append
for base_, want_ in (("Simplex Amulet", True), ("Onyx Amulet", False)):
    rt._clear()
    for which_ in "AB":
        rt.load_item_text(SIMPLEX_.format(base_), which_)
    rt.rows[0]["want"].set(True)
    rt._calc()
    said_ = "\n".join(t for t, _tag in put_[-1])
    check(("Simplex Amulet takes 1 prefix and 2 suffixes" in said_) == want_ and "in the pool" in said_, f"Recombinator, two {base_}s ({said_[-300:]})")
rt._clear()
rt._put = sv_put
worth_, sv_val, sv_cfg = {}, a.craft_value, pl.worth_lbl.config
a.craft_value, pl.worth_lbl.config = (lambda spec, done: done({"value": 100.0, "cost": 40.0})), lambda **k: worth_.update(k)
for base_, want_ in (("Simplex Amulet", True), ("Onyx Amulet", False)):
    pl._priced = {"cls": "Amulets", "base": base_, "ilvl": 84, "wanted": [["x"]], "need": 1, "cost": 40, "how": "h", "regex": "r", "v": 2}
    pl._worth()
    check("profit ~60c" in worth_["text"] and ("raises its modifiers" in worth_["text"]) == want_, f"sell price on a {base_} ({worth_['text']})")
a.craft_value, pl.worth_lbl.config, pl._priced = sv_val, sv_cfg, None
row_ = {}
sv_v = a.craft_value
a.craft_value, pl.worth_lbl.config = (lambda spec, done: done({"value": None, "cost": 40.0, "listed": 40, "no_rate": "No price in chaos: poe.ninja gave no rate for what they ask."})), lambda **k: row_.update(k)
pl._priced = {"cls": "Rings", "base": "Ruby Ring", "ilvl": 84, "wanted": [["x"]], "need": 1, "cost": 40, "how": "h", "regex": "r", "v": 2}
pl._worth()
check("no rate" in row_["text"], f"sell price: listings in Divine Orbs without a rate aren't 'none listed' ({row_['text']})")
a.craft_value = lambda spec, done: done({"value": 100.0, "cost": 40.0, "listed": 40, "no_rate": "3 of the 10 cheapest aren't counted: poe.ninja gave no rate for what they ask."})
pl._worth()
check("profit ~60c" in row_["text"] and "3 of the 10 cheapest aren't counted" in row_["text"], f"sell price: ... and some of them left out is said too ({row_['text']})")
a.craft_value, pl._priced = sv_v, None
sv_ = a.trade, a._league, a._trade_lists, a._currency_rates, m.TR.finished_query, a.after, m.threading.Thread
a.trade = type("S", (), {"search": lambda s_, q, lg, n=10: (40, [{"amount": 2, "currency": "divine"}] * 10, "id")})()
a._league, a._trade_lists, a._currency_rates = (lambda: "x"), (lambda: (None, None)), (lambda lg: {})
m.TR.finished_query, a.after = (lambda *x, **k: ({"query": {}}, ["x"], [])), (lambda ms, f=None, *x: f and f(*x))
m.threading.Thread = type("Now", (), {"__init__": lambda s_, target=None, args=(), daemon=None, **k: setattr(s_, "t", target), "start": lambda s_: s_.t()})
got_ = []
a.craft_value({"base": "Ruby Ring", "cls": "Rings", "wanted": [["x"]], "need": 1}, got_.append)
a.trade = type("S", (), {"search": lambda s_, q, lg, n=10: (40, [{"amount": 5, "currency": "chaos"}] * 7 + [{"amount": 2, "currency": "divine"}] * 3, "id")})()
a.craft_value({"base": "Ruby Ring", "cls": "Rings", "wanted": [["x"]], "need": 1}, got_.append)
a.trade, a._league, a._trade_lists, a._currency_rates, m.TR.finished_query, a.after, m.threading.Thread = sv_
check(got_[0]["value"] is None and "no rate" in got_[0].get("no_rate", ""), f"... the search says so ({got_[0].get('no_rate')})")
check(got_[1]["value"] == 5 and "3 of the 10" in got_[1]["no_rate"], f"... also when only some are left out ({got_[1]})")
# only the game's own window counts as the game: a browser tab about it, or PoE2, must not get the clicks
check(m.is_game_title("Path of Exile") and not m.is_game_title("Path of Exile 2")
      and not m.is_game_title("Trade - Path of Exile - Google Chrome"), "only the game's own window title counts")
# the stash reader waits for the game: started from the roller's own window it copied nothing and said "0 items"
# (live 2026-12-21)
st_ = next(w for w in vars(a).values() if hasattr(w, "cell_grid") and hasattr(w, "scan"))
sv_f, sv_q, sv_t = m.game_in_focus, m.quick_copy, m.threading.Thread
class Now_:
    def __init__(self, target=None, args=(), **k): self.t, self.args = target, args
    def start(self): self.t(*self.args)
reads_, focus_ = [], []
m.quick_copy = lambda app, wait=0.3: reads_.append(1) or ""
m.threading.Thread = Now_
sv_after, st_.after = st_.after, (lambda ms, f=None, *x: f and f())
for k_, v_ in (("st_x1", 10), ("st_y1", 10), ("st_x2", 120), ("st_y2", 120), ("st_skip_empty", False)):
    a.vars[k_].set(v_)
said_ = []
sv_cfg, st_.scan_note.config = st_.scan_note.config, (lambda **k: said_.append(k.get("text", "")))
m.game_in_focus = lambda: False
sv_wait, m.GAME_WAIT_S = m.GAME_WAIT_S, 0.3
sv_guard = a.vars["focus_guard"].get()
a.vars["focus_guard"].set(True)
st_.scan()
check(not reads_ and any("active window" in t for t in said_), f"no game in front: nothing is read ({len(reads_)}, {said_[-2:]})")
m.game_in_focus = lambda: focus_.append(1) or len(focus_) < 6
said_.clear()
st_.scan()
check(0 < len(reads_) < 144 and any("active window" in t for t in said_), f"the game lost: reading stops ({len(reads_)})")
# nothing came back from any cell: it said "Done" in green, with 0 items (the PoE2 app had the same, 2026-12-25)
m.game_in_focus = lambda: True
said_.clear(), reads_.clear()
st_.scan()
check(len(reads_) == 144 and "Nothing could be read" in said_[-1] and "Done" not in " ".join(said_), f"no cell gave an item: it says so ({len(reads_)}, {said_[-2:]})")
sv_cells, m.ST.filled_cells, sv_pic, pg.screenshot = m.ST.filled_cells, lambda *x: set(), getattr(pg, "screenshot", None), lambda **k: None
a.vars["st_skip_empty"].set(True)
said_.clear(), reads_.clear()
st_.scan()
check(not reads_ and "looks empty" in said_[-1], f"a tab that looks empty ({len(reads_)}, {said_[-2:]})")
a.vars["st_skip_empty"].set(False)
m.ST.filled_cells, pg.screenshot = sv_cells, sv_pic
m.game_in_focus, m.quick_copy, m.threading.Thread, m.GAME_WAIT_S = sv_f, sv_q, sv_t, sv_wait
# the price check: what it asks the trade site, and what it tells the player
SITE_ = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "trade_site.json"), encoding="utf-8"))
asked_, found_, pops_ = [], [], []
sv_lists = (m.TR.load_stats, m.TR.load_items, a.trade, a._currency_rates, a._league, a.overlay.popup, m.threading.Thread)
class Site_:
    """The trade site: answers each search with the next number of listings in found_."""
    def search(self, q, league, n=10):
        asked_.append(json.loads(json.dumps(q))["query"])
        total = found_.pop(0)
        return total, [{"amount": 5, "currency": "chaos"}] * min(total, n), "id"
a.trade, a._currency_rates, a._league = Site_(), (lambda lg: {"Divine Orb": 200.0}), (lambda: "Test")
m.TR.load_stats = lambda *x, **k: {"entries": SITE_["stats"]}
m.TR.load_items = lambda *x, **k: m.TR.parse_items(SITE_["items"])
a.overlay.popup = lambda title, rows, *x, **k: pops_.append((title, [t for t, _c in rows]))
m.threading.Thread = Now_
def price_(text, *found):
    asked_.clear(), pops_.clear()
    found_[:] = found
    a._lists = None
    a.price_check(text)
    while True:
        try:
            kind_, res_ = a.q.get_nowait()
        except Exception:
            break
        if kind_ == "price_result":
            a._price_result(res_)
    return res_
# what trades in bulk has a price per piece on poe.ninja; the search for single items finds none of it (live 2026-12-23: 31 Legion Threads,
# 15 chaos each, were "No listings"). Texts as the game copies them
def stack_(cls, name, n, size, rarity="Normal"):
    return f"Item Class: {cls}\r\nRarity: {rarity}\r\n{name}\r\n--------\r\nStack Size: {n}/{size}\r\n--------\r\nCan be used\r\n"


NINJA_ = {"Thread": {"Legion Thread": 15.37}, "Currency": {"Divine Orb": 200.0, "Orb of Alteration": 0.2, "Dextral Catalyst": 3.0}, "Essence": {"Deafening Essence of Greed": 6.0},
          "Fragment": {"Mortal Hope": 9.0}}
sv_nin_, kinds_ = m._ninja_exchange, []
m._ninja_exchange = lambda league, kind, *x: (kinds_.append((league, kind)), dict(NINJA_.get(kind, {})))[1]
shown_ = lambda: [k_.get("text") for k_ in big_ if k_.get("text")]
big_, sv_big, sv_det = [], a.price.r_big.config, a.price.r_detail.config
a.price.r_big.config = a.price.r_detail.config = lambda **k: big_.append(k)
for text_, one_, all_, asks_ in ((stack_("Map Fragments", "Legion Thread", 31, 100), "15 c", "2.4 div", ["Thread"]), (stack_("Stackable Currency", "Orb of Alteration", "1,250", 5000, "Currency"), "0.2 c", "1.2 div", ["Currency"]),
                                 (stack_("Stackable Currency", "Deafening Essence of Greed", 1, 10, "Currency"), "6.0 c", None, ["Essence"]), (stack_("Stackable Currency", "Divine Orb", 2, 20, "Currency"), "1.0 div", "2.0 div", ["Currency"]),
                                 (stack_("Map Fragments", "Mortal Hope", 4, 10), "9.0 c", "36 c", ["Fragment"]), (stack_("Stackable Currency", "Chaos Orb", 20, 20, "Currency"), "1.0 c", "20 c", [])):
    a._bulk.clear(), kinds_.clear(), big_.clear()
    r_ = price_(text_)
    say_ = " | ".join(pops_[-1][1])
    check(not asked_ and [k_ for _l, k_ in kinds_] == asks_ and say_.startswith(f"{one_} each") and ((all_ or "of them") in say_) == bool(all_) and "poe.ninja" in say_, f"price of a stack: {text_.splitlines()[2]} ({say_}, {kinds_}, {len(asked_)})")
    check(shown_()[0] == f"{one_} each" and ((all_ or "of them") in shown_()[1]) == bool(all_) and a.price.history[-1]["price"] == one_, f"... on the page ({shown_()}, {a.price.history[-1]['price']})")
price_(stack_("Map Fragments", "Legion Thread", 31, 100))
kinds_.clear()
price_(stack_("Map Fragments", "Legion Thread", 7, 100))
check(not kinds_ and "of them" in " ".join(pops_[-1][1]) and "108 c" in " ".join(pops_[-1][1]), f"the list is asked for once in 15 minutes ({kinds_}, {pops_[-1]})")
# without a price there: the trade site is asked, as before. No answer from poe.ninja is no price of 0
r_ = price_(stack_("Map Fragments", "Strange Relic", 3, 10), 0)
check(len(asked_) == 1 and "No listings like it." in pops_[-1][1] and "bulk" not in r_, f"nothing on poe.ninja: the trade site is asked ({len(asked_)}, {pops_[-1]})")
def down_(*x):
    raise RuntimeError("could not reach poe.ninja (offline)")
m._ninja_exchange = down_
a._bulk.clear()
r_ = price_(stack_("Map Fragments", "Legion Thread", 31, 100), 0)
check(len(asked_) == 1 and "bulk" not in r_ and not any(t_.startswith("0") for t_ in pops_[-1][1]), f"poe.ninja can't be reached ({pops_[-1]})")
m._ninja_exchange, a.price.r_big.config, a.price.r_detail.config = sv_nin_, sv_big, sv_det
FLAME_ = ("Item Class: Jewels\nRarity: Unique\nForbidden Flame\nCrimson Jewel\n--------\nItem Level: 84\n--------\n"
          "{ Unique Modifier }\nAllocates Berserker if you have the matching modifier on Forbidden Flesh\n")
r_ = price_(FLAME_, 7)
check(len(asked_) == 1 and asked_[0]["stats"] and r_["total"] == 7, f"price check: a unique of the same version ({asked_})")
check(not any("good roll" in t for t in pops_[-1][1]), f"a unique without rolls: nothing left out ({pops_})")
price_(FLAME_ + "+58(0-60) to maximum Life\n", 7)
check(any("good roll" in t for t in pops_[-1][1]), f"the pop-up says rolls aren't compared ({pops_})")
check(a.price.history[-1]["price"].endswith(" ?") and not a.price.history[-2]["price"].endswith("?"), f"and the history marks it ({a.price.history[-2:]})")
r_ = price_(FLAME_, 0, 31)
check(len(asked_) == 2 and not asked_[1]["stats"] and r_["total"] == 31, f"nobody sells that version: any version ({asked_})")
check(any("any version" in t for t in pops_[-1][1]) and "%22stats%22%3A%5B%5D" in r_["link"], f"and the player is told ({pops_}, {r_['link'][:90]})")
r_ = price_("Item Class: Rings\nRarity: Rare\nA\nAmethyst Ring\n--------\nItem Level: 84\n--------\n+75 to maximum Life\n"
            "Some new stat 5\n", 3)
check(any("Not compared: Some new stat 5" in t for t in pops_[-1][1]), f"the pop-up names what was left out ({pops_})")
# prices the app can't turn into chaos (poe.ninja gave no rates) aren't "no listings", and one left out as bait is named
class Paid_(Site_):
    prices = [{"amount": 2, "currency": "divine"}] * 8
    def search(self, q, league, n=10):
        return 40, self.prices[:n], "id"
RING_ = "Item Class: Rings\nRarity: Rare\nA\nAmethyst Ring\n--------\nItem Level: 84\n--------\n+75 to maximum Life\n"
sv_site, sv_rates = a.trade, a._currency_rates
a.trade = Paid_()
price_(RING_)
check("2.0 div" in pops_[-1][1][0], f"prices in Divine Orbs ({pops_})")
a._currency_rates = lambda lg: {}
price_(RING_)
check("40 listed" in pops_[-1][1][0] and "poe.ninja" in pops_[-1][1][0] and a.price.history[-1]["price"] == "?", f"no rates: it says so ({pops_}, {a.price.history[-1]})")
a.trade.prices = [{"amount": 30, "currency": "chaos"}] * 2 + [{"amount": 2, "currency": "divine"}] * 8
price_(RING_)
check("30 c" in pops_[-1][1][0] and any("8 of the 10 cheapest" in t for t in pops_[-1][1]) and a.price.history[-1]["price"].endswith("?"), f"some without a rate ({pops_})")
a._currency_rates = sv_rates
a.trade.prices = [{"amount": n_, "currency": "chaos"} for n_ in (35, 99, 150, 150, 226)]
price_(RING_)
check(any("35 c" in t for t in pops_[-1][1]), f"a listing left out as too cheap to be true is named ({pops_})")
a.trade = sv_site
# the pop-up opens beside the mouse, over the next items. While it covers one the game doesn't see the mouse there and
# copies the item before: Physical to Lightning showed Ancestral Call's price (live 2026-12-22)
class Pop_:
    def destroy(self): events_.append("closed")
# copying an item on every keyboard (found in the PoE2 app, 2026-12-23): with a Russian or Greek one Windows has no key that prints "c", and pyautogui
# pressed Alt, Ctrl and Shift instead. The game goes by the key itself, which has the capital letter's number everywhere
latin_ = {c_: ord(c_.upper()) for c_ in "abcdefghijklmnopqrstuvwxyz"}
russian_ = dict({c_: -1 for c_ in latin_}, enter=13, ctrl=17)
check(sorted(m.fill_letters(russian_)) == sorted(latin_) and russian_ == dict(latin_, enter=13, ctrl=17), f"letters without a key get their own ({russian_})")
check(m.fill_letters(dict(latin_)) == [] and m.fill_letters(None) == [], "a Latin keyboard stays as it is")
# another program can have Ctrl+Alt+C for all of Windows (Claude's app has it on the owner's PC): the game never gets it. With Shift as well it gives the same
# text, and so does Ctrl+C, with and without Shift (all tried in 3.30.0f, 25 Dec 2026)
keys_seen_, sv_down, sv_taken, sv_shift = [], pg.keyDown, m.keys_taken, m.shift_down
pg.keyDown = lambda k: keys_seen_.append(k)
for taken_, held_, adv_, want_ in (((), False, True, ["ctrl", "alt", "c"]), ((False,), False, True, ["ctrl", "shift", "alt", "c"]), ((False,), True, True, ["ctrl", "alt", "c"]),
                                   ((False, True), False, True, ["ctrl", "alt", "c"]), ((False,), False, False, ["ctrl", "c"])):
    m.keys_taken, m.shift_down = lambda shift: shift in taken_, lambda: held_
    keys_seen_.clear()
    m.press_copy(adv_)
    check(keys_seen_ == want_, f"copy keys, taken {taken_}, Shift held {held_}, names wanted {adv_}: {keys_seen_}")
    check(bool(m.COPY_HINT[0]) == (taken_ == (False, True)), f"... and the app says when none is left ({taken_}, {m.COPY_HINT[0]!r})")
m.keys_taken, m.shift_down = lambda shift: shift, lambda: True
m.press_copy(True)
check("Another program" in m.COPY_HINT[0], "with the orb in hand the app can't add Shift, it is down already: it says why nothing is read")
m.press_copy(False)
check(m.COPY_HINT[0] == "", "Ctrl+C is not in the way of that")
# then a run copies with Ctrl+C, and so it does when a copy brings nothing: a program that watches the keyboard can take the keys without Windows knowing. But only
# with the names of the modifiers in the text: without them a run would roll past a hit that it knows by its name (numbers review 2026-12-25)
ADV_, m.keys_taken = "Item Class: Rings\nRarity: Magic\nA Ring\n--------\n{ Prefix Modifier \"Hale\" (Tier: 10) }\n+9 to maximum Life\n", lambda shift: False
def swallowed_(k):
    keys_seen_.append(k)
    if k == "c" and slot_[0] and "alt" not in keys_seen_[-3:]:
        clip["text"] = slot_[0]
pg.keyDown, slot_, was_way = swallowed_, [ADV_], dict(m.COPY_WAY)
m.COPY_WAY.update(plain=False, ok=0.0)
def copy_():
    keys_seen_.clear(); clip["text"] = ""
    return m.read_clip(a, True), "+".join(keys_seen_)
got_, again_ = copy_(), copy_()
check(got_ == (ADV_, "ctrl+alt+c+ctrl+c"), f"nothing came back: the other keys {got_}")
check(again_ == (ADV_, "ctrl+c"), f"... and from then on only those {again_}")
slot_[0] = NO_NAMES_ = "Item Class: Rings\nRarity: Magic\nA Ring\n--------\n+9 to maximum Life\n"
got_, again_ = copy_(), copy_()
check(got_ == ("", "ctrl+c+ctrl+alt+c") and "names" in m.COPY_HINT[0] and not m.COPY_WAY["plain"], f"one text without the names: it isn't used, and the other keys are tried again {got_} {m.COPY_HINT}")
check(again_ == ("", "ctrl+alt+c+ctrl+c") and "names" in m.COPY_HINT[0], f"... every time {again_}")
for what_, text_ in (("a white item", "Item Class: Rings\nRarity: Normal\nRuby Ring\n--------\nItem Level: 84\n"), ("an unidentified one", NO_NAMES_.replace("+9 to maximum Life", "Unidentified")),
                     ("another language", NO_NAMES_.replace("Rarity: Magic", "Seltenheit: Magisch"))):
    slot_[0] = text_
    check(copy_()[0] == text_, f"{what_}: no names to miss")
m.keys_taken = lambda shift: True
slot_[0] = ADV_
got_, again_ = copy_(), copy_()
check(got_ == again_ == (ADV_, "ctrl+c") and not m.COPY_HINT[0], f"Windows knows that they are taken: Ctrl+C at once {got_} {m.COPY_HINT}")
slot_[0] = NO_NAMES_
got_ = copy_()
check(got_[0] == "" and "Another program" in m.COPY_HINT[0], f"... without the names: nothing is read, and it says why {got_} {m.COPY_HINT}")
m.keys_taken = lambda shift: False
slot_[0] = ""
m.COPY_WAY.update(plain=False, ok=0.0)
check(copy_() == ("", "ctrl+alt+c+ctrl+c") and not m.COPY_HINT[0], f"an empty slot: both were tried {m.COPY_HINT}")
m.COPY_WAY.update(plain=False, ok=m.time.time() - 5)
check(copy_() == ("", "ctrl+alt+c"), "Ctrl+Alt+C worked a moment ago: an empty slot is just empty, and costs no second try")
pg.keyDown = lambda k: (keys_seen_.append(k), clip.update(text=ADV_) if k == "c" else None)
m.COPY_WAY.update(plain=False, ok=0.0)
check(copy_() == (ADV_, "ctrl+alt+c") and m.time.time() - m.COPY_WAY["ok"] < 5 and not m.COPY_WAY["plain"], "as always when the game gets them")
# once the app knows that only Ctrl+C works here, everything that copies uses it: Stash tools and the price check still pressed Ctrl+Alt+C, and a map run
# that counts prefixes read nothing (found with the PoE2 app's fixes, 2026-12-25)
pg.keyDown, slot_[0] = swallowed_, ADV_
m.COPY_WAY.update(plain=True, ok=0.0)
keys_seen_.clear()
check(m.quick_copy(a) == ADV_ and keys_seen_ == ["ctrl", "c"], f"Stash tools read with the keys that work ({keys_seen_})")
m.COPY_WAY.update(plain=False, ok=0.0)
for want_ in (["ctrl", "alt", "c", "ctrl", "c"], ["ctrl", "c"]):
    keys_seen_.clear()
    check(m.quick_copy(a) == ADV_ and keys_seen_ == want_, f"Stash tools find out by themselves that only Ctrl+C works ({keys_seen_})")
slot_[0] = ""
for ok_, want_ in ((0.0, ["ctrl", "alt", "c", "ctrl", "c"]), (900.0, ["ctrl", "alt", "c", "ctrl", "c"]), (5.0, ["ctrl", "alt", "c"])):
    m.COPY_WAY.update(plain=False, ok=ok_ and m.time.time() - ok_)
    keys_seen_.clear()
    check(m.quick_copy(a) == "" and keys_seen_ == want_ and not m.COPY_WAY["plain"], f"... and an empty cell gets one try when Ctrl+Alt+C worked {ok_:.0f} s ago ({keys_seen_})")
slot_[0] = ADV_
m.COPY_WAY.update(plain=False, ok=0.0)
m.keys_taken = lambda shift: True
keys_seen_.clear()
check(m.quick_copy(a) == ADV_ and keys_seen_ == ["ctrl", "c"], f"... also when Windows says that all others are taken ({keys_seen_})")
m.keys_taken = lambda shift: False
priced_, sv_parse = [], m.TR.parse_item
m.TR.parse_item = lambda text: priced_.append(text) or None
for plain_ in (False, True):                          # nothing was read before: the price check finds out by itself
    m.COPY_WAY.update(plain=plain_, ok=0.0)
    keys_seen_.clear()
    a.price_check()
    check(priced_[-1:] == [ADV_] and "+".join(keys_seen_) == ("ctrl+c" if plain_ else "ctrl+alt+c+ctrl+c"), f"the price check reads with them, too ({plain_}, {keys_seen_}, {priced_[-1:]})")
m.TR.parse_item = sv_parse
m.COPY_WAY.update(plain=False, ok=0.0)
MAP_ADV_ = "Item Class: Maps\nRarity: Rare\nX\nCrypt Map\n--------\nItem Level: 84\n--------\n{ Prefix Modifier \"A\" }\n12% increased Pack Size\n{ Suffix Modifier \"of B\" }\nMonsters reflect\n"
slot_[0] = MAP_ADV_
drain("match")
g = Game("x")
keys_seen_.clear()
roll(g, pre="1", suf="1")
check(g.orbs == 0 and [x[1] for x in drain("match")] == [MAP_ADV_], f"a map run that counts prefixes and suffixes ({g.orbs}, {'+'.join(keys_seen_[:9])})")
m.COPY_WAY.update(was_way)
pg.keyDown, m.keys_taken, m.shift_down = sv_down, sv_taken, sv_shift
asked_keys_ = []
class User32_:
    def RegisterHotKey(self, _w, _id, mods, vk): asked_keys_.append((mods, vk)); return 0 if mods == 3 else 1
    def UnregisterHotKey(self, _w, _id): asked_keys_.append("back"); return 1
check(m.keys_taken(False, User32_(), lambda: 1409) is True and m.keys_taken(True, User32_(), lambda: 0) is False, "Windows says who has the keys")
check(asked_keys_ == [(3, 0x43), (7, 0x43), "back"], f"... and gets them back at once ({asked_keys_})")
check(m.keys_taken(False, User32_(), lambda: 5) is False, "any other error doesn't mean that they are taken")
events_, sv_keys, sv_copy = [], m.press_copy, pc.copy
m.press_copy = lambda adv, ok=None: (events_.append("copied"), clip.update(text=FLAME_))
a.overlay.pops = [Pop_()]
found_[:] = [7]
a.price_check()
check(events_ == ["closed", "copied"] and a.overlay.pops == [], f"the last pop-up closes before the next item is copied ({events_})")
# a busy clipboard keeps the last item's text: no price rather than that item's
clip["text"], asked_[:] = FLAME_, []
pc.copy = lambda t: 1 / 0
drain()
m.press_copy = lambda adv, ok=None: None
a.price_check()
res_ = [mm for mm in drain("price_result")]
check(not asked_ and res_ and "clipboard" in res_[-1][1].get("error", ""), f"the clipboard can't be emptied: no price ({asked_}, {res_})")
check(m.quick_copy(a) == "", "nor does the stash reader take the old text")
m.press_copy, pc.copy = sv_keys, sv_copy
m.TR.load_items = lambda *x, **k: 1 / 0
r_ = price_("Item Class: Rings\nRarity: Rare\nA\nAmethyst Ring\n--------\nItem Level: 84\n--------\n+75 to maximum Life\n", 3)
check(not r_.get("error") and r_["total"] == 3, f"without the list of names a ring still has a price ({r_.get('error')})")
r_ = price_("Item Class: Utility Flasks\nRarity: Magic\nOdd Thing\n--------\nItem Level: 84\n", 3)
check(asked_ and asked_[0]["filters"]["type_filters"]["filters"].get("category") == {"option": "flask"}, "an unknown base: its category")
r_ = price_("Item Class: Odd Things\nRarity: Magic\nOdd Thing\n--------\nItem Level: 84\n", 3)
check(not asked_ and "which base" in r_.get("error", ""), f"no base and no category: no price, not the cheapest item there is ({r_})")
# pricing a stash tab: the site's limit is waited out. The items after it silently had no price
m.TR.load_items = lambda *x, **k: m.TR.parse_items(SITE_["items"])
a._lists = None
class Busy_(Site_):
    """Refuses the second search until its pause is over, or for an hour."""
    pause, wait_until, n = 0.2, 0.0, 0
    clock = staticmethod(time.time)
    def search(self, q, league, n=10):
        self.n += 1
        if self.n == 2:
            self.wait_until = time.time() + self.pause
        if time.time() < self.wait_until:
            raise m.TR.RateLimited("the trade site asks to wait 10 minutes")
        return 9, [{"amount": 5, "currency": "chaos"}], "id"
def tab_(pause):
    a.trade, a.trade.pause = Busy_(), pause
    items_ = [{"item": m.TR.parse_item(f"Item Class: Rings\nRarity: Rare\nR{i}\nAmethyst Ring\n--------\nItem Level: 84\n")}
              for i in range(3)]
    said_.clear()
    st_._price(items_, True, 2.0)
    return [it["price"] for it in items_]
sv_nin, m._ninja_exchange = m._ninja_exchange, (lambda *x: {})
sv_after, st_.after = st_.after, (lambda ms, f=None, *x: f and f())
sv_cfg, st_.scan_note.config = st_.scan_note.config, (lambda **k: said_.append(k.get("text", "")))
sv_trade, a.trade = a.trade, None
a.stop_event.clear()
check(tab_(0.2) == [5.0] * 3 and any("carrying on in" in t for t in said_), f"stash prices: a short limit is waited out ({said_})")
check(tab_(3600) == [5.0, None, None] and "2 items have no price: the trade site asks to wait 10 minutes." in st_.price_gap, f"a long one ends the pricing and says so, and how long ({st_.price_gap})")
# "vendor" only for a price of the item itself: not for another version of a unique, one with unread modifiers, or money
a.trade = Site_()
m._ninja_exchange = lambda *x: {"Orb of Alteration": 0.2, "Divine Orb": 200.0}
asked_.clear()
found_[:] = [0, 9, 9, 9]
its_ = [{"item": m.TR.parse_item(t)} for t in (
    FLAME_, "Item Class: Rings\nRarity: Rare\nA\nAmethyst Ring\n--------\nItem Level: 84\n--------\n+75 to maximum Life\nSome new stat 5\n",
    "Item Class: Rings\nRarity: Rare\nA\nAmethyst Ring\n--------\nItem Level: 84\n--------\n+75 to maximum Life\n",
    "Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n--------\nStack Size: 1/20\n",
    "Item Class: Stackable Currency\nRarity: Currency\nDivine Orb\n--------\nStack Size: 1/20\n")]
st_._price(its_, True, 10.0)
check([(it["price"], it["adv"]) for it in its_] == [(5.0, "?"), (5.0, "?"), (5.0, "vendor"), (1.0, "keep"), (200.0, "sell")],
      f"stash advice ({[(it['price'], it['adv']) for it in its_]})")
# Threads took the place of scarabs in 3.30. poe.ninja has them in a list of their own, and its scarab list is empty (looked up 2026-12-23)
m._ninja_exchange = lambda league, kind, *x: {"Thread": {"Ultimatum Thread": 2.01}}.get(kind, {})
its_ = [{"item": m.TR.parse_item("Item Class: Map Fragments\r\nRarity: Normal\r\nUltimatum Thread\r\n--------\r\nStack Size: 25/100\r\n--------\r\n"
                                 "Threads an Ultimatum Encounter into an Area\r\n--------\r\nCan be used in a personal Map Device to add content to a Map.\r\n")}]
st_._price(its_, False, 10.0)
check(its_[0]["price"] is not None and abs(its_[0]["price"] - 50.25) < 0.001 and its_[0]["adv"] == "sell", f"25 Threads at 2.01 chaos ({its_[0]['price']}, {its_[0]['adv']})")
check("Thread" in m.FLIP_KINDS and "Scarab" not in m.FLIP_KINDS + m.NINJA_KINDS, "the Flip finder offers Threads, not scarabs")
m._ninja_exchange = lambda *x: {"Orb of Alteration": 0.2, "Divine Orb": 200.0}
# a unique is priced whatever its rolls, so a cheap one that has rolls can still be a good one (review 2026-12-22)
found_[:] = [9, 9]
UNI_ = "Item Class: Jewels\nRarity: Unique\nForbidden Flame\nCrimson Jewel\n--------\nItem Level: 84\n--------\n{ Unique Modifier }\n"
its_ = [{"item": m.TR.parse_item(t), "text": t} for t in (UNI_ + "+58(0-60) to maximum Life\n", UNI_ + "Allocates Berserker if you have the "
                                                          "matching modifier on Forbidden Flesh\n")]
st_._price(its_, True, 10.0)
check([it["adv"] for it in its_] == ["?", "vendor"], f"a unique with rolls is never 'vendor' ({[it['adv'] for it in its_]})")
# nor is a map, contract or logbook, whose modifiers aren't compared at all
found_[:] = [9] * 4
its_ = [{"item": m.TR.parse_item(t), "text": t} for t in (
    "Item Class: Maps\nRarity: Rare\nPain Desire\nMap (Tier 16)\n--------\nAtlas Drops: +55% (augmented)\n--------\nItem Level: 84\n--------\n"
    "{ Prefix Modifier \"Burning\" (Tier: 1) }\nMonsters deal 100(90-110)% extra Physical Damage as Fire\n",
    "Item Class: Contracts\nRarity: Rare\nX\nContract: Bunker\n--------\nArea Level: 83\n--------\nItem Level: 83\n",
    "Item Class: Expedition Logbooks\nRarity: Rare\nX\nExpedition Logbook\n--------\nArea Level: 83\n--------\nItem Level: 83\n", RING_)]
st_._price(its_, True, 10.0)
check([(it["price"], it["adv"], bool(it.get("other"))) for it in its_] == [(5.0, "?", True)] * 3 + [(5.0, "vendor", False)],
      f"a map, contract or logbook is never 'vendor' ({[(it['price'], it['adv'], it.get('other')) for it in its_]})")
# a price of another version, or of only a part of the modifiers, is marked wherever it is shown
row_ = []
sv_ins, st_.tree.insert = st_.tree.insert, (lambda *x, values=(), **k: row_.append(values[2]))
st_._show([{"item": m.TR.parse_item(FLAME_), "price": 3.0, "adv": "sell", "other": o_, "first": (0, 0), "cells": [(0, 0)], "idx": n_}
           for n_, o_ in enumerate((True, False))], 2.0)
st_.tree.insert = sv_ins
check(row_ == ["3.0 c ?", "3.0 c"], f"stash list ({row_})")
a.price.history = []
for extra_ in ({"note": "x"}, {"skipped": ["x"]}, {"no_rate": "x"}, {}):
    a.price.show(dict({"name": "X", "summary": {"low": 3.0, "min": 3.0, "median": 3.0, "n": 1}, "total": 9}, **extra_))
check([h["price"][-1] for h in a.price.history] == ["?", "?", "?", "c"], f"price history ({[h['price'] for h in a.price.history]})")
a.price.history = []
a.trade, m._ninja_exchange, st_.after, st_.scan_note.config = sv_trade, sv_nin, sv_after, sv_cfg
# the planner's sell price for a cluster jewel: "Enchant: Bow Damage" is no base, the jewel and its enchant are
rows_ = []
found_[:] = [4]
asked_.clear()
a.after, sv_after = (lambda ms, f=None, *x: f and f(*x)), a.after
a.craft_value({"cls": "Large Cluster Jewels", "base": "Enchant: Bow Damage", "need": 1, "ilvl": 84,
               "wanted": [["1 Added Passive Skill is Feed the Fury"]]}, rows_.append)
check(rows_ and rows_[0].get("value") == 5.0 and asked_[0]["type"] == "Large Cluster Jewel", f"planner: cluster jewel price ({rows_}, {asked_})")
check("enchant.stat_3948993189|4" in [f["id"] for s_ in asked_[0]["stats"] for f in s_["filters"]], f"planner: with its enchant ({asked_})")
check(m.sell_terms(rows_[0]) == "lowest accepted rolls, any number of passives" and m.sell_terms({"cls": "Rings"}) == "lowest accepted rolls",
      "planner: the price says what it is for")
a.craft_value({"cls": "Small Cluster Jewels", "base": "Enchant: Dexterity", "need": 1, "ilvl": 84,
               "wanted": [["1 Added Passive Skill is Feed the Fury"]]}, rows_.append)
check(rows_[-1].get("value") is None and "Dexterity" in str(rows_[-1].get("missing")), f"planner: an enchant the site doesn't list has no price ({rows_[-1]})")
a.after = sv_after
m.TR.load_stats, m.TR.load_items, a.trade, a._currency_rates, a._league, a.overlay.popup, m.threading.Thread = sv_lists
a._lists = None
st_.after, st_.scan_note.config = sv_after, sv_cfg
a.vars["focus_guard"].set(sv_guard)
# an item you copy in the game goes into the planner while it is open. A price check copied one too, and that replaced "Your
# item" (live 2026-12-22); so did the stash reader and a run
sv_keys, sv_load, sv_aft = m.press_keys, a.planner.load_item_text, a.after
sv_wc, got_ = a.vars["watch_clip"].get(), []
a.tabs.nametowidget, a.planner.load_item_text, a.after = (lambda x: a.planner), got_.append, (lambda *x: "after#1")
a.vars["watch_clip"].set(True)
def copies_(name):
    """What the copy keys bring; the watcher looks right then, as it can in the window."""
    def keys(*k, ok=None):
        clip["text"] = f"Item Class: Rings\nRarity: Rare\n{name}\nAmethyst Ring\n--------\nItem Level: 84\n"
        a._clip_watch()
    return keys
copies_("Yours")()
check(len(got_) == 1, f"planner: an item you copied ({got_})")
a.stop_event.clear()
for name_, own_ in (("price check", a.price_check), ("stash", lambda: m.quick_copy(a)), ("run", lambda: m.read_clip(a, True))):
    m.press_keys = copies_(name_)
    own_()
    a._clip_watch()
check(len(got_) == 1, f"planner: not one the app copied ({got_[1:]})")
time.sleep(0.3)
copies_("Yours too")()
check(len(got_) == 2, "planner: your next one again")
m.press_keys, a.planner.load_item_text, a.after = sv_keys, sv_load, sv_aft
del a.tabs.nametowidget
a.vars["watch_clip"].set(sv_wc)
drain()
# the game's own explanation of a mod can go over two lines. No line of it is something a search should find
KEY_ = ("Item Class: Rings\nRarity: Rare\nX\nRuby Ring\n--------\nItem Level: 84\n--------\n{ Suffix Modifier \"of Fire\" (Tier: 1) }\nAvatar of Fire\n"
        "(50% of Physical, Cold and Lightning Damage Converted to Fire Damage.\nDeal no Non-Fire Damage)\n{ Prefix Modifier \"Virile\" (Tier: 1) }\n+78(70-79) to maximum Life\n")
for f_ in (m.normalize_item_text, m.craft_match_text):
    check("Physical" not in f_(KEY_) and "Non-Fire" not in f_(KEY_) and "Avatar of Fire" in f_(KEY_) and "maximum Life" in f_(KEY_), f"{f_.__name__}: {f_(KEY_)!r}")
check([x["text"] for x in m.recomb_parse_item(KEY_)] == ["Avatar of Fire", "+78(70-79) to maximum Life"], f"Recombinator: {m.recomb_parse_item(KEY_)}")
check([t for _k, t in m.adv_mod_blocks(KEY_)] == ["Avatar of Fire", "+78(70-79) to maximum Life"], f"wanted counts: {m.adv_mod_blocks(KEY_)}")
# the ready-made search for Tier 16 maps finds them the way the game writes it (live 2026-12-22: it found none)
T16_ = "Item Class: Maps\nRarity: Rare\nAncient Bearings\nMap (Tier 16)\n--------\nAtlas Drops: +61% (augmented)\n--------\nItem Level: 83\n"
lib_ = next(x for x in m.REGEX_LIBRARY if x[1] == "Tier 16 maps")[2]
check(all(t.search(T16_) for t in m.parse_terms(lib_)[0]), f"Tier 16 maps ({lib_})")
# the boxes over the game: the click-through style goes on the outer window, which Windows only has once it is shown.
# Set before, it went on the inner one and nothing was ever drawn (live 2026-12-22)
order_ = []
sv_top, sv_na = tk.Toplevel, m.win_noactivate
class Top_(W):
    def deiconify(self): order_.append("shown")
tk.Toplevel, m.win_noactivate = Top_, (lambda w, clickthrough=False: order_.append("style"))
m.Highlight(a).show([(1, 1, 9, 9)])
tk.Toplevel, m.win_noactivate = sv_top, sv_na
check(order_ == ["shown", "style"], f"highlight boxes: shown first, then made click-through ({order_})")
# a Horticrafting dry run uses no lifeforce: none comes off "Lifeforce you have", and none is said to be used (live
# 2026-12-22: "Lifeforce used: 200 Vivid")
h_ = a.horti
cost_ = m.HORTI_CRAFTS[max(0, h_.craft_cb.current())]["cost"]
k_life = next(iter(cost_))
said_ = []
sv_life, h_.life_lbl.config = h_.life_lbl.config, (lambda **k: said_.append(k.get("text", "")))
for dry_, left_ in ((True, "100000"), (False, str(100000 - 4 * cost_[k_life]))):
    m.DRY["on"], h_.crafts, h_._cost = dry_, 4, cost_
    a.vars["h_have_" + k_life].set("100000")
    h_.handle(("crafts", 4, {k_life: 4 * cost_[k_life]}))
    h_._spend_life()
    check(a.vars["h_have_" + k_life].get() == left_, f"lifeforce left after a {'dry ' if dry_ else ''}run ({a.vars['h_have_' + k_life].get()})")
m.DRY["on"] = False
check("used" not in said_[0] and "Lifeforce used" in said_[1], f"and what the page says ({said_})")
h_.life_lbl.config = sv_life
a.vars["h_have_" + k_life].set("")
# the wheel scrolls the page over a number box or a drop-down too (they don't react to it themselves)
sf_ = m.ScrollFrame(W())
moved_ = []
sf_._bar_on = True
sf_.canvas.yview_scroll = lambda n, what: moved_.append(n)
for cls_ in ("TSpinbox", "TCombobox", "Frame"):
    box_ = W()
    box_.winfo_class, box_.master = (lambda c=cls_: c), sf_
    sf_.winfo_containing = lambda *x, b=box_: b
    sf_._wheel(type("Ev", (), {"x_root": 1, "y_root": 1, "delta": -120})())
check(moved_ == [1, 1, 1], f"the wheel over a number box, a drop-down and the page ({moved_})")


# clicking the Pause button (or any other window) takes the game out of front: a copy at that moment brings nothing.
# The run ended with "EMPTY" or "ORB CHECK" instead of pausing (live 2026-12-22)
class Blink(Game):
    def __init__(self, *lines, at=2, pause=True, **k):
        super().__init__(*lines, **k)
        self.copies, self.blink, self.pause, self.away = 0, at, pause, 0

    def copy(self):
        self.copies += 1
        if self.copies == self.blink:
            self.away = 3                                # looks at the window before the player is back
            if self.pause:
                a.pause_event.set()
        elif not self.away:
            super().copy()

    def front(self):
        self.away = max(0, self.away - 1)
        if not self.away:
            a.pause_event.clear()
        return not self.away


def alt_go(game, **more):
    GAME[0] = game
    m._real_click = game.click
    a.stop_event.clear()
    a.pause_event.clear()
    while not a.q.empty():
        a.q.get_nowait()
    a.craft.counts = dict.fromkeys(m.CRAFT_COUNT_KEYS, 0)
    cfg = {"hold": HOLD[0], "slots": [("Item", MAP, None)], "orbs": dict.fromkeys(m.CRAFT_COUNT_KEYS, ORB), "max": dict.fromkeys(m.CRAFT_COUNT_KEYS, 20),
           "action": "stop", "stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0, "adv": False, "smart": False, "prep": False,
           "orb_check": True, "focus": False, "target_class": "", "regex": "", "final_regex": "", "settle": 0, "settle_p": 0, "settle_s": 0,
           "sides": "", "have": {}, "budget": None}
    cfg.update(more)
    a.craft._run(m.parse_terms('"pack size"')[0], [], cfg)
    return game.orbs, done_text()


MAGIC_ = "Item Class: Rings\nRarity: Magic\nRing\n--------\n{}\n"
n, msg = alt_go(Game("bad 1", "bad 2", HIT, "ruined", name="Orb of Alteration", text=MAGIC_))
check(n == 2 and "target hit" in msg, f"Alteration run ({n}, {msg!r})")
sv_f = m.game_in_focus
m.game_in_focus = lambda: GAME[0].front() if isinstance(GAME[0], Blink) else True
sv_guard = a.vars["focus_guard"].get()
for pause_ in (True, False):
    for at_ in (1, 2, 3, 4):
        why_ = f"copy {at_}, {'paused' if pause_ else 'another window'}"
        g = Blink("bad 1", "bad 2", HIT, "ruined", at=at_, pause=pause_, name="Orb of Alteration", text=MAGIC_)
        n, msg = alt_go(g, focus=True)
        check(n == 2 and "target hit" in msg and not g.lifted, f"Alteration, {why_}: waits and goes on ({n}, {msg!r})")
        g = Blink("bad 1", "bad 2", HIT, "ruined", at=at_, pause=pause_)
        check(ess_run(g, focus=True) == 2 and not g.lifted, f"Orb spam, {why_} ({g.orbs}, {done_text()!r})")
        g = Blink("bad 1", "bad 2", HIT, "ruined", at=at_, pause=pause_)
        GAME[0], m._real_click = g, g.click
        a.vars["focus_guard"].set(True)
        sv_set = a.vars["focus_guard"].set
        a.vars["focus_guard"].set = lambda v: None        # roll() turns the guard off
        roll(g)
        a.vars["focus_guard"].set = sv_set
        check(g.orbs == 2 and not g.lifted, f"Map chaos, {why_} ({g.orbs})")
g = HortiGame(*NEVER)
class BlinkHorti(Blink, HortiGame):
    pass
g = BlinkHorti("bad 1", "bad 2", HIT, "ruined", at=2)
_g, txt = horti_go(g, focus=True)
check(g.crafts == 2 and "Matched after 2 crafts" in txt, f"Horticrafting, paused during a read ({g.crafts}, {txt[-160:]})")
# stop still stops at once, whatever is being waited for
g = Blink(*NEVER, at=3, name="Orb of Alteration", text=MAGIC_)
g.front = lambda: a.stop_event.set()
n, msg = alt_go(g, focus=True)
check(n <= 1 and "topped" in msg, f"stopped while it waits ({n}, {msg!r})")


# a wait is also when the player can put another item in the slot. It has to be read before anything is used on it: an
# orb landed on an item the run had never seen (numbers review 2026-12-22)
class Swap(Game):
    """The player pauses at read number `at` (with the key, or by clicking another window, and then that copy brings
    nothing), puts `second` in the slot and resumes. blind: orbs that landed on it before it was read; wasted: all."""
    def __init__(self, *lines, at=2, key=False, second=HIT, **k):
        super().__init__(*lines, **k)
        self.copies, self.pause_at, self.key, self.second = 0, at, key, second
        self.away, self.swapped, self.seen, self.blind, self.wasted = 0, False, True, 0, 0

    def swap(self):
        self.swapped, self.seen, self.lines, self.at = True, False, (self.second, "ruined", "ruined again"), 0

    def copy(self):
        self.copies += 1
        if self.copies == self.pause_at:
            a.pause_event.set()
            if not self.key:                        # with the key: see player_back
                self.away = 3
                return
        elif self.away:
            return
        super().copy()
        if self.near(self.item_at) and clip["text"]:
            self.seen = True

    def front(self):
        if self.away:
            self.away -= 1
            if self.away == 1:
                self.swap()
            elif not self.away:
                a.pause_event.clear()
        return not self.away

    def used(self):
        return self.orbs + getattr(self, "crafts", 0)

    def click(self, *args, **k):
        was = self.used()
        super().click(*args, **k)
        if self.swapped and self.used() > was:
            self.wasted += 1
            self.blind += not self.seen


import threading


class SwapHorti(Swap, HortiGame):
    pass


def player_back(slot_):
    """The run has stopped for a pause made with the key: the player swaps the item now and resumes a moment later."""
    g_ = GAME[0]
    if isinstance(g_, Swap) and (g_.key or g_.swapped):
        threading.Timer(0.005, lambda: (g_.swapped or g_.swap(), a.pause_event.clear())).start()
    elif hasattr(g_, "back"):
        threading.Timer(0.005, lambda: (g_.back(), a.pause_event.clear())).start()
    sv_resume(slot_)


sv_resume, m.Slot.wait_resume = m.Slot.wait_resume, player_back


def map_go(g, **more):
    """Map chaos with the "game in front" check on (roll() turns it off)."""
    a.vars["focus_guard"].set(True)
    keep, a.vars["focus_guard"].set = a.vars["focus_guard"].set, lambda v: None
    GAME[0] = g
    a.pause_event.clear()
    while not a.q.empty():
        a.q.get_nowait()
    roll(g, **more)
    a.vars["focus_guard"].set = keep
    said = []
    while not a.q.empty():
        said.append(a.q.get_nowait())
    return next(("Matched" if x[0] == "match" else str(x[1]) for x in reversed(said) if x[0] in ("match", "done", "inv_done")), "")


def ess_end(g, **more):
    ess_run(g, focus=True, **more)
    return done_text()


ADV_ = "Item Class: Rings\nRarity: Rare\nX\nRuby Ring\n--------\nItem Level: 84\n--------\n{}\n"
LIFE_, FIRE_, STR_ = ('{ Prefix Modifier "Virile" (Tier: 1) }\n+100(100-114) to maximum Life', '{ Suffix Modifier "of Magma" (Tier: 1) }\n+47(46-48)% to Fire Resistance',
                      '{ Suffix Modifier "of the Titan" (Tier: 1) }\n+52(51-55) to Strength')
FX_ = {"fx_on": True, "fx_ann_pos": [ORB], "fx_exa_pos": [ORB], "fx_keep": 0, "fx_pre": 0, "fx_suf": 0, "fx_ann": 5, "fx_exa": 5,
       "fx_miss": 1, "fx_annx": False, "adv": True, "regex": '"maximum life" "fire res"'}
m.game_in_focus = lambda: GAME[0].front() if isinstance(GAME[0], (Blink, Swap)) else True
for key_ in (False, True):
    for at_ in range(1, 7):
        why_ = f"another item put in at read {at_}, paused by {'key' if key_ else 'button'}"
        for name_, g, go_ in (
                ("Map chaos", Swap(*NEVER, at=at_, key=key_), map_go),
                ("Orb spam", Swap(*NEVER, at=at_, key=key_), ess_end),
                ("Alteration", Swap(*NEVER, at=at_, key=key_, name="Orb of Alteration", text=MAGIC_), lambda g: alt_go(g, focus=True)[1]),
                ("Horticrafting", SwapHorti(*NEVER, at=at_, key=key_), lambda g: horti_go(g, focus=True)[1]),
                ("Annul fix-up", Swap("bad", "\n".join((LIFE_, FIRE_, STR_)), "\n".join((LIFE_, FIRE_, STR_.replace("+52", "+53"))), at=at_, key=key_, name="Orb of Annulment",
                                      text=ADV_, second="\n".join((LIFE_, FIRE_))), lambda g: ess_end(g, max=2, **FX_))):
            end_ = go_(g)
            check(g.swapped or name_ == "Annul fix-up" and at_ > 5, f"{name_}, {why_}: the test reached its pause ({g.copies} reads)")
            check(not g.swapped or not g.wasted and "atch" in end_ or "target hit" in end_, f"{name_}, {why_}: the finished item is read first and kept ({g.wasted} orbs on it, {g.blind} blind, {end_!r})")
        for act_ in ("regal_exalt", "regal_exalt_check", "annul_to"):
            g = Swap("bad 1", HIT, HIT + " after one orb", HIT + " after two orbs", at=at_, key=key_, second="another item", text=MAGIC_,
                     name="Orb of Alteration, Regal Orb, Exalted Orb, Orb of Annulment, Orb of Scouring")
            _n, end_ = alt_go(g, focus=True, action=act_, orb_check=False, max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 3))
            check(not g.blind, f"Alteration, {act_}, {why_}: never an orb on an unread item ({g.blind}, {end_!r})")
# the same item still there after the pause: nothing is lost, and Orb spam keeps a finished item it is started on
g = Swap("bad 1", "bad 2", HIT, "ruined", at=4, second="bad 1")
check("atch" in map_go(g) or g.used() > 1, f"Map chaos goes on after the pause ({g.used()})")
g = Game(HIT, "ruined")
check(ess_run(g) == 0 and "atch" in done_text(), f"Orb spam started on a finished item: nothing is used ({g.orbs})")


# another window in front with text selected in it: Ctrl+C copies that text, and the run took it for the item
class Foreign(Blink):
    def copy(self):
        super().copy()
        if self.copies == self.blink:
            clip["text"] = "selected text in the browser"


class ForeignHorti(Foreign, HortiGame):
    pass


for at_ in (1, 2, 3, 4):
    for name_, g, go_ in (("Map chaos", Foreign("bad 1", HIT, "the hit is gone", "bad 3", at=at_, pause=False), map_go),
                          ("Orb spam", Foreign("bad 1", HIT, "the hit is gone", "bad 3", at=at_, pause=False), ess_end),
                          ("Alteration", Foreign("bad 1", HIT, "the hit is gone", at=at_, pause=False, name="Orb of Alteration", text=MAGIC_), lambda g: alt_go(g, focus=True)[1]),
                          ("Horticrafting", ForeignHorti("bad 1", HIT, "the hit is gone", "bad 3", at=at_, pause=False), lambda g: horti_go(g, focus=True)[1])):
        end_ = go_(g)
        check(g.lines[g.at] == HIT, f"{name_}, another window's text at read {at_}: the hit is kept ({g.lines[g.at]!r}, {end_[-120:]!r})")
# Stop while a run waits: no more keys go to the window in front, and the run says that it was stopped
for name_, g, go_ in (("Map chaos", Blink(*NEVER, at=3), map_go), ("Orb spam", Blink(*NEVER, at=3), ess_end),
                      ("Alteration", Blink(*NEVER, at=3, name="Orb of Alteration", text=MAGIC_), lambda g: alt_go(g, focus=True)[1]),
                      ("Horticrafting", BlinkHorti(*NEVER, at=3), lambda g: horti_go(g, focus=True)[1])):
    g.front = lambda g=g: (a.stop_event.set(), False)[1] if g.away else True
    end_ = go_(g)
    check(g.copies == 3 and "topped" in end_[-160:], f"{name_} stopped while it waits: no more copies ({g.copies - 3}), says so ({end_[-160:]!r})")


# second review, 2026-12-22. Back in the game a moment after Resume: the copy keys went to the other window, but the game is
# in front again before the wait for the text is over. That was taken for an empty slot and ended the run
class Miss(Game):
    def __init__(self, *lines, at=2, **k):
        super().__init__(*lines, **k)
        self.copies, self.miss = 0, at

    def copy(self):
        self.copies += 1
        if self.copies != self.miss:
            super().copy()


class MissHorti(Miss, HortiGame):
    pass


for at_ in (1, 2, 3, 4, 5):
    for name_, g, go_ in (("Map chaos", Miss("bad 1", "bad 2", HIT, "ruined", at=at_), map_go), ("Orb spam", Miss("bad 1", "bad 2", HIT, "ruined", at=at_), ess_end),
                          ("Alteration", Miss("bad 1", "bad 2", HIT, "ruined", at=at_, name="Orb of Alteration", text=MAGIC_), lambda g: alt_go(g, focus=True)[1]),
                          ("Horticrafting", MissHorti("bad 1", "bad 2", HIT, "ruined", at=at_), lambda g: horti_go(g, focus=True)[1])):
        end_ = go_(g)
        check(g.lines[g.at] == HIT and ("atch" in end_ or "target hit" in end_), f"{name_}: copy {at_} brought nothing once ({g.lines[g.at]!r}, {end_[-120:]!r})")
# the game in another language: only its item text says so (Horticrafting and Orb spam worked with it before)
GERMAN = "Gegenstandsklasse: Ringe\nSeltenheit: Selten\nX\nRubinring\n--------\n{}\n"
_g, end_ = horti_go(HortiGame("bad 1", HIT, "ruined", text=GERMAN))
check("Matched after 1 craft." in end_, f"Horticrafting with a German game ({end_[-160:]!r})")
for text_, want_ in (("Gegenstandsklasse: Stapelbare Währung\nSeltenheit: Währung\nChaossphäre\n--------\nStapelgröße: 1.234/5.000\n--------\nx: 3/4", (1234, "Chaossphäre")),
                     ("Classe d'objet : Objets monétaires empilables\nRareté : Objet monétaire\nOrbe du chaos\n--------\nTaille de la pile : 7/20\n", (7, "Orbe du chaos")),
                     (GERMAN.format("+20 zu maximalem Leben"), (0, "X")),
                     ("Gegenstandsklasse: Gemmen\nSeltenheit: Gemme\nFeuerball\n--------\nFeuer, Zauber\nStufe: 20\n--------\nErfahrung: 1.234.567/2.345.678\n", (0, "Feuerball")), ("selected text: 3/4 of it", (0, "")), ("", (0, ""))):
    check(m.orb_stack(text_) == want_, f"an orb stack in another language ({m.orb_stack(text_)}, {want_})")


class German(Game):
    def copy(self):
        super().copy()
        clip["text"] = clip["text"].replace("Item Class: Stackable Currency\nRarity: Currency", "Gegenstandsklasse: Stapelbare Währung\nSeltenheit: Währung").replace("Stack Size", "Stapelgröße")


g = German("bad 1", HIT, "ruined", text=GERMAN)
n = ess_run(g)
check(n == 1 and "Matched after" in done_text(), f"Orb spam with a German game ({n})")
g = German(HIT, "ruined", text=GERMAN)
n = ess_run(g)
check(n == 0 and "already matches" in done_text(), f"... and a finished item is kept there too ({n})")


class TwoOrbs(Swap):
    """An essence at ORB and a Scouring Orb at (30, 30); the lines are whole items."""
    def click(self, *args, button="left", **k):
        if button == "right" and abs(self.mouse[0] - 30) <= 4:
            events.append((button, frozenset(keys_down)))
            self.held = "shift" not in keys_down
        else:
            super().click(*args, button=button, **k)

    def copy(self):
        if abs(self.mouse[0] - 30) <= 4 and self.copies + 1 != self.pause_at and not self.away:
            self.copies += 1
            clip["text"] = currency("Orb of Scouring", 20)
        else:
            super().copy()


# essences that only work on Normal items: the item is scoured in between. One put in while the scoured one is read is new too
ITEM_ = "Item Class: Rings\nRarity: {}\nX\nRuby Ring\n--------\n{}\n"
for key_ in (False, True):
    for at_ in range(1, 9):
        g = TwoOrbs(*[ITEM_.format(*x) for x in (("Rare", "bad 1"), ("Normal", ""), ("Rare", "bad 2"), ("Normal", ""), ("Rare", "bad 3"), ("Normal", ""), ("Rare", "bad 4"))],
                    at=at_, key=key_, second=ITEM_.format("Rare", HIT), text="{}", name="Wailing Essence of Greed")
        ess_run(g, focus=True, chaos=False, mode="scour", max=3)
        end_ = done_text()
        check(g.swapped and not g.wasted and "atche" in end_, f"Essence with Scouring, a finished item put in at read {at_}, {'key' if key_ else 'button'} ({g.wasted} orbs on it, {end_!r})")
# the essence's own stack is read like everything else: while another window was in front it wasn't, and every try was scoured
g = Blink(*[ITEM_.format("Rare", x) for x in ("bad 1", "bad 2", HIT, "ruined")], at=1, pause=False, text="{}", name="Deafening Essence of Greed")
ess_run(g, focus=True, chaos=False, mode="auto")
end_ = done_text()
check("0 scours" in end_ and "Matched after 2" in end_, f"Essence, started while another window was in front ({end_!r})")
# "already matches" is about the item that is there now
g = Swap(HIT, "ruined", at=1, key=True, second="bad 1")
end_ = ess_end(g)
check("already matches" not in end_ and g.used() > 0, f"Orb spam: the finished item was taken out in the pause ({end_!r}, {g.used()})")
# a budget that runs out ends the run after the item is looked at, not before
sv_prices = {k_: a.vars[k_].get() for k_ in ("c_price_mode", "c_price_alt", "c_price_regal", "c_price_exalt")}
a.vars["c_price_mode"].set("each")
a.vars["c_price_alt"].set("0.1")
a.vars["c_price_regal"].set("1")
a.vars["c_price_exalt"].set("8")
g = Game("bad 1", "bad 2", HIT, HIT + " after the Regal", text=MAGIC_, name="Orb of Alteration, Regal Orb")
n, end_ = alt_go(g, action="regal", budget=1.2, orb_check=False)
check(n == 3 and "target hit after 2 Alterations" in end_ and "Budget reached" in end_, f"budget reached with the Regal Orb: the finished item is reported ({n}, {end_!r})")
g = Game("bad 1", "bad 2", HIT, "ruined", text=MAGIC_, name="Orb of Alteration, Regal Orb")
n, end_ = alt_go(g, action="regal", budget=0.2, orb_check=False)
check(n == 2 and "Regal" in end_ and "Budget reached" in end_, f"budget reached before the Regal Orb: the run says what is left to do ({n}, {end_!r})")
h_ = m.history_load()[-1]
check((h_["result"], h_["hits"]) == ("MATCH", 1) and HIT in h_["items"], f"... and that the target was hit ({h_['result']}, {h_['hits']})")
# "own results for this target" count every time the target came up, whatever was done with it: "keep every hit" counted 1 hit a run
def own_rows(go, tab, kind, between=lambda: None):
    """([(target, orb and item, tries, hits)] that a run adds to the own results, what the page's log says about them)."""
    def filed():
        try:
            return [json.loads(ln) for ln in open(m.CRAFT_RESULTS_FILE, encoding="utf-8")]
        except OSError:
            return []
    said_, log_, before_ = [], [], len(filed())
    sv_q, sv_log = a.q, tab._log
    a.q = type("Q", (), {"put": lambda s_, x: said_.append(x), "empty": lambda s_: True, "get_nowait": sv_q.get_nowait})()
    tab._log = lambda text, *x: log_.append(text)
    try:
        go()
        between()
        for x in said_:
            if x[0] == kind:
                tab.handle(x[1:])
    finally:
        a.q, tab._log = sv_q, sv_log
    return [(r["key"], r.get("made", ""), r["tries"], r["hits"]) for r in filed()[before_:]], [ln for ln in log_ if "own results" in ln]


def own_go(game, **more):
    """(Alterations, hits) that a run adds to the own results."""
    rows_, _said = own_rows(lambda: alt_go(game, **more), a.craft, "craft")
    return rows_[-1][2:] if rows_ else None


MIX_ = "Item Class: Rings\n{}\n"
NORMAL_, MAG_ = "Rarity: Normal\nRing\n--------\nplain", "Rarity: Magic\nRing\n--------\n"
g = Game(MAG_ + "bad", MAG_ + HIT, NORMAL_, MAG_ + "bad", MAG_ + HIT, NORMAL_, MAG_ + "bad", MAG_ + "worse", text=MIX_, name="Orb of Alteration")
got_ = own_go(g, action="scour", orb_check=False, max=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, 20), scour=2, alt=1), stall=9)
check(got_ == (3, 2), f"own results, keep every hit: 2 hits in 3 Alterations ({got_})")
got_ = own_go(Game("bad 1", "bad 2", HIT, "ruined", text=MAGIC_, name="Orb of Alteration"))
check(got_ == (2, 1), f"own results, stop at the hit ({got_})")
class StopAtHit(Game):
    """Stop is pressed when the item is copied with the target on it."""
    def copy(self):
        super().copy()
        if HIT in clip["text"]:
            a.stop_event.set()


g = StopAtHit("bad 1", "bad 2", HIT, "ruined", text=MAGIC_, name="Orb of Alteration")
n, end_ = alt_go(g, action="regal", orb_check=False)
h_ = m.history_load()[-1]
check(n == 2 and h_["result"] == "STOPPED" and (h_["hits"] == 1) == ("target" in end_), f"stopped right at a hit: the history has it when the run saw it ({n}, {end_!r}, {h_['hits']})")
got_ = own_go(Game("bad 1", "bad 2", "bad 3", text=MAGIC_, name="Orb of Alteration", stack=2), orb_check=False)
check(got_ == (2, 0), f"own results, no hit ({got_})")
g = Game("bad 1", "bad 2", HIT, "ruined", text=MAGIC_, name="Orb of Alteration")
n, end_ = alt_go(g, action="regal", orb_check=False, orbs=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, ORB), regal=(30, 30)))
h_ = m.history_load()[-1]
check(n == 2 and "arget hit" in end_ and "Regal Orb" in end_ and h_["hits"] == 1, f"the same when there is no Regal Orb ({n}, {end_!r}, {h_['hits']})")
g = Game(MAG_ + "bad", MAG_ + HIT, "Rarity: Rare\nRing\n--------\n" + HIT + "\nnew modifier", "ruined", text=MIX_, name="Orb of Alteration, Regal Orb")
n, end_ = alt_go(g, action="regal_exalt", orb_check=False, orbs=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, ORB), exalt=(30, 30)))
h_ = m.history_load()[-1]
check(n == 2 and "arget hit" in end_ and "Exalted Orb" in end_ and "new modifier" in h_["items"], f"no Exalted Orb after the Regal: the item as it is now ({n}, {end_!r}, {h_['items'][-40:]!r})")
g = Game("bad 1", "bad 2", HIT, "ruined", text=MAGIC_, name="Orb of Alteration, Regal Orb")
n, end_ = alt_go(g, action="regal", orb_check=False, have={"regal": 0})
check(n == 2 and "arget hit" in end_ and m.history_load()[-1]["hits"] == 1, f"... or none left under In stash ({n}, {end_!r})")
g = Game(*NEVER, text=MAGIC_, name="Orb of Alteration", stack=3)
n, end_ = alt_go(g, orb_check=False)
check(n == 3 and "arget hit" not in end_ and m.history_load()[-1]["hits"] == 0, f"... but not without a hit ({end_!r})")
g = Game(*NEVER, text=MAGIC_, name="Orb of Alteration")
n, end_ = alt_go(g, budget=0.5, orb_check=False)
check(n == 5 and "Budget reached" in end_, f"a budget is never passed ({n}, {end_!r})")
# an Annulment or Exalted Orb of a fix-up counts from the click, also when Stop comes right after it
for name_, run_ in (("Orb spam", lambda g, f_: ess_run(g, **dict(FX_, fx_exa_pos=[(30, 30)], regex='"maximum life" "fire res"'))),
                    ("Horticrafting", lambda g, f_: horti_go(g, **dict(FX_, fx_exa_pos=[(30, 30)], regex='"maximum life" "fire res"')))):
    g = (TwoOrbs if name_ == "Orb spam" else type("TwoHorti", (TwoOrbs, HortiGame), {}))(*[ADV_.format(x) for x in (LIFE_, LIFE_ + "\n" + STR_, "bad 2", "bad 3")], at=99, text="{}", name="Chaos Orb")
    g.on_click = lambda g=g: g.held and abs(g.mouse[0] - 50) <= 4 and g.at >= (1 if name_ == "Orb spam" else 0) and a.stop_event.set()
    real_copy = g.copy
    g.copy = lambda g=g, real_copy=real_copy: clip.update(text=currency("Exalted Orb", 20)) if abs(g.mouse[0] - 30) <= 4 else real_copy()
    run_(g, None)
    h_ = m.history_load()[-1]["counts"]
    exa_ = g.used() - (h_.get("orb") or 0) - (h_.get("crafts") or 0)
    check(exa_ == h_["exalt"] == 1, f"{name_}: Stop right after a fix-up's Exalted Orb ({exa_} used, {h_})")
# the fix-up's last affordable orb finishes the item: it is kept, and nothing more is used
for name_, run_ in (("Orb spam", ess_run), ("Horticrafting", horti_go)):
    g = (TwoOrbs if name_ == "Orb spam" else type("TwoHorti", (TwoOrbs, HortiGame), {}))(
        *[ADV_.format(x) for x in ("bad 1", LIFE_, LIFE_ + "\n" + FIRE_, "ruined", "ruined again")][name_ != "Orb spam":], at=99, text="{}", name="Chaos Orb")
    real_copy = g.copy
    g.copy = lambda g=g, real_copy=real_copy: clip.update(text=currency("Exalted Orb", 20)) if abs(g.mouse[0] - 30) <= 4 else real_copy()
    out_ = run_(g, **dict(FX_, fx_exa_pos=[(30, 30)], regex='"maximum life" "fire res"', budget=8.0))
    end_ = out_[1] if isinstance(out_, tuple) else done_text()
    check("Matched after" in end_ and "1 exalt." in end_ and "ruined" not in g.lines[g.at], f"{name_}: the budget's last orb finishes the item ({end_[-200:]!r})")
for k_, v_ in sv_prices.items():
    a.vars[k_].set(v_)
# a map put in during a pause is not one of the run's results
a.stop_event.clear()
sv_add, kept_ = m.sample_add, []
m.sample_add = kept_.append
for at_ in range(1, 8):
    g = Swap(*NEVER, at=at_, second="put in by the player")
    map_go(g)
    check(g.swapped and not any("put in by" in t for t in kept_), f"map samples: only maps the run rolled ({at_}, {[t[-24:] for t in kept_][-4:]})")
check(any("bad 1" in t for t in kept_), "map samples: those are kept")
m.sample_add = sv_add
# the last orb's map is looked at too: at the orb limit, and with "stop after N orbs without a match" (Dashboard)
# Delirium Orbs reroll maps too, but one suffix is always theirs: such a map says nothing about Chaos Orbs, so it isn't one
# of the samples the map odds are counted on (live 2026-12-22)
MAP_ADV_ = ("Item Class: Maps\nRarity: Rare\nVoid Navigation\nMap (Tier 14)\n--------\nAtlas Drops: +42% (augmented)\n--------\nItem Level: 83\n--------\n"
            "{ Prefix Modifier \"Parrying\" (Tier: 1) }\nMonsters have +50% chance to Block Attack Damage\n"
            "{ Suffix Modifier \"of Exposure\" (Tier: 1) }\nPlayers have -20% to all maximum Resistances\n")
MAD_ = "{ Rare-only Suffix Modifier \"of Madness\" }\nPlayers in Area are 100% Delirious \u2014 Unscalable Value\nDelirium Reward Type: Jewellery \u2014 Unscalable Value\n"
check(len(m.map_sample(MAP_ADV_)["m"]) == 2, "a map rolled with a Chaos Orb is a sample")
check(m.map_sample(MAP_ADV_ + MAD_) is None, "one rolled with a Delirium Orb isn't")
sv_rows = m.SAMPLES["rows"]
with open(m.SAMPLES_FILE, "w", encoding="utf-8") as f_:
    for mods_ in ([["P", ["a"]]], [["S", ["players in area are #% delirious", "delirium reward type: jewellery"]]]):
        f_.write(json.dumps({"t": "T14", "st": {}, "m": mods_}) + "\n")
m.SAMPLES["rows"] = None
check([r_["m"] for r_ in m.samples_load()] == [[["P", ["a"]]]], f"... nor when it's in the file already ({m.samples_load()})")
os.remove(m.SAMPLES_FILE)
m.SAMPLES["rows"] = sv_rows


class Bag(Game):
    """Maps next to each other in the inventory, each with its own lines."""
    def __init__(self, *maps, **k):
        super().__init__("", **k)
        self.maps = [[list(x), 0] for x in maps]

    def here(self):
        return next((x for i, x in enumerate(self.maps) if abs(self.mouse[0] - 10 * i) <= 4 and abs(self.mouse[1]) <= 4), None)

    def click(self, *args, button="left", **k):
        x = self.here()
        if button == "left" and x:
            events.append((button, frozenset(keys_down)))
            if self.held:
                self.held, self.orbs, self.stack, x[1] = "shift" in keys_down, self.orbs + 1, self.stack - 1, min(x[1] + 1, len(x[0]) - 1)
            else:
                self.lifted = self.lifted or "shift" not in keys_down
        else:
            super().click(*args, button=button, **k)

    def copy(self):
        x = self.here()
        if x:
            clip["text"] = ITEM.format(x[0][x[1]])
        else:
            super().copy()


four_ = ("bad 1", "bad 2", "bad 3", HIT, "ruined")
g = Game(*four_)
end_ = map_go(g, max_rolls=3)
check(g.orbs == 3 and end_ == "Matched", f"the map after the last orb of the limit is looked at ({g.orbs}, {end_!r})")
bag_ = {"mode": "inventory", "slots": {(0, 0), (0, 1)}}
g = Bag(four_, NEVER)
end_ = map_go(g, max_rolls=3, **bag_)
check(g.orbs == 3 and "Roll limit reached at Slot 1,2. 1 match(es)" in end_, f"... in the inventory too ({g.orbs}, {end_!r})")
a.vars["dry_stop"].set(3)
a._dry_note()
g = Game(*four_)
end_ = map_go(g)
check(g.orbs == 3 and end_ == "Matched", f"stop after 3 orbs without a match: the third one's map is looked at ({g.orbs}, {end_!r})")
g = Game(*NEVER)
end_ = map_go(g)
check(g.orbs == 3 and "3 Chaos Orbs in a row without a match" in end_, f"... then it stops ({g.orbs}, {end_!r})")
g = Bag(four_, NEVER)
end_ = map_go(g, **bag_)
check(g.orbs == 6 and "3 Chaos Orbs in a row" in end_ and "1 match(es), 6 chaos" in end_, f"... and a match starts the count again ({g.orbs}, {end_!r})")
a.vars["dry_stop"].set(0)
a._dry_note()
# an unidentified map can't be counted either. In the inventory it's skipped like a corrupted one, and the maps after it get their orbs
named_ = lambda n, more="": "\n".join(f'{{ Prefix Modifier "P{i}" }}\n{10 + i}% more Monster Life' for i in range(n)) + more
g = Bag(("Unidentified\n--------\nCorrupted",), ("Unidentified",), (named_(3), named_(3, " a"), named_(1), "ruined"))
end_ = map_go(g, terms='"!reflect"', pre="2", mode="inventory", slots={(0, 0), (0, 1), (0, 2)})
check(g.orbs == 2 and "1 match(es), 0 gave up, 2 skipped" in end_, f"unidentified maps are skipped when prefixes are counted ({g.orbs}, {end_!r})")
g = Game("Unidentified")
end_ = map_go(g, terms='"!reflect"', pre="2")
check(g.orbs == 0 and "Identify it first" in end_, f"... and alone it says what to do ({g.orbs}, {end_!r})")
# "Your own results" belong to the target, the orb and the item: the same regex with 6 essences and 8 Eldritch Embers became
# "none in 14 orbs" (in the game, 2026-12-23), and a regex typed during the run got the results of the one it was started with
CORAL_ = "Item Class: Rings\nRarity: Rare\nDoom Loop\nCoral Ring\n--------\nItem Level: 84\n--------\n{}\n"
ON_CORAL = "Coral Ring, item level 84"
rows_, said_ = own_rows(lambda: ess_run(Game("bad 1", "bad 2", "bad 3", HIT, "ruined", text=CORAL_, name="Lesser Eldritch Ember")), a.essence, "essence")
check(rows_ == [('"pack size"', f"with Lesser Eldritch Ember on {ON_CORAL}", 3, 1)], f"own results, Orb spam ({rows_})")
a.vars["e_chaos"].set(False)
rows_, said_ = own_rows(lambda: ess_run(Game(*NEVER, text=CORAL_, name="Deafening Essence of Greed"), chaos=False, max=2), a.essence, "essence", lambda: a.vars["e_regex"].set('"another target"'))
check(rows_ == [('"pack size"', f"with Deafening Essence of Greed on {ON_CORAL}", 2, 0)] and said_ == [f"Your own results for this target with Deafening Essence of Greed on {ON_CORAL}: none in 2 essences so far."],
      f"own results, essences, and another regex typed during the run ({rows_}, {said_})")
rows_, said_ = own_rows(lambda: ess_run(Game(*NEVER, text=CORAL_), max=2, settle=1, regex='"pack size" "zzz"', **{k: v for k, v in FX_.items() if k != "regex"}), a.essence, "essence")
check(rows_ == [('"pack size" "zzz"|at least 1', f"with Chaos Orb and the fix-up on {ON_CORAL}", 2, 0)], f"own results: need at least and the fix-up are part of the target ({rows_})")
rows_, said_ = own_rows(lambda: ess_run(Game(HIT, "ruined", text=CORAL_)), a.essence, "essence")
check(not rows_ and not said_, f"own results: an item that was finished already is not a result ({rows_})")
for at_ in range(1, 7):
    for tab_, kind_, go_ in ((a.essence, "essence", lambda: ess_end(g)), (a.horti, "horti", lambda: horti_go(g, focus=True)), (a.craft, "craft", lambda: alt_go(g, focus=True))):
        g = SwapHorti(*NEVER, at=at_, key=True, text=CORAL_ if kind_ != "craft" else CORAL_.replace("Rare\nDoom Loop", "Magic"), name="Orb of Alteration" if kind_ == "craft" else "Chaos Orb")
        rows_, said_ = own_rows(go_, tab_, kind_)
        check(g.swapped and not any(r_[3] for r_ in rows_) and sum(r_[2] for r_ in rows_) in (g.used() - 1, g.used()),
              f"own results, {kind_}: a finished item put in during a pause at read {at_} is not a hit, and the try before it isn't counted ({rows_}, {g.used()} used)")
rows_, said_ = own_rows(lambda: horti_go(HortiGame("bad 1", "bad 2", HIT, text=CORAL_), craft="Reforge a Rare item with a Fire modifier"), a.horti, "horti")
check(rows_ == [('"pack size"', f"with Reforge a Rare item with a Fire modifier on {ON_CORAL}", 2, 1)], f"own results, Horticrafting ({rows_})")
rows_, said_ = own_rows(lambda: alt_go(Game("bad 1", "bad 2", HIT, text=CORAL_.replace("Rare\nDoom Loop", "Magic"), name="Orb of Alteration"), regex='"pack size"'), a.craft, "craft")
check(rows_ == [('"pack size"', f"on {ON_CORAL}", 2, 1)] and said_[0].startswith(f"Your own results for this target on {ON_CORAL}: "), f"own results, Alterations ({rows_}, {said_})")
# a click that changed nothing is no try: a run that ended because the lifeforce was out filed its last 4 clicks as misses (number check 2026-12-23)
for tab_, kind_, go_ in ((a.essence, "essence", lambda: ess_run(Game("bad 1", "bad 2", "bad 3", text=CORAL_))), (a.essence, "essence", lambda: ess_run(Game("bad 1", "bad 2", "bad 3", text=CORAL_, name="Shrieking Essence of Woe"), chaos=False)),
                         (a.horti, "horti", lambda: horti_go(HortiGame("bad 1", "bad 2", "bad 3", text=CORAL_))),
                         (a.craft, "craft", lambda: alt_go(Game("bad 1", "bad 2", "bad 3", text=CORAL_.replace("Rare\nDoom Loop", "Magic"), name="Orb of Alteration")))):
    rows_, said_ = own_rows(go_, tab_, kind_)
    check([r_[2:] for r_ in rows_] == [(2, 0)], f"own results, {kind_}: the clicks that did nothing at the end are no tries ({rows_})")
# the line under the target box follows what is typed, as on the Alteration page (it still said "1 target term(s)" after a second one)
for tab_, key_ in ((a.essence, "e_regex"), (a.horti, "h_regex")):
    seen_ = []
    sv_lbl, tab_.regex_status = tab_.regex_status, type("L", (), {"config": lambda s_, **k: seen_.append(k.get("text"))})()
    a.vars[key_].set('"life" "fire"')
    for call_ in getattr(a.vars[key_], "listeners", []):
        call_()
    check(seen_ and seen_[-1].startswith("2 target"), f"{key_}: the target line is refreshed while typing ({seen_})")
    tab_.regex_status = sv_lbl
# one of something is written as one
for go_, want_ in ((lambda: ess_run(Game(*NEVER, name="Shrieking Essence of Woe"), max=1, chaos=False), "maximum of 1 essence."), (lambda: ess_run(Game(*NEVER), max=1), "maximum of 1 orb."),
                   (lambda: ess_run(Game("bad", HIT, "ruined", name="Shrieking Essence of Woe"), chaos=False), "after 1 essence and 0 scours."), (lambda: alt_go(Game("bad", HIT, "ruined", text=MAGIC_, name="Orb of Alteration")), "after 1 Alteration.")):
    go_()
    a.essence and check(want_ in (end_ := done_text()) or want_ in str(m.history_load()[-1]["detail"]), f"{want_!r} ({end_!r}, {m.history_load()[-1]['detail']!r})")
# what was picked when the run started counts, not what the boxes say when it ends: the lifeforce boxes went down by another
# craft's cost, and the counter called Embers essences
sv_thread, m.threading.Thread = m.threading.Thread, type("Idle", (), {"__init__": lambda s_, **k: None, "start": lambda s_: None, "is_alive": lambda s_: False})
sv_cur, at_ = a.horti.craft_cb, [0]
a.horti.craft_cb = type("Pick", (), {"current": lambda s_, *x: at_.__setitem__(0, x[0]) if x else at_[0], "config": lambda s_, **k: None})()
a.vars["h_regex"].set('"pack size"')
a.vars["h_have_W"].set("1000")
a.vars["h_have_V"].set("1000")
a.horti.start()
at_[0] = 1
for msg_ in (("crafts", 3, {"W": 150}), ("done", "Reached the maximum of 3 crafts.", "LIMIT", m.ACCENT)):
    a.horti.handle(msg_)
check((a.vars["h_have_W"].get(), a.vars["h_have_V"].get()) == ("850", "1000"), f"lifeforce used: the craft that ran ({a.vars['h_have_W'].get()}, {a.vars['h_have_V'].get()})")
a.vars["h_have_W"].set("")
a.vars["h_have_V"].set("")
a.horti.craft_cb = sv_cur
seen_, sv_lbl = [], a.essence.count_lbl
a.vars["e_regex"].set('"pack size"')
a.vars["e_chaos"].set(True)
a.essence.start()
a.essence.count_lbl = type("L", (), {"config": lambda s_, **k: seen_.append(k.get("text"))})()
a.vars["e_chaos"].set(False)
a.essence.handle(("counts", 4, 0))
check(seen_ == ["Orbs used: 4"], f"the counter says what the run uses ({seen_})")
a.essence.count_lbl = sv_lbl
a.essence._run_ui(False) if hasattr(a.essence, "_run_ui") else None
m.threading.Thread = sv_thread
m.game_in_focus = sv_f
a.vars["focus_guard"].set(sv_guard)
a.pause_event.clear()
a.stop_event.clear()
# ----- the orb stays in hand: Shift is held after the right-click, so each further orb is one click on the item -----
m.shift_down = lambda: "shift" in keys_down


def picks():
    """Right-clicks of the last run, and whether Shift was down at every click on the item."""
    out = sum(b == "right" for b, _k in events), all("shift" in k for b, k in events if b == "left")
    events.clear()
    return out


def pages(*lines, cls=Game, **k):
    """(page, pretend game, run) for the three pages that repeat one orb. A run returns the message it ends with."""
    return (("Map chaos", cls(*lines, **k), map_go), ("Orb spam", cls(*lines, **k), ess_end),
            ("Alteration", cls(*lines, name="Orb of Alteration", text=MAGIC_, **k), lambda g, **c: alt_go(g, focus=True, **c)[1]))


def found(end):
    return "atch" in end or "target hit" in end


HOLD[0] = True
m.game_in_focus = lambda: GAME[0].front() if isinstance(GAME[0], (Blink, Swap)) else True
for name_, g, go_ in pages(*four_):
    events.clear()
    end_ = go_(g)
    n_, all_ = picks()
    check(g.orbs == 3 and n_ == 1 and all_ and not g.lifted and found(end_), f"{name_}, orb in hand: 3 orbs, 1 right-click ({g.orbs}, {n_}, {all_}, {end_!r})")
    check(not keys_down, f"{name_}, orb in hand: Shift is let go at the end ({keys_down})")
for name_, g, go_ in pages(*NEVER, stack=3):
    end_ = go_(g)
    check(g.orbs == 3 and not g.lifted and ("stack ran out" in end_ or "used up" in end_) and not keys_down, f"{name_}, orb in hand: out of orbs ({g.orbs}, lifted={g.lifted}, {end_!r})")
for name_, g, go_ in pages(*NEVER):
    g.on_click = lambda g=g: g.orbs >= 3 and a.stop_event.set()
    end_ = go_(g)
    check(g.orbs <= 4 and "topped" in end_ and not keys_down, f"{name_}, orb in hand: Stop ({g.orbs}, {end_!r}, {keys_down})")
# the mouse in a corner of the screen ends the run, and Shift goes up although pyautogui sends no keys from there
sv_move = pg.moveTo


def corner(x=None, y=None, *a_, **k_):
    if GAME[0].orbs >= 2:
        GAME[0].mouse = (0, 0)
        raise pg.FailSafeException("corner")
    sv_move(x, y)


pg.moveTo = corner
for name_, g, go_ in pages(*NEVER):
    end_ = go_(g)
    check(g.orbs == 2 and "corner" in end_ and not keys_down and pg.FAILSAFE, f"{name_}, orb in hand: corner abort ({g.orbs}, {end_!r}, {keys_down})")
pg.moveTo = sv_move


# paused, or another window in front: Shift goes up first (it would act on that window), and the orb is picked up anew after it
class Watch(Blink):
    stuck = False

    def front(self):
        was, back_ = self.away, super().front()
        self.stuck = self.stuck or was and back_ and "shift" in keys_down
        return back_


for pause_ in (True, False):
    for at_ in range(1, 7):
        for name_, g, go_ in pages(*four_, cls=Watch, at=at_, pause=pause_):
            events.clear()
            end_ = go_(g)
            n_, all_ = picks()
            check(g.orbs == 3 and not g.lifted and all_ and n_ <= 2 and not g.stuck and found(end_), f"{name_}, orb in hand, away at read {at_} (paused: {pause_}): goes on "
                  f"({g.orbs}, {n_} right-clicks, lifted={g.lifted}, Shift stayed down: {g.stuck}, {end_!r})")
# the orbs are gone after a pause (he moved them, or used them up): their cell is looked at again before the next right-click. A right-click on an
# empty cell holds nothing, and the click after it lifts the item
class Gone(Game):
    def __init__(self, *lines, at=2, **k):
        super().__init__(*lines, **k)
        self.copies, self.pause_at, self.were = 0, at, None

    def copy(self):
        super().copy()
        self.copies += 1
        if self.copies == self.pause_at:
            a.pause_event.set()

    def back(self):                               # see player_back: he resumes a moment later
        self.stack, self.were = 0, self.orbs


for hold_ in (True, False):
    HOLD[0] = hold_
    for at_ in range(2, 7):
        for name_, g, go_ in pages(*NEVER, cls=Gone, at=at_):
            end_ = go_(g)
            check(not g.lifted and g.orbs == g.were and not keys_down, f"{name_}, orb in hand: {hold_}, the orbs are gone after a pause at read {at_}: nothing is clicked "
                  f"({g.orbs - g.were} more, lifted={g.lifted}, {end_!r}, {keys_down})")


class Other(Gone):
    """He puts another orb there in the pause. Orb spam and the Essence page take any orb, so they used that one on the item (numbers review 2026-12-25)."""
    def back(self):
        self.were, self.stack, self.name = self.orbs, 7, "Deafening Essence of Horror" if "Essence" in self.name else "Divine Orb"


ess_page_ = lambda at: ("Essences", Other(*NEVER, name="Deafening Essence of Greed", at=at), lambda g: ess_end(g, chaos=False))
for hold_ in (True, False):
    HOLD[0] = hold_
    for at_ in range(2, 7):
        for name_, g, go_ in pages(*NEVER, cls=Other, at=at_) + (ess_page_(at_),):
            end_ = go_(g)
            check(not g.lifted and g.orbs == g.were and g.name in end_ and not keys_down, f"{name_}, orb in hand: {hold_}, another orb lies there after a pause at read {at_}: it isn't used "
                  f"({g.orbs - (g.were or 0)} more, lifted={g.lifted}, {end_!r}, {keys_down})")
HOLD[0] = True
# another item put in during the pause: the same promises as without Shift
for key_ in (False, True):
    for at_ in range(1, 7):
        for name_, g, go_ in pages(*NEVER, cls=Swap, at=at_, key=key_):
            end_ = go_(g)
            check(g.swapped and not g.wasted and not g.lifted and found(end_), f"{name_}, orb in hand, another item put in at read {at_} ({g.wasted} orbs on it, lifted={g.lifted}, {end_!r})")


# the pause also counts in the middle of an orb: another item put in after the last read never gets it. Without the orb in
# hand that holds until the right-click; after it the orb is on the cursor, and it's used at once
class Mid(Swap):
    """The player pauses at mouse move number `at`, and the other item is in the slot from that moment."""
    def __init__(self, *lines, **k):
        super().__init__(*lines, **k)
        self.moves, self.at_move, self.pause_at, self.to_orb = 0, self.pause_at, 0, None

    @property
    def mouse(self):
        return self.__dict__.get("m_", (0, 0))

    @mouse.setter
    def mouse(self, v):
        self.__dict__["m_"] = v
        if "moves" in self.__dict__ and v != (0, 0):
            self.moves += 1
            if self.moves == self.at_move:
                self.to_orb = self.near(self.orb_at)
                a.pause_event.set()
                self.swap()


for hold_ in (True, False):
    HOLD[0], seen_ = hold_, 0
    for at_ in range(1, 17):
        for name_, g, go_ in pages(*NEVER, cls=Mid, at=at_):
            end_ = go_(g)
            if hold_ or g.to_orb:
                seen_ += 1
                check(g.swapped and not g.wasted and not g.lifted and found(end_), f"{name_}, orb in hand: {hold_}, paused at mouse move {at_}, another item there: no orb on it ({g.wasted}, lifted={g.lifted}, {end_!r})")
    check(seen_ >= (48 if hold_ else 9), f"enough moments were tried ({seen_})")
HOLD[0] = True


# another window comes to the front in the middle of a run: it gets no click and no copy keys (Ctrl+Shift+C opens a browser's
# developer tools), and Shift goes up at once
class Elsewhere(Game):
    """Another window is in front from mouse move number `at` on, for a second and a half."""
    def __init__(self, *lines, at=2, **k):
        super().__init__(*lines, **k)
        self.moves, self.at_move, self.until, self.stray, self.typed, self.shift = 0, at, 0, 0, 0, 0

    mouse = property(lambda self: self.__dict__.get("m_", (0, 0)), lambda self, v: self.moved(v))

    def moved(self, v):
        self.__dict__["m_"] = v
        if "at_move" in self.__dict__ and v != (0, 0):
            self.moves += 1
            if self.moves == self.at_move:
                self.until = m.time.time() + 1.5

    def front(self):
        away_ = m.time.time() < self.until
        self.shift += away_ and "shift" in keys_down
        return not away_

    def click(self, *args, **k):
        self.stray += not self.front()
        super().click(*args, **k)

    def copy(self):
        if self.front():
            super().copy()
        else:
            self.typed += 1


sv_front = m.game_in_focus
m.game_in_focus = lambda: GAME[0].front() if isinstance(GAME[0], (Blink, Swap, Elsewhere)) else True
for hold_ in (True, False):
    HOLD[0] = hold_
    for at_ in range(1, 15):
        for name_, g, go_ in pages(*four_, cls=Elsewhere, at=at_):
            end_ = go_(g)
            check(not g.stray and not g.typed and g.shift <= 2 and g.orbs == 3 and not g.lifted and found(end_) and not keys_down, f"{name_}, orb in hand: {hold_}, another window at mouse move {at_}: "
                  f"nothing goes there ({g.stray} clicks, {g.typed} copies, Shift seen down {g.shift}x, {g.orbs} orbs, lifted={g.lifted}, {end_!r}, {keys_down})")
# a window that comes and goes right when the keys would be pressed, several reads in a row: the run waits, it doesn't take the slot for empty
sv_keys = m.copy_keys
for name_, g, go_ in pages(*four_):
    n_ = [0]

    def shy(app, adv):
        n_[0] += 1
        if 3 <= n_[0] <= 7:
            app.reading = None
            return False
        return sv_keys(app, adv)

    m.copy_keys = shy
    end_ = go_(g)
    check(g.orbs == 3 and found(end_) and not g.lifted, f"{name_}: another window at 5 copies in a row ({g.orbs} orbs, {end_!r})")
m.copy_keys = sv_keys
m.game_in_focus = sv_front
HOLD[0] = True


class Tap(Game):
    """The player presses and lets go of the real Shift key: the orb is gone from the cursor."""
    def copy(self):
        super().copy()
        if self.orbs == 2 and not getattr(self, "tapped", False):
            self.tapped, self.held = True, False
            keys_down.discard("shift")


class Lost(Game):
    """The orb falls off the cursor without the program noticing: the next click changes nothing."""
    def copy(self):
        super().copy()
        if self.orbs == 1 and not getattr(self, "fell", False):
            self.fell, self.held = True, False


for cls_, why_ in ((Tap, "the player's own Shift key"), (Lost, "a click that changed nothing is followed by a new right-click")):
    for name_, g, go_ in pages(*four_, cls=cls_):
        events.clear()
        end_ = go_(g)
        n_, all_ = picks()
        check(g.orbs == 3 and n_ == 2 and all_ and not g.lifted and found(end_), f"{name_}, orb in hand: {why_} ({g.orbs}, {n_}, lifted={g.lifted}, {end_!r})")
m.shift_down = lambda: False
for name_, g, go_ in pages(*four_):
    end_ = go_(g)
    check(g.orbs == 3 and not g.lifted and found(end_) and not keys_down, f"{name_}: Shift never stays down on this PC, so each orb is picked up ({g.orbs}, lifted={g.lifted}, {end_!r})")
m.shift_down = lambda: "shift" in keys_down
g = Bag(four_, four_)
events.clear()
end_ = map_go(g, **bag_)
check(g.orbs == 6 and picks() == (1, True) and "2 match(es)" in end_, f"a bag of maps: one right-click for all of them ({g.orbs}, {end_!r})")
# an essence with Scouring in between uses two orbs in turn, so none is kept in hand; one that rerolls the Rare is
g = TwoOrbs(*[ITEM_.format(*x) for x in (("Rare", "bad 1"), ("Normal", ""), ("Rare", "bad 2"), ("Normal", ""), ("Rare", HIT), ("Normal", "ruined"))], at=99, text="{}", name="Wailing Essence of Greed")
events.clear()
end_ = ess_end(g, chaos=False, mode="scour")
check("Matched after 2 essences and 2 scours" in end_ and sum(b == "right" for b, _k in events) == 4 and not any(k for b, k in events if b == "right") and not keys_down,
      f"essence with Scouring: each orb is picked up, and Shift is only down for the click on the item ({end_!r}, {events[:4]})")
g = Game(*[ITEM_.format("Rare", x) for x in four_], text="{}", name="Deafening Essence of Greed")
events.clear()
end_ = ess_end(g, chaos=False, mode="auto")
check(g.orbs == 3 and picks() == (1, True) and "Matched after 3 essences" in end_, f"a Deafening Essence stays in hand ({g.orbs}, {end_!r})")


# Alteration page: with an Alteration in hand, Alt + click uses an Orb of Augmentation (PoE wiki; tried in the game 2026-12-22)
class Swapper(Game):
    """The lines are whole items; one that ends with AUG is only reached with an Augmentation. alt_key: what Alt + click does:
    "aug" (the game's setting), "alt" (the player gave that swap to another key) or "none"."""
    def __init__(self, *lines, alt_key="aug", augs=5, **k):
        self.hand = ""
        super().__init__(*lines, name="Orb of Alteration", text="{}", **k)
        self.alt_key, self.augs, self.done = alt_key, augs, []

    held = property(lambda self: bool(self.hand), lambda self, v: v or setattr(self, "hand", ""))

    def at_augs(self):
        return abs(self.mouse[0] - 30) <= 4 and abs(self.mouse[1] - 30) <= 4

    def click(self, *args, button="left", **k):
        events.append((button, frozenset(keys_down)))
        shift = "shift" in keys_down
        if button == "right":
            self.hand = "" if shift else "alt" if self.near(self.orb_at) and self.stack else "aug" if self.at_augs() and self.augs else ""
        elif self.near(self.item_at) and self.hand:
            kind = self.alt_key if self.hand == "alt" and "alt" in keys_down else self.hand
            if kind != "none":
                self.done.append(kind)
                nxt = self.lines[self.at + 1].endswith("AUG\n")
                self.stack, self.augs = self.stack - (kind == "alt"), self.augs - (kind == "aug" and nxt)       # no orb is used when it changes nothing
                self.at += (2 if nxt else 1) if kind == "alt" else int(nxt)
            self.hand = self.hand if shift and (self.stack if self.hand == "alt" else self.augs) else ""
        elif self.near(self.item_at) and not shift:
            self.lifted = True

    def copy(self):
        if self.at_augs():
            clip["text"] = currency("Orb of Augmentation", self.augs) if self.augs else clip["text"]
        else:
            super().copy()


def ring_(*mods, end=""):
    return "Item Class: Rings\nRarity: Magic\nRing\n--------\nItem Level: 84\n--------\n" + "".join(x + "\n" for x in mods) + end


DEX_, ALT_AUG = '{ Suffix Modifier "of the Fox" (Tier: 6) }\n+24(23-27) to Dexterity', {"adv": True, "smart": True, "smart_pair": True, "smart_open": True, "target_class": "Rings", "orb_check": False}
STEPS_ = (ring_(DEX_), ring_(STR_), ring_(LIFE_), ring_(LIFE_, FIRE_, end="AUG\n"), ring_(DEX_), ring_(LIFE_), ring_(LIFE_, FIRE_, end="AUG\n"), ring_(STR_), ring_(DEX_))


drain_ = []          # the kinds of message the last run sent


def aug_go(g, **more):
    GAME[0], m._real_click = g, g.click
    a.stop_event.clear()
    a.pause_event.clear()
    drain()
    events.clear()
    a.craft.counts = dict.fromkeys(m.CRAFT_COUNT_KEYS, 0)
    cfg = {"hold": True, "hold_alt": True, "slots": [("Item", MAP, None)], "max": dict.fromkeys(m.CRAFT_COUNT_KEYS, 20), "action": "stop", "stall": 3, "dmin": 0.0, "dmax": 0.0,
           "countdown": 0, "prep": False, "focus": True, "regex": "", "final_regex": "", "settle": 0, "settle_p": 0, "settle_s": 0, "sides": "", "have": {}, "budget": None,
           "orbs": dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, ORB), augment=(30, 30))}
    more = dict(ALT_AUG, **more)
    rx_, final_ = more.pop("rx", '"maximum life" "fire res"'), more.pop("final", "")
    a.craft._run(m.parse_terms(rx_, m.craft_match_text)[0], m.parse_terms(final_, m.craft_match_text)[0] if final_ else [], dict(cfg, **more))
    said_ = []
    while not a.q.empty():
        said_.append(a.q.get_nowait())
    drain_[:] = [x[1] for x in said_ if x[0] == "craft"]
    return next((str(x[2]) for x in reversed(said_) if x[:2] == ("craft", "done")), ""), {k: v for k, v in a.craft.counts.items() if v}


g = Swapper(*STEPS_)
end_, n_ = aug_go(g)
check(g.done == ["alt", "alt", "aug"] and n_ == {"alt": 2, "augment": 1} and "target hit" in end_ and picks()[0] == 1 and not g.lifted and not keys_down,
      f"Alt + click: an Augmentation without leaving the item ({g.done}, {n_}, {end_!r}, {keys_down})")
g = Swapper(*STEPS_)
end_, n_ = aug_go(g, hold_alt=False)
check(g.done == ["alt", "alt", "aug"] and n_ == {"alt": 2, "augment": 1} and "target hit" in end_ and picks()[0] == 2, f"... ticked off: the Augmentation is picked up ({g.done}, {n_}, {end_!r})")
# the game lets the player give that swap to another key: Alt + click then uses an Alteration. Seen once, it isn't tried again
g = Swapper(*STEPS_, alt_key="alt")
end_, n_ = aug_go(g)
check(g.done == ["alt", "alt", "alt", "alt", "aug"] and n_ == {"alt": 4, "augment": 1} and "target hit" in end_ and not g.lifted, f"Alt is another key in the game: noticed and counted right ({g.done}, {n_}, {end_!r})")
g = Swapper(*STEPS_, alt_key="none")
end_, n_ = aug_go(g)
check(g.done == ["alt", "alt", "aug"] and n_ == {"alt": 2, "augment": 1} and "target hit" in end_ and not g.lifted, f"Alt + click does nothing: the Augmentation is picked up instead ({g.done}, {n_}, {end_!r})")
# "Augment, then check" uses the orb on the finished item: never by Alt + click before that has worked once in this run, and only when
# there is room for a modifier (numbers review 2026-12-22: Alt + click on another key rerolled the hit, and the run said MATCH)
ONE_ = (ring_(DEX_), ring_(LIFE_), ring_(LIFE_, FIRE_, end="AUG\n"), ring_(STR_), ring_(DEX_), ring_(STR_))
TWO_ = (ring_(DEX_), ring_(LIFE_, STR_), ring_(DEX_), ring_(STR_), ring_(LIFE_), ring_(LIFE_, FIRE_, end="AUG\n"), ring_(DEX_))
for key_ in ("aug", "alt", "none"):
    for hold_ in (True, False):
        g = Swapper(*ONE_, alt_key=key_)
        end_, n_ = aug_go(g, rx='"maximum life"', action="augment", hold=hold_, smart=False)
        check(g.done == ["alt", "aug"] and n_ == {"alt": 1, "augment": 1} and "done after" in end_ and "maximum Life" in g.lines[g.at], f"augment the hit, Alt + click is {key_}, orb in hand: {hold_} ({g.done}, {n_}, {end_!r})")
        g = Swapper(*TWO_, alt_key=key_)
        end_, n_ = aug_go(g, rx='"maximum life"', action="augment", hold=hold_, smart=False)
        check(g.done == ["alt"] and n_ == {"alt": 1} and "room" in end_ and "arget hit" in end_ and not drain_.count("no_alt") and m.history_load()[-1]["hits"] == 1,
              f"a hit with two modifiers has no room for a third: no orb is used on it (Alt + click is {key_}, {hold_}: {g.done}, {n_}, {end_!r}, {drain_})")
g = Swapper(*TWO_)
end_, n_ = aug_go(g, rx='"maximum life"', action="augment", final="fire res", smart=False)
check(g.done == ["alt", "alt", "alt", "alt", "aug"] and "done after" in end_ and n_ == {"alt": 4, "augment": 1}, f"... with a final regex it goes on until both are there ({g.done}, {n_}, {end_!r})")
# once Alt + click has worked in the run, the hit gets it too
PROVED_ = (ring_(LIFE_), ring_(LIFE_, STR_, end="AUG\n"), ring_(DEX_), ring_(DEX_, STR_, end="AUG\n"), ring_(LIFE_), ring_(LIFE_, FIRE_, end="AUG\n"), ring_(STR_))
for key_, rights_ in (("aug", 4), ("alt", None)):
    g = Swapper(*PROVED_, alt_key=key_)
    end_, n_ = aug_go(g, rx='"maximum life" "fire res"', action="stop")
    check("target hit" in end_ if key_ == "aug" else "maximum Life" in g.lines[g.at] or "target hit" not in end_, f"smart Augmentations, Alt + click is {key_} ({g.done}, {n_}, {end_!r})")
# a stash regex with a number, ^ or $ stops the run at the item it means: up to 1.5.0 the run rolled past it (seen in the game, 2026-12-24)
for rx_ in ('"10. to maximum life"', r'"^\+100 to max"', '"to maximum life$"', '"(?m)^virile$"'):
    g = Swapper(ring_(DEX_), ring_(STR_), ring_(LIFE_), ring_(STR_), ring_(DEX_), ring_(DEX_))
    end_, n_ = aug_go(g, rx=rx_, action="stop", smart=False)
    check("target hit" in end_ and g.at == 2 and n_ == {"alt": 2}, f"{rx_} stops at the item ({g.done}, {n_}, {end_!r})")
g = Swapper(ring_(DEX_), ring_(LIFE_), ring_(STR_), ring_(DEX_))
end_, n_ = aug_go(g, rx='"11[0-4] to maximum life"', action="stop", smart=False, max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 2))
check("target hit" not in end_ and n_ == {"alt": 2}, f"... and not at +100 when you want 110 or more ({g.done}, {n_}, {end_!r})")
# the target has to be on the item still when the run says that it's done
g = Swapper(ring_(DEX_), ring_(LIFE_, STR_), ring_(STR_), ring_(DEX_), ring_(LIFE_), ring_(LIFE_))
end_, n_ = aug_go(g, rx='"maximum life"', action="annul", hold=False, smart=False, max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 2))
check("done after" not in end_ or "maximum Life" in g.lines[g.at], f"an Annulment that takes the target away is no match ({g.done}, {end_!r}, {g.lines[g.at][-60:]!r})")


# with a final regex that one decides: annulling "life and fire resistance" down to "life" takes a part of the target away on purpose
g = Swapper(ring_(DEX_), ring_(LIFE_, FIRE_), ring_(LIFE_), ring_(STR_), ring_(DEX_))
end_, n_ = aug_go(g, action="annul", final="maximum life", hold=False, smart=False)
check("done after" in end_ and g.at == 2, f"annul down to the final regex ({g.done}, {end_!r})")
# a target whose final regex missed is no hit any more when the budget, the limit or the orbs end the run
g = Swapper(ring_(DEX_), ring_(LIFE_), ring_(LIFE_, STR_, end="AUG\n"), ring_(DEX_), ring_(STR_), stack=1)
end_, n_ = aug_go(g, rx='"maximum life"', action="augment", final="fire res", hold=False, smart=False)
h_ = m.history_load()[-1]
check(g.done == ["alt", "aug"] and h_["result"] != "MATCH" and h_["hits"] == 0, f"final regex missed, then no more Alterations: no match ({g.done}, {h_['result']}, {end_!r})")


# the mouse in the corner between Alt and its click, and another item put in right after an Alt + click that worked
class AltCorner(Swapper):
    def click(self, *args, **k):
        if "alt" in keys_down:
            self.mouse = (0, 0)
            raise pg.FailSafeException("corner")
        super().click(*args, **k)


g = AltCorner(*STEPS_)
end_, n_ = aug_go(g)
check("corner" in end_ and not keys_down, f"corner abort at the Alt + click: every key goes up ({keys_down}, {end_!r})")


class SwapAfterAlt(Swapper):
    def copy(self):
        if self.done and self.done[-1] == "aug" and not getattr(self, "paused_", False):
            self.paused_ = True
            a.pause_event.set()                        # player_back presses Resume and puts the other item in
        else:
            super().copy()

    def back(self):
        self.lines = self.lines[:self.at] + (ring_(STR_, end="other item\n"),) + self.lines[self.at + 1:]


g = SwapAfterAlt(*(STEPS_[:4] + (ring_(DEX_), ring_(STR_), ring_(DEX_), ring_(STR_), ring_(DEX_))))
end_, n_ = aug_go(g, max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 5))
check(n_ == {"alt": 5, "augment": 1} and "no_alt" not in drain_, f"another item put in right after a working Alt + click: counted right, and the swap stays on ({n_}, {g.done}, {drain_})")
g = Swapper(*STEPS_, augs=0)
end_, n_ = aug_go(g)
check("aug" not in g.done and "Augmentation" in end_ and not g.lifted, f"no Augmentation left: nothing is clicked for it ({g.done}, {end_!r})")
# an Annulment is only for an item that isn't finished yet (number check 2026-12-23: the hit was the wanted item, one Annulment took its
# only modifier away and the run went back to Alterations). One modifier can only be lost to it
for what_, act_, item_, final_, want_, used_ in (
        ("Life alone, the final regex is there already", "annul_to", ring_(LIFE_), '"maximum life" "!strength"', "final regex already", {"alt": 1}),
        ("Life and Fire, the final regex is there already", "annul_to", ring_(LIFE_, FIRE_), '"maximum life" "!strength"', "final regex already", {"alt": 1}),
        ("Annul, then check: Life alone", "annul", ring_(LIFE_), '"maximum life" "!strength"', "only one modifier", {"alt": 1}),
        ("... with a final regex that only avoids", "annul", ring_(LIFE_), '"!strength"', "only one modifier", {"alt": 1}),
        ("... without a final regex", "annul", ring_(LIFE_), "", "only one modifier", {"alt": 1})):
    g = Swapper(ring_(DEX_), item_, ring_(), ring_(STR_), ring_(DEX_))
    end_, n_ = aug_go(g, rx='"maximum life"', action=act_, final=final_, hold=False, smart=False)
    h_ = m.history_load()[-1]
    check(n_ == used_ and want_ in end_ and "maximum Life" in g.lines[g.at] and (h_["result"], h_["hits"]) == ("MATCH", 1), f"{what_}: nothing more is used on it ({n_}, {end_!r}, {h_['result']})")
for act_ in ("annul", "annul_to"):
    g = Swapper(ring_(DEX_), ring_(LIFE_), ring_(STR_), ring_(LIFE_, STR_), ring_(LIFE_), ring_(DEX_), ring_(STR_))
    end_, n_ = aug_go(g, rx='"maximum life"', action=act_, final='"maximum life" "fire res"', hold=False, smart=False, max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 4))
    check(n_.get("annul", 0) == 1 and "Annul" not in end_, f"{act_}: one modifier and the final regex isn't there: no Annulment, back to Alterations ({n_}, {end_!r})")
    g = Swapper(ring_(DEX_), ring_(LIFE_, STR_), ring_(LIFE_), ring_(DEX_))
    end_, n_ = aug_go(g, rx='"maximum life"', action=act_, final='"maximum life" "!strength"', hold=False, smart=False)
    check(n_ == {"alt": 1, "annul": 1} and "done after" in end_ and g.at == 2, f"{act_}: with two modifiers one Annulment can finish it ({n_}, {end_!r})")


# Stop in the pause right after the hit: the run says that the target is on the item, whatever would have come next
class StopInPause(Swapper):
    def copy(self):
        super().copy()
        if "maximum Life" in clip["text"] and not getattr(self, "paused_", False):
            self.paused_ = True
            a.pause_event.set()

    def back(self):
        a.stop_event.set()


for act_ in ("stop", "augment", "annul", "annul_to", "regal", "regal_check"):
    two_ = act_.startswith("annul")
    g = StopInPause(ring_(DEX_), ring_(LIFE_, STR_) if two_ else ring_(LIFE_), ring_(LIFE_), ring_(DEX_))
    end_, n_ = aug_go(g, rx='"maximum life"', action=act_, final="" if act_ == "stop" else '"maximum life" "!strength"' if two_ else '"maximum life" "fire res"', hold=False, smart=False)
    h_ = m.history_load()[-1]
    check(h_["hits"] == 1 and "target" in end_, f"{act_}: stopped in a pause at the hit, the history has the hit ({h_['result']}, {h_['hits']}, {end_!r})")
# the last Alteration of the stack leaves the hand empty: Alt + click then does nothing, which said nothing about the player's keys
g = Swapper(ring_(DEX_), ring_(LIFE_), ring_(LIFE_, FIRE_, end="AUG\n"), ring_(STR_), stack=1)
end_, n_ = aug_go(g)
check(g.done == ["alt", "aug"] and n_ == {"alt": 1, "augment": 1} and "target hit" in end_ and "no_alt" not in drain_, f"the last Alteration is used up: the Augmentation comes from its stack, the swap stays on ({g.done}, {n_}, {drain_})")
# smart Augmentations: a stat that can't roll at the item's level is no reason for one
low_ = lambda *mods: ring_(*mods).replace("Item Level: 84", "Item Level: 12")
HIGH_ = next(r for r in m.craft_data()[0]["Rings"] if r[4] == "IncreasedLife" and r[2] == "Regular")[6]                 # tier 1 life: item level 60 or more
g = Swapper(low_(DEX_), low_(STR_), low_(DEX_), low_(STR_), low_(DEX_), low_(STR_))
end_, n_ = aug_go(g, rx=f'"{HIGH_[2]}"', max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 3))
check(n_ == {"alt": 3}, f"smart augment: no orb for a prefix that needs item level {HIGH_[1]} on an item of level 12 ({n_}, {end_!r})")
g = Swapper(ring_(DEX_), ring_(DEX_, end="AUG\n"), ring_(STR_), ring_(STR_, end="AUG\n"), ring_(DEX_), ring_(DEX_, end="AUG\n"), ring_(STR_))
end_, n_ = aug_go(g, rx=f'"{HIGH_[2]}"', max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 2))
check(n_.get("augment"), f"... on one of level 84 it is used ({n_}, {end_!r})")


# bases whose implicit changes their numbers of prefixes and suffixes: that counts from the magic item's own 1 and 1 (PoE wiki, Cogwork Ring and
# Simplex Amulet, read 2026-12-23): a magic Simplex Amulet has no modifiers at all, a magic Cogwork Ring up to 2 suffixes and no prefix
named_ = lambda text, base: text.replace("Magic\nRing\n", f"Magic\n{base}\n")
g = Swapper(*[named_(ring_(), "Simplex Amulet")] * 4)
end_, n_ = aug_go(g)
check(not n_ and "can't have modifiers" in end_, f"a magic Simplex Amulet: no orb is used on it ({n_}, {end_!r})")
g = Swapper(*[named_(x, "Virile Cogwork Ring of the Fox") for x in (ring_(DEX_), ring_(STR_), ring_(DEX_), ring_(STR_), ring_(DEX_))])
end_, n_ = aug_go(g, rx=f'"{HIGH_[2]}"', max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 3))
check(n_ == {"alt": 3}, f"a magic Cogwork Ring has no room for a prefix: no Augmentation for one ({n_}, {end_!r})")
g = Swapper(*[named_(x, "Cogwork Ring of the Fox") for x in (ring_(DEX_), ring_(DEX_, FIRE_, end="AUG\n"), ring_(STR_))])
end_, n_ = aug_go(g, rx='"fire res"')
check(n_ == {"augment": 1} and "target hit" in end_, f"... but it has for a second suffix ({n_}, {end_!r})")
# two modifiers are the most on a magic item, whatever the implicit says: "+3 Prefix Modifiers allowed" on a Composite Ring makes 2 prefixes, not 4
# (PoE wiki, Composite Ring and Ratcheting Ring, read 2026-12-23)
MANA_ = '{ Prefix Modifier "Sapphire" (Tier: 3) }\n+66(65-68) to maximum Mana'
g = Swapper(*[named_(x, "Virile Composite Ring") for x in (ring_(MANA_), ring_(LIFE_, MANA_), ring_(LIFE_, MANA_, end="AUG\n"), ring_(MANA_), ring_(LIFE_))])
end_, n_ = aug_go(g, rx='"maximum life"', action="augment", smart=False)
check(n_ == {"alt": 1} and "no room for an Augmentation" in end_, f"a magic Composite Ring with two prefixes is full ({n_}, {end_!r})")


# an orb that isn't kept in hand: the game window is left and entered again between the two clicks, and the orb is gone from the cursor
class Blinked(Game):
    """The orb falls off the cursor right after the right-click number `at`. Regal Orbs are at (30, 30)."""
    def __init__(self, *lines, at=1, **k):
        super().__init__(*lines, **k)
        self.rights, self.at_right = 0, at

    def regals(self):
        return abs(self.mouse[0] - 30) <= 4 and abs(self.mouse[1] - 30) <= 4

    def click(self, *args, button="left", **k):
        super().click(*args, button=button, **k)
        if button == "right":
            self.rights += 1
            self.held = (self.held or self.regals()) and self.rights != self.at_right

    def copy(self):
        if self.regals():
            clip["text"] = currency("Regal Orb", 5)
        else:
            super().copy()


HOLD[0] = True
for at_ in (1, 2, 3):
    g = Blinked("bad 1", HIT, HIT + " after the Regal", "ruined", at=at_, text=MAGIC_, name="Orb of Alteration")
    n, end_ = alt_go(g, focus=True, action="regal", orb_check=False, orbs=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, ORB), regal=(30, 30)))
    check(not g.lifted and not keys_down and (at_ == 2 or "Regal orb used" in end_ and n == 2), f"the orb fell off the cursor after right-click {at_}: the item stays in its slot ({n}, {end_!r}, {keys_down})")
HOLD[0] = False
# number pad 5 has no name of its own while Shift is held
check(m.hk_of_key(type("K", (), {"char": None, "vk": 0x0C})()) == "clear" and m.NUMPAD["clear"] == "5", f"number pad 5 with Shift held ({m.hk_of_key(type('K', (), {'char': None, 'vk': 0x0C})())})")
# another window comes to the front while the copy keys go down: C is not pressed there
front_, sv_front2 = [True], m.game_in_focus
m.game_in_focus = lambda: front_[0]
downs_, sv_down = [], pg.keyDown
pg.keyDown = lambda k: (downs_.append(k), front_.__setitem__(0, False) if k == "ctrl" else None, sv_down(k))
a.reading = True
got_ = m.copy_keys(a, True)
pg.keyDown = sv_down
check(got_ is False and a.reading is None and "c" not in downs_ and not keys_down, f"copy keys: C isn't pressed in another window ({downs_}, {got_}, {a.reading}, {keys_down})")
a.reading, m.game_in_focus = False, sv_front2


# Horticrafting: its Annul / Exalt fix-up clicks as carefully as the other pages
class ElseHorti(Elsewhere, HortiGame):
    pass


m.game_in_focus = lambda: GAME[0].front() if isinstance(GAME[0], (Blink, Swap, Elsewhere)) else True
for at_ in range(1, 22):
    g = ElseHorti("\n".join((LIFE_, FIRE_, STR_)), "\n".join((LIFE_, FIRE_)), LIFE_, LIFE_, at=at_, text=ADV_, name="Orb of Annulment", btn=(80, 80))
    _g, end_ = horti_go(g, focus=True, max=2, fx_on=True, **{k: v for k, v in FX_.items() if k != "fx_on"})
    check(not g.stray and not g.typed and not g.lifted and "Matched after 0 crafts, 1 annul" in end_, f"Horticrafting fix-up, another window at mouse move {at_}: nothing goes there ({g.stray} clicks, {g.typed} copies, lifted={g.lifted}, {end_[-160:]!r})")
m.game_in_focus = sv_front2
HOLD[0] = False
g = Game(*four_)
events.clear()
roll(g)
check(not any("shift" in k for _b, k in events) and picks()[0] == 3, "without the tick box: a right-click for every orb, never Shift")
# the tick box: off in a dry run, and without the check that the game is in front (Shift would stay down in another window)
a.vars["hold_orb"].set(True)
a.vars["focus_guard"].set(True)
said_ = []
check(a.hold_on(lambda t, c=None: said_.append(t)) is True and not said_, "keep the orb in hand: on")
a.vars["focus_guard"].set(False)
check(a.hold_on(lambda t, c=None: said_.append(t)) is False and "active window" in said_[0], f"... needs the check that the game is in front ({said_})")
a.vars["focus_guard"].set(True)
a.vars["dry_run"].set(True)
check(a.hold_on(lambda t, c=None: None) is False, "... not in a dry run")
a.vars["dry_run"].set(False)
a.vars["hold_orb"].set(m.DEFAULTS["hold_orb"])
check(m.DEFAULTS["hold_orb"] and m.DEFAULTS["hold_alt"], "both are on unless the player unticks them (owner, 2026-12-22: on once it's proven in the game)")
# with Shift (or Ctrl) held a key's character changes: the Stop key is found by the key itself
sv_ch, m.key_char = m.key_char, lambda vk: {0x31: "1", 0x51: "q", 0xBA: ";"}.get(vk, "")
got_ = [m.hk_of_key(type("K", (), {"char": ch_, "vk": vk_})()) for ch_, vk_ in (("!", 0x31), ("Q", 0x51), ("\x11", 0x51), (":", 0xBA), ("z", 0x5A), ("1", 0x61))]
check(got_ == ["1", "q", "q", ";", "z", "1"], f"keys are found with Shift or Ctrl down ({got_})")
m.key_char = sv_ch
sv_hk, a.hk = a.hk, dict(a.hk, stop="1", pause="f10")
sv_hand = a.hand
for held_, want_ in ((True, True), (False, False)):
    a.stop_event.clear()
    a.hand = type("Hand", (), {"orb": (1, 1) if held_ else None, "tick": lambda s_: None})()
    a._on_key(type("K", (), {"name": "end"})())
    check(a.stop_event.is_set() == want_, f"number pad 1 as the Stop key, Shift held by the run: {held_} ({a.stop_event.is_set()})")
a.hk, a.hand = sv_hk, sv_hand
m.game_in_focus, m.Slot.wait_resume = sv_f, sv_resume
a.pause_event.clear()
a.stop_event.clear()
# dry run left on from last time: the Alteration page says so as soon as it opens (live 2026-12-21: the label was
# filled in before it existed, so it stayed empty until the box was ticked again)
real_config, seen_text = W.config, []
W.config = lambda self, *a_, **k: seen_text.append(k["text"]) if "text" in k else None
a.vars["dry_run"].set(True)
m.CraftTab(W(), a)
check("DRY RUN: no clicks" in seen_text, "a dry run left on is shown at the start")
a.vars["dry_run"].set(False)
W.config = real_config
# a price check that finds nothing names its key: the game may use it too
check("F7" in m.price_key_hint("f7") and "Hotkeys" in m.price_key_hint("f7") and m.price_key_hint("") == "", "price key hint")
# a wrong number in the flip boxes says so and leaves the page ready for another scan
fl_ = next(w for w in vars(a).values() if isinstance(w, m.FlipTab))
real_mv = fl_.min_val.get()
fl_.min_val.set("two")
fl_.scan()
check(not fl_._busy, "flip finder: a wrong number does not leave it scanning")
fl_.min_val.set(real_mv)
# a search with a space needs quotes, or the game looks for each word on its own
bad_rx = [r[1] for r in m.REGEX_LIBRARY if " " in r[2] and not r[2].startswith('"')]
check(not bad_rx, f"library searches with spaces are quoted ({bad_rx})")
# reading an item sets its own base and influences, not the ones left from the last plan (live test 2026-12-21: a
# pasted Two-Stone Ring was planned as an Opal Ring)
picked_ = []
real_choose = pl.base_cb.choose
pl.base_cb.choose = lambda nm: picked_.append(nm) or real_choose(nm)
real_get = pl.item_box.get
pl.item_box.get = lambda *x: ("Item Class: Body Armours\nRarity: Rare\nX\nVaal Regalia\n--------\nItem Level: 86\n--------\n"
                             "+90 to maximum Life\n+40% to Cold Resistance\n--------\nShaper Item\n")
a.vars["h_o_inf2"].set(True)
pl.cls_var.set("Rings")
pl._load_class()
pl._read_box()
check(pl.cls_var.get() == "Body Armours" and picked_[-1:] == ["Vaal Regalia"], f"read item: its type and base ({pl.cls_var.get()}, {picked_})")
check(a.vars["h_o_inf1"].get() and not a.vars["h_o_inf2"].get(), "read item: its influences")
pl.base_cb.choose, pl.item_box.get = real_choose, real_get
a.vars["h_o_inf1"].set(False)
pl._clear_item()
pl.cls_var.set("Rings")
pl._load_class()
a.vars["pl_regex"].set('"maximum life"')
pl._set_floor("maximum life", 0)
check(m.plan_floors(a.vars["pl_floors"].get()) == {}, "Any tier clears the floor")
# ----- the base you pick -----
# the list starts on the best ordinary base (Focused Amulet takes other slots than nearly every amulet), and your own pick
# is kept by its name: only its group's number was, so a restart and the other tabs made a Simplex Amulet a Focused one
def on_base(name, class_="Amulets"):
    pl.cls_var.set(class_)
    pl._class_changed()
    check(pl.base_cb.choose(name) is not None, f"{name} is in the list")
    pl._base_picked()
pl.cls_var.set("Amulets")
pl._class_changed()
check(pl.base_cb.name() == "Blue Pearl Amulet", f"the first base is an ordinary one ({pl.base_cb.name()})")
on_base("Simplex Amulet")
sig_ = pl._plan_sig()
check(a.vars["pl_base"].get() == "Simplex Amulet", f"your base is kept by name ({a.vars['pl_base'].get()})")
pl._load_class(keep_base=True)
check(pl.base_cb.name() == "Simplex Amulet", f"... over a restart ({pl.base_cb.name()})")
a.vars["h_o_class"].set("Amulets")
a.vars["h_o_base"].set("Simplex Amulet")
odds_ = m.HortiOddsWindow(a.horti)
check(odds_.base_cb.name() == "Simplex Amulet" and a.vars["h_o_base"].get() == "Simplex Amulet", f"... and in the odds windows ({odds_.base_cb.name()})")
a.vars["pl_base"].set("Focused Amulet")
pl.pull()
check(pl.base_cb.name() == "Focused Amulet" and pl._plan_sig() != sig_, f"a base picked there comes back, and is planned again ({pl.base_cb.name()})")
pl.cls_var.set("Gloves")
a.vars["pl_base"].set("2")
pl._load_class(keep_base=True)
check(pl.base_cb.name() == "Warlock Gloves", f"a number from older settings still means its group ({pl.base_cb.name()})")
a.vars["pl_class"].set("Rings")
a.vars["pl_base"].set("Cogwork Ring")
a.recomb.s_cls.set("Rings")
a.recomb._s_class(first=True)
check(a.recomb.s_base_cb.name() == "Cogwork Ring", f"the Recombinator starts on it too ({a.recomb.s_base_cb.name()})")
# an Atlas base and its influences are read from the item (it had no base, so the last item's stayed)
real_get = pl.item_box.get
pl.item_box.get = lambda *x: ("Item Class: Rings\nRarity: Rare\nX\nVermillion Ring\n--------\nItem Level: 86\n--------\n+70 to maximum Life\n--------\nShaper Item\n")
pl._read_box()
check((pl.base_cb.name(), a.vars["h_o_inf1"].get()) == ("Vermillion Ring", True), f"a Shaper Vermillion Ring ({pl.base_cb.name()}, {a.vars['h_o_inf1'].get()})")
pl.item_box.get = real_get
a.vars["h_o_inf1"].set(False)
pl._clear_item()

# ----- what a special base changes in a plan -----
jobs_, put_ = [], []
sv_ = (m.run_plan, m.planner_prices, m.threading.Thread, pl.after, pl._put, pl._auto_plan_later)
m.planner_prices = lambda lg="", **k: {"errors": [], "fossil": {}, "reson": {}, "ess": {}, "frac": 50.0, "life": None, "league": ""}
def run_plan_(j, progress=None):
    jobs_.append(j)
    return sv_[0](j, progress)
m.run_plan, m.threading.Thread = run_plan_, Now_
pl.after, pl._put, pl._auto_plan_later = (lambda ms, f=None, *x: f and f(*x)), put_.append, (lambda *x: None)
def plan_(regex, need=0):
    put_.clear()
    a.vars["pl_regex"].set(regex)
    a.vars["pl_need"].set(need)
    pl._reparse()
    pl._plan()
    return "\n".join(t for t, _tag in put_[-1])
on_base("Simplex Amulet")
sv_sim, ess_ = m.horti_simulate, []
m.horti_simulate = lambda pool, *x, **k: (ess_.append(k["k_dist"]) if k.get("craft") == "essence" else None) or sv_sim(pool, *x, **k)
said_ = plan_('"to dexterity"')
m.horti_simulate = sv_sim
check(ess_ and all(k_ == {3: 1.0} for k_ in ess_), f"planner: an essence fills its three slots ({ess_[:2]})")
check(jobs_ and (jobs_[-1]["mp"], jobs_[-1]["ms"], jobs_[-1]["kd"]) == (1, 2, {3: 1.0}), f"planner: the base's own slots ({[(j['mp'], j['ms'], j['kd']) for j in jobs_]})")
check("takes 1 prefix and 2 suffixes" in said_ and not any("Fracture" in o_["cat"] for o_ in pl._res["opts"]),
      "planner: it says so, and offers no Fracturing Orb on three mods")
said_ = plan_('"to maximum life" "increased maximum energy shield"')
check(not pl._res["opts"] and "takes 1 prefix and 2 suffixes" in said_, f"planner: two prefixes can't be made on it, and the reason is there ({said_[:300]})")
on_base("Cryonic Ring", "Rings")
said_ = plan_('"to fire resistance"')
check("Cryonic Ring" in said_ and "can't roll" in said_ and not pl._res["opts"], f"planner: no fire mods on a Cryonic Ring ({said_[:300]})")
said_ = plan_('"to cold resistance"')
check(pl._res["opts"] and "Cryonic Ring can't roll" in said_, f"... but cold ones ({said_[:200]})")
# "Add a new modifier and remove another" is for non-Influenced items (the craft's own text)
def on_item(infl):
    a.vars["h_o_inf1"].set(infl)
    pl.have, pl.frac_group, pl.have_tiers, pl.have_crafted = ["IncreasedLife", "Dexterity"], None, {}, []
    plan_('"to maximum life" "to fire resistance"')
    pl._clear_item()
    return [o_["title"] for o_ in pl._res["opts"] if "remove another" in o_["title"]]
on_base("Opal Ring", "Rings")
check(on_item(False) and not on_item(True), "planner: add and remove isn't offered on an influenced item")
a.vars["h_o_inf1"].set(False)
# the app has no Redeemer mods (yet): on such an item they take slots too, so its odds are too good. It says so
on_base("Onyx Amulet")
a.vars["h_o_inf4"].set(True)
check("no Redeemer mods" in plan_('"to dexterity"'), "planner: missing influence mods are named")
said_ = plan_('"to maximum life" "to maximum mana" "to maximum energy shield" "increased maximum energy shield"')
check(not pl._res["opts"] and "no Redeemer mods" in said_, f"... also when nothing works ({len(pl._res['opts'])}, {said_[:300]})")
check("impossible, or so rare" in said_ and "can make" not in said_, f"... which doesn't always mean that it can't be made ({said_[:300]})")
a.vars["h_o_inf4"].set(False)
a.vars["h_o_inf1"].set(True)
said_ = plan_('"to dexterity"')
check("no Shaper mods" not in said_, "planner: Shaper mods are there")
# Fracturing Orbs: "Cannot be used on Influenced or Fractured items" (their text, PoE wiki)
check(not any("Fracture" in o_["cat"] for o_ in pl._res["opts"]) and "Fracturing Orb" in said_ and "influenced" in said_, f"planner: no Fracturing Orb on an influenced item, and why ({said_[-400:]})")
a.vars["h_o_inf1"].set(False)
said_ = plan_('"to dexterity"')
check(any("Fracture" in o_["cat"] for o_ in pl._res["opts"]), "planner: on a plain one it is offered")
# the ticked influences aren't those on the item: no way starts from it, and the plan says so (numbers review 2026-12-25: it planned with modifiers that can't come)
on_base("Opal Ring", "Rings")
for line_, tick_, want_, own_ in (("Shaper Item\n", None, "", True), ("Shaper Item\n", (), "Your item has Shaper influence, and this plan is for one without influence", False),
                                  ("Shaper Item\n", (2,), "this plan is for one with Elder influence", False), ("", (1,), "Your item has no influence yet, so rerolling it never brings Shaper modifiers", False), ("", None, "", True)):
    pl.item_box.get = lambda *x, _l=line_: "Item Class: Rings\nRarity: Rare\nX\nOpal Ring\n--------\nItem Level: 86\n--------\n{ Prefix Modifier \"Robust\" (Tier: 3) }\n+80(70-84) to maximum Life\n" + ("--------\n" + _l if _l else "")
    pl._read_box()
    for k_ in range(1, 7) if tick_ is not None else ():
        a.vars[f"h_o_inf{k_}"].set(k_ in tick_)
    said_ = plan_('"to maximum life" "to fire resistance"')
    check((want_ in said_ if want_ else "Your item has" not in said_) and (not line_ and any(o_.get("own") for o_ in pl._res["opts"])) == (own_ and not line_), f"planner, {line_!r}, ticked {tick_}: {said_[:300]!r}")
# rerolls never make such an item again, and one orb can finish it: the page has that orb's chance, not "No way found" (numbers review 2026-12-25)
for k_ in range(1, 7):
    a.vars[f"h_o_inf{k_}"].set(False)
sv_sim, big_, sv_big = m.horti_simulate, [], pl.big.config
m.horti_simulate, pl.big.config = lambda pool, *x, **k: {"p": 0.0, "trials": 40000}, lambda **k: big_.append(k.get("text", ""))
m.planner_prices = lambda lg="", **k: {"errors": [], "fossil": {}, "reson": {}, "ess": {}, "frac": 50.0, "life": None, "league": "", "exalt": 12.0}
said_ = plan_('"to maximum life" "to fire resistance"')
check(big_[-1] == "Your best bet: Craft on your item with one Exalted Orb" and "% that it finishes your item (1 in " in said_ and "isn't known" in said_ and "Each attempt costs 12.0 chaos" in said_
      and "Use an Exalted Orb on your item" in said_ and "a miss can't be priced" in said_, f"planner, one orb away: {big_[-1]!r}, {said_[:900]!r}")
check(pl.next_use() == (["Exalted Orb"], "Exalted Orb"), f"... and it's the next orb to use ({pl.next_use()})")
check("takes one of the stats you want away" not in said_, "... which can't take anything away")
sv_run = m.run_plan
m.run_plan = lambda j, progress=None: [m.plan_once_option(.0075, "bench", 8.0, .668, j)]
said_ = plan_('"to maximum life" "to fire resistance"')
check(("67 of 100 times it takes one of the stats you want away", "r") in [(t.strip().rstrip("."), tag) for t, tag in put_[-1]], f"planner: a step that can ruin the item says so in red ({said_[:500]!r})")
check(big_[-1] == "No good way found" and "Do this, in order" not in said_ and "If you try it anyway:" in said_ and pl.next_use() == ([], ""), f"... and it isn't what the page tells you to do ({big_[-1]!r}, {pl.next_use()})")
m.run_plan = lambda j, progress=None: [m.plan_once_option(.3, "Add a new Cold modifier", 30.0, .2, j)]
said_ = plan_('"to maximum life" "to fire resistance"')
check(big_[-1].startswith("Your best bet: ") and "20 of 100 times" in said_ and "Do this, in order" in said_, f"... unless it's more likely to finish it ({big_[-1]!r})")
m.run_plan = sv_run
m.horti_simulate, pl.big.config = sv_sim, sv_big
m.planner_prices = lambda lg="", **k: {"errors": [], "fossil": {}, "reson": {}, "ess": {}, "frac": 50.0, "life": None, "league": ""}
pl.item_box.get = real_get
pl._clear_item()
on_base("Astrolabe Amulet")
said_ = plan_('"to dexterity"')
check("all six influences" in said_ and "no Redeemer or Hunter or Warlord mods" in said_ and jobs_[-1]["infl"] == [1, 2, 3, 4, 5, 6]
      and not any("Fracture" in o_["cat"] for o_ in pl._res["opts"]), f"planner: an Astrolabe Amulet has every influence ({said_[:400]})")
# a number in the regex counts as it does in a run (tests/test_plan_numbers.py compares the chances with pretend crafts): the plan says which tiers
# and rolls it counts, finds stats by a number that isn't at the end of a tier, and prices the lowest roll that matches
on_base("Ruby Ring", "Rings")
typed_, sv_lbl, sv_fl, chance_ = [], pl.parse_lbl.config, a.vars["pl_floors"].get(), {}
m.run_plan = lambda j, progress=None: jobs_.append(j) or []            # what goes into the calculation is enough here
def chaos_(j):
    how_ = {"marks": j["marks"], "want": {}} if j["marks"]["part"] else {"want": {g_: j["want"].get(g_) for s_ in j["sets"] for g_ in s_}, "want_any": j["sets"], "avoid": j["avoid"]}
    return m.horti_simulate(j["pool"], "chaos", need=j["need"], k_dist=j["kd"], max_p=j["mp"], max_s=j["ms"], trials=40000, min_trials=40000, **how_)["p"]
pl.parse_lbl.config = lambda **k: typed_.append(k.get("text", ""))
for regex_, floors_, want_, box_ in (('"to maximum life"', {}, "", False), ('"[789]. to maximum life"', {}, "Counted for [789]. to maximum life: T", True), ('"7. to maximum life"', {}, "% of its rolls)", True),
                                     (r'"\d+ to maximum life"', {}, "", False), (r'"\d\d\d to maximum life"', {r"\d\d\d to maximum life": 1}, "to maximum life: T1.", True),
                                     ('"to maximum life" "7. to maximum life"', {}, "Counted for 7. to maximum life: T", True), ('"to maximum life" "^essences$"', {}, "only what an essence gives", True), ('"to fire res" "!7. to maximum life"', {}, "", False)):
    a.vars["pl_floors"].set(json.dumps(floors_))
    said_ = plan_(regex_)
    chance_[regex_] = chaos_(jobs_[-1])
    check(want_ in said_ and ("Counted for" in said_) == (want_[:4] in ("Coun", "% of", "to m", "only")), f"planner, {regex_}, tiers {floors_}: {said_[:300]!r}")
    check(("only the tiers and rolls that match" in typed_[-1]) == box_ and "nothing on this" not in typed_[-1], f"planner, {regex_}, under the box: {typed_[-1]!r}")
check(abs(chance_['"to maximum life" "7. to maximum life"'] / chance_['"7. to maximum life"'] - 1) < 0.15, f"planner: a second term on the same stat that adds nothing changes nothing ({chance_})")
check(0 < chance_['"7. to maximum life"'] < chance_['"[789]. to maximum life"'] < chance_['"to maximum life"'] == chance_[r'"\d+ to maximum life"'], f"planner: fewer rolls, less chance ({chance_})")
plan_('"7[5-9] to maximum life"')
check(any("(75-79) to maximum Life" in x_ for labs__ in pl._spec["wanted"] for x_ in labs__), f"planner: the sell price is for the lowest roll that matches ({pl._spec['wanted']})")
a.vars["pl_floors"].set(sv_fl)
# a mod on your item: whether its own roll matches decides, not its tier
sv_get_, sv_have_ = pl.item_box.get, (pl.have, pl.have_tiers, pl.frac_group)
for roll_, regex_, met_, low_ in ((72, '"7. to maximum life"', 1, False), (81, '"7. to maximum life"', 0, True), (72, '"to fire res" "!7. to maximum life"', -1, False), (81, '"to fire res" "!7. to maximum life"', 0, False)):
    pl.item_box.get = lambda *x, _r=roll_: "Item Class: Rings\nRarity: Rare\nx\nRuby Ring\n--------\nItem Level: 84\n--------\n{ Prefix Modifier \"Robust\" (Tier: 3) }\n+%d(70-84) to maximum Life\n" % _r
    pl._read_box()
    plan_(regex_)
    job_ = jobs_[-1]
    on_ = job_["marks"]["on"]["IncreasedLife"][0][1]
    check(m.marks_met(job_["marks"], on_) == met_ and pl._scratch == (met_ == 1) and (pl._scratch or bool(job_["have_low"]) == low_), f"planner: +{roll_} life on the item, {regex_}: {on_}, {pl._scratch}, {job_['have_low']}")
    said_ = "\n".join(t for t, _tag in put_[-1])
    check(("has a roll that your regex doesn't match" in said_) == low_, f"... and it says so: {said_[:300]!r}")
pl.item_box.get = sv_get_
pl._clear_item()
# a fractured mod picked from the list instead: its roll isn't known, so only what all of its rolls meet counts
pl.frac_group = "IncreasedLife"
plan_('"to maximum life" "4.% to fire res"')
check(jobs_[-1]["frac"] == "IncreasedLife" and jobs_[-1]["marks"]["on"]["IncreasedLife"] == ((1.0, 1),) and not jobs_[-1]["have_unread"], f"planner: a fractured mod picked by hand counts ({jobs_[-1]['marks']['on']})")
pl.frac_group = "IncreasedLife"
plan_('"[789]. to maximum life" "to fire res"')
said_ = "\n".join(t for t, _tag in put_[-1])
check(jobs_[-1]["have_unread"] == ["IncreasedLife"] and "has a roll that isn't known" in said_, f"... and it says when its roll would matter ({jobs_[-1]['have_unread']}, {said_[:300]!r})")
pl._clear_item()
pl.parse_lbl.config = sv_lbl
m.run_plan, m.planner_prices, m.threading.Thread, pl.after, pl._put, pl._auto_plan_later = sv_

# ----- the same in the odds windows -----
def odds_on(cls_, base, win=m.HortiOddsWindow, tab=None):
    a.vars["h_o_class"].set(cls_)
    a.vars["h_o_base"].set(base)
    w = win(tab or a.horti)
    w.shown = []
    w._show = lambda big, lines: w.shown.append((big, "\n".join(t for t, _tag in lines)))
    w.after = lambda ms, f=None, *x: f and f(*x)
    return w
sv_t, m.threading.Thread = m.threading.Thread, Now_
sv_sim, sims_ = m.horti_simulate, []
def sim_(pool, *x, **k):
    sims_.append(dict(k, pool=pool))
    k.update(trials=20000, min_trials=5000, time_cap=0.3)
    return sv_sim(pool, *x, **k)
m.horti_simulate = sim_
fire_ = next(i for i, c in enumerate(m.HORTI_CRAFTS) if c["model"] == ("reforge", "fire"))
def odds_want(w, *groups, craft=fire_):
    w.craft_cb.current(craft)
    w._craft_changed()
    w.states.clear()
    for g in groups:
        w.states[g] = {"w": 0}
w = odds_on("Rings", "Cryonic Ring")
check(not [e for e in w.pool.entries if e[2] & {"fire", "lightning", "chaos", "physical"}], "odds window: a Cryonic Ring's own mods")
odds_want(w, "IncreasedLife")
w._calc()
check("Cryonic Ring can't roll" in w.shown[-1][1], f"... and it says so ({w.shown[-1]})")
w = odds_on("Amulets", "Simplex Amulet")
odds_want(w, "Dexterity")
w._calc()
check((sims_[-1]["max_p"], sims_[-1]["max_s"]) == (1, 2) and "takes 1 prefix and 2 suffixes" in w.shown[-1][1], f"odds window: Simplex Amulet ({w.shown[-1]})")
w._compare()
check("takes 1 prefix and 2 suffixes" in w.shown[-1][1], f"Compare crafts: Simplex Amulet ({w.shown[-1][1][:200]})")
# ticked influences count for every craft: a Shaper ring rolls Shaper mods with a Fire reforge too
a.vars["h_o_inf1"].set(True)
w = odds_on("Rings", "Opal Ring")
odds_want(w, "IncreasedLife")
check({e[5] for e in w.pool.entries} == {0, 1}, f"odds window: a Shaper ring's pool ({ {e[5] for e in w.pool.entries} })")
a.vars["h_o_inf1"].set(False)
# an essence leaves four mods, or as many as fit (it was four on every base)
e_ = odds_on("Amulets", "Simplex Amulet", m.EssenceOddsWindow, a.essence)
e_.states.clear()
e_.states["Dexterity"] = {"w": 0}
e_._calc()
check(sims_[-1]["craft"] == "essence" and sims_[-1]["k_dist"] == {3: 1.0}, f"essence on a Simplex Amulet ({sims_[-1].get('k_dist')})")
check("Plus 2 random modifiers" in str(e_.craft_cb._hints), f"... and its hint ({str(list(e_.craft_cb._hints.values())[:1])})")
e_ = odds_on("Rings", "Opal Ring", m.EssenceOddsWindow, a.essence)
check("Plus 3 random modifiers" in str(e_.craft_cb._hints), "essence hint on an ordinary ring")
# "Add a new Fire modifier and remove another random modifier from a non-Influenced item"
aug_ = next(i for i, c in enumerate(m.HORTI_CRAFTS) if c["model"] == ("augment", "fire"))
w = odds_on("Rings", "Opal Ring")
odds_want(w, "FireResistance", craft=aug_)
w.states["IncreasedLife"] = {"h": True}
w._calc()
check("Chance per craft" in w.shown[-1][1], f"odds window: add and remove ({w.shown[-1][1][:120]})")
a.vars["h_o_inf1"].set(True)
w._refresh()
w._calc()
check("Chance per craft" not in w.shown[-1][1] and "influenced" in w.shown[-1][1], f"... never on an influenced item ({w.shown[-1][1][:200]})")
sims_.clear()
w._compare()
check(sims_ and not any(k_["craft"] == "augment" for k_ in sims_), "... and Compare crafts leaves it out")
a.vars["h_o_inf1"].set(False)
# "Paste item" there reads what the planner reads: low tiers, the base, the level and the fractured mod
PASTE_ = ("Item Class: Rings\nRarity: Rare\nWoe Finger\nVermillion Ring\n--------\nItem Level: 71\n--------\n{ Implicit Modifier \u2014 Life }\n"
          "6(5-7)% increased maximum Life\n--------\n{ Prefix Modifier \"Healthy\" (Tier: 7) \u2014 Life }\n+16(10-19) to maximum Life\n"
          "{ Fractured Suffix Modifier \"of the Salamander\" (Tier: 7) \u2014 Elemental, Fire, Resistance }\n+14(12-17)% to Fire Resistance\n--------\nFractured Item\n")
sv_clip, clip["text"] = clip["text"], PASTE_
w = odds_on("Amulets", "Simplex Amulet")
w._paste()
check((w.cls_var.get(), w.base_cb.name(), int(a.vars["h_o_ilvl"].get())) == ("Rings", "Vermillion Ring", 71), f"Paste item: type, base, level ({w.cls_var.get()}, {w.base_cb.name()})")
check(sorted(g for g, st in w.states.items() if st.get("h")) == ["FireResistance", "IncreasedLife"], f"... its low tiers ({w.states})")
check(w._frac() == "FireResistance", f"... and its fractured mod ({w.frac_var.get()})")
clip["text"] = sv_clip
# Best base leaves the special bases out, and says so; the Fracturing Orb's cost has no meaning on an influenced item
b_ = m.BestBaseWindow(w)
b_.put = []
b_._put, b_.after = b_.put.append, (lambda ms, f=None, *x: f and f(*x))
odds_want(w, "IncreasedLife")
b_._start()
said_ = [t for t, _tag in b_.put[-1]]
check(not any("Cogwork Ring" in t for t in said_ if "in this group" in t) and any("Cogwork Ring" in t and "left out" in t for t in said_),
      f"Best base: the special ones are left out ({said_})")
a.vars["h_o_inf1"].set(True)
f_ = m.FractureCostWindow(w)
f_.put = []
f_._put = f_.put.append
f_._start()
check("influenced" in "\n".join(t for t, _tag in f_.put[-1]), f"Fracture cost: not on an influenced item ({f_.put[-1]})")
a.vars["h_o_inf1"].set(False)
f_.odds = odds_on("Amulets", "Simplex Amulet")
odds_want(f_.odds, "Dexterity")
f_._start()
check("at least 4 modifiers" in "\n".join(t for t, _tag in f_.put[-1]), f"Fracture cost: not on a base with three slots ({f_.put[-1]})")
m.horti_simulate, m.threading.Thread = sv_sim, sv_t
a.vars["h_o_ilvl"].set(84)
a.horti_state.clear() if isinstance(a.horti_state, dict) else None
pl.cls_var.set("Rings")
pl._class_changed()
a.vars["pl_need"].set(0)
a.vars["pl_regex"].set('"maximum life"')
pl._reparse()
# ----- the live fix-up: an Exalted Orb needs an open slot, and one on the side of the stat that is missing -----
def fix_(base, sides, regex, **more):
    """(result, Exalted Orbs used) for a rare on this base: life first, then other mods on the sides given."""
    text = f"Item Class: {'Rings' if 'Ring' in base else 'Amulets'}\nRarity: Rare\nX\n{base}\n--------\nItem Level: 84\n--------\n"
    for n_, sd_ in enumerate(sides):
        text += f'{{ {"Prefix" if sd_ == "P" else "Suffix"} Modifier "x" (Tier: 1) }}\n' + ("+78(70-79) to maximum Life\n" if not n_ else f"+{n_}% to Something\n")
    used_, terms_ = [], m.parse_terms(regex)[0]
    pos_ = [t for t in terms_ if not t.neg]
    end_ = more.pop("end", "")
    cfg_ = dict({"fx_keep": 0, "fx_pre": 0, "fx_suf": 0, "fx_ann": 0, "fx_exa": 1, "fx_miss": 1, "fx_annx": False,
                 "fx_ann_pos": [("annul",)], "fx_exa_pos": [("exalt",)]}, **more)
    r_ = m.run_fixup(a, cfg_, text + end_, pos_, lambda t: all(x.search(t) for x in terms_), lambda: text + end_, used_.append, lambda t: None, lambda: None)
    return r_[0], len(used_)
a.stop_event.clear()
LIFE_FIRE = '"to maximum life" "to fire resistance"'
check(fix_("Opal Ring", "PSS", LIFE_FIRE) == ("missed", 1), f"fix-up: a suffix is missing and one is open ({fix_('Opal Ring', 'PSS', LIFE_FIRE)})")
check(fix_("Opal Ring", "PSSS", LIFE_FIRE) == ("unfixable", 0), f"fix-up: the suffixes are full, so no Exalted Orb can add it ({fix_('Opal Ring', 'PSSS', LIFE_FIRE)})")
check(fix_("Opal Ring", "PPP", LIFE_FIRE) == ("missed", 1), "fix-up: ... full prefixes don't matter for it")
check(fix_("Opal Ring", "PSSS", '"to maximum life" "4\\d% to fire res"') == ("missed", 1), "fix-up: a term whose side isn't known is tried")
check(fix_("Simplex Amulet", "PSS", '"to maximum life" "to maximum mana"') == ("unfixable", 0), "fix-up: a Simplex Amulet with three mods is full")
check(fix_("Opal Ring", "PSS", '"to maximum life" "!to something"') == ("unfixable", 0), "fix-up: an avoided stat isn't fixed by adding one more")
check(fix_("Opal Ring", "PSSS", LIFE_FIRE, end="--------\nHunter Item\n") == ("missed", 1), "fix-up: an influenced item can have a prefix the lists lack")
check(fix_("Opal Ring", "PSSS", '"to maximum life"', fx_pre=2, fx_keep=5) == ("missed", 1), "fix-up: 2 prefixes wanted, one is there")
check(fix_("Opal Ring", "PSSS", '"to maximum life"', fx_suf=4, fx_keep=5) == ("unfixable", 0), "fix-up: more suffixes wanted than fit")
check(fix_("Ratcheting Ring", "SSSSS", '"to maximum life" "to fire resistance"') == ("missed", 1), "fix-up: a Ratcheting Ring takes six suffixes")
# the Build crafter: a PoB build's item, its mods' tiers, and Plan this item filling the Craft planner
import poe1_build as PB_
import poe1_pobcraft as PCB_
BODY_ = """Rarity: RARE
Carrion Shell
Glorious Plate
Item Level: 86
Implicits: 0
+215 to maximum Life
+120 to Armour
40% increased Armour
16% increased Stun and Block Recovery
+44% to Cold Resistance
{crafted}+(26-30)% to Fire Resistance"""
XML_ = ('<PathOfBuilding><Build level="90" className="Marauder" ascendClassName="Juggernaut"/><Items activeItemSet="1">'
        '<Item id="1">' + BODY_ + '</Item><Item id="2">Rarity: UNIQUE\nKaom\'s Heart\nGlorious Plate\nImplicits: 0\n'
        '+500 to maximum Life</Item><ItemSet id="1" title="Maps {1}"><Slot name="Body Armour" itemId="1"/></ItemSet>'
        '<ItemSet id="2" title="Bossing"><Slot name="Body Armour" itemId="2"/></ItemSet></Items></PathOfBuilding>')
bt = a.build_tab
check(bt._use(PB_.encode(XML_), save=False), "the build crafter reads a build")
check(bt.stage_var.get() == "Maps" and bt.item is not None and bt.item.base == "Glorious Plate", "first stage's rare picked")
keys = sorted(mt.key for mt in bt.matches)
check(len(keys) == 4 and not bt.left, f"four mods matched, nothing left over ({keys}, {bt.left})")
box = "\n".join(t for t, _tag in bt.box_lines())
check("Armour:" in box and "(crafted)" in box and "Item level:" in box, "the item box shows defences, the craft and the level")
said_, sv_ = [], (bt.item_lbl.config, bt._done)
bt.item_lbl.config, bt._done = (lambda **k: said_.append(k.get("text", ""))), (lambda w: said_.extend(w))
own_, bt.item = bt.item, None
for text_, want_ in (("Rarity: RARE\nA\nLarge Cluster Jewel\nItem Level: 84\nImplicits: 0\n+5 to Strength", "Cluster jewels aren't read here"),
                     ("Rarity: RARE\nA\nOnyx Amulet\nRedeemer Item\nItem Level: 84\nImplicits: 0\n+50 to Dexterity", "no Redeemer mods")):
    said_.clear()
    bt._show_item(PCB_.PobItem("Amulet", text_))
    check(any(want_ in t for t in said_), f"build crafter: {want_} ({said_})")
bt.item_lbl.config, bt._done = sv_
bt._item_picked()
fill = bt.plan_fill()
check(fill and fill["class"] == "Body Armours" and fill["regex"].count('"') == 8 and not fill["missing"],
      f"plan fill: four terms for body armour ({fill})")
pool_b, label_b, _c, _v = a.planner._state()
for t in [x for x in fill["regex"].split('"') if x.strip()]:
    sets_b, _a, _d, _u = m.plan_wants(f'"{t}"', pool_b, label_b)
    check(len(sets_b) == 1 and len(sets_b[0]) == 1, f"term {t!r} finds exactly one mod ({sets_b})")
bt._to_planner()
check(a.vars["pl_regex"].get() == fill["regex"] and m.plan_floors(a.vars["pl_floors"].get()) == fill["floors"],
      "Plan this item fills the planner's stats and floors")
check(int(a.vars["pl_ilvl"].get()) == fill["ilvl"] >= 68, "the planner's item level is set (never under the base's 68)")
# low floors: the planner gets item level 84 (most endgame bases) and is told the tiers roll from a lower level
for mt_ in bt.matches:
    bt.floor_vars[mt_.key].set(PCB_.floor_label(len(mt_.fam.tiers)))
fill_low = bt.plan_fill()
check(fill_low["ilvl"] == 84 and 68 <= fill_low["need_ilvl"] < 84, f"low floors fill item level 84 ({fill_low['ilvl']}, {fill_low.get('need_ilvl')})")
check(any("or more" in t for t, _tag in bt.box_lines()), "the item box says the level is a minimum")
check("84" in fill_low.get("note", "") and f"from item level {fill_low.get('need_ilvl')}" in fill_low.get("note", ""),
      f"the planner fill says why 84 ({fill_low.get('note')})")
bt.stage_var.set("Bossing")
bt._stage_picked()
check(bt.item is not None and bt.item.rarity == "unique" and not bt.matches and bt.plan_fill() is None,
      "a unique has nothing to plan")
# an influenced copy of a normal mod: Plan this item targets the copy the item has (the Shaper sword's Faster
# Attacks / attack speed hybrid, not the normal attack speed), and its tier drop-down knows its tiers
SWORD_ = """Rarity: RARE
Doom Edge
Jewelled Foil
Shaper Item
Item Level: 86
Implicits: 0
Socketed Gems are Supported by Level 20 Faster Attacks Support
21% increased Attack Speed"""
XML2_ = ('<PathOfBuilding><Build level="90" className="Duelist" ascendClassName="Slayer"/><Items activeItemSet="1">'
         '<Item id="1">' + SWORD_ + '</Item><ItemSet id="1" title="Maps"><Slot name="Weapon 1" itemId="1"/></ItemSet>'
         '</Items></PathOfBuilding>')
check(bt._use(PB_.encode(XML2_), save=False) and [mt.key for mt in bt.matches] == ["IncreasedAttackSpeed|S|1"],
      f"the Shaper hybrid is matched ({[mt.key for mt in bt.matches]}, {bt.left})")
fill2 = bt.plan_fill()
pool_s, label_s, _c, vi_s = a.planner._state()
terms2 = [x for x in fill2["regex"].split('"') if x.strip()]
got2 = [m.plan_wants(f'"{t}"', pool_s, label_s)[0] for t in terms2]
# the planner's words also search a mod's affix names, but Shaper suffixes all share "of Shaping": a term must
# not reach other mods through that shared name
hit_as = {g for st_ in m.plan_wants('"attack speed"', pool_s, label_s)[0] for g in st_}
check({"IncreasedAttackSpeed", "IncreasedAttackSpeed (Shaper)"} <= hit_as and "AccuracyRatingPerFrenzyCharge" not in hit_as,
      f"'attack speed' finds the attack speed mods, not every 'of Shaping' suffix ({sorted(hit_as)})")
# a mod that shares its affix name ("of Shaping") is labelled with its own text, so the Faster Attacks hybrid has a
# term of its own; it never falls back to the normal attack speed mod (numbers review 2026-12-21)
check(len(terms2) == 1 and got2 == [[["IncreasedAttackSpeed (Shaper)"]]] and not fill2["loose"],
      f"Plan this item targets the Shaper copy alone ({terms2}, {got2}, {fill2})")
lab_fa = label_s(pool_s.by_group["IncreasedAttackSpeed (Shaper)"])
check("Faster Attacks" in lab_fa and "Attack Speed" in lab_fa, f"the Shaper hybrid's label shows both its lines ({lab_fa!r})")
hit_sh = {g for st_ in m.plan_wants('"of shaping"', pool_s, label_s)[0] for g in st_}
check("AccuracyRatingPerFrenzyCharge" in hit_sh, f"a Shaper mod is still found by its affix name ({sorted(hit_sh)[:6]})")
check(len(a.planner._tier_levels("IncreasedAttackSpeed (Shaper)", vi_s)) == 2,
      f"the planner knows the Shaper copy's two tiers ({a.planner._tier_levels('IncreasedAttackSpeed (Shaper)', vi_s)})")
# Shaper ring: "critical" finds the crit mods only, not other "of Shaping" suffixes such as the Heralds
a.planner.cls_var.set("Rings")
a.planner._load_class()
for k_ in range(1, 7):
    a.vars[f"h_o_inf{k_}"].set(k_ == 1)
pool_r, label_r, _c, _v = a.planner._state()
hit_cr = {g for st_ in m.plan_wants('"critical"', pool_r, label_r)[0] for g in st_}
bad_cr = [g for g in hit_cr if "critical" not in label_r(pool_r.by_group[g]).lower()]
check(hit_cr and not bad_cr, f"'critical' on a Shaper ring finds only crit mods ({sorted(hit_cr)}, not {bad_cr})")
for k_ in range(1, 7):
    a.vars[f"h_o_inf{k_}"].set(False)
bt._use(PB_.encode(XML_), save=False)
# Add as another stage: a second code's item sets become more stages, come back next time, and can be removed
bt._use(PB_.encode(XML_), save=True)
check(bt._extras() == [], "a new build starts with no added stages")
added_ = bt._add_code(PB_.encode(XML_), "Extra", save=True)
check(added_ == ["Extra \u00b7 Maps", "Extra \u00b7 Bossing"] and len(bt.build.stages) == 4, f"stages added ({added_})")
check(len(bt._extras()) == 1, "the added code is remembered")
bt.build = None
bt._use(PB_.encode(XML_), save=False)                 # coming back to the page later
check([st.title for st in bt.build.stages] == ["Maps", "Bossing", "Extra \u00b7 Maps", "Extra \u00b7 Bossing"],
      f"added stages come back ({[st.title for st in bt.build.stages]})")
bt.stage_var.set("Extra \u00b7 Maps")
bt._remove_stage()
check(len(bt.build.stages) == 3 and len(bt._extras()) == 1, "removing one stage keeps the code for the other")
bt.stage_var.set("Extra \u00b7 Bossing")
bt._remove_stage()
check(len(bt.build.stages) == 2 and bt._extras() == [], "removing the last one forgets the code")
bt.stage_var.set("Maps")
bt._remove_stage()
check(len(bt.build.stages) == 2, "the build's own stages can't be removed")
# orb counts read like English in the session summary and the run history (1 Alteration, 12 Alterations)
summ = m.session_lines(a.vars, "craft", {"alt": 1, "augment": 2, "regal": 1}, None, 60, None)[0]
check("1 Alteration, 2 Augments, 1 Regal" in summ, f"session counts singular and plural ({summ})")
hist = m.HistoryWindow.orbs_text({"counts": {"alt": 12, "regal": 1}})
check(hist == "12 Alterations, 1 Regal", f"history counts ({hist})")
check((m.count_text(2, "orb", "Orb of Annulment"), m.count_text(1, "orb", "Orb of Annulment"),
       m.count_text(3, "orb", "Eldritch Exalted Orb")) == ("2 Orbs of Annulment", "1 Orb of Annulment", "3 Eldritch Exalted Orbs"),
      "an 'Orb of ...' name puts its plural on Orb")
check(m.HistoryWindow.orbs_text({"counts": {"crafts": 1}}) == "1 station craft", "one station craft")
check(m.HistoryWindow.orbs_text({"counts": {"essence": 3, "scour": 1}}) == "3 Essences, 1 Scour", "essence counts")
# the item regex editor: which kind of wand, ring... and only what can roll on it
ed_ = m.CraftRegexEditor(a, a.craft)
seen_ = lambda typ, src="Regular": any(r[4] == typ and r[2] == src for r in ed_._visible())
ed_._load_class("Wands")
check(ed_.sub_var.get() == "Caster wands" and not seen_("MinionDamageOnWeapon") and seen_("WeaponSpellDamage"), f"editor, wands: caster wands first ({ed_.sub_var.get()})")
ed_.sub_var.set("Minion wands (Convoking)")
check(seen_("MinionDamageOnWeapon"), "editor: minion modifiers on minion wands")
ed_.sub_var.set("Attack wands (Kinetic)")
check(not seen_("WeaponSpellDamage") and seen_("LocalPhysicalDamagePercent"), "editor: no spell damage on attack wands")
ed_._load_class("Helmets")
ed_.sub_var.set("Ward (Runic)")
check(seen_("LocalWardPercent") and not seen_("LocalEnergyShieldPercent") and seen_("IncreasedLife"), "editor: Runic helmets")
ed_._load_class("Large Cluster Jewels")
check(ed_.sub_var.get() == "All base types" and len(ed_._visible()) > 5, f"editor: cluster jewels have their enchant instead ({ed_.sub_var.get()})")
# one name can belong to two modifiers on cluster jewels too: "of the Cloud" is +4 to all attributes and lightning resistance, and nothing said so
ed_.enchant = sorted(ed_.ench["Large Cluster Jewels"])[0]
ed_.note = type("L", (), {"config": lambda s_, **k: setattr(s_, "text", k.get("text"))})()
key_ = next(m.craft_row_key(r) for r in ed_._rows() if r[4] == "AfflictionJewelSmallPassivesGrantAttributes")
ed_._states().clear()
ed_._states()[key_] = "want"
for tier_, want_ in ((3, True), (1, False)):
    ed_._row_tiers()[key_] = [tier_]
    ed_._regen()
    check(("of the Cloud" in ed_.note.text) == want_, f"editor, cluster jewels: tier {tier_}, a name two modifiers share is said so: {want_} ({ed_.note.text!r}, {ed_._current})")
# a target made before 2026-12-23 can have a piece that other modifiers have too ("hel" for 35% movement speed is also in "of the Whelpling"). The
# pages ask before a run with it, else it goes on stopping on the wrong items. Linked tabs give the Alteration page's target to the others
sv_ = {k_: a.vars[k_].get() for k_ in ("c_regex", "c_target_class", "h_regex", "e_regex")}
sv_ask, asked_ = m.messagebox.askyesno, []
m.messagebox.askyesno = lambda title, text, **k: asked_.append(text)
sv_run = m.HortiTab._run, m.EssenceTab._run, m.CraftTab._run
m.HortiTab._run = m.EssenceTab._run = m.CraftTab._run = lambda self, *x: asked_.append("ran")
try:
    a.vars["c_target_class"].set("Boots")
    for tab_, key_ in ((a.craft, "c_regex"), (a.horti, "h_regex"), (a.essence, "e_regex")):
        for rx_, mine_, want_ in (('"hel"', '"hel"', True), ('"fire res"', '"fire res"', False), ('"hel"', '"fire res"', key_ == "c_regex")):
            a.vars["c_regex"].set(rx_ if key_ == "c_regex" else mine_)
            a.vars[key_].set(rx_)
            asked_.clear()
            tab_.worker = None
            tab_.start()
            tab_.worker and tab_.worker.join()
            check(("whelpling" in "".join(asked_)) == want_ and ("ran" in asked_) != want_, f"{key_} {rx_}, Alteration page {mine_}: asked before the start: {want_} ({asked_})")
finally:
    m.HortiTab._run, m.EssenceTab._run, m.CraftTab._run = sv_run
    m.messagebox.askyesno = sv_ask
    for k_, v_ in sv_.items():
        a.vars[k_].set(v_)
# a pick saved on the row that version 1.3.8 had for the +2% tier of an abyss jewel stat: the same tier of the stat's own row
sv_st, a.craft_state = a.craft_state, {"cls": "Abyss Jewels", "sel": {"Abyss Jewels": {"Regular|S|AbyssSpellDodgeAndDodgeChanceIfHitRecentlyJewel|": "want"}}}
ed_ = m.CraftRegexEditor(a, a.craft)
ed_._regen()
check(ed_._states() == {"Regular|S|SpellBlockChanceIfHitRecently|": "want"} and "Readiness".lower() in "of readiness" and m.Term(m.parse_terms(ed_._current)[1][0]).rx.search("of Readiness")
      and not m.Term(m.parse_terms(ed_._current)[1][0]).rx.search("of Instinct"), f"editor: an old pick still loads ({ed_._states()}, {ed_._current!r})")
a.craft_state = sv_st
# the odds window says which base types its average is of, and which game version the weights are from
def odds_says(cls, *types, fin=(), mode="any", sub="All base types"):
    a.craft_state = {"cls": cls, "mode": mode}
    ed = m.CraftRegexEditor(a, a.craft)
    ed.sub_var.set(sub)
    keys = [m.craft_row_key(next(r for r in ed._rows() if r[4] == t and r[2] == "Regular")) for t in types]
    ed._states().update(dict.fromkeys(keys, "want"))
    ed._fin_keys().update(keys[i] for i in fin)
    said = {}
    for name in ("note", "big", "big2", "fbig", "fsub"):
        setattr(ed.odds, name, type("L", (), {"config": lambda s_, _n=name, **k: said.__setitem__(_n, k.get("text", said.get(_n, "")))})())
    ed.odds.update_view()
    return said


said_ = odds_says("Helmets", "LocalBaseEnergyShieldAndLife")
check(all(x in said_["note"] for x in ("3.30.0", "Int (Energy Shield) (1 in ", "Str/Int (Armour+ES) (1 in ", "Dex/Int (Evasion+ES) (1 in ")) and "Str (Armour)" not in said_["note"], f"odds window, no base type picked ({said_['note']})")
said_ = odds_says("Helmets", "LocalArmourAndEvasion")
check("Only one base type can have it: Str/Dex (Armour+Evasion)." in said_["note"], f"odds window: one base type only ({said_['note']})")
said_ = odds_says("Helmets", "LocalArmourAndEvasion", sub="Str/Dex (Armour+Evasion)")
check("base type" not in said_["note"], f"odds window: base type picked ({said_['note']})")
said_ = odds_says("Body Armours", "LocalEvasionAndEnergyShield", "LocalEnergyShield", fin=(1,))
check(said_["big"] == "-" and "No base type can have all of these" in said_["note"], f"odds window: a full craft that no base can hold ({said_})")
said_ = odds_says("Rings", "IncreasedLife", sub="Most rings")
check("Cogwork" in said_["note"] and "Simplex" not in said_["note"], f"odds window, rings: not for those with other numbers of prefixes and suffixes ({said_['note']})")
said_ = odds_says("Amulets", "IncreasedLife", sub="")
check("Simplex" in said_["note"] and "Cogwork" not in said_["note"], f"odds window, amulets ({said_['note']})")
said_ = odds_says("Staves", "GlobalIncreaseChaosSpellSkillGemLevel", "GlobalIncreaseLightningSpellSkillGemLevel", fin=(1,), sub="")
check(said_["fbig"] == "Cannot land it" and "same group" in said_["fsub"], f"odds window: a Regal can't add a modifier of the same group ({said_})")
# Fast mode uses Augmentations as the normal way does, also for one stat (owner, 2026-12-25): the odds window says the same with it
for where_, mode_, types_ in (("single", "any", ("IncreasedLife",)), ("single", "all", ("IncreasedLife",)), ("inventory", "any", ("IncreasedLife",)), ("single", "all", ("IncreasedLife", "FireResistance"))):
    sv_mode, both_ = a.vars["c_mode"].get(), []
    for fast_ in (False, True):
        a.vars["fast_alt"].set(fast_), a.vars["c_mode"].set(where_)
        both_.append(odds_says("Rings", *types_, mode=mode_, sub="Most rings"))
        a.vars["fast_alt"].set(False), a.vars["c_mode"].set(sv_mode)
    check(both_[0] == both_[1] and both_[1]["big2"].startswith("With Smart augment"), f"odds window with Fast mode, {where_}, {mode_} of {types_} ({both_})")
a.craft_state = sv_st
# ----- a run that ends because nothing changes any more: those last clicks used no orb and no lifeforce, so they aren't counted (seen in
# the game on 2026-12-23: 4 station crafts without lifeforce were 300 Wild and 23.8 chaos in the session, the history and "Lifeforce you have")
class Refuses(Game):
    """After `good` orbs the item takes no more of them: the orb stays on the cursor, and nothing changes."""
    def __init__(self, *lines, good=2, **k):
        super().__init__(*lines, **k)
        self.good = good

    def click(self, *args, button="left", **k):
        if button == "right" or not self.near(self.item_at) or self.orbs < self.good:
            super().click(*args, button=button, **k)


a.pause_event.clear()
a.vars["focus_guard"].set(False)
for hold_ in (True, False):
    HOLD[0] = hold_
    n, msgs_ = roll(Refuses(*NEVER)), []
    while not a.q.empty():          # roll() reads nothing of the run
        msgs_.append(a.q.get_nowait())
    rolls_, end_ = [x for x in msgs_ if x[0] == "rolls"], next((x[1] for x in msgs_ if x[0] == "done"), "")
    check(n == 2 and rolls_ and rolls_[-1][1] == 2, f"map: 2 Chaos Orbs used, then 3 clicks that did nothing (orb in hand: {hold_}): {rolls_[-1:]}")
    # an item in a remove-only stash tab: the game says "Items in remove-only stash tabs cannot be modified." and nothing happens (in the game, 25 Dec 2026).
    # The message on each page named every other cause
    check("remove-only" in end_, f"... and it names a remove-only stash tab as a cause ({end_})")
    n = ess_run(Refuses(*NEVER))
    last_ = m.history_load()[-1]
    check(n == 2 and last_["result"] == "STALLED" and last_["counts"].get("orb") == 2 and "remove-only" in last_["detail"], f"orb spam: 2 used ({hold_}, {last_})")
    n = ess_run(Refuses(*NEVER, good=0, name="Orb of Scouring", orb=(30, 30)), chaos=False, mode="scour", ess=(70, 70))
    last_ = m.history_load()[-1]
    check(n == 0 and last_["result"] == "STALLED" and not last_["counts"].get("scour") and "remove-only" in last_["detail"], f"essence: no Orb of Scouring used ({hold_}, {last_})")
check("remove-only" in m.CRAFT_WHY["STALLED"], "the Alteration page says it too")
HOLD[0] = False


class DeadPauseDead(Refuses):
    """Two clicks do nothing, then a pause with another item put in the slot, then nothing does anything (numbers review 2026-12-23: the two
    clicks from before the pause stayed counted)."""
    seen_, paused_ = 0, False

    def copy(self):
        super().copy()
        self.seen_ += self.near(self.item_at)
        if self.near(self.item_at) and self.seen_ == 3 and not self.paused_:       # the third read: two dead clicks are known
            self.paused_ = True
            a.pause_event.set()
            m.threading.Timer(0.15, lambda: (setattr(self, "at", 1), a.pause_event.clear())).start()


for go_, key_ in ((lambda g_: roll(g_), None), (lambda g_: ess_run(g_), "orb")):
    g = DeadPauseDead("bad 1", "bad 2", good=0)
    go_(g)
    msgs_ = drain("rolls")
    used_ = msgs_[-1][1] if key_ is None else m.history_load()[-1]["counts"].get(key_)
    check(g.paused_ and g.orbs == 0 and not used_, f"two dead clicks, a pause, another item, dead clicks: nothing was used ({key_ or 'map'}: {used_}, {g.orbs})")


class Trades(Game):
    """A map is on the cursor from the start: every click swaps it with the one in the slot."""
    n = 0

    def click(self, *args, button="left", **k):
        if button == "left" and self.near(self.item_at):
            self.n, self.at = self.n + 1, 1 - self.at


fx_ = {"fx_keep": 0, "fx_pre": 0, "fx_suf": 0, "fx_ann": 5, "fx_exa": 5, "fx_ann_pos": [ORB], "fx_exa_pos": [(30, 30)], "fx_miss": 1}
two_ = ADV_.format(LIFE_ + "\n" + STR_)
for rx_, want_ in (('"maximum life" "fire res"', "exalt"), ('"maximum life"', "annul")):
    said_, clicks_ = [], []
    t_ = m.parse_terms(rx_, m.craft_match_text)[0]
    got_ = m.run_fixup(a, dict(fx_), two_, t_, lambda x: all(t.search(x) for t in t_), lambda: two_, clicks_.append, said_.append, lambda: None)
    check(got_ == ("missed", two_, 0, 0) and len(clicks_) == 1 and "did not change" in said_[-1], f"fix-up: the {want_} did nothing, so it isn't counted ({got_[0]}, {got_[2:]}, {clicks_}, {said_[-1:]})")
    slow_ = [two_, two_ + "x", two_ + "x"]
    got_ = m.run_fixup(a, dict(fx_), two_, t_, lambda x: all(t.search(x) for t in t_), lambda: slow_.pop(0) if len(slow_) > 1 else slow_[0], clicks_.append, said_.append, lambda: None)
    check(got_[1:] == (two_ + "x", int(want_ == "annul"), int(want_ == "exalt")), f"... in a slow game the first look still shows the old item: it did land ({got_[0]}, {got_[2:]})")
    slow_, clicks_ = [two_] * 5 + [two_ + "x"], []                                       # ... and with a second stack: it was taken for an empty one, and a second orb landed on the item
    got_ = m.run_fixup(a, dict(fx_, fx_ann_pos=[ORB, (70, 70)], fx_exa_pos=[(30, 30), (90, 90)]), two_, t_, lambda x: all(t.search(x) for t in t_) and x != two_ + "x", lambda: slow_.pop(0) if len(slow_) > 1 else slow_[0],
                       clicks_.append, said_.append, lambda: None, enough=lambda: bool(clicks_))
    check(len(clicks_) == 1 and got_[1:] == (two_ + "x", int(want_ == "annul"), int(want_ == "exalt")), f"... nor is a second {want_} used while the first is still on its way ({clicks_}, {got_[0]}, {got_[2:]})")
    reads_, clicks_ = [], []

    def look_():
        reads_.append(a.pause_event.is_set())
        if len(reads_) == 2:
            a.pause_event.set()                                                           # the player presses pause in that wait
        return two_ if len(reads_) < 4 else two_ + "x"

    got_ = m.run_fixup(a, dict(fx_), two_, t_, lambda x: all(t.search(x) for t in t_), look_, clicks_.append, said_.append, a.pause_event.clear, enough=lambda: bool(clicks_))
    check(not any(reads_) and got_[1:] == (two_ + "x", int(want_ == "annul"), int(want_ == "exalt")), f"... and the pause key works in that wait, too ({reads_}, {got_[0]}, {got_[2:]})")
m.DRY["on"] = True
got_ = m.run_fixup(a, dict(fx_), two_, t_, lambda x: all(t.search(x) for t in t_), lambda: two_, clicks_.append, said_.append, lambda: None)
m.DRY["on"] = False
check(got_ == ("unfixable", two_, 1, 0), f"fix-up in a dry run: it goes on, and shows what would be used ({got_[0]}, {got_[2:]})")
# on the pages: the run stops and leaves the item, which has all or nearly all of the target. It was rerolled


class MissFix(HortiGame):
    """The click after `good` orbs misses the item, the later ones don't."""
    good, missed = 0, False

    def click(self, *args, button="left", **k):
        if button == "left" and self.near(self.item_at) and self.held and self.orbs == self.good and not self.missed:
            self.missed = True
        else:
            super().click(*args, button=button, **k)


page_ = dict(fx_, fx_on=True, fx_annx=False, adv=True, regex='"maximum life"')
for go_, good_, lines_ in ((lambda g_: ess_run(g_, **page_), 1, (DEX_, LIFE_ + "\n" + STR_)), (lambda g_: horti_go(g_, None, **page_), 0, (LIFE_ + "\n" + STR_,))):
    g = MissFix(*lines_, LIFE_, DEX_, STR_, DEX_, STR_, item=MAP, name="Chaos Orb, Orb of Annulment", text=ADV_)
    g.good = good_
    go_(g)
    last_ = m.history_load()[-1]
    check(g.missed and g.at == good_ and not g.crafts and last_["result"] == "STOPPED" and "did nothing" in last_["detail"] and not last_["counts"].get("annul"),
          f"... on the page: the run stops there ({g.at}, {g.crafts} crafts, {last_['result']}, {last_['counts']}, {last_['detail']!r})")
g = Trades("bad 1", "bad 2")
roll(g)
msgs_ = drain("rolls")
check(g.n == 6 and msgs_ and msgs_[-1][1] == 0, f"map: two maps that trade places used no orb ({g.n}, {msgs_[-1:]})")
hg, txt = horti_go(HortiGame("bad 1", "bad 2", "bad 3", item=MAP), cost={"W": 100})
last_ = m.history_load()[-1]
check(last_["result"] == "STALLED" and hg.crafts == 5 and last_["counts"]["crafts"] == 2 and last_["life"] == {"W": 200} and "crafts 2 {'W': 200}" in txt and "Lifeforce used: 200 Wild" in txt,
      f"horti: 2 crafts, then 3 without lifeforce ({hg.crafts}, {last_['counts']}, {last_['life']}, {txt[-330:]})")


class SwapperRefuses(Swapper):
    """Takes `good` orbs, then none: neither Alterations nor Augmentations."""
    good = 1

    def click(self, *args, button="left", **k):
        if button == "right" or not self.near(self.item_at) or len(self.done) < self.good:
            super().click(*args, button=button, **k)


class MissesOne(Swapper):
    """The click after `good` orbs misses the item, the later ones don't."""
    good, missed = 1, False

    def click(self, *args, button="left", **k):
        if button == "left" and self.near(self.item_at) and self.hand and len(self.done) == self.good and not self.missed:
            self.missed = True
        else:
            super().click(*args, button=button, **k)


class Slow(Swapper):
    """From the second orb on, the first copy after an orb still shows the item from before it. The other orbs have a spot of their own."""
    late = 0

    def near(self, p):
        return super().near(p) or p == self.orb_at and super().near((160, 60))

    def copy(self):
        at_ = self.at
        if self.near(self.item_at) and len(self.done) > max(1, self.late):
            self.late, self.at = len(self.done), at_ - 1
        super().copy()
        self.at = at_


class SlowRefuses(Slow):
    """Only the second orb's result comes late, and after three orbs the item takes no more."""
    def copy(self):
        self.late = 9 if len(self.done) > 2 else self.late
        super().copy()

    def click(self, *args, button="left", **k):
        if button == "right" or not self.near(self.item_at) or len(self.done) < 3:
            super().click(*args, button=button, **k)


class SlowGame(HortiGame):
    """The first copy after the second orb (or craft) still shows the item from before it. At the last line the item takes no more orbs, so none is used."""
    late = False

    def click(self, *args, button="left", **k):
        if button == "right" or not self.near(self.item_at) or self.at < len(self.lines) - 1:
            super().click(*args, button=button, **k)

    def copy(self):
        at_ = self.at
        if self.near(self.item_at) and at_ == 2 and not self.late:
            self.late, self.at = True, 1
        super().copy()
        self.at = at_


for hold_ in (True, False):
    g = SwapperRefuses(ring_(DEX_), ring_(LIFE_), ring_(STR_), ring_(DEX_))
    end_, n_ = aug_go(g, hold=hold_)
    check(g.done == ["alt"] and n_ == {"alt": 1} and "not changing" in end_ and m.history_load()[-1]["counts"] == dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, 0), alt=1),
          f"alteration: 1 Alteration, then 3 and the smart Augmentations did nothing (orb in hand: {hold_}): {g.done}, {n_}, {end_!r}")
    # ... also when the last orb that worked was the Augmentation after a hit, or a smart one (numbers review 2026-12-23: 1 dead Alteration counted)
    g = SwapperRefuses(ring_(DEX_), ring_(LIFE_), ring_(LIFE_, STR_, end="AUG\n"), ring_(DEX_))
    g.good = 2
    end_, n_ = aug_go(g, rx='"maximum life"', action="augment", final="fire res", smart=False, hold=hold_)
    check(g.done == ["alt", "aug"] and n_ == {"alt": 1, "augment": 1} and "not changing" in end_, f"... after the Augmentation of a hit ({hold_}): {g.done}, {n_}, {end_!r}")
    g = SwapperRefuses(ring_(LIFE_), ring_(LIFE_, STR_, end="AUG\n"), ring_(DEX_))
    end_, n_ = aug_go(g, rx='"maximum life" "fire res"', action="stop", hold=hold_)
    check(g.done == ["aug"] and n_ == {"augment": 1} and "not changing" in end_, f"... after a smart Augmentation ({hold_}): {g.done}, {n_}, {end_!r}")
    # the item doesn't change with any other orb either (found on 2026-12-23 with the checks above): the run clicked on until that orb's Max,
    # counted every click, and filed a hit once more for each Scouring that did nothing
    ANY_ = "Orb of Alteration, Orb of Transmutation, Orb of Scouring, Regal Orb, Orb of Annulment, Exalted Orb"
    rare_ = lambda *mods: ring_(*mods).replace("Rarity: Magic", "Rarity: Rare")
    plain_ = ring_().replace("Rarity: Magic", "Rarity: Normal")
    for what_, lines_, good_, more_, used_, hits_ in (
            ("Transmutation on the normal item", (plain_, ring_(DEX_)), 0, {"prep": True}, {}, 0),
            ("Scouring of the rare item", (rare_(DEX_), plain_), 0, {"prep": True}, {}, 0),
            ("Scouring of a hit", (ring_(DEX_), ring_(LIFE_), plain_), 1, {"action": "scour"}, {"alt": 1}, 1),
            ("Scouring after a missed final regex", (ring_(DEX_), ring_(LIFE_), rare_(LIFE_, STR_), plain_), 2, {"action": "regal_check", "final": "fire res"}, {"alt": 1, "regal": 1}, 0),
            ("Alterations after an Annulment that isn't allowed", (ring_(DEX_), ring_(LIFE_), ring_(DEX_)), 1, {"action": "annul", "final": '"maximum life" "fire res"'}, {"alt": 1}, 0),
            ("... the same with Annul until", (ring_(DEX_), ring_(LIFE_), ring_(DEX_)), 1, {"action": "annul_to", "final": '"maximum life" "fire res"'}, {"alt": 1}, 0)):
        g = SwapperRefuses(*lines_, ring_(STR_))
        g.good, g.name = good_, ANY_
        end_, n_ = aug_go(g, rx='"maximum life"', smart=False, hold=hold_, **more_)
        h_ = m.history_load()[-1]
        check((h_["result"], h_["hits"]) == ("STALLED", hits_) and n_ == used_ and "not changing" in end_ and not g.lifted, f"nothing changes any more, {what_} ({hold_}): {n_}, {h_['result']}, {h_['hits']} hits, {end_!r}")
    # the next orb of a hit does nothing (a missed click): the hit stays as it is, for the player. It was scoured or rerolled
    for act_, item_, final_, orb_ in (("regal", ring_(LIFE_), "", "Regal"), ("regal_exalt", ring_(LIFE_), "", "Regal"), ("regal_check", ring_(LIFE_), "fire res", "Regal"),
                                      ("regal_exalt_check", ring_(LIFE_), "fire res", "Regal"), ("augment", ring_(LIFE_), "fire res", "Augmentation"), ("augment", ring_(LIFE_), "", "Augmentation"),
                                      ("annul", ring_(LIFE_, STR_), '"maximum life" "!strength"', "Annulment"), ("annul", ring_(LIFE_, STR_), "", "Annulment"),
                                      ("annul_to", ring_(LIFE_, STR_), '"maximum life" "!strength"', "Annulment")):
        g = MissesOne(ring_(DEX_), item_, ring_(DEX_), ring_(STR_), ring_(DEX_), ring_(STR_))
        g.good, g.name = 1, ANY_
        end_, n_ = aug_go(g, rx='"maximum life"', action=act_, final=final_, smart=False, hold=hold_)
        h_ = m.history_load()[-1]
        check((h_["result"], h_["hits"]) == ("MATCH", 1) and n_ == {"alt": 1} and g.at == 1 and f"{orb_} Orb changed nothing" in end_.replace("Orb of Annulment", "Annulment Orb").replace("Orb of Augmentation", "Augmentation Orb") and not g.lifted,
              f"{act_}, final {final_!r}: the click missed, the hit is kept ({hold_}): {n_}, at {g.at}, {h_['result']}, {end_!r}")
    # ... but a slow game, whose copy shows the new item a moment later, is no missed click
    for act_, lines_, final_, used_ in (("regal", (ring_(LIFE_), rare_(LIFE_, STR_)), "", {"alt": 1, "regal": 1}), ("regal_exalt", (ring_(LIFE_), rare_(LIFE_, STR_), rare_(LIFE_, STR_, FIRE_)), "", {"alt": 1, "regal": 1, "exalt": 1}),
                                        ("annul", (ring_(LIFE_, STR_), ring_(LIFE_)), "", {"alt": 1, "annul": 1}), ("annul_to", (ring_(LIFE_, STR_), ring_(LIFE_)), '"maximum life" "!strength"', {"alt": 1, "annul": 1})):
        g = Slow(ring_(DEX_), *lines_, ring_(DEX_))
        g.name = ANY_
        end_, n_ = aug_go(g, rx='"maximum life"', action=act_, final=final_, smart=False, hold=hold_, orbs=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, (160, 60)), alt=ORB))
        check(n_ == used_ and "nothing" not in end_ and g.at == len(lines_) and m.history_load()[-1]["hits"] == 1, f"{act_}: a slow game is no missed click ({hold_}): {n_}, at {g.at}, {end_!r}")
    # a plain copy (Ctrl + C) doesn't show how many modifiers there are: an Augmentation that does nothing can mean that the item is full. With
    # a final regex that isn't met the run goes on, as before (numbers review 2026-12-23: it stopped and called it a missed click)
    bare_ = lambda *mods: ring_(*[x.split("\n")[1] for x in mods])
    g = Swapper(bare_(DEX_), bare_(LIFE_, STR_), bare_(DEX_), bare_(LIFE_, FIRE_), bare_(DEX_))
    end_, n_ = aug_go(g, rx='"maximum life"', action="augment", final="fire res", smart=False, adv=False, hold=hold_)
    check(g.at == 3 and n_ == {"alt": 3} and m.history_load()[-1]["hits"] == 1 and "no room" in end_, f"plain copy, the hit is full ({hold_}): {n_}, at {g.at}, {end_!r}")
    g = MissesOne(bare_(DEX_), bare_(LIFE_, STR_), bare_(LIFE_), bare_(DEX_), bare_(STR_), bare_(DEX_))
    end_, n_ = aug_go(g, rx='"maximum life"', action="annul", final='"maximum life" "!strength"', smart=False, adv=False, hold=hold_)
    check(g.at == 1 and n_ == {"alt": 1} and "use it yourself" in end_, f"plain copy, the Annulment missed ({hold_}): {n_}, at {g.at}, {end_!r}")
    # a hit that a smart Augmentation finished is filed once too when its Scouring does nothing
    g = SwapperRefuses(ring_(LIFE_), ring_(LIFE_, FIRE_, end="AUG\n"), plain_, ring_(DEX_))
    g.name = ANY_
    end_, n_ = aug_go(g, action="scour", hold=hold_)
    h_ = m.history_load()[-1]
    check((h_["result"], h_["hits"]) == ("STALLED", 1) and n_ == {"augment": 1}, f"the Scouring of a hit from a smart Augmentation ({hold_}): {n_}, {h_['result']}, {h_['hits']} hits")
    # the game answers late: those orbs were used
    g = SlowRefuses(ring_(DEX_), ring_(STR_), ring_(DEX_, STR_), ring_(DEX_), ring_(STR_))
    end_, n_ = aug_go(g, rx='"maximum life"', smart=False, hold=hold_)
    check(g.done == ["alt"] * 3 and n_ == {"alt": 3} and "not changing" in end_, f"a slow game, then nothing changes any more ({hold_}): {g.done}, {n_}, {end_!r}")
for go_, key_ in ((lambda g_: roll(g_), None), (lambda g_: ess_run(g_), "orb"), (lambda g_: horti_go(g_), "crafts")):
    g = SlowGame("bad 1", "bad 2", "bad 3", "bad 4", item=MAP)
    go_(g)
    msgs_ = drain("rolls")
    used_ = msgs_[-1][1] if key_ is None else m.history_load()[-1]["counts"].get(key_)
    check(g.at == 3 and used_ == 3, f"a slow game, then nothing changes any more: 3 used ({key_ or 'map'}: {used_}, at {g.at})")

# ----- the server answers late, or the game misses a click in the middle of a run (found 2026-12-25). An answer more than a second late was taken for a missed
# click, so the next orb landed on the new roll, even on a hit; and a missed click stayed on the count when the run went on. Maps, Alterations and Chaos: smoke_fast.py
class LateOrDeaf(HortiGame):
    """What craft number `slow` made shows only at the fifth look, and click number `deaf` on the Craft button does nothing."""
    slow = deaf = looks = clicks = 0

    def copy(self):
        at_ = self.at
        if self.near(self.item_at) and at_ == self.slow and self.looks < 4:
            self.looks, self.at = self.looks + 1, at_ - 1
        super().copy()
        self.at = at_

    def click(self, *args, button="left", **k):
        self.clicks += self.near(self.btn)
        if not self.near(self.btn) or self.clicks != self.deaf:
            super().click(*args, button=button, **k)


for slow_, deaf_ in ((3, 0), (1, 0), (0, 2), (0, 3), (3, 2)):
    g = LateOrDeaf("bad 1", "bad 2", "bad 3", HIT, "ruined", "ruined", item=MAP)
    g.slow, g.deaf = slow_, deaf_
    _g, txt = horti_go(g)
    last_ = m.history_load()[-1]
    check(g.at == 3 and last_["result"] == "MATCH" and last_["counts"]["crafts"] == 3 and last_["life"]["W"] == 300, f"horti: craft {slow_} answers late, click {deaf_} is missed: 3 crafts, and the hit stays "
          f"(at {g.at}, {last_['result']}, {last_['counts']}, {txt[-200:]})")

# ... the Pause button right after such a craft. The station has no stack to look at, so the item says what happened: a new roll that came meanwhile stays counted.
# comes_: it's there when the pause is over. Else it comes after that, and the run has to go on waiting for it
sv_front3 = m.game_in_focus
for slow_, deaf_, comes_ in ((2, 0, True), (0, 2, True), (3, 0, True), (2, 0, False), (3, 0, False)):
    g, sv_sleep2, cut_, front_ = LateOrDeaf("bad 1", "bad 2", "bad 3", HIT, "ruined", "ruined", item=MAP), a._sleep, [], [True]
    g.slow, g.deaf = slow_, deaf_
    m.game_in_focus = lambda: front_[0]

    def pause_late(secs):
        if secs == m.Slot.AGAIN and not cut_:
            cut_.append(1)
            front_[0] = False                # the app's window is in front then
            a.pause_event.set()
            m.threading.Timer(0.25, lambda: (comes_ and setattr(g, "looks", 4), front_.__setitem__(0, True), a.pause_event.clear())).start()
        sv_sleep2(secs)

    a._sleep = pause_late
    _g, txt = horti_go(g, focus=True)
    a._sleep, m.game_in_focus = sv_sleep2, sv_front3
    last_ = m.history_load()[-1]
    check(cut_ and g.at == 3 and last_["result"] == "MATCH" and last_["counts"]["crafts"] == 3 and last_["life"]["W"] == 300, f"horti: the Pause button right after craft {slow_ or deaf_} ({'late' if slow_ else 'missed'}, {comes_}): 3 crafts "
          f"(at {g.at}, {last_['result']}, {last_['counts']}, {txt[-200:]})")

# ... a pause right between the two looks, with another item put in: the first look had seen that the click did nothing
g, sv_sleep2, cut_ = Refuses("bad 1", "bad 2", good=0), a._sleep, []


def pause_cut(secs):
    if secs == m.Slot.AGAIN and not cut_:
        cut_.append(1)
        a.pause_event.set()
        g.lifted = True                      # the player takes the item out
        m.threading.Timer(0.25, lambda: (setattr(g, "at", 1), setattr(g, "lifted", False), a.pause_event.clear())).start()
    sv_sleep2(secs)


a._sleep = pause_cut
ess_run(g)
a._sleep = sv_sleep2
last_ = m.history_load()[-1]
check(cut_ and g.orbs == 0 and last_["result"] == "STALLED" and not last_["counts"].get("orb"), f"a pause between the two looks: no orb was used ({last_['result']}, {last_['counts']})")


# ----- the roller's own window over a spot ("Keep this window on top" is on from the start): the click would press something in the roller
sv_own, m.own_window_here = m.own_window_here, lambda: True
hg, txt = horti_go(HortiGame(*NEVER, item=MAP))
check(hg.crafts == 0 and not hg.lifted and "own window" in txt and m.history_load()[-1]["counts"]["crafts"] == 0, f"horti: the window covers the Craft button ({hg.crafts}, {txt[-300:]})")
check(m.history_load()[-1]["result"] == "WINDOW IN THE WAY" and "Error" not in m.history_load()[-1]["detail"], f"... said as what it is, not as an error to report ({m.history_load()[-1]})")
g = Game(*NEVER)
check(roll(g) == 0 and not g.held, "map: ... no orb is picked up")
drain()
roll(Game(*NEVER))
said_1 = done_text()
ess_run(Game(*NEVER))
g = Swapper(*STEPS_)
end_, n_ = aug_go(g)
check(said_1.startswith("The roller's own window") and [h_["result"] for h_ in m.history_load()[-2:]] == ["WINDOW IN THE WAY"] * 2 and not n_ and not g.done and end_.startswith("The roller's own window"),
      f"... on every page ({said_1!r}, {[h_['result'] for h_ in m.history_load()[-2:]]}, {n_}, {end_!r})")
m.own_window_here = sv_own
# ... and a pop-up of the roller ("whisper from ...") that is still open when a run goes on is closed first: it can lie over the orbs
pop_log, sv_after2, g = [], a.after, Game(*NEVER)
a.after = lambda ms, f=None, *x: f and f(*x)


def whisper_():
    if g.orbs == 2 and g.held and not a.overlay.pops:
        a.overlay.pops = [type("Pop", (), {"destroy": lambda s_: pop_log.append(len(events) - at_[0])})()]
        at_[0] = len(events) + 1
        a.pause_event.set()
        m.threading.Timer(0.05, a.pause_event.clear).start()


at_, g.on_click = [0], whisper_
events.clear()
n = roll(g, max_rolls=6)
a.after = sv_after2
check(n == 6 and pop_log[:1] == [0] and not a.overlay.pops, f"a pop-up from the pause is closed before the next click ({n}, {pop_log}, {len(a.overlay.pops)})")
a.overlay.pops = []


# ----- the Stash tools page: moving items, the factory and the map device click by themselves, so they keep the same rules as every run:
# stop key, pause, screen corner, dry run, the game in front (found by reading the code, 2026-12-23: they had none of these checks here) -----
class StashGame:
    """The stash over the inventory. A cell holds an item's text; Ctrl + click moves it between the open tab and the inventory. Maps and
    magic rings ("2 to go") are rolled by the orb stack in the inventory: each orb brings the target one nearer."""
    SRC, DST = (100, 60), (200, 60)

    def __init__(self, tab, inv=None, room=144, on_click=None, big=False, affinity=None, lag=0, after_dst="src"):
        self.big = big                       # items have their real size, kept under their top left cell
        self.affinity = affinity             # the tab that Ctrl + click sends every item to, whichever is open; with Shift it goes to the open one
        self.lag, self.next = lag, None      # seconds until the game shows the tab that was clicked
        self.after_dst = after_dst           # what the place of this tab's name opens once the done tab was open: the row of names can move along
        self.tabs, self.open, self.inv = {"src": dict(tab), "dst": {}, "third": {(7, 7): TO_MAP.format(99, 9)}}, "src", dict(inv or {})
        self.room, self.on_click, self.mouse, self.held, self.did = room, on_click, (5, 5), None, []

    def cells(self, where):
        return {"tab": ((100, 100), 12, 12), "inv": ((300, 100), 5, 12)}[where]

    def holds(self, p):
        cells, key = self.here(p)
        return key in cells

    def here(self, p=None):
        if self.next and m.time.time() >= self.next[0]:
            self.open, self.next = self.next[1], None
        x, y = p or self.mouse
        for where in ("tab", "inv"):
            (x0, y0), rows, cols = self.cells(where)
            r, c = round((y - y0) / 10), round((x - x0) / 10)
            if 0 <= r < rows and 0 <= c < cols:
                cells = self.tabs[self.open] if where == "tab" else self.inv
                return cells, next((k for k, t in cells.items() if (r, c) in self.covers(k, t)), (r, c))
        return {}, None

    def covers(self, key, text):
        w, h = m.ST.item_size(text) if self.big else (1, 1)
        return {(key[0] + r, key[1] + c) for r in range(h) for c in range(w)}

    def place(self, to, rows, cols, text):
        """The first place in `to` where the item fits, or None."""
        full = set().union(*(self.covers(k, t) for k, t in to.items()))
        return next((k for k in ((r, c) for r in range(rows) for c in range(cols))
                     if all(r < rows and c < cols and (r, c) not in full for r, c in self.covers(k, text))), None)

    def near(self, p):
        return abs(self.mouse[0] - p[0]) <= 4 and abs(self.mouse[1] - p[1]) <= 4

    def click(self, *args, button="left", **k):
        self.on_click and self.on_click()
        cells, key = self.here()
        self.did.append((button, frozenset(keys_down), self.mouse))
        for name, spot in (("src", self.SRC), ("dst", self.DST)):
            if self.near(spot):
                self.next = m.time.time() + self.lag, self.after_dst if name == "src" and self.open == "dst" else name
        if key not in cells:
            return
        elif "ctrl" in keys_down:
            to = self.tabs[self.affinity if self.affinity and "shift" not in keys_down else self.open]
            to, rows, cols, room = (self.inv, 5, 12, 60) if cells is not self.inv else (to, 12, 12, self.room)
            spot = self.place(to, rows, cols, cells[key])
            if len(to) < room and spot:
                to[spot] = cells.pop(key)
        elif button == "right":
            self.held = key if "Stack Size" in cells[key] else None
        elif self.held and "to go" in cells[key]:
            orb, n = self.inv[self.held].split("Stack Size: ")[0], int(self.inv[self.held].split("Stack Size: ")[1].split("/")[0]) - 1
            left = int(re.search(r"(\d+) to go", cells[key]).group(1)) - 1
            cells[key] = re.sub(r"\d+ to go.*", f"{left} to go" + (" " + HIT if left <= 0 else ""), cells[key])
            if n:
                self.inv[self.held] = f"{orb}Stack Size: {n}/20\n"
            else:
                del self.inv[self.held]
            if not n or "shift" not in keys_down:
                self.held = None

    def copy(self):
        cells, key = self.here()
        if key in cells:
            clip["text"] = cells[key]


SLOT_AT, ACT_AT = (700, 75), (700, 90)


class DeviceGame(StashGame):
    """The map device of 3.30.0f, as tried in the game on 2026-12-23. It opens the Atlas over everything. The slot for the map and Activate are
    there only when an area is chosen (the game remembers it), and the inventory comes with them. It stays (bag) when the area is left again.
    Ctrl + click puts a map into the slot, or into the device's storage when there is no free slot; Threads always go into the storage. The tooltip
    of an area under the mouse covers the title of the Atlas. Activate is gold with a map in the slot, else grey, and lit under the mouse. The
    panel lies over its area: always at the same height, but further left or right (shift) for another one."""
    DEVICE = (500, 60)

    def __init__(self, inv, atlas=False, area=True, slot="", stash=False, lag=0, far=False, stuck=False, dead=False, bag=False, shift=0):
        super().__init__({}, inv, lag=lag)
        self.atlas, self.area, self.slot, self.stash = atlas, area, slot, stash
        self.far, self.stuck, self.dead = far, stuck, dead      # too far from the device; Ctrl + click does nothing; Activate does nothing
        self.bag, self.SLOT, self.ACTIVATE = bag, (SLOT_AT[0] + shift, SLOT_AT[1]), (ACT_AT[0] + shift, ACT_AT[1])
        self.storage, self.device, self.opens = [], [], None

    def tick(self):
        if self.opens and m.time.time() >= self.opens:
            self.atlas, self.stash, self.opens = True, False, None

    def panel(self):
        self.tick()
        return self.atlas and self.area

    def shown(self):
        """Is the inventory on screen?"""
        return self.panel() or (self.bag if self.atlas else self.stash)

    def holds(self, p):
        return super().holds(p) if self.shown() else sum(p) % 40 < 30      # walls and floor look like items

    def copy(self):
        if self.panel() and self.near(self.SLOT):
            clip["text"] = self.slot or clip["text"]
        elif self.shown():
            super().copy()

    def click(self, *args, button="left", **k):
        self.on_click and self.on_click()
        self.did.append((button, frozenset(keys_down), self.mouse))
        cells, key = self.here()
        if not self.panel():
            if self.near(self.DEVICE):
                self.device.append("a click on the Atlas" if self.atlas else "open")
                self.opens = None if self.atlas or self.far else m.time.time() + self.lag
            elif self.shown() and key in cells and "ctrl" in keys_down:
                self.storage.append(cells.pop(key))
                self.device.append("into the storage" if self.atlas else "into the stash")
        elif self.near(self.DEVICE):
            self.device.append("a click on the Atlas")
        elif self.near(self.ACTIVATE):
            self.device.append("activate " + (self.slot.split("\n")[2] if self.slot else "nothing"))
            if self.slot and not self.dead:
                self.atlas, self.slot = False, ""
        elif key in cells and "ctrl" in keys_down and not self.stuck:
            text = cells.pop(key)
            if "Maps" in text and not self.slot:
                self.slot = text
            else:
                self.storage.append(text)

    def shot(self, region):
        """What the screen shows there: the title of the Atlas in dark letters on a gold plate, or the hideout."""
        self.tick()
        x, y, w, h = region
        im = Image.new("RGB", (1000, 400), (60, 45, 35))
        d = ImageDraw.Draw(im)
        for i in range(0, 1000, 9):
            d.line((i, 0, 1000 - i, 400), fill=(90, 70, 40), width=2)
        area_tip = self.atlas and not self.area and self.near(self.DEVICE)
        if self.atlas and not area_tip:
            d.rectangle((420, 10, 580, 40), fill=(182, 154, 99))
            for i, c in enumerate("ATLAS"):
                d.rectangle((470 + i * 13, 16, 474 + i * 13, 34), fill=(25, 20, 15))
                d.rectangle((470 + i * 13, 16 + "ATLAS".index(c) * 4, 479 + i * 13, 19 + "ATLAS".index(c) * 4), fill=(25, 20, 15))
        if self.panel():
            lit, x0 = 40 * self.near(self.ACTIVATE), self.ACTIVATE[0]
            d.rectangle((x0 - 60, 78, x0 + 60, 102), fill=(70 + lit, 30 + lit, 20 + lit) if self.slot else (45 + lit,) * 3)
            for i, bar in enumerate((0, 3, 1, 2, 3, 0, 2, 1, 3)):
                d.rectangle((x0 - 50 + i * 12, 83, x0 - 47 + i * 12, 97), fill=(215 + lit, 160 + lit, 80 + lit) if self.slot else (175 + lit,) * 3)
                d.rectangle((x0 - 50 + i * 12, 83 + bar * 4, x0 - 42 + i * 12, 85 + bar * 4), fill=(215 + lit, 160 + lit, 80 + lit) if self.slot else (175 + lit,) * 3)
        return im.crop((x, y, x + w, y + h))


TO_MAP = "Item Class: Maps\nRarity: Rare\nDread {}\nCrypt Map\n--------\n{} to go\n"
TO_RING = "Item Class: Rings\nRarity: Magic\nCoral Ring {}\n--------\n{} to go\n"
ORB_AT, st_ = (0, 0), a.stash
sv_stash = (st_.after, m.ST.filled_cells, pg.moveTo, m.game_in_focus, dict((k_, v_.get()) for k_, v_ in a.vars.items()), a.regex_text.typed, set(a.selected), set(a.craft.selected), a._active_runner)
m.ST.filled_cells = lambda img, cen, origin, size, thr=9.0: {k for k, p in cen.items() if GAME[0].holds(p)}
StashGame.shot = lambda self, region: "picture"
pg.screenshot = lambda region=None: GAME[0].shot(region)
sv_rect, m._game_rect = m._game_rect, lambda: (0, 0, 1000, 400)
FRONT = [True]
m.game_in_focus = lambda: FRONT[0]
for k_, v_ in dict(unsafe_on=True, focus_guard=True, dry_run=False, st_grid="Normal stash tab (12 x 12)", st_x1=100, st_y1=100, st_x2=210, st_y2=210, inv_x1=300, inv_y1=100, inv_x2=410, inv_y2=140,
                   inv_cols=12, inv_rows=5, fa_src_x=100, fa_src_y=60, fa_dst_x=200, fa_dst_y=60, md_x=500, md_y=60, md_sx=700, md_sy=75, md_ax=700, md_ay=90, md_activate=True, chaos_x=300, chaos_y=100,
                   max_rolls=5000, per_map=20, stall_limit=3, delay_min=0.1, delay_max=0.15, start_delay=1, chaos_have="", hit_value="", dry_stop=0, budget_val="", mode="single", use_selection=False,
                   m_pre="Any", m_suf="Any", m_wp="Off", m_ws="Off", hold_orb=True, c_regex='"pack size"', c_final_regex="", c_target_class="", c_action="stop", c_mode="single", c_smart=False, c_prep=False,
                   c_orb_check=False, c_adv=False, c_alt_x=300, c_alt_y=100, c_max=20, c_settle=0, debug_log=False).items():
    a.vars[k_].set(v_)
a.regex_text.typed = '"pack size"'
said_ = {}
for name_ in ("move_note", "fa_note", "md_note"):
    setattr(st_, name_, type("L", (), {"config": lambda s_, _n=name_, **k: said_.setdefault(_n, []).append(k.get("text", ""))})())


def stash_go(game, start, note, during=None):
    """Runs one of the page's loops: its clicks on their own thread, timers and messages here, as in the window. Returns what its line says at the end."""
    GAME[0], m._real_click, todo = game, game.click, []
    st_.after = lambda ms, f=None, *x: todo.append((f, x))
    while not a.q.empty():
        a.q.get_nowait()
    said_.clear()
    clip["text"] = ""
    keys_down.clear()
    FRONT[0] = True
    start()
    end = time.time() + 12
    while (st_._busy or todo) and time.time() < end:
        while todo:
            f_, x_ = todo.pop(0)
            f_ and f_(*x_)
        a._poll()
        during and during()
        time.sleep(0.001)
    check(not st_._busy, f"the loop ends ({said_})")
    a.worker and a.worker.join(5)
    a.craft.worker and a.craft.worker.join(5)
    a._poll()
    return (said_.get(note) or [""])[-1]


def stock_(n, text=TO_MAP, go=lambda i: 1 + i % 3):
    return {(i // 12, i % 12): text.format(i, go(i)) for i in range(n)}


orbs_ = lambda n, name="Chaos Orb": {ORB_AT: currency(name, n)}
ready_ = lambda g, where: sum(HIT in t for t in (g.tabs["dst"] if where == "dst" else g.inv if where == "inv" else g.tabs["src"]).values())

# the factory: takes the maps out of the tab, rolls them, puts them in the done tab. The orbs lie in the inventory and stay there. (In Windows
# deiconify also makes the window the active one, so after every batch the roller itself was in front instead of the game)
g = StashGame(stock_(70), orbs_(500))
sv_dei, a.deiconify = a.deiconify, lambda: FRONT.__setitem__(0, False)
end_ = stash_go(g, st_.factory, "fa_note")
a.deiconify = sv_dei
check(not g.tabs["src"] and len(g.tabs["dst"]) == ready_(g, "dst") == 70 and list(g.inv) == [ORB_AT] and "2 batches done" in end_, f"factory, 70 maps: all rolled and in the done tab ({len(g.tabs['src'])}, {ready_(g, 'dst')}, {list(g.inv)}, {end_!r})")
check((a.vars["mode"].get(), a.vars["use_selection"].get(), a.selected) == ("single", False, sv_stash[6]) and not a._factory and not keys_down, "... and the Map chaos page has your own settings again")
a.vars["fa_kind"].set("Alteration crafting")
g = StashGame({**stock_(6, TO_RING), (3, 3): currency("Orb of Fusing", 7), (3, 4): "Item Class: Map Fragments\nRarity: Normal\nTitanic Scarab\n--------\nx\n"}, orbs_(500, "Orb of Alteration"))
end_ = stash_go(g, st_.factory, "fa_note")
check(len(g.tabs["dst"]) == ready_(g, "dst") == 6 and set(g.tabs["src"]) == {(3, 3), (3, 4)} and list(g.inv) == [ORB_AT] and "1 batch done" in end_, f"factory, 6 rings for Alterations: orbs and scarabs stay in the tab ({g.tabs}, {end_!r})")
# gloves take four cells: each pair is crafted once, not once for every cell, and only as many are taken as there is room for
a.vars["c_max"].set(2)
g = StashGame({(r_, c_): TO_RING.replace("Rings", "Gloves").format(f"{r_}-{c_}", 5) for r_ in (0, 2, 4) for c_ in range(0, 12, 2)}, orbs_(500, "Orb of Alteration"), big=True)
end_ = stash_go(g, st_.factory, "fa_note")
used_ = 500 - int(g.inv[ORB_AT].split("Stack Size: ")[1].split("/")[0])
check(len(g.tabs["dst"]) == 18 and not g.tabs["src"] and used_ == 36 and all("3 to go" in t for t in g.tabs["dst"].values()), f"factory, 18 gloves with 2 Alterations at most: {used_} used ({len(g.tabs['dst'])}, {end_!r})")
a.vars["c_max"].set(20)
# the orbs run out in the middle of a batch: the rest of the tab was put in the done tab unrolled
for kind_, text_, orb_ in (("Map chaos", TO_MAP, "Chaos Orb"), ("Alteration crafting", TO_RING, "Orb of Alteration")):
    a.vars["fa_kind"].set(kind_)
    g = StashGame(stock_(70, text_), orbs_(9, orb_))
    end_ = stash_go(g, st_.factory, "fa_note")
    check(not g.tabs["dst"] and len(g.tabs["src"]) == 11 and "stopped" in end_ and "in your inventory" in end_, f"factory, {kind_}: out of orbs, so it stops and nothing goes in the done tab ({len(g.tabs['src'])}, {len(g.tabs['dst'])}, {end_!r})")
a.vars["fa_kind"].set("Map chaos")
# a run that doesn't start, or a full done tab
a.vars["chaos_have"].set("0")
g = StashGame(stock_(5), orbs_(50))
sv_info, m.messagebox.showinfo = m.messagebox.showinfo, lambda *x, **k: FRONT.__setitem__(0, False)            # its message is in front now
end_ = stash_go(g, st_.factory, "fa_note")
m.messagebox.showinfo = sv_info
check(not g.tabs["dst"] and len(g.inv) == 6 and "didn't start" in end_, f"factory: the page's run doesn't start ({len(g.tabs['dst'])}, {len(g.inv)}, {end_!r})")
a.vars["chaos_have"].set("")
a.regex_text.typed = ""
g = StashGame(stock_(5), orbs_(50))
end_ = stash_go(g, st_.factory, "fa_note")
check(not g.did, f"factory: no target regex, so it doesn't begin ({len(g.did)}, {end_!r})")
a.regex_text.typed = '"pack size"'
a.vars["st_grid"].set("Inventory (12 x 5)")
end_ = stash_go(g, st_.factory, "fa_note")
check(not g.did and "stash tab" in end_, f"factory: the inventory isn't a stash tab ({end_!r})")
a.vars["st_grid"].set("Normal stash tab (12 x 12)")
a.vars["st_x2"].set(0)
end_ = stash_go(g, st_.factory, "fa_note")
check(not g.did and "first and last cell" in end_, f"factory: the tab's cells aren't set ({end_!r})")
a.vars["st_x2"].set(210)
g = StashGame(stock_(65), orbs_(500), room=20)
end_ = stash_go(g, st_.factory, "fa_note")
check(len(g.tabs["dst"]) == 20 and len(g.tabs["src"]) == 6 and "full" in end_, f"factory: the done tab is full, so no second batch ({len(g.tabs['dst'])}, {len(g.tabs['src'])}, {end_!r})")
# with an affinity for maps the game puts a Ctrl + clicked map into that tab, whichever is open: the rolled maps went back between the
# others and were rolled again. Ctrl + Shift + click goes into the open tab (tried in PoE1 3.30.0f, 2026-12-23)
g = StashGame(stock_(70), orbs_(500), affinity="src")
end_ = stash_go(g, st_.factory, "fa_note")
check(len(g.tabs["dst"]) == ready_(g, "dst") == 70 and not g.tabs["src"] and "2 batches done" in end_, f"factory: maps have an affinity for the tab they come from ({len(g.tabs['dst'])}, {len(g.tabs['src'])}, {end_!r})")
# a game that takes a second to show a tab: the results didn't go into the done tab, and that tab's items were taken for the next batch
g = StashGame(stock_(70), orbs_(500), lag=1.2)
end_ = stash_go(g, st_.factory, "fa_note")
check(len(g.tabs["dst"]) == ready_(g, "dst") == 70 and not g.tabs["src"] and "2 batches done" in end_, f"factory: a slow stash ({len(g.tabs['dst'])}, {len(g.tabs['src'])}, {end_!r})")
# a name that opens another tab than the one it was picked for: it stops before the first item moves
third_ = {(7, 7): TO_MAP.format(99, 9)}
for what_, game_, vars_, say_ in (
        ("the done tab's name opens this tab", {}, {"fa_dst_x": 100}, "another tab"),
        ("this tab's name opens the done tab", {}, {"fa_src_x": 200}, "another tab"),
        ("the names move along", {"after_dst": "third"}, {}, "while you see both")):
    sv_pick = {k_: a.vars[k_].get() for k_ in vars_}
    for k_, v_ in vars_.items():
        a.vars[k_].set(v_)
    g = StashGame(stock_(70), orbs_(500), **game_)
    end_ = stash_go(g, st_.factory, "fa_note")
    check(len(g.tabs["src"]) == 70 and g.tabs["third"] == third_ and list(g.inv) == [ORB_AT] and not any(k_ for _b, k_, _m in g.did) and say_ in end_, f"factory: {what_} ({len(g.tabs['src'])}, {g.tabs['third'] == third_}, {len(g.did)}, {end_!r})")
    for k_, v_ in sv_pick.items():
        a.vars[k_].set(v_)
# ... and when they move only later on, after the first batch
g = StashGame(stock_(70), orbs_(500))
g.on_click = lambda: g.did and g.did[-1][1] == {"ctrl", "shift"} and setattr(g, "after_dst", "third")
end_ = stash_go(g, st_.factory, "fa_note")
check(len(g.tabs["dst"]) == 60 - 1 and len(g.tabs["src"]) == 70 - 59 and g.tabs["third"] == third_ and "1 batch" in end_ and "another tab" in end_, f"factory: the names move along after the first batch ({len(g.tabs['dst'])}, {len(g.tabs['src'])}, {end_!r})")
# the questions a page asks before a run come once, before the factory begins. A pop-up in every batch took the game's place in front
sv_ask, asked_ = m.messagebox.askyesno, []
m.messagebox.askyesno = lambda title, text, **k: asked_.append(text) or yes_
a.vars["fa_kind"].set("Alteration crafting")
a.vars["c_target_class"].set("Boots")
a.vars["c_regex"].set('"hel|pack size"')
for yes_ in (True, False):
    asked_.clear()
    g = StashGame(stock_(70, TO_RING), orbs_(500, "Orb of Alteration"))
    end_ = stash_go(g, st_.factory, "fa_note")
    check(len(asked_) == 1 and len(g.tabs["dst"]) == 70 * yes_ and bool(g.did) == yes_, f"factory: asked once, answer {yes_} ({len(asked_)}, {len(g.tabs['dst'])}, {len(g.did)}, {end_!r})")
m.messagebox.askyesno = sv_ask
a.vars["c_target_class"].set("")
a.vars["c_regex"].set('"pack size"')
a.vars["fa_kind"].set("Map chaos")


# stop, pause, the corner, another window, dry run: for every loop of the page
def key_(name):
    return lambda: a._on_key(type("Key", (), {"name": a.hk[name], "char": None})())


THREADS_ = "Item Class: Map Fragments\nRarity: Normal\n{} Thread\n--------\nStack Size: 20/100\n"
BAG_ = {(0, 1): "Item Class: Rings\nRarity: Rare\nDoom Loop\nCoral Ring\n--------\nx\n", (1, 1): THREADS_.format("Breach"), (2, 1): TO_MAP.format(1, 1), (3, 1): TO_MAP.format(2, 1), (0, 2): THREADS_.format("Legion")}
# picking the Activate button also teaches the roller how the title of the Atlas and the button look, the latter without the mouse on it
GAME[0] = DeviceGame({}, atlas=True)
GAME[0].mouse = ACT_AT
sv_position, pg.position, sv_after = pg.position, lambda: GAME[0].mouse, st_.after
st_.after = lambda ms, f=None, *x: f and f(*x)
st_._pick("Activate button", "md_ax", "md_ay", 0)
pg.position, st_.after = sv_position, sv_after
check(GAME[0].mouse == ACT_AT and Image.open(m._icon_file("md_ax")).convert("RGB").getpixel((20, 30)) == (45, 45, 45), "picking Activate: the mouse is back on it, and the picture was taken without it")
for what_, game_, want_ in (("the hideout", {}, (False, None)), ("the Atlas without an area", dict(atlas=True, area=False), (True, None)), ("an area chosen", dict(atlas=True), (True, (0, 0))),
                            ("a map in the slot", dict(atlas=True, slot=TO_MAP.format(1, 1)), (True, (0, 0))), ("an area further left", dict(atlas=True, shift=-463), (True, (-463, 0))),
                            ("one further right, with a map in the slot", dict(atlas=True, shift=222, slot=TO_MAP.format(1, 1)), (True, (222, 0)))):
    GAME[0] = DeviceGame({}, **game_)
    got_ = st_._title_there(), st_._panel_at(ACT_AT)
    check(got_ == want_, f"map device: what is on screen, {what_}: {got_} (title, how far the panel is from where it was picked)")


def read_(g):
    """The items of the open tab as "Read the cells" leaves them."""
    st_.items = [{"idx": n, "text": t, "first": k, "cells": [k], "adv": "vendor"} for n, (k, t) in enumerate(sorted(g.tabs["src"].items()))]
    return st_.items


# (name, a new game, how it starts, its line, clicks at least, the click at which something happens, the copy or Ctrl + click at which the window changes)
LOOPS = (("moving", lambda: StashGame(stock_(9)), lambda: st_.move(read_(GAME[0] or g)), "move_note", 9, 2, 7), ("factory", lambda: StashGame(stock_(9), orbs_(50)), st_.factory, "fa_note", 20, 2, 7),
         ("map device", lambda: DeviceGame(BAG_), st_.load_device, "md_note", 3, 1, 5))
for name_, new_, start_, note_, most_, mid_, lose_ in LOOPS:
    GAME[0] = g = new_()
    end_ = stash_go(g, start_, note_)
    check(len(g.did) >= most_ and not keys_down, f"{name_}: runs to its end ({len(g.did)}, {end_!r})")
    if name_ == "map device":
        check(g.device == ["open", "activate Dread 1"] and set(g.inv) == set(BAG_) - {(2, 1)} and "Dread 1" in end_, f"map device: the first map, Activate ({g.device}, {end_!r})")
    if name_ == "moving":
        check(len(g.inv) == 9 and all("ctrl" in k_ for _b, k_, _m in g.did), f"moving: all nine are in the inventory ({len(g.inv)})")
    # stop key
    GAME[0] = g = new_()
    g.on_click = lambda: len(g.did) == mid_ and key_("stop")()
    end_ = stash_go(g, start_, note_)
    check(len(g.did) == mid_ + 1 and "topped" in end_ and not keys_down, f"{name_}: the stop key ({len(g.did)}, {end_!r})")
    # pause: no click until it goes on; the player's own mouse is somewhere else by then
    GAME[0] = g = new_()
    paused_ = []

    def wait_():
        if len(g.did) == mid_ + 1 and not paused_:
            key_("pause")()
            paused_.append((time.time(), None))
        elif paused_ and paused_[-1][1] is None and time.time() - paused_[0][0] > 0.1:
            paused_[:] = [(paused_[0][0], len(g.did))]
            g.mouse = (333, 333)
            key_("pause")()
    end_ = stash_go(g, start_, note_, wait_)
    check(paused_ and paused_[0][1] in (mid_ + 1, mid_ + 2) and len(g.did) >= most_ and (333, 333) not in [p for _b, _k, p in g.did], f"{name_}: the pause key ({paused_}, {len(g.did)}, {end_!r})")
    # the mouse in the corner: the click fails there, and no key goes up by pyautogui itself
    GAME[0] = g = new_()

    def corner_():
        if len(g.did) == mid_:
            g.mouse = (0, 0)
            raise pg.FailSafeException("corner")
    g.on_click = corner_
    end_ = stash_go(g, start_, note_)
    check(len(g.did) == mid_ and "corner" in end_ and not keys_down, f"{name_}: the screen corner, and no key stays down ({len(g.did)}, {end_!r}, {keys_down})")
    # another window comes to the front: it gets no click
    GAME[0] = g = new_()
    sv_click, count_ = g.click, []
    m_down = pg.keyDown
    pg.keyDown = lambda k: (m_down(k), k == "ctrl" and count_.append(1), len(count_) >= lose_ and FRONT.__setitem__(0, False))[0]
    g.on_click = lambda: check(FRONT[0], f"{name_}: a click in another window")
    end_ = stash_go(g, start_, note_)
    pg.keyDown = m_down
    check(not FRONT[0] and "active window" in end_ and not keys_down, f"{name_}: another window in front ends it ({len(g.did)}, {end_!r})")
    # dry run ticked, with no run since: it clicked for real. And the other way round: a dry run before, and nothing was moved
    for dry_ in (True, False):
        m.DRY["on"] = not dry_
        a.vars["dry_run"].set(dry_)
        GAME[0] = g = new_()
        end_ = stash_go(g, start_, note_)
        check((not g.did and "othing was clicked" in end_ and "oved" not in end_ and "oaded" not in end_) if dry_ else len(g.did) >= most_, f"{name_}, dry run {dry_} ({len(g.did)}, {end_!r})")
    m.DRY["on"] = False
    # the start key does nothing while a loop is on
    GAME[0] = g = new_()
    began_, sv_run, press_ = [], m.App._run, []
    if name_ != "factory":
        m.App._run = lambda *x: began_.append(1)
    end_ = stash_go(g, start_, note_, lambda: (len(g.did) == mid_ and not press_ and (press_.append(1), a.q.put(("hotkey_start",))), press_ and len(g.did) < 9 and a.run_active and began_.append(2)))
    m.App._run = sv_run
    check(not began_ and len(g.did) >= most_, f"{name_}: the start key begins no other run ({began_}, {end_!r})")
check(not a._any_run(), "nothing is going on any more")
MAP1_, MAP2_ = TO_MAP.format(1, 1), TO_MAP.format(2, 1)
for what_, game_, want_, slot_, left_, say_ in (
        ("the device is open already (first map, or Threads put in by hand)", dict(atlas=True), ["activate Dread 1"], "", 4, "Dread 1"),
        ("a map is in the slot already: that one runs", dict(atlas=True, slot=MAP2_), ["activate Dread 2"], "", 5, "Dread 2"),
        ("the stash is open: the map doesn't go back into it", dict(stash=True), ["open", "activate Dread 1"], "", 4, "Dread 1"),
        ("a slow device", dict(lag=1.5), ["open", "activate Dread 1"], "", 4, "Dread 1"),
        ("another area than the one it was picked for", dict(shift=-377), ["open", "activate Dread 1"], "", 4, "Dread 1"),
        ("another area, the device is open", dict(atlas=True, shift=181), ["activate Dread 1"], "", 4, "Dread 1"),
        ("too far away, so the device doesn't open", dict(far=True), ["open"], "", 5, "didn't open"),
        ("no area chosen yet", dict(area=False), ["open"], "", 5, "area"),
        ("no area chosen yet, the Atlas is open", dict(atlas=True, area=False), [], "", 5, "area"),
        ("the area was left again, so only the inventory is there", dict(atlas=True, area=False, bag=True), [], "", 5, "area"),
        ("the map stays in the inventory", dict(stuck=True), ["open"], "", 5, "Activate wasn't pressed"),
        ("Activate does nothing", dict(dead=True), ["open", "activate Dread 1"], MAP1_, 4, "still open")):
    g = DeviceGame(BAG_, **game_)
    end_ = stash_go(g, st_.load_device, "md_note")
    check(g.device == want_ and g.slot == slot_ and len(g.inv) == left_ and not g.storage and say_ in end_, f"map device: {what_} ({g.device}, {g.slot[:40]!r}, {len(g.inv)}, {len(g.storage)}, {end_!r})")
g = DeviceGame({k_: t_ for k_, t_ in BAG_.items() if "Maps" not in t_})
end_ = stash_go(g, st_.load_device, "md_note")
check(g.device == ["open"] and len(g.inv) == 3 and "No map" in end_, f"map device: no map in the inventory ({g.device}, {len(g.inv)}, {end_!r})")
a.vars["md_activate"].set(False)
g = DeviceGame(BAG_)
end_ = stash_go(g, st_.load_device, "md_note")
check(g.device == ["open"] and g.slot == MAP1_ and "Dread 1" in end_, f"map device: Activate is left to you ({g.device}, {g.slot[:40]!r}, {end_!r})")
a.vars["md_activate"].set(True)
# a dry run with the device open goes over the map and Activate, without a click
a.vars["dry_run"].set(True)
g, went_ = DeviceGame(BAG_, atlas=True), []
sv_move, pg.moveTo = pg.moveTo, lambda *x, **k: (went_.append(x), sv_move(*x, **k))[1]
end_ = stash_go(g, st_.load_device, "md_note")
pg.moveTo = sv_move
a.vars["dry_run"].set(False)
check(not g.did and ACT_AT in went_ and (310, 120) in went_ and "othing was clicked" in end_, f"map device: a dry run with the device open ({len(g.did)}, {end_!r})")
# what has to be picked before
for keys_, say_, to_ in ((("md_x", "md_y"), "Pick the map device", 0), (("md_sx", "md_sy"), "slot", 0), (("md_ax", "md_ay"), "Activate", 0), (("md_sx", "md_sx"), "same area", 400)):
    for k_ in keys_:
        a.vars[k_].set(to_)
    g = DeviceGame(BAG_)
    end_ = stash_go(g, st_.load_device, "md_note")
    check(not g.did and say_ in end_, f"map device: {keys_[0]} isn't picked ({len(g.did)}, {end_!r})")
    for k_, v_ in zip(("md_x", "md_y", "md_sx", "md_sy", "md_ax", "md_ay"), DeviceGame.DEVICE + SLOT_AT + ACT_AT):
        a.vars[k_].set(v_)
for pic_ in ("md_title", "md_ax"):
    os.rename(m._icon_file(pic_), m._icon_file(pic_) + ".away")
    g = DeviceGame(BAG_)
    end_ = stash_go(g, st_.load_device, "md_note")
    check(not g.did and "Activate" in end_, f"map device: positions from another PC, so the roller never saw the device ({pic_}, {len(g.did)}, {end_!r})")
    os.rename(m._icon_file(pic_) + ".away", m._icon_file(pic_))
# this window can be over the middle of the game, where the device and the title are: it is invisible, and lets clicks through, while the loader works
glass_, sv_attr = [], st_.attributes
st_.attributes = lambda *x, **k: x[:1] == ("-alpha",) and glass_.append(x[1])
for what_, game_, press_ in (("to its end", {}, None), ("the device doesn't open", dict(far=True), None), ("the stop key", {}, "stop")):
    g = DeviceGame(BAG_, **game_)
    seen_, glass_[:] = [], []
    g.on_click = lambda: (seen_.append(glass_[-1:]), press_ and key_(press_)())
    end_ = stash_go(g, st_.load_device, "md_note")
    check(seen_ and all(x_ == [0.0] for x_ in seen_) and glass_[-1] == 1.0, f"map device, {what_}: the roller's window is invisible for the clicks and back at the end ({seen_}, {glass_}, {end_!r})")
st_.attributes = sv_attr
# ... and a click that would still land in the roller itself isn't made, on this page either
sv_own, m.own_window_here = m.own_window_here, lambda: True
for what_, new_, start_, note_ in (("map device", lambda: DeviceGame(BAG_), st_.load_device, "md_note"), ("factory", lambda: StashGame(stock_(9), orbs_(50)), st_.factory, "fa_note")):
    g = new_()
    end_ = stash_go(g, start_, note_)
    check(not g.did and "own window" in end_, f"{what_}: the roller's window covers the spot ({len(g.did)}, {end_!r})")
m.own_window_here = sv_own
m._game_rect = sv_rect
st_._busy = True
check(a._any_run() and a.any_busy(), "moving your mouse pauses these loops too, and no test or price scan runs beside them")
st_._busy = False
# the tab changed since it was read (another tab open, something moved by hand): the wrong item went to the vendor
GAME[0] = g = StashGame(stock_(9))
read_(g)
g.tabs["src"][(0, 4)] = TO_MAP.format("another", 1)
end_ = stash_go(g, lambda: st_.move(st_.items), "move_note")
check(len(g.inv) == 4 and "Read the cells again" in end_ and any("another" in t for t in g.tabs["src"].values()), f"moving: stops at an item that isn't the one it read ({len(g.inv)}, {end_!r})")
# the pause key works on the run that is going, whatever page is open: with the Dashboard open it did nothing
a._active_runner = sv_stash[8]
sv_get, a.tabs.nametowidget = getattr(a.tabs, "nametowidget", None), lambda x: a.dashboard
for tab_, name_ in ((a.craft, "craft"), (a.horti, "horti"), (a.essence, "essence")):
    sv_worker, tab_.worker = tab_.worker, type("Alive", (), {"is_alive": lambda s_: True})()
    a.pause_event.clear()
    a.q.put(("hotkey_pause",))
    a._poll()
    check(a.pause_event.is_set(), f"pause key during a run of the {name_} page, with the Dashboard open")
    a.phone_command("resume")
    check(not a.pause_event.is_set(), f"... and resume from the phone ({name_})")
    tab_.worker = sv_worker
a.tabs.nametowidget = sv_get
# the chat, search and price keys press keys in the game and use the clipboard: not in the middle of a run of any page (only a Map chaos run
# kept them off), but they do while it is paused
sent_, sv_keys_ = [], (m.send_chat, m.paste_search, a.price_check, a.craft.worker, m.threading.Thread)
m.send_chat, m.paste_search, a.price_check, a.lib_regex = (lambda t: sent_.append("chat")), (lambda t: sent_.append("search")), (lambda *x: sent_.append("price")), "life"
m.threading.Thread = type("Now", (), {"__init__": lambda s_, target=None, args=(), **k: s_.__dict__.update(go=lambda: target(*args)), "start": lambda s_: s_.go()})
a.vars["chat1_cmd"].set("/hideout")
for runs_, paused_, want_ in ((False, False, 3), (True, False, 0), (True, True, 3)):
    a.craft.worker = type("Alive", (), {"is_alive": lambda s_, _r=runs_: _r})()
    (a.pause_event.set if paused_ else a.pause_event.clear)()
    sent_.clear()
    for key__ in ("chat1", "regex", "price"):
        a.xhk_fire(key__)
    check(len(sent_) == want_, f"chat, search and price key, a run going: {runs_}, paused: {paused_} ({sent_})")
a.pause_event.clear()
m.send_chat, m.paste_search, a.price_check, a.craft.worker, m.threading.Thread = sv_keys_
# what was in your clipboard comes back only when the game has had time to paste: a slow moment, and it went into the chat instead
for call_, name_ in ((m.send_chat, "chat"), (m.paste_search, "search")):
    slept_, sv_sleep, sv_kd, sv_cp = [], m.time.sleep, pg.keyDown, pc.copy
    clip["text"] = "something private"
    m.time.sleep = slept_.append
    pg.keyDown = lambda k: k == "v" and slept_.clear()
    pc.copy = lambda t: (slept_.append("back") if t == "something private" else None, clip.update(text=t))
    call_("/hideout")
    m.time.sleep, pg.keyDown, pc.copy = sv_sleep, sv_kd, sv_cp
    check(slept_[-1] == "back" and sum(slept_[:-1]) >= 0.4 and clip["text"] == "something private", f"{name_} key: the clipboard is put back after {sum(x_ for x_ in slept_ if x_ != 'back'):.2f} s")
    # an item you had copied before is no new one then: the Recombinator took it as its second item
    m.OWN_COPY[0], clip["text"], a._clip_last, got_ = 0.0, "Item Class: Rings\nx", "/hideout", []
    sv_get, sv_load, a.tabs.nametowidget, a.recomb.load_item_text = getattr(a.tabs, "nametowidget", None), a.recomb.load_item_text, lambda x: a.recomb, lambda *x: got_.append(x)
    call_("/hideout")
    a._clip_watch()
    a.tabs.nametowidget, a.recomb.load_item_text = sv_get, sv_load
    check(not got_ and clip["text"].startswith("Item Class"), f"{name_} key: the item from before isn't loaded again ({got_})")
# a regex saved from the item regex editor of 1.5.0 or older has (?m) in it, with which the game's search finds nothing: it's copied and pasted without
OLD_RX, NEW_RX, seen_ = '"(?m)^hellion\'s$" "life"', '"^hellion\'s$" "life"', []
sv_cp, sv_lib = pc.copy, getattr(a, "lib_regex", "")
pc.copy = seen_.append
m.paste_search(OLD_RX)
pc.copy = sv_cp
check(seen_[0] == NEW_RX, f"pasted into the game's search: {seen_}")
a.lib_regex, copied_ = OLD_RX, []
sv_add, a.clipboard_append = a.clipboard_append, copied_.append
a.library._copy()
a.clipboard_append, a.lib_regex = sv_add, sv_lib
check(copied_ == [NEW_RX], f"copied from the Search regex page: {copied_}")
st_.after, m.ST.filled_cells, pg.moveTo, m.game_in_focus = sv_stash[:4]
for k_, v_ in sv_stash[4].items():
    a.vars[k_].set(v_)
a.regex_text.typed, a.selected, a.craft.selected = sv_stash[5:8]
GAME[0], m._real_click = None, None
# a saved profile comes back as it was: with "Linked tabs" on, loading one whose pages have a regex of their own gave all of them the last one
os.makedirs(m.PROFILE_DIR, exist_ok=True)
sv_vars = {k_: v_.get() for k_, v_ in a.vars.items()}
sv_ask, m.simpledialog.askstring = getattr(m.simpledialog, "askstring", None), lambda *x, **k: "My: Witch"
sv_set, regexes_ = Var.set, {"pl_regex": '"life"', "h_regex": '"mana"', "e_regex": '"cold"', "c_regex": '"fire"'}
Var.set = lambda self, v: (sv_set(self, v), [f_() for f_ in self.__dict__.get("listeners", [])])[0]
try:
    a.vars["link_tabs"].set(False)
    for k_, v_ in dict(regexes_, max_rolls=77, notify_url="https://ntfy.sh/mine", h_have_W="").items():
        a.vars[k_].set(v_)
    a.settings._prof_save()
    check(a.settings._profiles() == ["My Witch"] and "ntfy" not in open(os.path.join(m.PROFILE_DIR, "My Witch.json"), encoding="utf-8").read(), f"a profile is saved, without your phone address ({a.settings._profiles()})")
    a.vars["link_tabs"].set(True)
    for k_, v_ in dict(c_regex='"other"', max_rolls=5, notify_url="https://ntfy.sh/new").items():
        a.vars[k_].set(v_)
    a.settings._prof_load()
    got_ = {k_: a.vars[k_].get() for k_ in regexes_}
    check(got_ == regexes_ and a.vars["max_rolls"].get() == 77 and a.vars["link_tabs"].get() is False and a.vars["notify_url"].get() == "https://ntfy.sh/new", f"... and loaded again ({got_}, {a.vars['max_rolls'].get()})")
finally:
    Var.set, m.simpledialog.askstring = sv_set, sv_ask
    for k_, v_ in sv_vars.items():
        a.vars[k_].set(v_)
# the map you were in is written when the roller is closed: the last map of every session was missing from the Map tracker
a.vars["confirm_close"].set(False)
os.makedirs(m.DATA_DIR, exist_ok=True)
a.tracker.feed(m.CL.parse_line('2026/12/23 09:00:01 1 a [DEBUG Client 1] Generating level 83 area "MapWorldsGorge" with seed 7'))
a.vars["tracker_on"].set(True)
panel_ = [t_ for t_, _c in a._hud_map()]
a.tracker.feed({"type": "slain", "who": "x"})
panel_ += [t_ for t_, _c in a._hud_map()]
check(re.fullmatch(r"Glacier  0:\d\d   0 deaths;1 map   0\.0 / hour;Glacier  0:\d\d   1 death;1 map   0\.0 / hour", ";".join(panel_)), f"the status panel over the game ({panel_})")
# the game is closed in a map, or Track maps ticked off: the map's clock stops
for how_ in ("the game is closed", "Track maps is ticked off"):
    a.tracker.inside, a.tracker.entered = True, a.tracker.clock()
    if how_.startswith("the game"):
        open_, sv_open, log_ = [True, True, False], m.game_open, os.path.join(m.DATA_DIR, "Client.txt")
        open(log_, "w").close()
        m.game_open = lambda: open_.pop(0) if len(open_) > 1 else open_[0]
        sv_find, m.CL.find_log = m.CL.find_log, lambda p_: log_
        a.log_restart()
        end_ = time.time() + 5
        while time.time() < end_ and not (evs_ := drain("log_ev")):
            time.sleep(0.05)
        a._log_gen += 1
        m.game_open, m.CL.find_log = sv_open, sv_find
        check([e_[1] for e_ in evs_] == [{"type": "gone"}], f"the closed game is noticed once ({evs_})")
        a._log_event(evs_[0][1] if evs_ else {})
    else:
        a.vars["tracker_on"].set(False)
        a.tracker_switch()
        a.vars["tracker_on"].set(True)
    check(a.tracker.cur and not a.tracker.inside, f"{how_}: the map's clock stops ({a.tracker.cur}, {a.tracker.inside})")
# ... and ticked on again in the same map it goes on, but not when you went somewhere else meanwhile
for moved_ in (False, True):
    a.tracker.inside, a.tracker.entered = True, a.tracker.clock()
    a.vars["tracker_on"].set(False)
    a.tracker_switch()
    if moved_:
        a._log_event({"type": "area", "area": "HideoutLofty", "level": 60, "seed": "9"})
    a.vars["tracker_on"].set(True)
    a.tracker_switch()
    check(a.tracker.inside is not moved_, f"Track maps off and on in a map, left it meanwhile: {moved_} ({a.tracker.inside})")
a.tracker.inside, a.tracker.entered = True, a.tracker.clock()
# the update (tried with the released files, 2026-12-24): it asked "Close ...?" in the middle, and after "No" the status, the Start key and Pause were
# dead; its helper showed a black window; and in a folder with an umlaut or a bracket in its name it couldn't work at all
popen_, asked_, gone_, later_ = [], [], [], []
up_dir = os.path.join(tempfile.mkdtemp(), "M\u00fcller (x86) & Co")
os.makedirs(up_dir)
new_exe, old_exe = os.path.join(up_dir, m.EXE_NAME + ".update.exe"), os.path.join(up_dir, m.EXE_NAME + ".exe")
sv_up = m.subprocess.Popen, m.messagebox.askyesno, a.destroy, a.after, a.craft.worker, a.update_btn.config, m.launch_swap, a.update_label.config
m.subprocess.Popen = lambda *x, **k: popen_.append((x, k))
m.launch_swap(new_exe, old_exe)
(cmd_,), how_ = popen_[0]
bat_ = os.path.join(up_dir, m.EXE_NAME + "_update.bat")
text_ = open(bat_, "rb").read()
check(how_["creationflags"] == 0x08000000, f"no black window during the update (DETACHED_PROCESS would bring it back): {how_['creationflags']:#x}")
check(cmd_ == f"cmd /d /c .\\{m.EXE_NAME}_update.bat" and how_["cwd"] == up_dir, f"the helper is started from its folder, whatever that is called: {cmd_}, {how_['cwd']}")
check(text_.isascii() and [how_["env"][k_] for k_ in ("ROE_NEW", "ROE_OLD")] == [os.path.basename(x_) for x_ in (new_exe, old_exe)], "... and gets bare file names")
net_ = "\\\\server\\games"
m.open = lambda *x, **k: io.StringIO()
sv_path, m.os.path = m.os.path, __import__("ntpath")
m.launch_swap(net_ + "\\a.update.exe", net_ + "\\a.exe")
m.os.path = sv_path
del m.open
(cmd_,), net_how = popen_[1]
check(cmd_ == f'cmd /d /s /c ""{net_}\\{m.EXE_NAME}_update.bat""' and net_how["cwd"] is None and net_how["env"]["ROE_OLD"] == net_ + "\\a.exe", f"a network folder gets whole paths: {cmd_}")
check(not [k_ for k_ in how_["env"] if k_.startswith(("_PYI", "_MEI"))], "the new program doesn't get the old one's unpacked files")
after_ = text_.decode().replace("\r", "").split("\n)\n")
check("goto retry" in after_[0] and after_[1].startswith('start "" "%ROE_OLD%"') and "exit" not in text_.decode(), f"when the file can't be replaced, the old version opens again ({after_})")
labels_, btn_ = [], []
m.messagebox.askyesno = lambda *x, **k: asked_.append(x) or False
a.destroy, a.after = lambda: gone_.append(1), lambda ms, call=None, *x: later_.append(getattr(call, "__name__", ""))
a.update_btn.config, a.update_label.config = lambda **k: btn_.append(k), lambda **k: labels_.append(k.get("text", ""))
swaps_ = []
m.launch_swap = lambda *x: swaps_.append(x)
a.vars["confirm_close"].set(True)
# a run was started while it was downloading: it waits, everything goes on working, and "Restart now" does the rest
a.craft.worker = type("Alive", (), {"is_alive": lambda s_: True, "join": lambda s_, t=None: None})()
a.q.put(("update_ready", new_exe, old_exe))
a._poll()
check(not gone_ and not swaps_ and not asked_ and later_ == ["_poll"], f"an update during a run waits ({gone_}, {swaps_}, {asked_}, {later_})")
check(btn_ and btn_[-1].get("text") == "Restart now" and btn_[-1].get("state") == "normal" and "Restart now" in labels_[-1], f"... with a button for later ({btn_}, {labels_})")
btn_[-1]["command"]()
check(not gone_ and not swaps_, "... which doesn't end the run either")
a.craft.worker = None
btn_[-1]["command"]()
check(gone_ == [1] and swaps_ == [(new_exe, old_exe)] and not asked_, f"after the run it installs without a question ({gone_}, {swaps_}, {asked_})")
gone_.clear(), swaps_.clear(), later_.clear()
a.q.put(("update_ready", new_exe, old_exe))
a._poll()
check(gone_ == [1] and swaps_ == [(new_exe, old_exe)] and not asked_ and not later_, f"without a run it installs right away ({gone_}, {swaps_}, {asked_}, {later_})")
# the helper can't be started: it says so and goes on
gone_.clear(), later_.clear()
m.launch_swap = lambda *x: 1 / 0
a.q.put(("update_ready", new_exe, old_exe))
a._poll()
check(not gone_ and later_ == ["_poll"] and "Update failed" in labels_[-1] and btn_[-1].get("text") == "Manual download", f"a helper that can't start ({gone_}, {later_}, {labels_[-1]!r})")
# closing the window yourself still asks
a._close()
check(len(asked_) == 1 and not gone_, f"the X still asks ({asked_}, {gone_})")
m.subprocess.Popen, m.messagebox.askyesno, a.destroy, a.after, a.craft.worker, a.update_btn.config, m.launch_swap, a.update_label.config = sv_up
a.vars["confirm_close"].set(False)
# Test read and Test positions press the copy keys, too, and those go to the window in front: with the game not there the program itself got them, or a
# browser, where Ctrl+Shift+C opens a tool (the PoE2 app had the same, 2026-12-25)
sv_front3, front_, sv_guard3, sv_wait3, typed_ = m.game_in_focus, [False], a.vars["focus_guard"].get(), m.TEST_WAIT_S, []
sv_down3, pg.keyDown = pg.keyDown, lambda k: (typed_.append(k), key_down(k))
m.game_in_focus, m.TEST_WAIT_S = lambda: front_[0], 2
a.vars["focus_guard"].set(True)
for k_, v_ in (("c_regex", '"maximum life"'), ("h_regex", '"maximum life"'), ("e_regex", '"maximum life"'), ("c_item_x", MAP[0]), ("c_item_y", MAP[1]), ("h_item_x", MAP[0]), ("h_item_y", MAP[1]),
               ("e_item_x", MAP[0]), ("e_item_y", MAP[1])):
    a.vars[k_].set(v_)
sv_xy, a._slot_xy, sv_rx, a._check_regex = a._slot_xy, lambda r, c: MAP, a._check_regex, lambda *x, **k: True


def pressed_test(page_, there):
    """What a Test read says, and the keys it pressed. there: the game comes to the front half a second after the button."""
    GAME[0], front_[0] = Game("+80 to maximum Life", text=MAGIC_), False
    typed_.clear()
    while not a.q.empty():
        a.q.get_nowait()
    if there:
        threading.Timer(3.5 / FAST, lambda: front_.__setitem__(0, True)).start()
    before_ = set(threading.enumerate())
    page_.test_read()
    for t_ in set(threading.enumerate()) - before_:
        t_.join(20)
    out = []
    while not a.q.empty():
        out.append(" ".join(str(x) for x in a.q.get_nowait()))
    return out, list(typed_)


for name_, page_ in (("Map chaos", a), ("Alteration", a.craft), ("Horticrafting", a.horti), ("Essence", a.essence)):
    out_, keys_ = pressed_test(page_, False)
    check(not keys_ and any("no key was pressed" in x for x in out_), f"{name_}, Test read, the game isn't in front: no key ({keys_}, {out_})")
    out_, keys_ = pressed_test(page_, True)
    check("c" in keys_ and any("maximum Life" in x or "PASS" in x for x in out_), f"{name_}, Test read: it waits for the game and reads ({keys_}, {out_})")
front_[0] = False
typed_.clear()
check("no key was pressed" in m.position_read_check(a, True) and not typed_, f"Test positions: no key in another window either ({typed_})")
front_[0], GAME[0] = True, Game("+80 to maximum Life", text=MAGIC_)
GAME[0].mouse = MAP
check("OK, read" in m.position_read_check(a, False) and "c" in typed_, f"... and in the game it reads ({typed_})")
# a Test button moves the mouse: during a run on another page it went to that page's item in the middle of the run, and an orb of the run landed there
# (found 2026-12-25). So there is no test during a run, a run that starts calls a waiting test off, and so does the stop key
moves_, sv_move3, on_move_ = [], pg.moveTo, [lambda: None]
pg.moveTo = lambda x=None, y=None, *_a, **_k: (sv_move3(x, y), moves_.append((x, y)), on_move_[0]())
alive_ = types.SimpleNamespace(is_alive=lambda: True)
four_pages = (("Map chaos", a), ("Alteration", a.craft), ("Horticrafting", a.horti), ("Essence", a.essence))


def test_button(page_, button, looks=(True,)):
    """What a Test button says, the keys it pressed and where the mouse went. looks: is the game in front, at each look (the last one stays); a function does something first."""
    GAME[0], looks = Game("+80 to maximum Life", text=MAGIC_), list(looks)

    def in_front():
        now = looks.pop(0) if len(looks) > 1 else looks[0]
        return now() if callable(now) else now
    m.game_in_focus = in_front
    typed_.clear(), moves_.clear()
    sv_log, said = page_._log, []
    page_._log = lambda text, *_c: said.append(str(text))
    while not a.q.empty():
        a.q.get_nowait()
    before_ = set(threading.enumerate())
    try:
        getattr(page_, button)()
    finally:
        page_._log = sv_log
    for t_ in set(threading.enumerate()) - before_:
        t_.join(20)
    while not a.q.empty():
        said.append(" ".join(str(x) for x in a.q.get_nowait()))
    return " | ".join(said), list(typed_), list(moves_)


for run_name, run_page in four_pages + (("Stash tools", a.stash),):
    if run_page is a.stash:
        a.stash._busy = True
    else:
        sv_worker, run_page.worker = run_page.worker, alive_
    for name_, page_ in four_pages:
        for button_ in ("test_read", "test_positions"):
            out_, keys_, went_ = test_button(page_, button_)
            check(not keys_ and not went_ and "Stop the run first" in out_, f"{name_}, {button_} during a run of {run_name}: the mouse stays where the run needs it ({keys_}, {went_}, {out_[-200:]})")
    if run_page is a.stash:
        a.stash._busy = False
    else:
        run_page.worker = sv_worker
started_ = lambda: setattr(a.horti, "worker", alive_)
for name_, page_ in four_pages:
    for why_, call_off, want_ in (("a run is started", started_, "a run was started"), ("the stop key is pressed", a.stop_event.set, "Test stopped")):
        out_, keys_, went_ = test_button(page_, "test_read", (lambda: call_off() and None, True))
        a.horti.worker = None
        check(not keys_ and not went_ and want_ in out_, f"{name_}, Test read waits for the game, and {why_}: it's called off ({keys_}, {went_}, {out_[-200:]})")
        on_move_[0] = lambda: len(moves_) == 2 and call_off()
        out_, keys_, went_ = test_button(page_, "test_positions")
        a.horti.worker, on_move_[0] = None, lambda: None
        check(len(went_) == 2 and want_ in out_, f"{name_}, {why_} during Test positions: no step more ({went_}, {out_[-200:]})")
    out_, keys_, went_ = test_button(page_, "test_read", (True, False))
    check("c" not in keys_ and "no key was pressed" in out_, f"{name_}, Test read: another window comes to the front right before the keys ({keys_}, {out_[-200:]})")
    out_, keys_, went_ = test_button(page_, "test_positions")
    check(len(went_) >= 2 and "finished" in out_, f"{name_}, Test positions goes to each place ({went_}, {out_[-200:]})")
a.stop_event.clear()
pg.moveTo, m.game_in_focus = sv_move3, lambda: True
# and a run waits for the second in which a test has its hands on the keys: its first click came with Ctrl or Alt down
for name_, go_ in (("Map chaos", lambda g: roll(g)), ("Alteration", lambda g: alt_go(g, focus=True)), ("Orb spam", lambda g: ess_run(g)), ("Horticrafting", lambda g: horti_go(g))):
    g = HortiGame("bad 1", "bad 2", HIT, "ruined", item=MAP) if name_ == "Horticrafting" else Game("bad 1", "bad 2", HIT, "ruined", **(dict(name="Orb of Alteration", text=MAGIC_) if name_ == "Alteration" else {}))
    used_ = lambda: getattr(g, "crafts", 0) + g.orbs
    a.hands.acquire()
    t_ = threading.Thread(target=go_, args=(g,), daemon=True)
    t_.start()
    time.sleep(0.4)
    n_ = used_()
    a.hands.release()
    t_.join(20)
    check(n_ == 0 and used_() == 2, f"{name_}: the run begins when a test has let go of the keys ({n_}, {used_()})")
pg.keyDown, m.game_in_focus, m.TEST_WAIT_S, a._slot_xy, a._check_regex = sv_down3, sv_front3, sv_wait3, sv_xy, sv_rx
a.vars["focus_guard"].set(sv_guard3)
# every kind of button has dark colours for the moment the mouse is on it: "Find" had none and turned white, with white text on it
sv_style, looks_ = ttk.Style, {}
ttk.Style = type("Style", (W,), {"map": lambda s_, name, **k: looks_.setdefault(name, {}).update(k)})
a._build_style()
ttk.Style = sv_style
for kind_ in ("TButton", "TMenubutton"):
    lit_ = dict((x_[:-1], x_[-1]) for x_ in looks_.get(kind_, {}).get("background", []))
    check(lit_.get(("active",)) == m.BORDER, f"{kind_} under the mouse: {lit_}")
a._close()
check([(r_["area"], r_["seed"]) for r_ in m.CL.history(m.DATA_DIR)][-1:] == [("MapWorldsGorge", "7")], f"closing the roller keeps the map you were in ({m.CL.history(m.DATA_DIR)})")
print(ok, "checks passed")
