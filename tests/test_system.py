# Linux and macOS: poe1_system.py. The rules are checked everywhere. On Linux with a (virtual) screen the full version also rolls a map in a
# pretend game: a real window that takes real clicks and copies items to the real clipboard. Run: python tests/test_system.py
import ast
import io
import json
import os
import random
import subprocess
import sys
import tarfile
import tempfile
import time
import types

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True


# =====================================================================
#  The pretend game (a program of its own: python tests/test_system.py --game <file for its notes>)
# =====================================================================
def game(notes):
    import tkinter as tk
    root = tk.Tk(className="steam_app_238960")
    root.title("Path of Exile")
    root.geometry("900x700+0+0")
    c = tk.Canvas(root, bg="#102030", width=900, height=700, highlightthickness=0)
    c.pack()
    c.create_rectangle(180, 280, 220, 320, fill="#aa8833")
    c.create_rectangle(680, 380, 720, 420, fill="#3355aa")
    st = {"orbs": 200, "used": 0, "lifted": 0, "hand": False, "clicks": 0, "copies": 0, "item": 0, "keys": 0}

    def note():
        with open(notes + ".new", "w", encoding="utf-8") as f:
            json.dump(st, f)
        os.replace(notes + ".new", notes)

    def where():
        x, y = root.winfo_pointerx() - root.winfo_rootx(), root.winfo_pointery() - root.winfo_rooty()
        return "orb" if abs(x - 200) < 20 and abs(y - 300) < 20 else "map" if abs(x - 700) < 20 and abs(y - 400) < 20 else ""

    def left(e):
        st["clicks"] += 1
        if where() and st["hand"]:
            st.update(hand=bool(e.state & 1), used=st["used"] + 1, orbs=st["orbs"] - 1, item=st["item"] + 1)
        elif where():
            st["lifted"] += 1                      # a click without an orb picks the item up: the thing that must never happen
        note()

    def right(e):
        st["clicks"] += 1
        st["hand"] = where() == "orb"
        note()

    def copy(e):
        st["copies"] += 1
        w = where()
        if w:
            root.clipboard_clear()
            root.clipboard_append(f"Item Class: Stackable Currency\r\nRarity: Currency\r\nChaos Orb\r\n--------\r\nStack Size: {st['orbs']}/20\r\n--------\r\n" if w == "orb" else
                                  f"Item Class: Maps\r\nRarity: Rare\r\nDread {st['item']}\r\nCrypt Map\r\n--------\r\nRoll number {st['item']} — é\r\n--------\r\n")
        note()
    c.bind("<ButtonPress-1>", left)
    c.bind("<ButtonPress-3>", right)
    for keys in ("<Control-c>", "<Control-C>", "<Control-Alt-c>", "<Control-Alt-C>"):
        root.bind(keys, copy)
    for side in "LR":                              # with Shift the orb stays in the hand until it goes up
        root.bind(f"<KeyRelease-Shift_{side}>", lambda e: (st.update(hand=False), note()))
    root.bind("<Key>", lambda e: st.update(keys=st["keys"] + 1), add="+")
    note()
    root.after(120000, root.destroy)
    root.mainloop()


if sys.argv[1:2] == ["--game"]:
    game(sys.argv[2])
    sys.exit()

ok = 0


def check(good, what):
    global ok
    if not good:
        raise SystemExit(f"FAIL {what}")
    ok += 1


# =====================================================================
#  Windows never sees any of it
# =====================================================================
source = open(os.path.join(ROOT, "chaos_map_ui.py"), encoding="utf-8").read()
tree = ast.parse(source)
guarded = [n for n in ast.walk(tree) if isinstance(n, ast.If) and ast.unparse(n.test) == "sys.platform != 'win32'"]
inside = {id(x) for g in guarded for part in g.body for x in ast.walk(part)}
loads = [n for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom)) and "poe1_system" in ast.unparse(n)]
check(len(loads) == 2 and all(id(n) in inside for n in loads), "the program loads poe1_system only when the computer isn't a Windows one")
check(source.count("poe1_system") == 4, "and speaks of it nowhere else")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_exe
import build_linux_mac as build
for edition in ("full", "safe"):
    call = build_exe.command(edition, "src", "dist")
    check({"poe1_system", "poe1_screen"} <= {call[i + 1] for i, x in enumerate(call) if x == "--exclude-module"}, f"the {edition} download for Windows doesn't have the files in it")
    check(not any("fonts" in x for x in call), "nor the fonts")
    for mac in (False, True):
        call = build.command(edition, "src", "dist", mac)
        left_out = {call[i + 1] for i, x in enumerate(call) if x == "--exclude-module"}
        check("poe1_system" not in left_out and any("fonts" in x for x in call), "the others do")
        check(set(build_exe.CLICKS) | {"poe1_screen"} == left_out if edition == "safe" else not left_out, f"only Safe goes without what clicks and what looks at the screen ({left_out})")
text = build.other_fonts('font=("Segoe UI Semibold", 10), font=("Segoe UI", 9), ("Consolas", 9)', "Menlo")
check(text == 'font=("Selawik Semibold", 10), font=("Selawik", 9), ("Menlo", 9)', f"the copy that is built gets the fonts that come with it: {text}")
check(not [w for w in ("Segoe", "Consolas") if f'"{w}' in build.other_fonts(source, "Menlo")], "everywhere")
workflow = open(os.path.join(ROOT, ".github", "workflows", "linux-mac.yml"), encoding="utf-8").read()
check("branches: [linux-mac]" in workflow and "main" not in workflow.split("jobs:")[0].replace("# ", ""), "the build for Linux and macOS doesn't run on what players on Windows get")
check("prerelease: true" in workflow and "make_latest: false" in workflow and "make_latest: true" not in workflow, "its page is a pre-release: the updater for Windows only sees the latest release")

import poe1_system as S

# =====================================================================
#  The rules, on every system
# =====================================================================
for name in ("Path of Exile", "path of exile", "PathOfExile", "PathOfExile_x64.exe", "PathOfExileSteam.exe", "PathOfExile_x64Steam.exe", "PathOfExileClient"):
    check(S.is_game(name), f"{name} is the game")
for name in ("Path of Exile 2", "PathOfExile2.exe", "Path of Exile - Mozilla Firefox", "Rolls of Exile 1 1.5.0 (test version)", "", None, "Forum - Path of Exile"):
    check(not S.is_game(name), f"{name} isn't")
for name, runs in (("steam_app_238960", 1), ("pathofexile_x64steam.exe", 1), ("wine64-preloader", 1), ("Path of Exile", 1), ("org.gnome.Nautilus", 0), ("Finder", 0), ("dolphin", 0), ("firefox", 0), (None, 0)):
    check(S.runs_games(name) == bool(runs), f"{name}: a program that runs the game: {bool(runs)}")


class Screen:
    front, why = True, ""

    def in_front(self):
        return self.front

    def why_not(self):
        return self.why


def full_version():
    """A tiny program with the parts that guard() changes, and what reached the mouse and keyboard."""
    did, said, started = [], [], []
    ag = types.SimpleNamespace(**{n: (lambda *a, n=n, **k: did.append(n)) for n in ("click", "keyDown", "keyUp", "press", "write", "hotkey", "mouseDown", "moveTo", "screenshot")})

    class Covered(Exception):
        pass
    g = {"pyautogui": ag, "Covered": Covered, "DRY": {"on": False}, "DEFAULTS": {"dry_run": False, "hold_orb": True, "hold_alt": True, "focus_guard": False},
         "messagebox": types.SimpleNamespace(showinfo=lambda t, x: said.append(x))}
    for n in ("App", "CraftTab", "HortiTab", "EssenceTab"):
        g[n] = type(n, (), {"start": lambda self, n=n: started.append(n)})
    g["StashTab"] = type("StashTab", (), {"_work": lambda self, note, loop, tell="": started.append("StashTab")})
    screen = Screen()
    S.guard(g, screen)
    return g, screen, did, said, started


for front in (False, None):                       # another window, and "this desktop doesn't tell"
    g, screen, did, said, started = full_version()
    screen.front = front
    for act in ("click", "keyDown", "press", "write", "hotkey", "mouseDown"):
        try:
            getattr(g["pyautogui"], act)("x")
            check(False, f"{act} went out with in_front {front}")
        except g["Covered"] as e:
            check("isn't the window in front" in str(e), "it says why")
    check(did == [], f"nothing reached the mouse or keyboard ({did})")
    g["pyautogui"].keyUp("shift")
    check(did == ["keyUp"], "a key always goes up again")
    g["DRY"]["on"] = True
    g["pyautogui"].click()
    check(did == ["keyUp", "click"], "in a dry run the click goes to the program's own dry-run stop, which swallows it")
g, screen, did, said, started = full_version()
g["pyautogui"].click()
g["pyautogui"].keyDown("ctrl")
check(did == ["click", "keyDown"], "with the game in front it clicks and types")
for n in ("App", "CraftTab", "HortiTab", "EssenceTab"):
    g[n]().start()
g["StashTab"]()._work("n", None, tell="x")
check(started == ["App", "CraftTab", "HortiTab", "EssenceTab", "StashTab"], "every run starts")
screen.why = "Allow it first."
for n in ("App", "CraftTab", "HortiTab", "EssenceTab"):
    g[n]().start()
check(g["StashTab"]()._work("n", None) is False, "the stash tools say no")
check(len(started) == 5 and said == ["Allow it first."] * 5, "none starts where the system doesn't let it click or hear the Stop key, and it says so")
check(g["DEFAULTS"] == {"dry_run": True, "hold_orb": False, "hold_alt": False, "focus_guard": True}, "a new player starts with a dry run, one click for each orb")
runs = {n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef) for f in n.body if isinstance(f, ast.FunctionDef) and f.name == "start"
        and any(isinstance(x, ast.Call) and "Thread" in ast.unparse(x.func) for x in ast.walk(f))}
check(runs == {"App", "CraftTab", "HortiTab", "EssenceTab"}, f"every page with a Start button is in the list ({runs})")

# updates: only from a page with a file for this system, so never the one for Windows, and Windows never gets this one
name = S.asset_name(False)
check(name != S.asset_name(True) and "Safe" in S.asset_name(True) and name.endswith((".tar.gz", ".zip")), "each version has its own file")
rel = lambda tag, *files, **k: dict({"tag_name": tag, "html_url": "page/" + tag, "body": "notes", "assets": [{"name": f, "browser_download_url": "dl/" + tag + "/" + f} for f in files]}, **k)
found = S.pick_release([rel("v1.6.0", "RollsOfExile1.exe", "MapChaosRoller.exe"), rel("linux-mac-v1.5.0", name, name + ".sha256", prerelease=True),
                        rel("linux-mac-v1.10.0", name, name + ".sha256", prerelease=True), rel("linux-mac-v1.11.0", name, draft=True), rel("linux-mac-v1.12.0", S.asset_name(True))], name)
check(found == {"version": "1.10.0", "exe_url": f"dl/linux-mac-v1.10.0/{name}", "sha_url": f"dl/linux-mac-v1.10.0/{name}.sha256", "notes": "notes", "page": "page/linux-mac-v1.10.0"}, f"the newest one with our file: {found}")
check(S.pick_release([rel("v1.6.0", "RollsOfExile1.exe")], name) is None, "no file for this system: no update")
check("releases/latest" in source, "Windows asks for the latest release, and that is never a pre-release")

# the game's log: Steam on another drive or an SD card
home = tempfile.mkdtemp(prefix="roe1-system-")
steam, card = os.path.join(home, ".local", "share", "Steam"), os.path.join(home, "sdcard")
os.makedirs(os.path.join(steam, "steamapps"))
with open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), "w", encoding="utf-8") as f:
    f.write('"libraryfolders"\n{\n"0"\n{\n"path"\t\t"%s"\n}\n"1"\n{\n"path"\t\t"%s"\n}\n}\n' % (steam, card))
keep = {k: os.environ.get(k) for k in ("HOME", "XDG_DATA_HOME")}
os.environ["HOME"] = home
os.environ.pop("XDG_DATA_HOME", None)
if S.LINUX:
    check([p.replace(home, "~") for p in S.log_paths()][:2] == ["~/.local/share/Steam/steamapps/common/Path of Exile/logs/Client.txt", "~/sdcard/steamapps/common/Path of Exile/logs/Client.txt"],
          f"both Steam folders: {S.log_paths()}")
    check(S.data_dir() == os.path.join(home, ".local", "share", "RollsOfExile1") and os.path.isdir(S.data_dir()), "settings have a folder of their own")
elif S.MAC:
    check(S.log_paths()[0].endswith("Library/Caches/com.GGG.PathOfExile/Logs/Client.txt"), "the Mac client's log")
for k, v in keep.items():
    if v is None:
        os.environ.pop(k, None)
    else:
        os.environ[k] = v

# a packed program brings its own OpenSSL, and that looks for the certificates where the computer that built it had them: no price and no
# update would come through on another Linux or a Mac
import ssl
env = {}
S.certificates(env)
check(os.path.isfile(env["SSL_CERT_FILE"]) and len(ssl.create_default_context(cafile=env["SSL_CERT_FILE"]).get_ca_certs()) > 50, f"the certificates of this computer: {env}")
places, S.CERTIFICATES = S.CERTIFICATES, ("/nowhere/a.pem",)
env = {}
S.certificates(env)
check("certifi" in env["SSL_CERT_FILE"] and os.path.isfile(env["SSL_CERT_FILE"]), f"or else the ones that come with the program: {env}")
S.CERTIFICATES, env = places, {"SSL_CERT_FILE": "/my/own.pem"}
S.certificates(env)
check(env == {"SSL_CERT_FILE": "/my/own.pem"}, "a player's own setting stays")
env = {"LD_LIBRARY_PATH": "/tmp/_MEI1", "LD_LIBRARY_PATH_ORIG": "/mine", "_MEIPASS2": "x", "_PYI_ARCHIVE_FILE": "y", "HOME": "/h"}
S.for_others(env)
check(env == {"LD_LIBRARY_PATH": "/mine", "HOME": "/h"}, f"a browser opened from the program doesn't get the program's own libraries: {env}")
env = {"LD_LIBRARY_PATH": "/tmp/_MEI1", "HOME": "/h"}
S.for_others(env)
check(env == {"HOME": "/h"}, "nor when there was no such setting before")

if S.LINUX:                                       # an update takes the place of the running program and starts
    old, new, sign = os.path.join(home, "RollsOfExile1"), os.path.join(home, "update.tar.gz"), os.path.join(home, "started")
    with open(old, "w") as f:
        f.write("old")
    script = f"#!/bin/sh\necho \"$LD_LIBRARY_PATH\" > '{sign}'\n".encode()
    with tarfile.open(new, "w:gz") as t:
        for fn, data in (("RollsOfExile1/READ_ME.txt", b"hello"), ("RollsOfExile1/RollsOfExile1", script)):
            info = tarfile.TarInfo(fn)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    helper = f"import sys; sys.path.insert(0, {ROOT!r}); import poe1_system as S; S.swap_and_restart({new!r}, {old!r})"
    subprocess.run([sys.executable, "-c", helper], check=True, env=dict(os.environ, LD_LIBRARY_PATH="/tmp/_MEI1", LD_LIBRARY_PATH_ORIG="/mine"))
    end = time.time() + 10
    while not os.path.exists(sign) and time.time() < end:
        time.sleep(0.1)
    time.sleep(0.2)
    check(open(old, "rb").read() == script and os.access(old, os.X_OK) and not os.path.exists(new), "the new program is in the old one's place")
    check(open(sign).read().strip() == "/mine", "and it was started, without the old one's folders")

if not S.LINUX:
    print(f"ALL PASSED ({ok} checks; the part with the pretend game runs on Linux)")
    sys.exit()

# =====================================================================
#  Linux: a real screen, a real window as the game, real clicks and keys
# =====================================================================
import shutil
mine = []
if not all(map(shutil.which, ("Xvfb", "openbox", "xdotool", "xclip"))):
    print(f"ALL PASSED ({ok} checks; no Xvfb, openbox, xdotool and xclip here, so the pretend game wasn't played)")
    sys.exit()
r, w = os.pipe()
mine.append(subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "1920x1200x24"], pass_fds=[w], stderr=subprocess.DEVNULL))
os.environ["DISPLAY"] = ":" + os.read(r, 20).decode().strip()
os.environ.pop("WAYLAND_DISPLAY", None)
import atexit
atexit.register(lambda: [p.kill() for p in reversed(mine)])


def do(*cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=20).stdout.decode()


def until(what, secs=10):
    end = time.time() + secs
    while time.time() < end:
        got = what()
        if got:
            return got
        time.sleep(0.05)
    return what()


x = S.X11()
check(x.in_front() is None and "which window is in front" in x.why_not(), "a desktop that doesn't tell which window is in front: no run")
mine.append(subprocess.Popen(["openbox"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
check(until(lambda: x.why_not() == ""), f"with a window manager it is fine ({x.why_not()})")
check(until(lambda: x.is_open() is False) and x.in_front() is False and x.rect() is None, "no game yet")

# the clipboard
clip = S.XClipboard()
xclip = lambda: do("xclip", "-selection", "clipboard", "-o")


def other_copies(text):
    p = subprocess.Popen(["xclip", "-selection", "clipboard", "-i"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p.communicate(text.encode())


check(clip.paste() == "", "an empty clipboard")
clip.copy("Rôle — ≥ 5")
check(xclip() == "Rôle — ≥ 5" and clip.paste() == "Rôle — ≥ 5", "other programs get what we copy")
clip.copy("")
first = xclip()
clip.copy("")
check(first.startswith(S.MARK) and xclip() != first and clip.paste() == "", "'empty' is a new marker each time (KDE refills an empty clipboard with the old item), and reads as nothing")
other_copies("Item Class: Rings\r\nMaelström")
check(until(lambda: clip.paste() == "Item Class: Rings\r\nMaelström"), "what another program copies")
big = "".join(random.choices("abcdefghij", k=700_000))
other_copies(big)
check(until(lambda: clip.paste() == big), "a long one, in pieces")
clip.copy("x" * 150_000)
check(xclip() == "x" * 150_000, "a build code of 150,000 letters")

# the pretend game
notes = os.path.join(home, "game.json")
mine.append(subprocess.Popen([sys.executable, os.path.abspath(__file__), "--game", notes]))
said = lambda: json.load(open(notes, encoding="utf-8"))
check(until(lambda: os.path.exists(notes) and x.is_open()), "the game is open")
check(until(lambda: x.in_front() is True), "and in front")
import poe1_screen
g_rect = x.rect()
check(g_rect[2:] == (900, 700) and g_rect[0] < 10 and g_rect[1] < 40, f"where it is: {g_rect}")
until(lambda: poe1_screen.picture(x, (g_rect[0] + 5, g_rect[1] + 5, 1, 1)).getpixel((0, 0)) == (16, 32, 48))
pic = poe1_screen.picture(x, (g_rect[0] + 190, g_rect[1] + 290, 20, 20))
check(pic.size == (20, 20) and pic.getpixel((10, 10)) == (0xAA, 0x88, 0x33), f"a picture of a part of the screen has the right colors: {pic.getpixel((10, 10))}")
folder = subprocess.Popen([sys.executable, "-c", "import tkinter as t; r = t.Tk(className='org.gnome.Nautilus'); r.title('Path of Exile'); r.geometry('300x200+1500+900'); r.after(60000, r.destroy); r.mainloop()"])
mine.append(folder)
check(until(lambda: x.in_front() is False), "a folder window called Path of Exile isn't the game")
folder.kill()
check(until(lambda: x.in_front() is True), "the game is in front again")
do("xdotool", "keydown", "shift")
check(x.shift(), "Shift is down")
do("xdotool", "keyup", "shift")
check(not x.shift(), "Shift is up")

# the full version in it
os.environ.pop("POEROLLER_EDITION", None)
import urllib.request


def offline(*a, **k):
    raise OSError("no internet in tests")


urllib.request.urlopen = offline
import chaos_map_ui as m
for n in [n for n in dir(m) if n.endswith(("_FILE", "_CACHE", "_DIR")) and isinstance(getattr(m, n), str)]:
    setattr(m, n, os.path.join(home, os.path.basename(getattr(m, n))))
TOLD = []
for n in ("showinfo", "showerror", "showwarning"):
    setattr(m.messagebox, n, lambda t, s, *a, **k: TOLD.append(s))
S.install(vars(m))
a = m.App()
check(a.vars["dry_run"].get() is True and "test version" in a.title(), "it opens as a test version, with dry run on")
a.after(3000, a.quit)                            # the notes about the test version open by themselves
a.mainloop()
opened = [c for c in a.winfo_children() if c.winfo_class() == "Toplevel" and c.winfo_viewable()]
check([c.title() for c in opened] == ["What's new"], f"the first thing a player sees is what kind of version this is: {[c.title() for c in opened]}")
opened[0].destroy()
a.geometry("880x900+1000+100")
gx, gy = g_rect[:2]
for key, v in dict(chaos_x=gx + 200, chaos_y=gy + 300, map_x=gx + 700, map_y=gy + 400, start_delay=0, delay_min=0.08, delay_max=0.12, overlay_on=False).items():
    a.vars[key].set(v)


def regex(text):
    a.regex_text.delete("1.0", "end")
    a.regex_text.insert("1.0", text)


def front_game():
    do("xdotool", "windowactivate", "--sync", do("xdotool", "search", "--name", "^Path of Exile$").split()[0])


def play(during=None, secs=40):
    """Start, then what happens during the run, until it is over. Returns what the game saw in this run and the status."""
    before = said()
    front_game()
    a.start()
    if not a.run_active:
        return {}, ""
    end, todo = time.time() + secs, [during]

    def look():
        if todo[0] and todo[0]({k: said()[k] - before[k] for k in ("used", "clicks")}):
            todo[0] = None
        if a.run_active and time.time() < end:
            a.after(15, look)
        else:
            a.after(300, a.quit)
    a.after(15, look)
    a.mainloop()                                  # as in the program: its threads read settings, and that needs the main loop
    check(not a.run_active, f"the run came to its end: {a.status_lbl.cget('text')}, {a.detail_lbl.cget('text')}, {said()}, in front {x.in_front()}, {TOLD}\n" + a.log_box.get("1.0", "end")[-900:])
    after = said()
    return {k: after[k] - before[k] for k in ("used", "clicks", "lifted", "copies", "item")}, a.log_box.get("1.0", "end")


regex('"Roll number 4 "')
got, log = play(lambda g: g["clicks"] or a.after(4000, a.stop))
check(got["clicks"] == 0 and got["copies"] > 0 and got["used"] == 0, f"a dry run reads the item and clicks nothing: {got}\n{log[-900:]}")
a.vars["dry_run"].set(False)
got, log = play()
check(got["used"] == 4 and got["lifted"] == 0 and got["clicks"] == 8, f"a real run uses 4 orbs, stops at the map it was told to and never lifts it: {got}\n{log[-600:]}")
got, log = play()
check(got["clicks"] == 0 and got["copies"] >= 1, f"the map matches already: nothing is clicked ({got})")
a.vars["hold_orb"].set(True)
regex(f'"Roll number {said()["item"] + 5} "')
got, log = play()
check(got["used"] == 5 and got["lifted"] == 0 and got["clicks"] == 6 and not said()["hand"], f"with the orb kept in hand: one right-click, 5 clicks, and Shift goes up at the end: {got} {said()}\n{log[-600:]}")
check(not x.shift() and m.shift_down() is False, "Shift is up again")
a.vars["hold_orb"].set(False)
regex('"never there"')
got, log = play(lambda g: g["used"] >= 2 and (do("xdotool", "key", "F8"), 1))
check(2 <= got["used"] <= 3 and got["lifted"] == 0, f"the Stop key, pressed in the game, ends the run at once: {got}")
other, held = [], {}


def step(g):
    """Another window comes to the front for a while."""
    if g["used"] >= 2 and not other:
        other.append(subprocess.Popen([sys.executable, "-c", "import tkinter as t; r = t.Tk(); r.title('notes'); r.geometry('300x200+50+500'); r.after(3000, r.destroy); r.mainloop()"]))
        until(lambda: x.in_front() is False)
        held["at"] = said()["clicks"], time.time()
    if other and other[0].poll() is None and time.time() - held["at"][1] > 1:
        held["later"] = said()["clicks"]
    if other and other[0].poll() is not None and g["used"] >= 4:
        a.stop()
        return True


got, log = play(step)
check(held["later"] - held["at"][0] <= 1 and got["lifted"] == 0 and got["used"] >= 4, f"with another window in front nothing is clicked; it goes on after that: {held} {got}")
got, log = play(lambda g: g["used"] >= 2 and (do("xdotool", "mousemove", "0", "0"), 1))
check(got["used"] <= 4 and got["lifted"] == 0, f"the mouse in a corner of the screen ends it: {got}")
S.X11.why_not, real = lambda self: "The desktop doesn't allow it.", S.X11.why_not
got, log = play()
check(got == {} and TOLD[-1] == "The desktop doesn't allow it.", "Start says why it can't")
S.X11.why_not = real

# the program's own windows
a.geometry("600x500+300+200")                     # right over the map
a.lift()
until(lambda: (a.update(), x.own_at_mouse())[1] if not do("xdotool", "mousemove", str(gx + 700), str(gy + 400)) else 0)
check(x.own_at_mouse() and m.own_window_here(), "it knows its own window over the item")
do("xdotool", "mousemove", "20", "1100")
check(not x.own_at_mouse(), "and when it isn't there")
pop = m.tk.Toplevel(a)
pop.overrideredirect(True)
pop.geometry("200x100+1500+1000")
for _ in range(10):
    pop.update()
    time.sleep(0.02)
do("xdotool", "mousemove", "1600", "1050")
check(until(x.own_at_mouse, 3), "a pop-up of its own")
m.win_noactivate(pop, clickthrough=True)
check(until(lambda: not x.own_at_mouse(), 3), "a status panel lets clicks through")
pop.destroy()

# scrolling with the wheel: the page moves, a number under the mouse doesn't change
a.geometry("880x500+1000+100")


def all_of(w):
    yield w
    for c in w.winfo_children():
        yield from all_of(c)


for t in a.tabs.tabs():
    if a.tabs.tab(t, "text").strip() == "Map chaos":
        a.tabs.select(t)
for _ in range(20):
    a.update()
    time.sleep(0.02)
frames = [w for w in all_of(a) if isinstance(w, m.ScrollFrame) and w.winfo_ismapped() and w.canvas.yview() != (0.0, 1.0)]
check(frames, "a page long enough to scroll")
f = frames[0]
top = f.canvas.yview()[0]
do("xdotool", "mousemove", str(f.canvas.winfo_rootx() + 150), str(f.canvas.winfo_rooty() + 150), "click", "5", "click", "5")
check(until(lambda: (a.update(), f.canvas.yview()[0] > top)[1], 3), "the wheel scrolls down")
do("xdotool", "click", "4", "click", "4", "click", "4")
check(until(lambda: (a.update(), f.canvas.yview()[0] == 0)[1], 3), "and up")
spin = next(w for w in all_of(a) if w.winfo_class() == "TSpinbox" and w.winfo_viewable())
was = spin.get()
do("xdotool", "mousemove", str(spin.winfo_rootx() + 8), str(spin.winfo_rooty() + 8), "click", "5", "click", "4", "click", "5")
for _ in range(15):
    a.update()
    time.sleep(0.02)
check(spin.get() == was, f"a number under the mouse stays as it is ({was} -> {spin.get()})")

# keys as the program names them
from pynput import keyboard
K = keyboard.KeyCode
check([m.hk_of_key(k) for k in (keyboard.Key.f8, K.from_char("q"), K.from_char("Q"), K.from_char("%"))] == ["f8", "q", "q", "5"], f"Shift doesn't change a key's name: {[m.hk_of_key(k) for k in (keyboard.Key.f8, K.from_char('q'), K.from_char('Q'), K.from_char('%'))]}")
a.destroy()
print(f"ALL PASSED ({ok} checks, with the pretend game)")
