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
OTHERS = "poe1_system"                       # only Linux and macOS load it (tests/test_system.py)


def imports(name):
    return {full.split(".")[0] for node in ast.walk(ast.parse(read(name + ".py")))
            for full in ([a.name for a in node.names] if isinstance(node, ast.Import) else [node.module] if isinstance(node, ast.ImportFrom) and not node.level else [])}


used, todo = {}, ["chaos_map_ui"]
while todo:
    name = todo.pop()
    used[name] = imports(name) - {OTHERS}
    todo += [m for m in used[name] & own if m not in used and m not in todo]
libraries = {m for mods in used.values() for m in mods} - own - set(sys.stdlib_module_names)
check({"PIL", "pyautogui", "pynput", "pyperclip"} <= libraries, f"the libraries are found: {sorted(libraries)}")
# pyautogui brings Pillow along only up to Python 3.11, so v1.3.8 (built with 3.12) couldn't read the screen: no orb was found, no stash
# tab read, and the factory and the map device loader stopped at once (seen on the owner's PC 2026-12-23)
launcher, bundle = read("Start-RollsOfExile1.ps1"), read("make_offline_bundle.bat")
lists = {"requirements.txt": read("requirements.txt").split(),
         "Start-RollsOfExile1.ps1, $Packages": re.findall(r'"([^"]+)"', re.search(r"^\$Packages\s*=\s*@\((.*)\)", launcher, re.M).group(1)),
         "make_offline_bundle.bat": re.search(r"^%PY% -m pip wheel --wheel-dir wheels (.*)$", bundle, re.M).group(1).split()}
for place, packages in lists.items():
    missing = {PIP_NAMES.get(m, m).lower() for m in libraries} - {p.lower() for p in packages}
    check(not missing, f"{place} doesn't have {', '.join(sorted(missing))}")
# Linux and macOS need a few more, and only there
more = {{"Xlib": "python-xlib", "AppKit": "pyobjc-framework-cocoa", "Foundation": "pyobjc-framework-cocoa", "objc": "pyobjc-core"}.get(m, "pyobjc-framework-" + m.lower() if m in ("Quartz", "CoreText", "ApplicationServices") else m)
        for m in (imports(OTHERS) | imports("poe1_full")) - {"PIL"} - own - set(sys.stdlib_module_names)}
listed = {line.split(";")[0].strip().lower() for line in read("requirements-linux-mac.txt").splitlines()}
check({"python-xlib", "pyobjc-framework-quartz", "certifi"} <= more <= listed and "-r requirements.txt" in listed, f"requirements-linux-mac.txt doesn't have {', '.join(sorted(more - listed))}")
check(not more & {p.lower() for packages in lists.values() for p in packages}, "Windows isn't asked for them")
# the launcher installs them again when one is missing: a computer set up by an older launcher has no Pillow yet
asked = set(re.split(r",\s*", re.search(r'\$vpy -c "import ([^"]+)"', launcher).group(1)))
check(libraries <= asked, f"the launcher doesn't look whether {', '.join(sorted(libraries - asked))} is there")
check('Start-RollsOfExile1.ps1"' in read("Start_RollsOfExile1.bat") and "Start_RollsOfExile1.bat" in bundle and "Start-RollsOfExile1.ps1" in bundle, "the launchers belong together")
check("-r requirements.txt" in read("build_exe.bat") and "-r requirements.txt" in read(".github/workflows/build-exe.yml"), "both ways to build the exe install requirements.txt")
# the offline zip holds every file of the program: it had only the first one, and that doesn't start without the others
copied = re.findall(r"^copy /y (\S+) _bundle", bundle, re.M)
for name in used:
    check(any(re.fullmatch(c.replace(".", r"\.").replace("*", ".*"), name + ".py") for c in copied), f"make_offline_bundle.bat doesn't copy {name}.py ({copied})")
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
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_exe
safe, full = build_exe.command("safe", "src", "dist"), build_exe.command("full", "src", "dist")
left_out = {safe[i + 1] for i, x in enumerate(safe) if x == "--exclude-module"}
check({"pyautogui", "pyscreeze", "mouseinfo", "pygetwindow"} <= left_out and {full[i + 1] for i, x in enumerate(full) if x == "--exclude-module"} == {OTHERS, "poe1_full"}, f"Safe is built without the library that clicks ({left_out})")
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
print("ALL PASSED")
