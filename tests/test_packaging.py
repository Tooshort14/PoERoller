# Whoever gets the program gets everything it needs: the exe, the launcher and the offline zip. Run: python tests/test_packaging.py
import ast
import glob
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PIP_NAMES = {"PIL": "pillow"}             # the name to import and the name to install, where they differ


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return f.read()


def check(good, what):
    if not good:
        raise SystemExit("FAIL " + what)


# every module that the program's files import, at the top or inside a function
own = {os.path.basename(p)[:-3] for p in glob.glob(os.path.join(ROOT, "poe1_*.py"))}
used, todo = {}, ["chaos_map_ui"]
while todo:
    name = todo.pop()
    used[name] = set()
    for node in ast.walk(ast.parse(read(name + ".py"))):
        for full in [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and not node.level else []:
            used[name].add(full.split(".")[0])
    todo += [m for m in used[name] & own if m not in used and m not in todo]
libraries = {m for mods in used.values() for m in mods} - own - set(sys.stdlib_module_names)
check({"PIL", "pyautogui", "pynput", "pyperclip", "lupa"} <= libraries, f"the libraries are found: {sorted(libraries)}")
# pyautogui brings Pillow along only up to Python 3.11, so v1.3.8 (built with 3.12) couldn't read the screen: no orb was found, no stash
# tab read, and the factory and the map device loader stopped at once (seen on the owner's PC 2026-12-23)
launcher, bundle = read("Start-RollsOfExile1.ps1"), read("make_offline_bundle.bat")
# the damage check's library is the only one the program can start without: the launcher gets it in a step of its own that never stops the start
extra = launcher[launcher.index("function Add-DamageCheck"):launcher.index("\ntry {\n")]
check("lupa" in extra and "throw" not in extra and re.search(r"Initialize-Environment \$pythonExe\s+Add-DamageCheck\s+Start-Process", launcher), "the launcher gets lupa, and starts without it too")
lists = {"requirements.txt": read("requirements.txt").split(),
         "Start-RollsOfExile1.ps1, $Packages": re.findall(r'"([^"]+)"', re.search(r"^\$Packages\s*=\s*@\((.*)\)", launcher, re.M).group(1)),
         "make_offline_bundle.bat": re.search(r"^%PY% -m pip wheel --wheel-dir wheels (.*)$", bundle, re.M).group(1).split()}
for place, packages in lists.items():
    missing = {PIP_NAMES.get(m, m).lower() for m in libraries} - {p.lower() for p in packages} - ({"lupa"} if "Packages" in place else set())
    check(not missing, f"{place} doesn't have {', '.join(sorted(missing))}")
# the launcher installs them again when one is missing: a computer set up by an older launcher has no Pillow yet
asked = set(re.split(r",\s*", re.search(r'\$vpy -c "import ([^"]+)"', launcher).group(1)))
check(libraries - {"lupa"} == asked, f"the launcher doesn't look whether {', '.join(sorted(libraries - asked))} is there")
check('Start-RollsOfExile1.ps1"' in read("Start_RollsOfExile1.bat") and "Start_RollsOfExile1.bat" in bundle and "Start-RollsOfExile1.ps1" in bundle, "the launchers belong together")
check("-r requirements.txt" in read("build_exe.bat") and "-r requirements.txt" in read(".github/workflows/build-exe.yml"), "both ways to build the exe install requirements.txt")
# the offline zip holds every file of the program: it had only the first one, and that doesn't start without the others
copied = re.findall(r"^copy /y (\S+) _bundle", bundle, re.M)
for name in used:
    check(any(re.fullmatch(c.replace(".", r"\.").replace("*", ".*"), name + ".py") for c in copied), f"make_offline_bundle.bat doesn't copy {name}.py ({copied})")
check(re.search(r"^xcopy /e /i /q data _bundle\\RollsOfExile1\\data", bundle, re.M), "the offline zip has the damage check's files")
# the source is the full version; only the Safe download swaps this file for one line
os.environ.pop("POEROLLER_EDITION", None)
edition = {}
exec(read("poe1_edition.py"), edition)
check(edition["EDITION"] == "full" and "poe1_edition" in used, "the source starts as the full version")
# both downloads come from one script, the release has them and the copy under the old name, and each has its checksum: players of
# PoE Roller (up to 1.4.0) only look for MapChaosRoller.exe
workflow, builder = read(".github/workflows/build-exe.yml"), read("tools/build_exe.py")
check("python tools/build_exe.py" in workflow and "tools\\build_exe.py" in read("build_exe.bat"), "both ways to build use tools/build_exe.py")
files = set(re.findall(r"^\s+dist/(\S+)$", workflow.split("Publish release")[1], re.M))
exes = {"RollsOfExile1.exe", "RollsOfExile1-Safe.exe", "MapChaosRoller.exe"}
check(files == exes | {e + ".sha256" for e in exes}, f"the release's files: {sorted(files)}")
check("name: Rolls of Exile 1 v" in workflow, "the release has the new name")
sys.path[:0] = [os.path.join(ROOT, "tools"), ROOT]
import build_exe
safe, full = build_exe.command("safe", "src", "dist"), build_exe.command("full", "src", "dist")
left_out = {safe[i + 1] for i, x in enumerate(safe) if x == "--exclude-module"}
full_out = {full[i + 1] for i, x in enumerate(full) if x == "--exclude-module"}
check({"pyautogui", "pyscreeze", "mouseinfo", "pygetwindow", "poe1_fast"} <= left_out and all(x.startswith("lupa.") for x in full_out), f"Safe is built without the library that clicks ({left_out})")
for call in (safe, full):             # the damage check: its files and its one kind of Lua
    check("lupa.luajit21" in call and "lupa.luajit21" not in full_out and call[call.index("--add-data") + 1] == os.path.join("src", "data") + os.pathsep + "data", f"the engine is packed ({call})")
# what a built file has to have and what it mustn't: PyInstaller only warns when a part is missing (seen 2026-12-25: no tkinter, so no window at all),
# and the updater would offer such a file to every player
parts = {"poe1_edition", "poe1_icon", "poe1_trade", "pynput", "pynput.keyboard._win32", "pynput.keyboard._xorg", "tkinter", "lupa.luajit21",
         "data/pob_engine.tar.xz", "data/pob_trees.tar.xz", "data/pob_jewels.tar.xz"}
check(build_exe.wrong("safe", parts) == "" == build_exe.wrong("full", parts | {"pyautogui", "poe1_fast"}), "a good build passes")
check(build_exe.wrong("safe", {n.replace("/", "\\") for n in parts}) == "", "Windows writes the names of the files its own way")
for part in sorted(parts - {"pynput.keyboard._win32", "pynput.keyboard._xorg"}):
    check(build_exe.wrong("safe", parts - {part}), f"a build without {part} isn't released")
check("tkinter" in build_exe.wrong("safe", parts - {"tkinter"}), "and it says what is missing")
for extra in ("pyautogui", "pyscreeze", "poe1_fast"):
    check(extra in build_exe.wrong("safe", parts | {extra}), f"nor is a Safe version with {extra} in it")
check(build_exe.wrong("full", parts) and build_exe.wrong("full", parts | {"pyautogui"}) and build_exe.wrong("full", parts | {"poe1_fast"}), "nor a full version without its clicks or Fast mode")
import poe1_engine
for path in poe1_engine.FILES.values():
    check(os.path.getsize(path) > 1e6, f"{os.path.basename(path)} is there")
check("RollsOfExile1-Safe" in safe and "RollsOfExile1" in full and "--icon" in safe and "--icon" in full, "names and icon")
line = {}
exec(build_exe.SAFE_EDITION, line)
check(line["EDITION"] == "safe" and "environ" not in build_exe.SAFE_EDITION, "nothing can switch the Safe download back")
check(os.path.exists(os.path.join(ROOT, "RollsOfExile1.ico")), "the icon file")
# the old name is only left where it has to be
OLD_NAME = re.compile(r"PoE ?Roller|MapChaosRoller|Map Chaos Roller")
for f in ["chaos_map_ui.py"] + sorted(n + ".py" for n in own):
    for node in ast.walk(ast.parse(read(f))):
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and OLD_NAME.search(node.value):
            text = node.value
            check(len(text) > 5000 or re.fullmatch(r"Tooshort14/PoERoller|MapChaosRoller|MapChaosRoller\.exe|PoE Roller|Formerly PoE Roller", text)
                  or "github.com/Tooshort14/PoERoller" in text or "was called PoE Roller" in text, f"{f}:{node.lineno} still has the old name: {text[:90]!r}")
# started from its folder, the program writes next to its own files: a player's build, prices and history must never end up in the public code
written = set(re.findall(r'os\.path\.join\(DATA_DIR, "([^"]+)"\)', read("chaos_map_ui.py")))
ignored = {line.strip().rstrip("/") for line in read(".gitignore").splitlines()}
check(len(written) > 10 and written <= ignored, f".gitignore doesn't have {sorted(written - ignored)}")
print("ALL PASSED")
