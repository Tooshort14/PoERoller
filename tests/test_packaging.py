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
check({"PIL", "pyautogui", "pynput", "pyperclip"} <= libraries, f"the libraries are found: {sorted(libraries)}")
# pyautogui brings Pillow along only up to Python 3.11, so v1.3.8 (built with 3.12) couldn't read the screen: no orb was found, no stash
# tab read, and the factory and the map device loader stopped at once (seen on the owner's PC 2026-12-23)
launcher, bundle = read("Start-PoERoller.ps1"), read("make_offline_bundle.bat")
lists = {"requirements.txt": read("requirements.txt").split(),
         "Start-PoERoller.ps1, $Packages": re.findall(r'"([^"]+)"', re.search(r"^\$Packages\s*=\s*@\((.*)\)", launcher, re.M).group(1)),
         "make_offline_bundle.bat": re.search(r"^%PY% -m pip wheel --wheel-dir wheels (.*)$", bundle, re.M).group(1).split()}
for place, packages in lists.items():
    missing = {PIP_NAMES.get(m, m).lower() for m in libraries} - {p.lower() for p in packages}
    check(not missing, f"{place} doesn't have {', '.join(sorted(missing))}")
# the launcher installs them again when one is missing: a computer set up by an older launcher has no Pillow yet
asked = set(re.split(r",\s*", re.search(r'\$vpy -c "import ([^"]+)"', launcher).group(1)))
check(libraries <= asked, f"the launcher doesn't look whether {', '.join(sorted(libraries - asked))} is there")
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
print("ALL PASSED")
