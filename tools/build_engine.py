"""Packs Path of Building's own calculation engine for PoE1 into data/, for the damage check (poe1_engine.py). Path of Building is MIT licensed
(github.com/PathOfBuildingCommunity/PathOfBuilding); its licence goes into the file. Only its code and data: the pictures are most of the size, and
the numbers don't need them.

    python tools/build_engine.py FOLDER

FOLDER: a checkout of the newest release (git clone --depth 1 --branch v2.69.1 ...).
data/pob_engine.tar.xz: the program, its data and the newest passive tree. data/pob_trees.tar.xz: every older tree. data/pob_jewels.tar.xz: the tables of
the five timeless jewels that are small enough (Glorious Vanity has 23 MB, the abyss jewels of 3.30 about 30 MB each)."""
import io
import json
import lzma
import os
import re
import sys
import tarfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LEFT_OUT = re.compile(r"^(Export|Assets)/|^(Update|LaunchServer|LaunchInstall)|QueryMods\.lua$|TradeSiteStats\.lua$")
JEWELS = ("LethalPride", "BrutalRestraint", "MilitantFaith", "ElegantHubris", "HeroicTragedy")


def pack(name, files):
    """One solid file: files that are alike lie next to each other, so the 44 trees take about 1 MB."""
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as t:
        for n, blob in files:
            i = tarfile.TarInfo(n)
            i.size, i.mtime = len(blob), 1767225600
            t.addfile(i, io.BytesIO(blob))
    path = os.path.join(ROOT, "data", f"pob_{name}.tar.xz")
    with open(path, "wb") as f:
        f.write(lzma.compress(raw.getvalue(), preset=9 | lzma.PRESET_EXTREME))
    print(path, os.path.getsize(path), "bytes,", len(files), "files,", len(raw.getvalue()), "unpacked")


def main(folder):
    src, files = os.path.join(folder, "src"), {}

    def take(top, keep):
        for d, _dirs, names in os.walk(top):
            for n in names:
                rel = os.path.relpath(os.path.join(d, n), top).replace(os.sep, "/")
                if keep(rel, n):
                    with open(os.path.join(d, n), "rb") as f:
                        files[rel] = f.read()
    take(src, lambda rel, n: n.endswith((".lua", ".jsonc")) and not LEFT_OUT.search(rel))
    take(os.path.join(folder, "runtime", "lua"), lambda rel, n: n.endswith(".lua") and n not in ("socket.lua", "lua-profiler.lua"))
    with open(os.path.join(folder, "LICENSE.md"), "rb") as f:
        files["LICENSE.md"] = f.read()
    with open(os.path.join(folder, "manifest.xml"), encoding="utf-8") as f:
        version = re.search(r'<Version number="([\d.]+)"', f.read()).group(1)
    newest = max((re.match(r"TreeData/(\d+)_(\d+)/", n) for n in files if re.match(r"TreeData/\d+_\d+/", n)), key=lambda m: (int(m.group(1)), int(m.group(2)))).group(0)
    files["engine.json"] = json.dumps({"version": version, "tree": newest.split("/")[1]}).encode()
    old = {n for n in files if re.match(r"TreeData/\d", n) and not n.startswith(newest)}
    if len(old) < 40 or not files.get(newest + "tree.lua"):
        sys.exit("The passive trees weren't found.")
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    pack("engine", sorted((n, b) for n, b in files.items() if n not in old))
    age = lambda n: ([int(x) for x in re.match(r"TreeData/(\d+)_(\d+)", n).groups()], n)
    pack("trees", sorted(((n, files[n]) for n in old), key=lambda x: (x[0].rsplit("/", 1)[1], age(x[0]))))
    tables = []
    for n in JEWELS:
        with open(os.path.join(src, "Data", "TimelessJewelData", n + ".zip"), "rb") as f:
            tables.append((f"Data/TimelessJewelData/{n}.zip", zlib.compress(zlib.decompress(f.read()), 0)))      # not packed twice: xz does it better
    pack("jewels", tables)
    print("Path of Building", version, "with the tree of", newest)


if __name__ == "__main__":
    main(*sys.argv[1:2])
