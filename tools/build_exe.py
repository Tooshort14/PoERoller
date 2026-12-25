"""Builds the program as single files for Windows, into dist/:

    RollsOfExile1.exe         everything
    RollsOfExile1-Safe.exe    no automation: poe1_edition.py says "safe", and the library that clicks and presses keys isn't in it
    MapChaosRoller.exe        the first one again under its old name: PoE Roller up to 1.4.0 only looks for that
    <file>.sha256             the checksum of each

Run: python tools/build_exe.py (needs: pip install -r requirements.txt pyinstaller). build_exe.bat and the release on GitHub use it."""
import glob
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = {"full": "RollsOfExile1", "safe": "RollsOfExile1-Safe"}
OLD_NAME = "MapChaosRoller"
SAFE_EDITION = '"""This copy is the Safe version of Rolls of Exile 1: it never presses a key, clicks or moves the mouse."""\nEDITION = "safe"\n'
CLICKS = ("pyautogui", "pymsgbox", "pytweening", "pyscreeze", "mouseinfo", "pygetwindow", "pyrect")      # pyautogui and what comes with it
FULL_ONLY = ("poe1_fast",)            # our own part that takes pictures of the screen
OTHER_LUA = ("lua51", "lua52", "lua53", "lua54", "lua55", "luajit20", "tests")          # lupa brings every kind of Lua along: the damage check runs in luajit21
EXE = ".exe" if os.name == "nt" else ""


def command(edition, src, dist):
    """The PyInstaller call for one version, from the folder src."""
    out = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--noupx", "--name", NAMES[edition],
           "--icon", os.path.join(ROOT, "RollsOfExile1.ico"), "--distpath", dist, "--workpath", os.path.join(src, "build"), "--specpath", src]
    system = "_win32" if os.name == "nt" else "_xorg"           # on Linux only to try a build
    out += ["--hidden-import", f"pynput.keyboard.{system}", "--hidden-import", f"pynput.mouse.{system}"]
    out += ["--add-data", os.path.join(src, "data") + os.pathsep + "data", "--hidden-import", "lupa.luajit21"]
    for name in [f"lupa.{x}" for x in OTHER_LUA] + [*CLICKS, *FULL_ONLY] * (edition == "safe"):
        out += ["--exclude-module", name]
    return out + [os.path.join(src, "chaos_map_ui.py")]


def modules(path):
    """The names of all Python modules inside a built file."""
    from PyInstaller.archive.readers import CArchiveReader
    arch = CArchiveReader(path)
    names = set(arch.toc)
    for name in arch.toc:
        if name.lower().endswith(".pyz"):
            names |= set(arch.open_embedded_archive(name).toc)
    return names


def wrong(edition, inside):
    """What keeps a built file from being released, in words ("" when nothing does). inside: the names from modules(). PyInstaller only warns
    when it leaves something out, and the updater offers a release to every player."""
    packed = {n.replace("\\", "/") for n in inside}
    if not {"poe1_edition", "poe1_icon", "poe1_trade", "pynput", "pynput.keyboard._win32" if EXE else "pynput.keyboard._xorg"} <= inside:
        return f"can't see what is in it ({len(inside)} names)"
    if "tkinter" not in inside:
        return "the library that draws its windows (tkinter) isn't in it, so it wouldn't open"
    if "lupa.luajit21" not in inside and not any(n.startswith("lupa/luajit21") for n in packed) or not {f"data/pob_{x}.tar.xz" for x in ("engine", "trees", "jewels")} <= packed:
        return "the damage check's engine isn't in it"
    clicks = sorted(n for n in inside if n.split(".")[0].lower() in CLICKS + FULL_ONLY)
    if edition == "safe" and clicks:
        return f"what clicks or looks at the screen got into the Safe version: {clicks}"
    if edition == "full" and not {"pyautogui", *FULL_ONLY} <= inside:
        return "the full version has no pyautogui or no Fast mode in it"
    return ""


def build(edition, dist):
    """Builds one version from a copy of the source, so the source stays the full version. Returns the file's path."""
    with tempfile.TemporaryDirectory(prefix="rollsofexile1-") as src:
        for f in [os.path.join(ROOT, "chaos_map_ui.py")] + glob.glob(os.path.join(ROOT, "poe1_*.py")):
            shutil.copy(f, src)
        shutil.copytree(os.path.join(ROOT, "data"), os.path.join(src, "data"))
        if edition == "safe":
            for name in FULL_ONLY:
                os.remove(os.path.join(src, name + ".py"))
            with open(os.path.join(src, "poe1_edition.py"), "w", encoding="utf-8") as f:
                f.write(SAFE_EDITION)
        subprocess.run(command(edition, src, dist), check=True, cwd=src)
    path = os.path.join(dist, NAMES[edition] + EXE)
    inside = modules(path)
    problem = wrong(edition, inside)
    if problem:
        sys.exit(f"{path}: {problem}. Nothing is released.")
    print(f"{os.path.basename(path)}: {len(inside)} modules, pyautogui {'inside' if 'pyautogui' in inside else 'not inside'}, {os.path.getsize(path) / 1e6:.1f} MB")
    return path


def main(dist=None):
    dist = os.path.abspath(dist or os.path.join(ROOT, "dist"))
    os.makedirs(dist, exist_ok=True)
    files = [build("full", dist), build("safe", dist)]
    files.append(shutil.copy(files[0], os.path.join(dist, OLD_NAME + EXE)))
    for path in files:
        with open(path, "rb") as f:
            digest = hashlib.sha256(f.read()).hexdigest()
        with open(path + ".sha256", "w", encoding="ascii", newline="\n") as f:
            f.write(f"{digest}  {os.path.basename(path)}\n")
        print(digest, os.path.basename(path))


if __name__ == "__main__":
    main(*sys.argv[1:2])
