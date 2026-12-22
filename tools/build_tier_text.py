"""Rebuilds poe1_tiertext.py: the text of every modifier tier (with its roll range) for the Craft planner's pools.

    python tools/build_tier_text.py path/to/repoe/data

The pools in chaos_map_ui.py (_HORTI_B64) hold each modifier's tiers as (item level, weights) only. The build
crafter also needs what each tier rolls, to tell a build's "+87 to maximum Life" is tier 3. This reads RePoE's
mods.json and mods_by_base.json (https://repoe-fork.github.io, game version in its version.txt) and writes, for
every pool entry, [mod id, text with ranges] per tier in the pool's own order (best tier first).
"""
import base64
import json
import os
import re
import sys
import zlib

INFL_KEY = {0: "", 1: "shaper", 2: "elder", 3: "crusader", 4: "eyrie", 5: "basilisk", 6: "adjudicator"}
HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(HERE, "..", "chaos_map_ui.py")
OUT = os.path.join(HERE, "..", "poe1_tiertext.py")


def horti_data():
    text = open(APP, encoding="utf-8").read()
    m = re.search(r"^_HORTI_B64 = \((.*?)^\)", text, re.S | re.M)
    if not m:
        sys.exit("_HORTI_B64 not found in chaos_map_ui.py")
    blob = "".join(re.findall(r'"([^"]*)"', m.group(1)))
    return json.loads(zlib.decompress(base64.b64decode(blob)))


def main(repoe):
    mods = json.load(open(os.path.join(repoe, "mods.json"), encoding="utf-8"))
    by_base = json.load(open(os.path.join(repoe, "mods_by_base.json"), encoding="utf-8"))
    try:
        version = open(os.path.join(repoe, "..", "version.txt"), encoding="utf-8").read().strip()
    except OSError:
        version = "unknown"
    d = horti_data()
    out, missing, total, ambiguous = {}, [], 0, 0
    for ci, name in sorted(d["names"].items(), key=lambda kv: int(kv[0])):
        sets = by_base.get(name)
        if not sets:
            missing.append(f"{name}: no RePoE entry")
            continue
        look = {}                                  # (side key, group or type, level) -> {mod id}
        for ts, v in sets.items():
            if ts == "essences" or not isinstance(v, dict):
                continue
            for side_key, types in (v.get("mods") or {}).items():
                for typ, ids in types.items():
                    for mid, w in ids.items():
                        mo = mods.get(mid)
                        if mo and w > 0:
                            for key in {typ, *(mo.get("groups") or ())}:     # the pools name a mod by its group
                                look.setdefault((side_key, key, mo["required_level"]), set()).add(mid)
        ent = {}
        for g, side, infl, _tg, tiers, _nm, _names, *x in d["c"][str(ci)]["m"]:
            side_key = ("prefix" if side == "P" else "suffix") + ("_" + INFL_KEY[infl] if infl else "")
            grp = (x[0] if x and x[0] else g).split("#")[0]     # "Group#1": one of several mods sharing a group
            stats = set(x[1]) if len(x) > 1 and x[1] else None
            row = []
            for lvl, _ws in tiers:
                total += 1
                ids = sorted(look.get((side_key, grp, lvl), set()) | look.get((side_key, g, lvl), set()))
                if stats and len(ids) > 1:
                    same = [i for i in ids if {st["id"] for st in mods[i]["stats"]} == stats]
                    ids = same or ids
                if len(x) > 2 and x[2] and len(ids) > 1:
                    same = [i for i in ids if mods[i].get("text") == x[2] or mods[i].get("name") == x[2]]
                    ids = same or ids
                if len(ids) > 1:
                    texts = {mods[i]["text"] for i in ids}
                    if len(texts) > 1:
                        ambiguous += 1
                if not ids:
                    missing.append(f"{name} {g} {side_key} lvl {lvl}")
                    row.append(["", ""])
                    continue
                mo = mods[ids[0]]
                text = re.sub(r"\[([^\]|]*\|)?([^\]]*)\]", r"\2", mo.get("text") or "")   # "[Blind]", "[a|b]"
                row.append([ids[0], text.replace("\n", " / ")])
            ent[f"{g}|{side}|{infl}"] = row
        out[ci] = ent
    data = {"version": version, "c": out}
    blob = base64.b64encode(zlib.compress(json.dumps(data, separators=(",", ":")).encode("utf-8"), 9)).decode()
    lines = "\n".join('    "%s"' % blob[i:i + 110] for i in range(0, len(blob), 110))
    src = ('"""The text of every modifier tier for the Craft planner\'s pools (built by tools/build_tier_text.py from\n'
           f'RePoE {version}). {{class index: {{"group|side|influence": [[mod id, text with ranges] per tier, best '
           'first]}}}}."""\nimport base64\nimport json\nimport zlib\n\nVERSION = %r\n_B64 = (\n%s\n)\n_cache = {}\n\n\n'
           'def tier_text():\n    """{class index (str): {"group|side|influence": [[mod id, text], ...]}}."""\n'
           '    if not _cache:\n        _cache.update(json.loads(zlib.decompress(base64.b64decode("".join(_B64))))["c"])\n'
           '    return _cache\n') % (version, lines)
    open(OUT, "w", encoding="utf-8").write(src)
    print(f"{total} tiers, {len(missing)} without text, {ambiguous} ambiguous; {len(blob)} bytes; RePoE {version}")
    for m_ in missing[:40]:
        print("  missing:", m_)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1])
