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


# a run on a pretend map: each Chaos Orb gives the next line
class Game:
    def __init__(self, *lines):
        self.lines, self.at, self.held, self.orbs, self.on_click = lines, 0, False, 0, None

    def click(self, *args, button="left", **k):
        if self.on_click:
            self.on_click()
        if button == "right":
            self.held = True
        elif self.held:
            self.held, self.orbs, self.at = False, self.orbs + 1, min(self.at + 1, len(self.lines) - 1)

    def copy(self, *keys):
        if keys[-1] == "c":
            clip["text"] = ITEM.format(self.lines[self.at])


clip = {"text": ""}
pc.copy = lambda t: clip.update(text=t)
pc.paste = lambda: clip["text"]


def roll(game, **more):
    m._real_click, pg.hotkey = game.click, game.copy
    a.stop_event.clear()
    a.vars["focus_guard"].set(False)
    cfg = {"chaos": (10, 10), "map": (50, 50), "max_rolls": 20, "stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0,
           "mode": "single", "inv1": (0, 0), "inv2": (110, 40), "cols": 12, "rows": 5, "per_map": 20, "slots": set(),
           "debug": False, "pre": "Any", "suf": "Any", "wp": "Off", "ws": "Off", "wmode": "Either", "wpieces": []}
    a._run(m.parse_terms('"pack size"')[0], dict(cfg, **more))
    return game.orbs


HIT = "12% increased Pack Size"
check(roll(Game("bad 1", "bad 2", "bad 3", HIT, "ruined")) == 3, "stops on the map that matches, not one orb later")
check(roll(Game(HIT, "ruined")) == 0, "a map that already matches costs nothing")
check(roll(Game(*[f"bad {i}" for i in range(30)]), max_rolls=5) == 5, "the orb limit is kept")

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
print(ok, "checks passed")
