# The whole program starts, every page is built, and the ways to stop it work. Stubbed window, game and internet:
# nothing is clicked. Run: python tests/smoke_app.py
import json
import os
import tempfile
import urllib.request
# the stand-ins for tkinter and the game come from test_recomb.py; the widgets below act a bit more like real ones
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "test_recomb.py"), encoding="utf-8").read()
     .split("import chaos_map_ui as m")[0])


ANSWERS = {"winfo_screenwidth": 1920, "winfo_screenheight": 1080, "winfo_width": 1000, "winfo_height": 900,
           "winfo_reqwidth": 400, "winfo_reqheight": 300, "winfo_rootx": 0, "winfo_rooty": 0, "winfo_exists": 1,
           "winfo_ismapped": 1, "winfo_children": (), "grid_slaves": (), "pack_slaves": (), "winfo_fpixels": 96.0,
           "winfo_id": 1, "get_children": (),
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
import chaos_map_ui as m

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
ORB, MAP = (10, 10), (50, 50)
keys_down, events, hotkeys_sent = set(), [], []
GAME = [None]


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
        if button == "right":
            self.held = self.near(self.orb_at) and self.stack > 0
        elif self.near(self.item_at):
            if self.held:
                self.held, self.orbs, self.stack = False, self.orbs + 1, self.stack - 1
                self.at = min(self.at + 1, len(self.lines) - 1)
            else:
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


pg.keyDown, pg.keyUp = key_down, keys_down.discard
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


def roll(game, **more):
    GAME[0] = game
    m._real_click = game.click
    a.stop_event.clear()
    a.vars["focus_guard"].set(False)
    drain()
    cfg = {"chaos": ORB, "map": MAP, "max_rolls": 20, "stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0,
           "mode": "single", "inv1": (0, 0), "inv2": (110, 40), "cols": 12, "rows": 5, "per_map": 20, "slots": set(),
           "debug": False, "pre": "Any", "suf": "Any", "wp": "Off", "ws": "Off", "wmode": "Either", "wpieces": []}
    a._run(m.parse_terms('"pack size"')[0], dict(cfg, **more))
    return game.orbs


HIT = "12% increased Pack Size"
check(roll(Game("bad 1", "bad 2", "bad 3", HIT, "ruined")) == 3, "stops on the map that matches, not one orb later")
check(roll(Game(HIT, "ruined")) == 0, "a map that already matches costs nothing")
check(roll(Game(*[f"bad {i}" for i in range(30)]), max_rolls=5) == 5, "the orb limit is kept")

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
    return str(d[-1][1] if d[-1][0] != "essence" else d[-1][2]) if d else ""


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
    cfg = {"ess": ORB, "scour": (30, 30), "item": MAP, "max": 20, "stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0,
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
    def fx_(app, cfg, text, pos_t, matches, read, use_orb, log, paused, live=None):
        live["exalt"] = 1
        return result, text, 0, 1
    return fx_


for k_, v_ in (("h_price_unit", "chaos"), ("h_price_W", "10"), ("c_price_exalt", "10")):
    a.vars[k_].set(v_)
hg, txt = horti_go(HortiGame(*NEVER, item=MAP), one_exalt("unfixable"), budget=10.0)
check(hg.crafts == 0 and "Budget reached" in txt, f"horti: the fix-up's exalt reaches the budget, no craft after it ({hg.crafts}, {txt[-200:]})")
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
pages_ = set(m.NAV_PAGES) - {"Home"}
check(pages_ == {n for n, _d in m.HomeTab.TILES}, f"Home cards match the pages ({pages_ ^ {n for n, _d in m.HomeTab.TILES}})")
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
# only the game's own window counts as the game: a browser tab about it, or PoE2, must not get the clicks
check(m.is_game_title("Path of Exile") and not m.is_game_title("Path of Exile 2")
      and not m.is_game_title("Trade - Path of Exile - Google Chrome"), "only the game's own window title counts")
# the stash reader waits for the game: started from the roller's own window it copied nothing and said "0 items"
# (live 2026-12-21)
st_ = next(w for w in vars(a).values() if hasattr(w, "cell_grid") and hasattr(w, "scan"))
sv_f, sv_q, sv_t = m.game_in_focus, m.quick_copy, m.threading.Thread
class Now_:
    def __init__(self, target=None, **k): self.t = target
    def start(self): self.t()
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
m.game_in_focus, m.quick_copy, m.threading.Thread, m.GAME_WAIT_S = sv_f, sv_q, sv_t, sv_wait
st_.after, st_.scan_note.config = sv_after, sv_cfg
a.vars["focus_guard"].set(sv_guard)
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
print(ok, "checks passed")
