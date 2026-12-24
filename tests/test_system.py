# Linux and macOS: poe1_system.py. The rules are checked everywhere. On Linux with a (virtual) screen the full version also rolls a map in a
# pretend game: a real window that takes real clicks and copies items to the real clipboard. Run: python tests/test_system.py
import ast
import io
import json
import os
import random
import re
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import types

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.dont_write_bytecode = True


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
    check({"poe1_system", "poe1_full"} <= {call[i + 1] for i, x in enumerate(call) if x == "--exclude-module"}, f"the {edition} download for Windows doesn't have the files in it")
    check(not any("fonts" in x for x in call), "nor the fonts")
    for mac in (False, True):
        call = build.command(edition, "src", "dist", mac)
        left_out = {call[i + 1] for i, x in enumerate(call) if x == "--exclude-module"}
        check("poe1_system" not in left_out and any("fonts" in x for x in call), "the others do")
        check(set(build_exe.CLICKS) | {"poe1_full"} == left_out if edition == "safe" else not left_out, f"only Safe goes without what clicks and what looks at the screen ({left_out})")
text = build.other_fonts('font=("Segoe UI Semibold", 10), font=("Segoe UI", 9), ("Consolas", 9)', "Menlo")
check(text == 'font=("Selawik Semibold", 10), font=("Selawik", 9), ("Menlo", 9)', f"the copy that is built gets the fonts that come with it: {text}")
check(not [w for w in ("Segoe", "Consolas") if f'"{w}' in build.other_fonts(source, "Menlo")], "everywhere")
try:                                              # every icon and sign in the program is in the fonts that come with it
    from fontTools.ttLib import TTFont
except ImportError:
    print("fonttools isn't here, so the icons weren't checked")
else:
    import glob
    have = set().union(*(TTFont(f, lazy=True).getBestCmap() for f in glob.glob(os.path.join(ROOT, "fonts", "*.ttf"))))
    signs = {c for f in [os.path.join(ROOT, "chaos_map_ui.py")] + glob.glob(os.path.join(ROOT, "poe1_*.py")) for n in ast.walk(ast.parse(open(f, encoding="utf-8").read()))
             if isinstance(n, ast.Constant) and isinstance(n.value, str) for c in n.value if 0x7E < ord(c) < 0xE000 and c.isprintable()}
    check(len(signs) > 30 and not {c for c in signs if ord(c) not in have}, f"signs without a font: {sorted(c for c in signs if ord(c) not in have)}")
workflow = open(os.path.join(ROOT, ".github", "workflows", "linux-mac.yml"), encoding="utf-8").read()
triggers = re.sub(r"#.*", "", workflow.split("permissions:")[0])
check("branches: [linux-mac]" in triggers and "tags: ['linux-mac-v*']" in triggers and "main" not in triggers and "dispatch" not in triggers,
      f"the build for Linux and macOS doesn't run on what players on Windows get: {triggers}")
check("startsWith(github.ref, 'refs/tags/linux-mac-v')" in workflow.split("publish:")[1].split("runs-on")[0], "a page for players needs its own tag")
windows_flow = open(os.path.join(ROOT, ".github", "workflows", "build-exe.yml"), encoding="utf-8").read()
check("tags:" not in windows_flow and "branches: [main, master]" in windows_flow, "and that tag starts nothing for Windows")
check("prerelease: true" in workflow and "make_latest: false" in workflow and "make_latest: true" not in workflow, "its page is a pre-release: the updater for Windows only sees the latest release")

import poe1_full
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
    poe1_full.guard(g, screen)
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

# macOS: every click and key says what is held, and nothing stays on afterwards
sent = []
quartz = types.SimpleNamespace(kCGHIDEventTap=0, CGEventCreateMouseEvent=lambda src, kind, at, button: {"what": kind, "at": at}, CGEventCreateKeyboardEvent=lambda src, code, down: {"what": (code, down)},
                               CGEventSetFlags=lambda e, f: e.update(flags=f), CGEventPost=lambda tap, e: sent.append((e["what"], e["flags"])))
osx = types.SimpleNamespace(keyboardMapping={"ctrl": 59, "alt": 58, "shift": 56, "c": 8, "nothing": None})
poe1_full.Held(osx, quartz)
for k in ("ctrl", "alt", "c"):
    osx._keyDown(k)
for k in ("c", "alt", "ctrl"):
    osx._keyUp(k)
check(sent == [((59, True), 0x40000), ((58, True), 0xC0000), ((8, True), 0xC0000), ((8, False), 0xC0000), ((58, False), 0x40000), ((59, False), 0)], f"Ctrl+Alt+C: {sent}")
sent.clear()
osx._keyDown("shift")
osx._sendMouseEvent("click", 5, 6, 0)
osx._keyUp("shift")
osx._sendMouseEvent("click", 5, 6, 0)
osx._keyDown("nothing")
check(sent == [((56, True), 0x20000), ("click", 0x20000), ((56, False), 0), ("click", 0)], f"Shift + click, then a plain one: {sent}")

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
if S.LINUX or S.MAC:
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

if not S.LINUX and not S.MAC:
    print(f"ALL PASSED ({ok} checks; the pretend game is played on Linux and macOS)")
    sys.exit()

# =====================================================================
#  Linux and macOS: a real screen, a real window as the game, real clicks and keys
# =====================================================================
import atexit
import shutil
mine = []
atexit.register(lambda: [p.kill() for p in reversed(mine)])


def do(*cmd):
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=60).stdout.decode("utf-8", "replace")


def until(what, secs=10):
    end = time.time() + secs
    while time.time() < end:
        got = what()
        if got:
            return got
        time.sleep(0.05)
    return what()


# the player's own hand: how this test moves the mouse and presses keys, apart from the program
if S.LINUX:
    KEYS = {"stop": "F8", "shift": "shift"}

    def mouse(x, y):
        do("xdotool", "mousemove", str(int(x)), str(int(y)))

    def key(name, *how):
        for h in how or ("keydown", "keyup"):
            do("xdotool", h, KEYS[name])

    def wheel(*notches):
        for n in notches:
            do("xdotool", "click", "4" if n > 0 else "5")

    def front_game():
        do("xdotool", "windowactivate", "--sync", do("xdotool", "search", "--name", "^Path of Exile$").split()[0])
        until(lambda: x.in_front() is True)
else:
    KEYS = {"stop": 100, "shift": 56}

    def mouse(x, y):
        import Quartz as Q
        Q.CGEventPost(Q.kCGHIDEventTap, Q.CGEventCreateMouseEvent(None, Q.kCGEventMouseMoved, (x, y), 0))
        time.sleep(0.1)

    def key(name, *how):
        import Quartz as Q
        for h in how or ("keydown", "keyup"):
            Q.CGEventPost(Q.kCGHIDEventTap, Q.CGEventCreateKeyboardEvent(None, KEYS[name], h == "keydown"))
            time.sleep(0.05)

    def wheel(*notches):
        import Quartz as Q
        for n in notches:
            Q.CGEventPost(Q.kCGHIDEventTap, Q.CGEventCreateScrollWheelEvent(None, Q.kCGScrollEventUnitLine, 1, n))
            time.sleep(0.05)

    def front_game():
        do("open", GAME_APP)
        until(lambda: x.in_front() is True)

GAME = os.path.join(ROOT, "tests", "pretend_game.py")
if S.LINUX:
    if not all(map(shutil.which, ("Xvfb", "openbox", "xdotool", "xclip"))):
        print(f"ALL PASSED ({ok} checks; no Xvfb, openbox, xdotool and xclip here, so the pretend game wasn't played)")
        sys.exit()
    r, w = os.pipe()
    mine.append(subprocess.Popen(["Xvfb", "-displayfd", str(w), "-screen", "0", "1920x1200x24"], pass_fds=[w], stderr=subprocess.DEVNULL))
    os.environ["DISPLAY"] = ":" + os.read(r, 20).decode().strip()
    os.environ.pop("WAYLAND_DISPLAY", None)
    x = S.X11()
    check(x.in_front() is None and "which window is in front" in x.why_not(), "a desktop that doesn't tell which window is in front: no run")
    mine.append(subprocess.Popen(["openbox"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
    check(until(lambda: x.why_not() == ""), f"with a window manager it is fine ({x.why_not()})")
    play_it = [sys.executable, GAME]
else:
    x = S.Mac()
    why = x.why_not()
    print("macOS:", why or "everything is allowed", x.size(), x.mouse(), flush=True)
    check(why == "" or "Privacy & Security" in why, "it says what to allow")
    if why:
        print(f"ALL PASSED ({ok} checks; this Mac doesn't allow clicking, so the pretend game wasn't played)")
        sys.exit()
    # a program is only the game when it is called like it, so here the pretend game has to be a real app
    out = os.path.join(home, "game")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--onedir", "--windowed", "--name", "Path of Exile", "--distpath", out, "--workpath", out + "-w",
                    "--specpath", out + "-w", GAME], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    GAME_APP = os.path.join(out, "Path of Exile.app")
    play_it = [os.path.join(GAME_APP, "Contents", "MacOS", "Path of Exile")]
check(until(lambda: x.is_open() is False) is True or x.is_open() is False, "the game isn't open")
check(x.in_front() is False and x.rect() is None, "so it isn't in front")

# the clipboard
if S.LINUX:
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
    check(first.startswith(S.MARK) and xclip() != first and clip.paste() == "",
          "'empty' is a new marker each time (KDE refills an empty clipboard with the old item), and reads as nothing")
    other_copies("Item Class: Rings\r\nMaelström")
    check(until(lambda: clip.paste() == "Item Class: Rings\r\nMaelström"), "what another program copies")
    big = "".join(random.choices("abcdefghij", k=700_000))
    other_copies(big)
    check(until(lambda: clip.paste() == big), "a long one, in pieces")
    clip.copy("x" * 150_000)
    check(xclip() == "x" * 150_000, "a build code of 150,000 letters")

# the pretend game
notes = os.path.join(home, "game.json")
mine.append(subprocess.Popen(play_it + [notes]))
said = lambda: json.load(open(notes, encoding="utf-8"))
check(until(lambda: os.path.exists(notes) and x.is_open(), 40), "the game is open")
front_game()
check(x.in_front() is True, "and in front")
gx, gy = said()["at"]
g_rect = x.rect()
check(g_rect[0] in (gx, gx - 1) and gy - 40 <= g_rect[1] <= gy and g_rect[2] == 900 and 700 <= g_rect[3] <= 740, f"where it is: {g_rect}, {gx, gy}")
near = lambda a, b: all(abs(i - k) < 25 for i, k in zip(a, b))
if S.LINUX or near(poe1_full.picture(x, (gx + 100, gy + 100, 1, 1)).getpixel((0, 0)), (16, 32, 48)):      # a Mac needs one more permission for this
    until(lambda: poe1_full.picture(x, (gx + 5, gy + 5, 1, 1)).getpixel((0, 0)) == (16, 32, 48), 3)
    pic = poe1_full.picture(x, (gx + 190, gy + 290, 20, 20))
    check(pic.size == (20, 20) and near(pic.getpixel((10, 10)), (0xAA, 0x88, 0x33)), f"a picture of a part of the screen has the right colors: {pic.getpixel((10, 10))}")
else:
    print("no picture of the screen on this Mac")
folder = subprocess.Popen([sys.executable, "-c", "import tkinter as t; r = t.Tk(className='org.gnome.Nautilus'); r.title('Path of Exile'); r.geometry('300x200+1500+800'); "
                                                 "r.lift(); r.focus_force(); r.after(60000, r.destroy); r.mainloop()"])
mine.append(folder)
check(until(lambda: x.in_front() is False), "a folder window called Path of Exile isn't the game")
folder.kill()
folder.wait()
front_game()
check(x.in_front() is True, "the game is in front again")
key("shift", "keydown")
check(until(x.shift, 2), "Shift is down")
key("shift", "keyup")
check(until(lambda: not x.shift(), 2), "Shift is up")

# the full version in it
os.environ.pop("POEROLLER_EDITION", None)
import urllib.request


def offline(*a, **k):
    raise OSError("no internet in tests")


urllib.request.urlopen = offline
import chaos_map_ui as m
for n in [n for n in dir(m) if n.endswith(("_FILE", "_CACHE", "_DIR")) and isinstance(getattr(m, n), str)]:
    setattr(m, n, os.path.join(home, os.path.basename(getattr(m, n))))
TOLD, ASKED = [], []
m.messagebox.askyesno = m.messagebox.askokcancel = lambda t, s, *a, **k: ASKED.append(s) or True
for n in ("showinfo", "showerror", "showwarning"):
    setattr(m.messagebox, n, lambda t, s, *a, **k: TOLD.append(s))
S.install(vars(m))
a = m.App()
check(a.vars["dry_run"].get() is True and "test version" in a.title(), "it opens as a test version, with dry run on")


def run_for(ms):
    a.after(ms, a.quit)
    a.mainloop()


run_for(3000)                                     # the notes about the test version open by themselves
opened = [c for c in a.winfo_children() if c.winfo_class() == "Toplevel" and c.winfo_viewable()]
check([c.title() for c in opened] == ["What's new"], f"the first thing a player sees is what kind of version this is: {[c.title() for c in opened]}")
opened[0].destroy()
a.geometry("880x900+1000+100")
for name, v in dict(chaos_x=gx + 200, chaos_y=gy + 300, map_x=gx + 700, map_y=gy + 400, start_delay=0, delay_min=0.08, delay_max=0.12, overlay_on=False).items():
    a.vars[name].set(v)


def regex(text):
    a.regex_text.delete("1.0", "end")
    a.regex_text.insert("1.0", text)


def play(during=None, secs=40):
    """Start, then what happens during the run, until it is over. Returns what the game saw in this run and the program's log."""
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


# text that was copied in one of the program's own boxes, and one of its buttons reads it: it must not wait for itself
a.regex_text.delete("1.0", "end")
a.regex_text.insert("1.0", "from — here")
a.regex_text.tag_add("sel", "1.0", "end-1c")
a.regex_text.focus_force()
a.regex_text.event_generate("<<Copy>>")
started = time.time()
read = m.pyperclip.paste()
check(read == "from — here" and time.time() - started < 0.3, f"its own text, at once: {read!r} after {time.time() - started:.2f} s")
got = []
threading.Thread(target=lambda: got.append(m.pyperclip.paste())).start()
run_for(1500)
check(got == ["from — here"], f"also from a run: {got}")
m.pyperclip.copy("")
check(m.pyperclip.paste() == "", "and empty is empty")

regex('"Roll number 4 "')
got, log = play(lambda g: g["clicks"] or a.after(4000, a.stop))
check(got["clicks"] == 0 and got["copies"] > 0 and got["used"] == 0, f"a dry run reads the item and clicks nothing: {got}\n{log[-900:]}")
a.vars["dry_run"].set(False)
got, log = play()
check(got["used"] == 4 and got["lifted"] == 0 and got["clicks"] == 8, f"a real run uses 4 orbs, stops at the map it was told to and never lifts it: {got}\n{log[-600:]}")
for t in a.tabs.tabs():                            # as a player has it: on that page, with the status panel over the game
    if a.tabs.tab(t, "text").strip() == "Map chaos":
        a.tabs.select(t)
a.vars["overlay_on"].set(True)
run_for(300)
regex(f'"Roll number {said()["item"] + 5} "')
panel, shot = [], os.environ.get("ROE1_PICTURE")


def panel_there(g):
    panel.extend(c.winfo_id() for c in a.winfo_children() if c.winfo_class() == "Toplevel" and c.winfo_viewable() and not panel)
    if g["used"] >= 3 and shot:
        subprocess.run(["import", "-window", "root", shot] if S.LINUX else ["screencapture", "-x", shot])
    return g["used"] >= 3


got, log = play(panel_there)
check(got["used"] == 5 and got["lifted"] == 0 and panel, f"with the status panel over the game it goes on just the same: {got} {panel}\n{log[-600:]}")
a.vars["overlay_on"].set(False)
got, log = play()
check(got["clicks"] == 0 and got["copies"] >= 1, f"the map matches already: nothing is clicked ({got})")
a.vars["hold_orb"].set(True)
regex(f'"Roll number {said()["item"] + 5} "')
got, log = play()
check(got["used"] == 5 and got["lifted"] == 0 and got["clicks"] == 6 and not said()["hand"],
      f"with the orb kept in hand: one right-click, 5 clicks, and Shift goes up at the end: {got} {said()}\n{log[-600:]}")
check(not x.shift() and m.shift_down() is False, "Shift is up again")
a.vars["hold_orb"].set(False)


def alterations(life):
    """Alteration crafting until the ring has that much life."""
    craft, before = a.craft, said()
    for name, v in dict(c_alt_x=gx + 200, c_alt_y=gy + 500, c_item_x=gx + 700, c_item_y=gy + 600, c_smart=False, c_prep=False, c_action="stop", c_orb_check=True).items():
        a.vars[name].set(v)
    a.vars["c_regex"].set(f'"{life}.* to maximum life"')
    front_game()
    craft.start()
    check(craft.busy(), f"the Alteration run starts: {TOLD} {ASKED}")
    end = time.time() + 40

    def look():
        a.after(15 if craft.busy() and time.time() < end else 300, look if craft.busy() and time.time() < end else a.quit)
    a.after(15, look)
    a.mainloop()
    after = said()
    return {k: after[k] - before[k] for k in ("used", "clicks", "lifted", "wrong", "ring")}, craft.log_box.get("1.0", "end")[-900:]


got, log = alterations(13)
check(got == {"used": 3, "clicks": 6, "lifted": 0, "wrong": 0, "ring": 3}, f"Alteration crafting reads the ring with Ctrl+Alt+C, uses 3 orbs and stops at the ring it was told to: {got}\n{log}")
a.vars["hold_orb"].set(True)
got, log = alterations(18)
check(got == {"used": 5, "clicks": 6, "lifted": 0, "wrong": 0, "ring": 5}, f"also with the orb kept in hand: {got}\n{log}")
a.vars["hold_orb"].set(False)

regex('"never there"')
got, log = play(lambda g: g["used"] >= 2 and (key("stop"), 1))
check(2 <= got["used"] <= 3 and got["lifted"] == 0, f"the Stop key, pressed in the game, ends the run at once: {got}")
other, held = [], {}


def step(g):
    """Another window comes to the front for a while."""
    if g["used"] >= 2 and not other:
        other.append(subprocess.Popen([sys.executable, "-c", "import tkinter as t; r = t.Tk(); r.title('notes'); r.geometry('300x200+50+500'); r.lift(); r.focus_force(); "
                                                             "r.after(5000, r.destroy); r.mainloop()"]))
        until(lambda: x.in_front() is False)
        held["at"] = said()["clicks"], time.time()
    if other and other[0].poll() is None and time.time() - held["at"][1] > 1:
        held["later"] = said()["clicks"]
    if other and other[0].poll() is not None:
        if not held.get("back"):
            held["back"] = True
            front_game()
        if g["used"] >= 4:
            a.stop()
            return True


got, log = play(step)
check(held.get("later", 10 ** 9) - held["at"][0] <= 1 and got["lifted"] == 0 and got["used"] >= 4, f"with another window in front nothing is clicked; it goes on after that: {held} {got}\n{log[-600:]}")
got, log = play(lambda g: g["used"] >= 2 and (mouse(0, 0), 1))
check(got["used"] <= 4 and got["lifted"] == 0, f"the mouse in a corner of the screen ends it: {got}")
kind = type(x)
kind.why_not, real = lambda self: "The system doesn't allow it.", kind.why_not
got, log = play()
check(got == {} and TOLD[-1] == "The system doesn't allow it.", "Start says why it can't")
kind.why_not = real

# the program's own windows
a.geometry("600x500+300+200")                     # right over the map
a.lift()
run_for(500)
mouse(gx + 700, gy + 400)
check(until(x.own_at_mouse, 3) and m.own_window_here(), "it knows its own window over the item")
mouse(20, 1000)
check(not x.own_at_mouse(), "and when it isn't there")
pop = m.tk.Toplevel(a)
pop.overrideredirect(True)
pop.geometry("200x100+1500+900")
run_for(500)
mouse(1600, 950)
check(until(x.own_at_mouse, 3), "a pop-up of its own")
m.win_noactivate(pop, clickthrough=True)
run_for(300)
check(until(lambda: not x.own_at_mouse(), 3), "a status panel lets clicks through")
pop.destroy()
a.geometry("600x500+1100+200")
run_for(500)
if S.LINUX:                                       # boxes around items in the stash: the game stays visible inside them, and clicks go through
    boxes = m.Highlight(a)
    boxes.show([(gx + 300, gy + 100, gx + 360, gy + 160), (gx + 420, gy + 200, gx + 480, gy + 260)], m.GREEN, 60, "2 items in this tab")
    run_for(500)
    dot = lambda x_, y_: poe1_full.picture(x, (gx + x_, gy + y_, 1, 1)).getpixel((0, 0))
    check(dot(330, 130) == dot(390, 180) == dot(450, 230) == (16, 32, 48), f"the game is visible in and between the boxes: {dot(330, 130)} {dot(390, 180)} {dot(450, 230)}")
    green = tuple(int(m.GREEN[i:i + 2], 16) for i in (1, 3, 5))
    check(dot(300, 130) == dot(480, 230) == green, f"their lines are there: {dot(300, 130)} {dot(480, 230)}")
    name = poe1_full.picture(x, (gx + 296, gy + 78, 160, 18))
    check(name.getextrema()[1][1] > 150, "and their name")
    mouse(gx + 300, gy + 130)
    check(not x.own_at_mouse(), "a click on a line goes to the game")
    boxes.hide()


# scrolling with the wheel: the page moves, a number under the mouse doesn't change
def all_of(w):
    yield w
    for c in w.winfo_children():
        yield from all_of(c)


a.geometry("880x500+1000+100")
for t in a.tabs.tabs():
    if a.tabs.tab(t, "text").strip() == "Map chaos":
        a.tabs.select(t)
run_for(700)
frames = [w for w in all_of(a) if isinstance(w, m.ScrollFrame) and w.winfo_ismapped() and w.canvas.yview() != (0.0, 1.0)]
check(frames, "a page long enough to scroll")
f = frames[0]
top = f.canvas.yview()[0]
mouse(f.canvas.winfo_rootx() + 150, f.canvas.winfo_rooty() + 150)
wheel(-1, -1)
run_for(500)
down = f.canvas.yview()[0]
check(down > top, f"the wheel scrolls down ({top} -> {down})")
wheel(1, 1, 1, 1)
run_for(500)
check(f.canvas.yview()[0] == 0, f"and up ({f.canvas.yview()})")
spin = next(w for w in all_of(a) if w.winfo_class() == "TSpinbox" and w.winfo_viewable())
was = spin.get()
mouse(spin.winfo_rootx() + 8, spin.winfo_rooty() + 8)
wheel(-1, 1, -1)
run_for(400)
check(spin.get() == was, f"a number under the mouse stays as it is ({was} -> {spin.get()})")

# keys as the program names them
from pynput import keyboard
K = keyboard.KeyCode
if S.LINUX:
    names = [m.hk_of_key(k) for k in (keyboard.Key.f8, K.from_char("q"), K.from_char("Q"), K.from_char("%"))]
else:
    names = [m.hk_of_key(k) for k in (keyboard.Key.f8, K.from_char("q", vk=12), K.from_char("Q", vk=12), K.from_char("%", vk=23))]
check(names == ["f8", "q", "q", "5"], f"Shift doesn't change a key's name: {names}")
a.destroy()
print(f"ALL PASSED ({ok} checks, with the pretend game)")
