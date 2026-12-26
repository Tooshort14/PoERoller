# Every page and every separate window as a real one, also on small screens and where Windows shows text larger (Settings > Display > Scale 125% or
# 150%, common on laptops): the whole menu is there, and no button, box, tick or (i) is pushed out of sight. Both versions of the program.
# Where there is no screen the test says so and stops. On Windows it only runs when asked for (set WINDOW_TEST=1): it opens real windows for some
# minutes, and somebody may be playing. Run: python tests/smoke_window.py [--all: go on after a failure]
import os
import re
import sys
import tempfile
import time
from unittest import mock

if sys.platform == "win32" and not os.environ.get("WINDOW_TEST"):
    print("skipped: set WINDOW_TEST=1 to let it open its windows here")
    sys.exit(0)
try:
    import tkinter as tk
    probe = tk.Tk()
    SCREEN = probe.winfo_screenwidth(), probe.winfo_screenheight()
    probe.destroy()
except Exception as e:
    print("skipped, no window here:", str(e)[:100])
    sys.exit(0)
SCALES = [x for x in (1.0, 1.25, 1.5, 2.0) if SCREEN[0] >= 1280 * x and SCREEN[1] >= 720 * x]
if not SCALES:                                              # GitHub's computers have a screen of 1024 x 768
    print("skipped, this screen is too small:", SCREEN)
    sys.exit(0)
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
if sys.platform != "win32":                                 # no game here, and no Windows to ask about it
    import ctypes
    ctypes.windll = mock.MagicMock()
    for name in ("FindWindowW", "GetForegroundWindow", "GetAsyncKeyState"):
        setattr(ctypes.windll.user32, name, lambda *a: 0)
import urllib.request


def no_net(*a, **k):
    raise OSError("no network in the tests")


urllib.request.urlopen = no_net
import chaos_map_ui as m

HOME = tempfile.mkdtemp()                                   # none of the player's files
for name in [x for x in dir(m) if x.endswith(("_FILE", "_CACHE", "_DIR")) and isinstance(getattr(m, x), str)]:
    setattr(m, name, os.path.join(HOME, os.path.basename(getattr(m, name))))
m._http_get = no_net
m.DEFAULTS["collapsed_cards"] = ""                          # every card open
SCALE, made, ok, bad = [1.0], tk.Tk.__init__, 0, 0


# Windows draws some widgets with a wider edge than other systems: a label is 2 pixels higher and wider there (Tk 8.6, listed on both 2026-12-25).
# Without this the menu fitted a low window here and not on Windows.
AS_ON_WINDOWS = {"Label.borderWidth": 2, "Button.borderWidth": 2, "Button.padX": 1, "Button.padY": 1, "Checkbutton.borderWidth": 2, "Radiobutton.borderWidth": 2,
                 "Entry.highlightThickness": 0, "Text.highlightThickness": 0, "Spinbox.highlightThickness": 0, "Canvas.highlightThickness": 2}


def scaled(self, *a, **k):
    made(self, *a, **k)
    self.tk.call("tk", "scaling", 96 / 72 * SCALE[0])       # what Windows' display setting does
    if sys.platform != "win32":
        for name, n in AS_ON_WINDOWS.items():
            self.option_add("*" + name, n, "widgetDefault")


tk.Tk.__init__ = scaled


def check(good, what):
    global ok, bad
    if good:
        ok += 1
        return
    print("FAIL", what)
    bad += 1
    if "--all" not in sys.argv:
        os._exit(1)


def wait(app, ms=60):
    app.after(ms, app.quit)
    app.mainloop()


def calm(app, box):
    """Waits until nothing in the box moves any more: on a busy computer a page wasn't laid out yet after a fixed time, and looked cut off."""
    was, end = None, time.time() + 8
    while time.time() < end:
        now = [(w.winfo_ismapped(), w.winfo_rootx(), w.winfo_rooty(), w.winfo_width(), w.winfo_height()) for w in all_of(box)]
        if now == was:
            return
        was = now
        wait(app, 120)


def windows(w):
    """The separate windows opened from the program or from another window."""
    for c in w.winfo_children():
        if c.winfo_class() == "Toplevel":
            yield c
        yield from windows(c)


def all_of(w):
    for c in w.winfo_children():
        if c.winfo_class() != "Toplevel":
            yield c
            yield from all_of(c)


def cut(win, w):
    """How many pixels of a widget are out of sight on its right side: outside the window, or outside a box that it is in. A box that scrolls
    sideways is fine."""
    right, most, p = w.winfo_rootx() + w.winfo_width(), 0, w
    most = max(0, w.winfo_reqwidth() - w.winfo_width()) if w.winfo_class() in ("TButton", "TCheckbutton", "TRadiobutton") else 0
    while p is not win:
        p = p.master
        if p.winfo_class() == "Canvas" and p.cget("xscrollcommand"):
            break
        most = max(most, right - (p.winfo_rootx() + p.winfo_width()))
    return most


CLICK = ("TButton", "TCheckbutton", "TRadiobutton", "TEntry", "TCombobox", "TSpinbox", "TScale")


def look_over(win, box, where):
    """Everything that can be clicked or typed in, and every (i), is whole."""
    for w in all_of(box):
        if w.winfo_class() in CLICK or isinstance(w, m.InfoIcon):
            text = ""
            for k in ("text", "textvariable"):
                try:
                    text = text or str(w.cget(k))
                except tk.TclError:
                    pass
            if w.winfo_ismapped():
                off = cut(win, w) if w.winfo_width() > 1 else 0
                check(off <= 2, (f"{SCALE[0]:.0%}", where, f"{off} pixels out of sight", w.winfo_class(), text[:60]))
            elif w.winfo_manager() == "pack" and w.master.winfo_ismapped():             # a full row leaves the rest of it out altogether
                check(False, (f"{SCALE[0]:.0%}", where, "not there: no room in its row", w.winfo_class(), text[:60]))


def holes(page):
    """The largest empty stretch between a card and the next one under it."""
    cards = [w for w in all_of(page) if isinstance(w, m.RoundCard) and w.winfo_ismapped()]
    most = 0
    for a in cards:
        end, x = a.winfo_rooty() + a.winfo_height(), a.winfo_rootx()
        under = [b.winfo_rooty() - end for b in cards if b.master is a.master and b.winfo_rooty() >= end and b.winfo_rootx() < x + a.winfo_width() and x < b.winfo_rootx() + b.winfo_width()]
        most = max([most] + ([min(under)] if under else []))
    return most


for SCALE[0] in SCALES:
    app = m.App()
    app._save_config = lambda *a, **k: None
    app.deiconify()
    wait(app, 1200)
    for w in [w for w in app.winfo_children() if isinstance(w, tk.Toplevel)]:       # the guide and What's new
        w.destroy()
    sw, sh = app.winfo_screenwidth(), app.winfo_screenheight()
    check(abs(m.ui_scale(app) - SCALE[0]) < .02, ("the scale it sees", m.ui_scale(app), SCALE[0]))
    check(abs(app.winfo_width() - min(1300 * SCALE[0], sw - 40)) < 3, ("larger text gets a larger window, never larger than the screen", app.winfo_width(), SCALE[0], sw))
    normal = app.geometry()
    for size in (normal, "%dx%d" % app.minsize())[:2 if SCALE[0] == 1 else 1]:      # and as small as the window goes
        app.geometry(size)
        wait(app, 300)
        for tid in app.tabs.tabs():
            page = app.tabs.tab(tid, "text").strip()
            app.tabs.select(tid)
            wait(app, 150)
            calm(app, app.nametowidget(tid))
            look_over(app, app.nametowidget(tid), f"{page} in a window of {size.split('+')[0]}")
            hole = holes(app.nametowidget(tid))                 # a row of text or buttons fits in between, nothing larger
            check(hole <= 100 * SCALE[0], (f"{SCALE[0]:.0%}", page, "a hole between two cards", hole))
    app.geometry(normal)
    if SCALE[0] == SCALES[0]:                               # another program can take Ctrl+Alt+C at any time: a page that is opened then asks for the keys that work
        asks = lambda: [str(w.cget("text")) for w in all_of(app.nametowidget(app.tabs.select())) if w.winfo_class() in ("Label", "TLabel") and w.winfo_ismapped()]
        free, seen = m.keys_taken, 0
        for taken in (True, False):
            m.keys_taken = lambda shift: taken
            for tid in app.tabs.tabs():
                app.tabs.select(tid)
                wait(app, 250)
                named = [t for t in asks() if re.search(r"(press|with) Ctrl\+Alt\+C", t)]
                seen += len(named)
                check(not (taken and named), (app.tabs.tab(tid, "text").strip(), "asks for keys that another program has", named))
        check(seen >= (9 if m.SAFE else 1), ("... and for the usual ones when they are free", seen))
        m.keys_taken = free
        # the list of stash searches showed 14 of its 21 rows, with nothing that said so, and Copy without a pick did nothing at all
        lib = app.library
        app.tabs.select(lib)
        wait(app, 300)
        unseen = [lib.tree.set(i, "name") for i in lib.tree.get_children() if not lib.tree.bbox(i)]
        check(len(lib.tree.get_children()) > 14 and not unseen, ("Search regex: every search is in sight", unseen))
        lib._copy()
        check("Pick a search" in str(lib.note.cget("text")), ("Search regex: Copy without a pick says what to do", lib.note.cget("text")))
        press = next(w for w in all_of(lib) if w.winfo_class() == "TButton" and str(w.cget("text")) == "Copy")
        check(max(press.winfo_rooty(), lib.note.winfo_rooty()) < lib.tree.winfo_rooty(), "Search regex: the buttons and their answer stay in sight above the long list")
        had, app.presets = app.presets, [(f"map {i}", f"regex {i}") for i in range(30)]
        lib.fill()
        wait(app, 300)
        unseen = [lib.tree.set(i, "name") for i in lib.tree.get_children() if not lib.tree.bbox(i)]
        check(len(lib.tree.get_children()) > 45 and not unseen, ("Search regex: with many saved searches, too", unseen))
        app.presets = had
        lib.fill()
        wait(app, 200)
        # two monitors, the program on the right one: a tip opens beside its button there. Tk only knows the main monitor, so it jumped over to that one
        if sw >= 2600:
            half, real_mon = sw // 2, m._monitor
            m._monitor = lambda x, y: (0, 0, half, sh) if x < half else (half, 0, sw, sh)
            for at in (half + 300, sw - 60, half - 60, 40):            # in the middle and at the edges
                t = tk.Toplevel(app)
                t.overrideredirect(True)
                t.geometry(f"50x30+{at}+300")
                b = tk.Label(t, text="?")
                b.pack()
                wait(app, 200)
                tip = m.Tooltip(b, "A tip that is long enough to be wider than what is left beside a button at the edge of the screen.")
                tip.show()
                wait(app, 200)
                left, right = tip.tip.winfo_rootx(), tip.tip.winfo_rootx() + tip.tip.winfo_width()
                mine = (0, half) if at < half else (half, sw)
                check(mine[0] <= left and right <= mine[1] and left - 20 <= at + 50 and right + 20 >= at, ("a tip on the monitor of its button", at, (left, right), mine))
                t.destroy()
                wait(app, 100)
            # the same for a window that the app opens: with the app on the second monitor the item regex editor opened on the main one (found 2026-12-25)
            was = app.geometry()
            for at, mine in ((half + 200, (half, sw)), (100, (0, half))):
                app.geometry(f"{app.winfo_width()}x{app.winfo_height()}+{at}+60")
                wait(app, 400)
                t = tk.Toplevel(app)
                m.fit_window(t, 700, 500, 300, 300)
                wait(app, 300)
                left, right = t.winfo_rootx(), t.winfo_rootx() + t.winfo_width()
                check(mine[0] <= left and right <= mine[1], ("a window opens on the monitor of the app", at, (left, right), mine))
                deep = tk.Toplevel(t)                                 # and a window of that window
                m.fit_window(deep, 600, 400, 300, 300)
                wait(app, 300)
                left, right = deep.winfo_rootx(), deep.winfo_rootx() + deep.winfo_width()
                check(mine[0] <= left and right <= mine[1], ("a window of a window opens there too", at, (left, right), mine))
                t.destroy()
                wait(app, 100)
                small = m.CompactView(app)
                wait(app, 300)
                left, right = small.winfo_rootx(), small.winfo_rootx() + small.winfo_width()
                check(mine[0] <= left and right <= mine[1], ("the compact view opens there, too", at, (left, right), mine))
                small.destroy()
                wait(app, 200)
                app.deiconify()
                wait(app, 200)
            app.geometry(was)
            wait(app, 300)
            m._monitor = real_mon
    # the separate windows: on the screen, whole, and not on top of each other
    luck = {"headline": "Hit in 312 Alteration Orbs", "title": "Alteration crafting: +1 to Level of all Fire Skill Gems", "good": True,
            "luck": "Luckier than 78 in 100 players (an estimate)", "sub": "On average it takes 640. This run: 12 minutes."}
    for name, go in (("Map regex builder", app.open_builder), ("Item regex editor", app.craft.open_editor), ("History", app.open_history),
                     ("Setup guide", lambda: m.SetupGuide(app)), ("Compact view", app.open_compact), ("Luck card", lambda: m.LuckCard(app, luck)),
                     ("Horticrafting odds", app.horti.open_odds), ("Essence odds", app.essence.open_odds), ("Live helper", lambda: m.LiveHelper(app)),
                     ("Best base", lambda: (app.horti.open_odds(), app.horti.odds._open_fracture())),
                     ("Fracture cost", lambda: (app.horti.open_odds(), app.horti.odds._open_fracture_cost())), ("What's new", app.show_whats_new)):
        go()
        wait(app, 1500)
        opened = [w for w in windows(app) if w.winfo_ismapped()]
        check(opened, (f"{SCALE[0]:.0%}", name, "opened"))
        for w in opened:
            calm(app, w)
            check(w.winfo_rootx() + w.winfo_width() <= sw and w.winfo_rooty() + w.winfo_height() <= sh,
                  (f"{SCALE[0]:.0%}", name, w.title(), "larger than the screen", w.winfo_geometry(), sw, sh))
            look_over(w, w, f"{name}: {w.title()}")
        if name == "Luck card":                      # over the program's own window: where Windows put it by itself, it lay over the stash and its orbs (25 Dec 2026)
            dx, dy = (opened[0].winfo_rootx() + opened[0].winfo_width() / 2 - app.winfo_rootx() - app.winfo_width() / 2, opened[0].winfo_rooty() - app.winfo_rooty())
            check(abs(dx) < 12 and 0 < dy < 130 * SCALE[0], (f"{SCALE[0]:.0%}", name, "not over the program's window", dx, dy))
        if len(opened) > 1 and name.endswith(("builder", "editor")):        # the list or the odds beside it: only where there is room
            (ax, aw), (bx, bw) = ((w.winfo_rootx(), w.winfo_width()) for w in opened[:2])
            hidden = min(ax + aw, bx + bw) - max(ax, bx)
            check(hidden <= .25 * min(aw, bw), (f"{SCALE[0]:.0%}", name, "one window over the other", [w.title() for w in opened], hidden))
        for w in opened:
            if w.winfo_exists():
                w.destroy()
    # the menu, also in a low window: every page's name, and none under the line above the last ones
    app.minsize(200, 200)
    for high in (min(round(940 * SCALE[0]), sh - 100), 760, 668):
        app.geometry(f"{app.winfo_width()}x{high}")
        wait(app, 200)
        end = app.winfo_rooty() + app.winfo_height()
        below = [p for p in app._side_pages if m.NAV_PAGES.get(p["text"]) == "bottom"]
        line = min(p["label"].winfo_rooty() for p in below)
        for p in app._side_pages:
            lbl = p["label"]
            low = lbl.winfo_rooty() + lbl.winfo_height()
            if high >= 480 * SCALE[0]:                       # lower than that there is no room for the names, however tight they stand
                check(lbl.winfo_ismapped() and low <= (end if p in below else line) + 1, (f"{SCALE[0]:.0%}", high, "cut off in the menu", p["text"], low, line, end))
            check(cut(app, lbl) <= 2, (f"{SCALE[0]:.0%}", "wider than the menu", p["text"], cut(app, lbl)))
    app.destroy()
print("Safe:" if m.SAFE else "Full:", ok, "checks passed,", bad, "failed on", SCREEN, "at", ", ".join(f"{x:.0%}" for x in SCALES))
if not m.SAFE:                                              # and the pages of the Safe version
    import subprocess
    bad += subprocess.run([sys.executable, os.path.abspath(__file__), *sys.argv[1:]], env=dict(os.environ, POEROLLER_EDITION="safe")).returncode
sys.exit(1 if bad else 0)
