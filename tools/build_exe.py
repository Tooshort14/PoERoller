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
EXE = ".exe" if os.name == "nt" else ""


def command(edition, src, dist):
    """The PyInstaller call for one version, from the folder src."""
    out = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--noupx", "--name", NAMES[edition],
           "--icon", os.path.join(ROOT, "RollsOfExile1.ico"), "--distpath", dist, "--workpath", os.path.join(src, "build"), "--specpath", src]
    system = "_win32" if os.name == "nt" else "_xorg"           # tools/build_linux_mac.py builds the versions for Linux and macOS
    out += ["--hidden-import", f"pynput.keyboard.{system}", "--hidden-import", f"pynput.mouse.{system}", "--exclude-module", "poe1_system", "--exclude-module", "poe1_screen"]
    for name in CLICKS if edition == "safe" else ():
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


def build(edition, dist):
    """Builds one version from a copy of the source, so the source stays the full version. Returns the file's path."""
    with tempfile.TemporaryDirectory(prefix="rollsofexile1-") as src:
        for f in [os.path.join(ROOT, "chaos_map_ui.py")] + glob.glob(os.path.join(ROOT, "poe1_*.py")):
            shutil.copy(f, src)
        if edition == "safe":
            with open(os.path.join(src, "poe1_edition.py"), "w", encoding="utf-8") as f:
                f.write(SAFE_EDITION)
        subprocess.run(command(edition, src, dist), check=True, cwd=src)
    path = os.path.join(dist, NAMES[edition] + EXE)
    inside = modules(path)
    if not {"poe1_edition", "poe1_icon", "poe1_trade", "pynput", "pynput.keyboard._win32" if EXE else "pynput.keyboard._xorg"} <= inside:
        sys.exit(f"{path}: can't see what is in it, so nothing is released ({len(inside)} names)")
    if {"poe1_system", "poe1_screen"} & inside:
        sys.exit("Files that are only for Linux and macOS got into the program for Windows.")
    clicks = sorted(n for n in inside if n.split(".")[0].lower() in CLICKS)
    if edition == "safe" and clicks:
        sys.exit(f"The library that clicks got into the Safe version: {clicks}")
    if edition == "full" and "pyautogui" not in inside:
        sys.exit("The full version has no pyautogui in it, so it can't click.")
    print(f"{os.path.basename(path)}: {len(inside)} modules, pyautogui {'inside' if clicks else 'not inside'}, {os.path.getsize(path) / 1e6:.1f} MB")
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
