"""Rebuilds the weights behind the Alteration odds (_CRAFT_W_B64 in chaos_map_ui.py) from the game data.

    python tools/build_alt_odds.py path/to/repoe/data [--check]

Reads RePoE's mods.json, base_items.json, item_classes.json and cluster_jewels.json (https://repoe-fork.github.io, game
version in its version.txt) and the modifier list of the regex editor (_CRAFT_DATA_B64). Run it when a new game version
changes modifier weights. --check only says what would change.

What it writes: {"v": game version,
                 "t": {item type: {base type: {influence tag or "": {"P" / "S": [[item level, weight], ...]}}}},
                 "r": {row of the list: {base type: [influence tag or "", [[item level, weight], ...]]}},
                 "n": {item type: [affix names and stat texts that an item of it can have and the list doesn't show]},
                 "s": {item type: [affix names that one row of the list has, but another modifier too]},
                 "b": {item type: {base type: how many bases it has}},
                 "g": {item type: [{"n": [modifier groups], "w": {base type: {influence tag or "": [[item level, weight], ...]}}}]},
                 "i": {row of the list: its number in "g"}}
An item never has two modifiers of one group. "g" has the groups that more than one row belongs to, and the weight of every
modifier in them.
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
# item types without weights here -> where their modifiers are
OTHER = {"Tinctures": "tincture", "Charms": "affliction_charm", "Trinkets": "heist_trinket", "Heist Cloaks": "heist_npc",
         "Heist Brooches": "heist_npc", "Heist Gear": "heist_npc", "Heist Tools": "heist_npc"}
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


def domain_of(cls):
    return ("affliction_jewel" if cls in CLUSTERS else {"Abyss Jewels": "abyss_jewel", "Jewels": "jewel"}.get(cls)
            or OTHER.get(cls) or ("flask" if "Flask" in cls else "item"))


def wording(text):
    """A stat text in small letters without its numbers and the game's [Key|Shown] marks."""
    return re.sub(r"\(?-?\d[\d.]*(?:-\d[\d.]*\))?", "#", re.sub(r"\[(?:[^\]|]*\|)?([^\]]*)\]", r"\1", text).lower())


def other_texts(cls, rows, mods_all, bases, influence_tags, own):
    """What else can be in the text of a copied item: names and stat texts that the list doesn't have (lower tiers, implicits,
    bench names), and the names of the list that belong to more than one modifier. A short piece of a name must not be in any.
    own: the tags of each base of the item type (of each enchant on a cluster jewel)."""
    seen = collections.Counter(n for r in rows for n in {t[2].lower() for t in r[6:10] if t and len(t) > 2 and t[2]})
    worded = {wording(x) for r in rows for t in r[6:10] if t for x in t[0].split(" / ")}
    names, texts = collections.defaultdict(set), set()
    for m in mods_all.values():
        kind = m["generation_type"]
        if kind in ("prefix", "suffix") and m["domain"] in (domain_of(cls), "delve" if domain_of(cls) == "item" else "") and not m["is_essence_only"]:
            if own and not any(weight(m, tags | {tag} if tag else tags) > 0 for tags in own for tag in [""] + influence_tags):
                continue
            names[(m["name"] or "").lower()].add(m["type"])
        elif not (kind in ("searing_exarch_implicit", "eater_of_worlds_implicit") and any(weight(m, tags) > 0 for tags in own)):
            continue
        texts |= {wording(x) for x in (m["text"] or "").split("\n")}
    for b in bases.values():
        if b["item_class"] == CLASSES.get(cls) or OTHER.get(cls) == b.get("domain"):
            texts |= {wording(x) for i in b["implicits"] if i in mods_all for x in (mods_all[i]["text"] or "").split("\n")}
    if domain_of(cls) == "item":
        names.update(dict.fromkeys(("upgraded", "of craft", "of prefixes", "suffixed"), set()))
    return sorted((set(names) - set(seen) | texts - worded) - {""}), sorted(n for n, types in names.items() if seen[n] == 1 and len(types) > 1)


def rollable(mod, tags, gone):
    """A modifier's weight on an item with these tags. gone: "Cannot roll Caster Modifiers" and the like (BASE_NO_TAGS)."""
    return 0 if set(gone) & set(mod["implicit_tags"]) else weight(mod, tags)


def base_types(cls, bases, clusters, enchants, mods, no_tags):
    """{name in the drop-down: (tags, modifier tags it can't roll, how many bases)} of one item type. Bases that roll the same
    modifiers are one entry, "" when the item type has only one."""
    if cls in CLUSTERS:
        base = set(next(b for b in bases.values() if b["name"] == f"{CLUSTERS[cls]} Cluster Jewel")["tags"])
        size = next(v for k, v in clusters.items() if k.endswith(CLUSTERS[cls]))
        tag = {p["name"]: p["tag"] for p in size["passive_skills"]}
        return dict({"": (base, (), 1)}, **{e: (base | {tag[e]}, (), 1) for e in enchants if e in tag})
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
        out["" if len(groups) == 1 else label] = bs[0][1:] + (len(names),)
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
    out = {"v": version, "t": {}, "r": {}, "n": {}, "s": {}, "b": {}, "g": {}, "i": {}}
    rows = collections.defaultdict(list)
    for r in sheet["f"]:
        rows[sheet["classes"][r[0]]].append(r)
    for ci, cls in enumerate(sheet["classes"]):
        tags_of = (item_classes.get(CLASSES.get(cls, "Jewel")) or {}).get("influence_tags") or []
        mods = [(i, m) for i, m in mods_all.items() if m["domain"] == domain_of(cls) and m["generation_type"] in ("prefix", "suffix")
                and not m["is_essence_only"]]
        types = base_types(cls, bases, clusters, sheet["ench"].get(cls) or {}, mods, no_tags) if cls in CLASSES or cls in CLUSTERS else {}
        if types or cls in OTHER:
            own = [x[0] for x in types.values()] if cls in CLUSTERS else [set(b["tags"]) for b in bases.values() if b["item_class"] == CLASSES.get(cls)]
            out["n"][str(ci)], out["s"][str(ci)] = other_texts(cls, rows[cls], mods_all, bases, tags_of, own)
        if not types:
            continue
        infl = {name: next((t for t in tags_of if t.endswith("_" + end)), None) for name, end in INFLUENCE.items()}
        totals, groups = out["t"].setdefault(str(ci), {}), {}
        for label, (tags, gone, count) in types.items():
            out["b"].setdefault(str(ci), {})[label] = count
            pools = {}
            for tag in [""] + [t for t in infl.values() if t]:
                got = []
                for _i, m in mods:
                    w = rollable(m, tags | {tag} if tag else tags, gone)
                    if w > 0 and not (tag and weight(m, tags) > 0):          # an influence's own modifiers only
                        got.append(("P" if m["generation_type"] == "prefix" else "S", m["type"], m["required_level"], w,
                                    (-sum(abs(x["min"]) + abs(x["max"]) for x in m["stats"]), m["name"]), frozenset(m["groups"])))
                pools[tag] = got
                if got or not tag:
                    totals.setdefault(label, {})[tag] = {sd: merged((x[2], x[3]) for x in got if x[0] == sd) for sd in "PS"}
            for r in rows[cls]:
                tag = infl.get(r[2]) if r[2] in INFLUENCE else ""
                if tag is None or r[2] in ("Essence", "Veiled", "Delve (Fossil)"):
                    continue
                # tiers stay apart, the best of those with one item level first. The same name too: a regex can't tell them apart, so one
                tiers = {}
                for lvl, (_roll, name), w in sorted((lvl, roll, w) for s, typ, lvl, w, roll, _g in pools.get(tag) or [] if s == r[3] and typ == r[4]):
                    tiers.setdefault((lvl, name), [lvl, 0])[1] += w
                own = list(tiers.values())
                if own:
                    names = [t[2] for t in (r[6], r[7] if len(r) > 7 else None) if t]
                    key = f"{r[0]}|{r[2]}|{r[3]}|{r[4]}|{names[0] if names else ''}"
                    out["r"].setdefault(key, {})[label] = [tag, own]
                    of = frozenset().union(*(x[5] for x in pools[tag] if x[0] == r[3] and x[1] == r[4]))
                    also = {t: [x for x in got if x[5] & of] for t, got in pools.items()}
                    if any((x[0], x[1], t) != (r[3], r[4], tag) for t, got in also.items() for x in got):
                        g = groups.setdefault(tuple(sorted(of)), {"n": sorted(of), "w": {}})
                        g["w"][label] = {t: merged((x[2], x[3]) for x in got) for t, got in also.items() if got}
                        out["i"][key] = list(groups).index(tuple(sorted(of)))
        out["g"][str(ci)] = list(groups.values())
    return out


def changes(old, new):
    """What a rebuild would change, line by line."""
    new = json.loads(json.dumps(new))                      # numbers as keys become text, as in the packed one
    out = [f"game version: {old['v']} -> {new['v']}"]
    for key, what in (("r", "rows of the list"), ("t", "item types with their total weights"), ("g", "item types with their shared groups"), ("b", "item types with their bases"),
                      ("s", "item types with names that two modifiers share"), ("i", "rows with their group")):
        a, b = old[key], new[key]
        out.append(f"{what}: {sum(a.get(k) != b.get(k) for k in set(a) | set(b))} of {len(b)} change")
    more = {k: set(new["n"].get(k, [])) ^ set(old["n"].get(k, [])) for k in set(old["n"]) | set(new["n"])}
    names = sorted({x for v in more.values() for x in v})
    out.append(f"names that a short regex must not hit: {len(names)} new or gone, in {sum(map(bool, more.values()))} item types" + (f", for example {', '.join(names[:3])}" if names else ""))
    return out


def main(argv):
    text = open(APP, encoding="utf-8").read()
    no_tags = ast.literal_eval(re.search(r"^BASE_NO_TAGS = (\{.*?\})", text, re.S | re.M).group(1))
    table = build(argv[0], packed("_CRAFT_DATA_B64", text), no_tags)
    print("game data", table["v"], "-", len(table["r"]), "rows with weights")
    if "--check" in argv:
        print("\n".join(changes(packed("_CRAFT_W_B64", text), table)))
        return table
    blob = base64.b64encode(zlib.compress(json.dumps(table, separators=(",", ":")).encode(), 9)).decode()
    lines = "\n".join(f'    "{blob[i:i + 100]}"' for i in range(0, len(blob), 100))
    m = re.search(r"^_CRAFT_W_B64 = \((.*?)^\)", text, re.S | re.M)
    with open(APP, "w", encoding="utf-8", newline="\n") as f:
        f.write(text[:m.start(1)] + "\n" + lines + "\n" + text[m.end(1):])


if __name__ == "__main__":
    main(sys.argv[1:])
