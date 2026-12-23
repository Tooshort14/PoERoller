"""Rebuilds the weights behind the Alteration odds (_CRAFT_W_B64 in chaos_map_ui.py) from the game data.

    python tools/build_alt_odds.py path/to/repoe/data [--check]

Reads RePoE's mods.json, base_items.json, item_classes.json and cluster_jewels.json (https://repoe-fork.github.io, game
version in its version.txt) and the modifier list of the regex editor (_CRAFT_DATA_B64). Run it when a new game version
changes modifier weights. --check only says what would change.

What it writes: {"v": game version,
                 "t": {item type: {base type: {influence tag or "": {"P" / "S": [[item level, weight], ...]}}}},
                 "r": {row of the list: {base type: [influence tag or "", [[item level, weight], ...]]}}}
A modifier's weight is its spawn weight for the first tag the item has, times its generation weight (in percent) for the
first tag the item has: attack modifiers count half on caster weapons. Path of Building works it out in the same way."""
import ast
import base64
import collections
import json
import os
import re
import sys
import zlib

APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chaos_map_ui.py")
# item type in the app -> item class in the game data
CLASSES = {"Claws": "Claw", "Daggers": "Dagger", "Rune Daggers": "Rune Dagger", "One Hand Swords": "One Hand Sword",
           "Thrusting One Hand Swords": "Thrusting One Hand Sword", "One Hand Axes": "One Hand Axe", "One Hand Maces": "One Hand Mace",
           "Sceptres": "Sceptre", "Wands": "Wand", "Bows": "Bow", "Staves": "Staff", "Warstaves": "Warstaff",
           "Two Hand Swords": "Two Hand Sword", "Two Hand Axes": "Two Hand Axe", "Two Hand Maces": "Two Hand Mace",
           "Fishing Rods": "FishingRod", "Quivers": "Quiver", "Helmets": "Helmet", "Body Armours": "Body Armour", "Gloves": "Gloves",
           "Boots": "Boots", "Shields": "Shield", "Amulets": "Amulet", "Rings": "Ring", "Belts": "Belt", "Jewels": "Jewel",
           "Abyss Jewels": "AbyssJewel", "Life Flasks": "LifeFlask", "Mana Flasks": "ManaFlask", "Hybrid Flasks": "HybridFlask",
           "Utility Flasks": "UtilityFlask"}
CLUSTERS = {"Large Cluster Jewels": "Large", "Medium Cluster Jewels": "Medium", "Small Cluster Jewels": "Small"}
# base types of the list's own drop-down, by tag
FAMILIES = (("str_dex_int_armour", "Str/Dex/Int"), ("str_dex_armour", "Str/Dex (Armour+Evasion)"), ("str_int_armour", "Str/Int (Armour+ES)"),
            ("dex_int_armour", "Dex/Int (Evasion+ES)"), ("ward_armour", "Ward (Runic)"), ("str_armour", "Str (Armour)"),
            ("dex_armour", "Dex (Evasion)"), ("int_armour", "Int (Energy Shield)"))
# what the drop-down calls a group of bases with modifiers of their own: one of its bases -> name
GROUPS = {"Imbued Wand": "Caster wands", "Kinetic Wand": "Attack wands (Kinetic)", "Convoking Wand": "Minion wands (Convoking)",
          "Two-Stone Ring": "Most rings", "Bone Ring": "Minion rings (Bone)", "Judgement Staff": "Most warstaves",
          "Capacity Rod": "Experimental rods", "Bone Spirit Shield": "Minion shields (Bone)", "Granite Flask": "Most flasks"}
INFLUENCE = {"Shaper": "shaper", "Elder": "elder", "Crusader": "crusader", "Redeemer": "eyrie", "Hunter": "basilisk", "Warlord": "adjudicator"}


def packed(name, text):
    m = re.search(r"^" + name + r" = \((.*?)^\)", text, re.S | re.M)
    return json.loads(zlib.decompress(base64.b64decode("".join(re.findall(r'"([^"]*)"', m.group(1))))))


def first(weights, tags, default):
    return next((x["weight"] for x in weights or [] if x["tag"] in tags), default)


def weight(mod, tags):
    w = first(mod["spawn_weights"], tags, 0) * first(mod.get("generation_weights"), tags, 100) / 100
    return int(w) if w == int(w) else w


def merged(pairs):
    out = collections.Counter()
    for lvl, w in pairs:
        out[lvl] += w
    return sorted([lvl, w] for lvl, w in out.items())


def rollable(mod, tags, gone):
    """A modifier's weight on an item with these tags. gone: "Cannot roll Caster Modifiers" and the like (BASE_NO_TAGS)."""
    return 0 if set(gone) & set(mod["implicit_tags"]) else weight(mod, tags)


def base_types(cls, bases, clusters, enchants, mods, no_tags):
    """{name in the drop-down: (tags, modifier tags it can't roll)} of one item type. Bases that roll the same modifiers are
    one entry, "" when the item type has only one."""
    if cls in CLUSTERS:
        base = set(next(b for b in bases.values() if b["name"] == f"{CLUSTERS[cls]} Cluster Jewel")["tags"])
        size = next(v for k, v in clusters.items() if k.endswith(CLUSTERS[cls]))
        tag = {p["name"]: p["tag"] for p in size["passive_skills"]}
        return dict({"": (base, ())}, **{e: (base | {tag[e]}, ()) for e in enchants if e in tag})
    groups = {}
    for key, b in bases.items():
        if b["item_class"] != CLASSES[cls] or "Cluster" in b["name"] or "Royale" in key or "Descent" in key:
            continue
        tags, gone = set(b["tags"]), no_tags.get(b["name"], ())
        fam = next((name for tag, name in FAMILIES if tag in tags), "")
        sig = tuple((i, rollable(m, tags, gone)) for i, m in mods if rollable(m, tags, gone) > 0)
        if sig:
            groups.setdefault((fam, sig), []).append((b["name"], tags, gone))
    out = {}
    for (fam, _sig), bs in sorted(groups.items(), key=lambda x: -len(x[1])):
        names = sorted({n for n, _t, _g in bs})
        label = next((GROUPS[n] for n in names if n in GROUPS), "") or (fam if fam and fam not in out else ", ".join(names))
        out["" if len(groups) == 1 else label] = bs[0][1:]
    order = ["Str (Armour)", "Dex (Evasion)", "Int (Energy Shield)", "Str/Dex (Armour+Evasion)", "Str/Int (Armour+ES)", "Dex/Int (Evasion+ES)",
             "Str/Dex/Int", "Ward (Runic)"]
    return dict(sorted(out.items(), key=lambda x: order.index(x[0]) if x[0] in order else len(order)))


def build(repoe, sheet, no_tags):
    load = lambda name: json.load(open(os.path.join(repoe, name), encoding="utf-8"))
    mods_all, bases, item_classes, clusters = load("mods.json"), load("base_items.json"), load("item_classes.json"), load("cluster_jewels.json")
    bases = {k: b for k, b in bases.items() if b.get("release_state") == "released"}
    try:
        version = open(os.path.join(repoe, "..", "version.txt"), encoding="utf-8").read().strip()
    except OSError:
        version = ""
    out = {"v": version, "t": {}, "r": {}}
    rows = collections.defaultdict(list)
    for r in sheet["f"]:
        rows[sheet["classes"][r[0]]].append(r)
    for ci, cls in enumerate(sheet["classes"]):
        if cls not in CLASSES and cls not in CLUSTERS:
            continue
        domain = "affliction_jewel" if cls in CLUSTERS else "abyss_jewel" if cls == "Abyss Jewels" else "jewel" if cls == "Jewels" else "flask" if "Flask" in cls else "item"
        mods = [(i, m) for i, m in mods_all.items() if m["domain"] == domain and m["generation_type"] in ("prefix", "suffix")
                and not m["is_essence_only"]]
        tags_of = (item_classes.get(CLASSES.get(cls, "Jewel")) or {}).get("influence_tags") or []
        infl = {name: next((t for t in tags_of if t.endswith("_" + end)), None) for name, end in INFLUENCE.items()}
        totals = out["t"][str(ci)] = {}
        for label, (tags, gone) in base_types(cls, bases, clusters, sheet["ench"].get(cls) or {}, mods, no_tags).items():
            pools = {}
            for tag in [""] + [t for t in infl.values() if t]:
                got = []
                for _i, m in mods:
                    w = rollable(m, tags | {tag} if tag else tags, gone)
                    if w > 0 and not (tag and weight(m, tags) > 0):          # an influence's own modifiers only
                        got.append(("P" if m["generation_type"] == "prefix" else "S", m["type"], m["required_level"], w, m["name"]))
                pools[tag] = got
                if got or not tag:
                    totals.setdefault(label, {})[tag] = {sd: merged((lvl, w) for s, _t, lvl, w, _n in got if s == sd) for sd in "PS"}
            for r in rows[cls]:
                tag = infl.get(r[2]) if r[2] in INFLUENCE else ""
                if tag is None or r[2] in ("Essence", "Veiled", "Delve (Fossil)"):
                    continue
                own = merged((lvl, w) for s, typ, lvl, w, _n in pools.get(tag) or [] if s == r[3] and typ == r[4])
                if own:
                    names = [t[2] for t in (r[6], r[7] if len(r) > 7 else None) if t]
                    key = f"{r[0]}|{r[2]}|{r[3]}|{r[4]}|{names[0] if names else ''}"
                    out["r"].setdefault(key, {})[label] = [tag, own]
    return out


def main(argv):
    text = open(APP, encoding="utf-8").read()
    no_tags = ast.literal_eval(re.search(r"^BASE_NO_TAGS = (\{.*?\})", text, re.S | re.M).group(1))
    table = build(argv[0], packed("_CRAFT_DATA_B64", text), no_tags)
    print("game data", table["v"], "-", len(table["r"]), "rows with weights")
    if "--check" in argv:
        return table
    blob = base64.b64encode(zlib.compress(json.dumps(table, separators=(",", ":")).encode(), 9)).decode()
    lines = "\n".join(f'    "{blob[i:i + 100]}"' for i in range(0, len(blob), 100))
    m = re.search(r"^_CRAFT_W_B64 = \((.*?)^\)", text, re.S | re.M)
    with open(APP, "w", encoding="utf-8", newline="\n") as f:
        f.write(text[:m.start(1)] + "\n" + lines + "\n" + text[m.end(1):])


if __name__ == "__main__":
    main(sys.argv[1:])
