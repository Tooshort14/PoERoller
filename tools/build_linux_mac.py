"""Builds the program for the computer this runs on, Linux or macOS, into dist/:

    RollsOfExile1-Linux.tar.gz, RollsOfExile1-Safe-Linux.tar.gz              one program file and a short how-to each
    RollsOfExile1-Mac-<chip>.zip, RollsOfExile1-Safe-Mac-<chip>.zip          an app and the how-to; <chip> is AppleChip or Intel
    <file>.sha256                                                            the checksum of each

The names have to be the ones poe1_system.asset_name() looks for. Windows has its own script, build_exe.py.
Run: python tools/build_linux_mac.py (needs: pip install -r requirements-linux-mac.txt)."""
import glob
import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_exe import CLICKS, NAMES, ROOT, SAFE_EDITION, modules

MAC = sys.platform == "darwin"
LEFT_OUT = CLICKS + ("poe1_full",)          # Safe has neither the library that clicks nor our file that uses it and looks at the screen
NOTICE = "This product isn't affiliated with or endorsed by Grinding Gear Games in any way."
LINUX_TEXT = """{name} {version} for Linux

START
  Unpack this folder and double-click {file}. If nothing happens, open a terminal in the folder and type ./{file}
  Steam Deck: switch to Desktop Mode first. It doesn't work in Gaming Mode.
  It needs Linux from 2022 or newer (Ubuntu 22.04, SteamOS 3.5, Fedora 36, ...).

{what}
Settings are in ~/.local/share/RollsOfExile1

{notice}
"""
LINUX_FULL = """THIS IS A TEST VERSION
  Nobody has tried its clicking in the real game yet. It starts with "Dry run" on: it moves the mouse and reads your item, but doesn't
  click. Try that first, with an item you don't need. Your Stop key (F8) or the mouse in a corner of the screen ends a run at once.
  It clicks only while Path of Exile is the window in front. On some Wayland desktops clicking or the Stop key won't work: choose the
  X11 / Xorg session when you log in, if there is one.
  Automation goes against Grinding Gear Games' rules and can get an account banned. That is your own risk.
"""
LINUX_SAFE = """GOOD TO KNOW
  This version never clicks, types or moves the mouse. It is the lowest-risk way to use the program, not a promise.
  The price check key may do nothing on some Wayland desktops. The button on the page always works.
"""
MAC_TEXT = """{name} {version} for Mac ({chip})

START
  1. Double-click {file}. macOS says it can't check the app: press Done. (The app isn't signed: Apple charges a yearly fee for that.)
  2. Open System Settings > Privacy & Security, scroll down to {file} and press "Open Anyway". You do this only once for each version.

{what}
Settings are in Library/Application Support/RollsOfExile1 in your home folder.

{notice}
"""
MAC_FULL = """ALLOW TWO THINGS
  System Settings > Privacy & Security > Accessibility: switch on Rolls of Exile 1 (so it can click).
  System Settings > Privacy & Security > Input Monitoring: the same (so your Stop key works). Then close the app and open it again.
  After an update macOS may want both again: remove the old entry with the minus button first.
  Find orb and some stash tools take a picture of the screen; they need Screen Recording as well.

THIS IS A TEST VERSION
  Nobody has tried its clicking in the real game yet. It starts with "Dry run" on: it moves the mouse and reads your item, but doesn't
  click. Try that first, with an item you don't need. Your Stop key (F8, on most keyboards Fn + F8) or the mouse in a corner of the
  screen ends a run at once. It clicks only while Path of Exile is in front.
  Automation goes against Grinding Gear Games' rules and can get an account banned. That is your own risk.
"""
MAC_SAFE = """GOOD TO KNOW
  This version never clicks, types or moves the mouse. It is the lowest-risk way to use the program, not a promise.
  For the price check key: System Settings > Privacy & Security > Input Monitoring, switch on Rolls of Exile 1 Safe, then open it again.
  Everything else works without it.
"""


def other_fonts(text, mono):
    """The source with the fonts that come with the program, in place of the ones only Windows has."""
    return text.replace('"Segoe UI', '"Selawik').replace('"Consolas"', f'"{mono}"')


# Every Linux desktop has these, in the version that understands its own font settings. The older ones of the computer that builds don't.
SYSTEMS_OWN = ("libfontconfig.so", "libfreetype.so", "libexpat.so", "libpng16.so", "libbrotlicommon.so", "libbrotlidec.so")


def without_systems_own(call, src):
    """PyInstaller can only leave libraries out from inside a spec file: makes one of the call, and returns the call that uses it."""
    from PyInstaller.utils.cliutils import makespec
    name = call[call.index("--name") + 1]
    own = {"--noconfirm": 0, "--clean": 0, "--distpath": 1, "--workpath": 1}
    keep, rest, i = [], [], 3
    while i < len(call):
        n = own.get(call[i])
        (rest if n is not None else keep).extend(call[i:i + 1 + (n or 0)])
        i += 1 + (n or 0)
    subprocess.run([sys.executable, makespec.__file__, *keep], check=True, cwd=src)
    spec = os.path.join(src, name + ".spec")
    with open(spec, encoding="utf-8") as f:
        text = f.read()
    mark = "pyz = PYZ(a.pure)"
    if text.count(mark) != 1:
        sys.exit("PyInstaller writes its spec files differently now")
    with open(spec, "w", encoding="utf-8") as f:
        f.write(text.replace(mark, f"a.binaries = [b for b in a.binaries if not b[0].startswith({SYSTEMS_OWN!r})]\n" + mark))
    return call[:3] + rest + [spec]


def command(edition, src, dist, mac=MAC):
    """The PyInstaller call for one version, from the folder src."""
    out = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--noupx", "--name", NAMES[edition], "--distpath", dist,
           "--workpath", os.path.join(src, "build"), "--specpath", src, "--add-data", os.path.join(src, "fonts") + ":fonts",
           "--hidden-import", "certifi", "--collect-data", "certifi"]
    if mac:
        out += ["--onedir", "--icon", os.path.join(ROOT, "RollsOfExile1.ico"), "--osx-bundle-identifier", "com.tooshort14.rollsofexile1" + (".safe" if edition == "safe" else "")]
        parts = ["pynput.keyboard._darwin", "pynput.mouse._darwin", "Quartz", "AppKit", "CoreText", "ApplicationServices"]
    else:
        out += ["--onefile", "--collect-submodules", "Xlib"]
        parts = ["pynput.keyboard._xorg", "pynput.mouse._xorg"]
    for name in parts:
        out += ["--hidden-import", name]
    for name in LEFT_OUT if edition == "safe" else ():
        out += ["--exclude-module", name]
    return out + [os.path.join(src, "chaos_map_ui.py")]


def build(edition, dist, version):
    """Builds one version from a copy of the source and packs it with its how-to. Returns the packed file's path."""
    import poe1_system
    name = NAMES[edition]
    with tempfile.TemporaryDirectory(prefix="rollsofexile1-") as src:
        for f in [os.path.join(ROOT, "chaos_map_ui.py")] + glob.glob(os.path.join(ROOT, "poe1_*.py")):
            with open(f, encoding="utf-8") as a, open(os.path.join(src, os.path.basename(f)), "w", encoding="utf-8") as b:
                b.write(other_fonts(a.read(), "Menlo" if MAC else "DejaVu Sans Mono"))
        shutil.copytree(os.path.join(ROOT, "fonts"), os.path.join(src, "fonts"))
        if edition == "safe":
            with open(os.path.join(src, "poe1_edition.py"), "w", encoding="utf-8") as f:
                f.write(SAFE_EDITION)
        call = command(edition, src, os.path.join(src, "out"))
        subprocess.run(call if MAC else without_systems_own(call, src), check=True, cwd=src)
        app = os.path.join(src, "out", name + (".app" if MAC else ""))
        inside = modules(os.path.join(app, "Contents", "MacOS", name) if MAC else app)
        clicks = sorted(n for n in inside if n.split(".")[0].lower() in LEFT_OUT)
        if not {"poe1_edition", "poe1_system", "poe1_trade", "certifi", "pynput.keyboard." + ("_darwin" if MAC else "_xorg")} <= inside:
            sys.exit(f"{name}: a part is missing or can't be seen ({len(inside)} names)")
        old = sorted(n for n in inside if n.startswith(SYSTEMS_OWN))
        if old and not MAC:
            sys.exit(f"{name}: it still brings its own {old}")
        if bool(clicks) != (edition == "full"):
            sys.exit(f"{name}: what clicks or looks at the screen is {'in' if clicks else 'not in'} it: {clicks}")
        folder = os.path.join(src, "pack", name)
        os.makedirs(folder)
        shutil.move(app, folder)
        full = edition == "full"
        with open(os.path.join(folder, "READ_ME.txt"), "w", encoding="utf-8") as f:
            f.write((MAC_TEXT if MAC else LINUX_TEXT).format(
                name="Rolls of Exile 1" + ("" if full else " Safe"), version=version, file=name, notice=NOTICE, chip="Apple chip, M1 and newer" if "AppleChip" in poe1_system.asset_name(False) else "Intel",
                what=(MAC_FULL if full else MAC_SAFE) if MAC else LINUX_FULL if full else LINUX_SAFE))
        with open(os.path.join(folder, "FONT_LICENSES.txt"), "w", encoding="utf-8") as f:
            for lic in ("OFL.txt", "DejaVu-LICENSE.txt"):
                with open(os.path.join(ROOT, "fonts", lic), encoding="utf-8") as a:
                    f.write(a.read() + "\n\n")
        path = os.path.join(dist, poe1_system.asset_name(not full))
        if MAC:
            subprocess.run(["ditto", "-c", "-k", "--keepParent", folder, path], check=True)
        else:
            with tarfile.open(path, "w:gz") as t:
                t.add(folder, name)
    print(f"{os.path.basename(path)}: {len(inside)} modules, pyautogui {'inside' if clicks else 'not inside'}, {os.path.getsize(path) / 1e6:.1f} MB")
    return path


def main(dist=None):
    import re
    sys.path.insert(0, ROOT)
    dist = os.path.abspath(dist or os.path.join(ROOT, "dist"))
    os.makedirs(dist, exist_ok=True)
    with open(os.path.join(ROOT, "chaos_map_ui.py"), encoding="utf-8") as f:
        version = re.search(r'^APP_VERSION = "([^"]+)"', f.read(), re.M).group(1)
    for edition in ("full", "safe"):
        path = build(edition, dist, version)
        with open(path, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        with open(path + ".sha256", "w", encoding="ascii") as f:
            f.write(f"{digest}  {os.path.basename(path)}\n")
        print(digest, os.path.basename(path))


if __name__ == "__main__":
    main(*sys.argv[1:2])
