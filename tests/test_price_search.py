"""The price check asks the trade site for the right thing (no network).

trade_site.json is an extract of the site's own lists (pathofexile.com/api/trade/data: filters, items, stats; fetched
2026-12-22). refused() uses it to say what the site would turn down with "error 400". Item texts marked "real" were
copied in the game on 2026-12-21; the others follow the layouts Awakened PoE Trade reads (client_strings.js,
2026-11-30) and were not seen live."""
import json, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import poe1_trade as T

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = json.load(open(os.path.join(HERE, "trade_site.json"), encoding="utf-8"))
IX = T.StatIndex({"entries": SITE["stats"]})
NAMES = T.NameIndex(T.parse_items(SITE["items"]))
STAT_IDS = {e["id"]: e["text"] for e in SITE["stats"]}
TYPES, VARIANTS, UNIQUES = set(), set(), set()
for g in SITE["items"]["result"]:
    for e in g["entries"]:
        (VARIANTS if e.get("disc") else TYPES).add((e["type"], e["disc"]) if e.get("disc") else e["type"])
        if e.get("name"):
            UNIQUES.add((e["name"], e["type"]))
fails = []


def check(ok, msg):
    if not ok:
        fails.append(msg)


def refused(q):
    """Why the site would refuse this search, or ''."""
    q = q["query"]
    t = q.get("type")
    if isinstance(t, dict):
        if (t["option"], t["discriminator"]) not in VARIANTS:
            return f"no such variant {t}"
        t = t["option"]
    elif t is not None and t not in TYPES:
        return f"Unknown item base type {t!r}"
    if q.get("name") is not None and (q["name"], t) not in UNIQUES:
        return f"Unknown item name {q['name']!r}"
    for group, body in (q.get("filters") or {}).items():
        for key, val in body["filters"].items():
            options = SITE["filters"].get(group, {}).get(key)
            if options is None:
                return f"no filter {group}.{key}"
            if options and val.get("option") not in options:
                return f"{group}.{key} has no option {val}"
    for s in q.get("stats") or []:
        for f in s["filters"]:
            if f["id"] not in STAT_IDS:
                return f"no stat {f['id']}"
            v = f.get("value") or {}
            if any(isinstance(x, float) and x.is_integer() for x in v.values()):
                return f"{f['id']} asks for {v}"
            if "#" not in STAT_IDS[f["id"]] and v:
                return f"{f['id']} has no number to compare"
    return ""


def ask(text, **kw):
    """(the parts of the search, lines used, lines skipped) for one copied item."""
    item = T.parse_item(text)
    q, used, skipped = T.build_query(item, IX, names=NAMES, **kw)
    why = refused(q)
    check(not why, f"{(item['name'] or item['base'])}: the site would refuse this: {why}")
    q = q["query"]
    fl = {}
    for body in (q.get("filters") or {}).values():
        fl.update(body["filters"])
    st = {f["id"]: f.get("value") for s in q.get("stats") or [] if s["type"] != "not" for f in s["filters"]}
    return {"type": q.get("type"), "name": q.get("name"), "f": fl, "stats": st,
            "not": [f["id"] for s in q.get("stats") or [] if s["type"] == "not" for f in s["filters"]]}, used, skipped


def item(cls, rarity, *names, body=""):
    head = [f"Item Class: {cls}"] + ([f"Rarity: {rarity}"] if rarity else []) + list(names)
    return "\r\n".join(head) + "\r\n--------\r\n" + body.strip("\n").replace("\n", "\r\n") + "\r\n"


# ----- influences: the site has no "hunter_item" filter any more -----
RING = item("Rings", "Rare", "Gale Knuckle", "Amethyst Ring", body="""
Item Level: 84
--------
{ Prefix Modifier "Fecund" (Tier: 2) — Life }
+75(70-79) to maximum Life
--------
Hunter Item
""")
r, used, _s = ask(RING)
check("pseudo.pseudo_has_hunter_influence" in r["stats"], f"Hunter influence is searched ({r})")
check("pseudo.pseudo_has_warlord_influence" in ask(RING.replace("Hunter Item", "Warlord Item"))[0]["stats"], "Warlord too")
check(ask(RING.replace("Hunter Item", "Searing Exarch Item"))[0]["f"].get("searing_item") == {"option": "true"}, "Searing Exarch")
check(ask(RING.replace("Hunter Item", "Eater of Worlds Item"))[0]["f"].get("tangled_item") == {"option": "true"}, "Eater of Worlds")

# ----- "at least 90%" of a small whole number is the number itself: +2 arrows were priced as +1 -----
BOW = item("Bows", "Rare", "Doom Thirst", "Spine Bow", body="""
Item Level: 86
--------
{ Suffix Modifier "of Many" (Tier: 1) — Attack }
Bow Attacks fire 2 additional Arrows
{ Suffix Modifier "of the Volcano" (Tier: 2) — Elemental, Fire, Resistance }
+44(42-45)% to Fire Resistance
""")
r, _u, _s = ask(BOW)
check(r["stats"]["explicit.stat_3885405204"] == {"min": 2}, f"2 additional arrows stay 2 ({r['stats']})")
check(ask(BOW, pct=50)[0]["stats"]["explicit.stat_3885405204"] == {"min": 1}, "unless the player asks for half")
check("category" not in r["f"], "a known base needs no category: a wrong one finds nothing")

# ----- a weapon's attack speed is its own, a glove's is the character's; armour is the other way round -----
def one_mod(cls, base, line):
    return list(ask(item(cls, "Rare", "Doom Thirst", base, body=f"""
Item Level: 86
--------
{{ Prefix Modifier "X" (Tier: 1) }}
{line}
"""))[0]["stats"])
check(one_mod("Gloves", "Fingerless Silk Gloves", "16(14-16)% increased Attack Speed") == ["explicit.stat_681332047"], "attack speed on gloves")
check(one_mod("Quivers", "Primal Arrow Quiver", "16(14-16)% increased Attack Speed") == ["explicit.stat_681332047"], "attack speed on a quiver")
check(one_mod("Bows", "Spine Bow", "16(14-16)% increased Attack Speed") == ["explicit.stat_210067635"], "attack speed on a bow")
check(one_mod("Helmets", "Royal Burgonet", "+300(250-350) to Accuracy Rating") == ["explicit.stat_803737631"], "accuracy on a helmet")
check(one_mod("Body Armours", "Vaal Regalia", "+90(80-100) to maximum Energy Shield") == ["explicit.stat_3489782002", "explicit.stat_4052037485"],
      "energy shield on armour: the item's own or yours, either will do")
check(one_mod("Rings", "Amethyst Ring", "+40(30-45) to maximum Energy Shield") == ["explicit.stat_3489782002"], "energy shield on a ring")
q = T.finished_query("Fingerless Silk Gloves", "Gloves", [["(14-16)% increased Attack Speed"]], 1, IX)[0]
check([f["id"] for f in q["query"]["stats"][0]["filters"]] == ["explicit.stat_681332047"], f"the planner's sell price too ({q['query']['stats']})")
q = T.finished_query("Large Cluster Jewel", "Large Cluster Jewels", [["1 Added Passive Skill is Feed the Fury"]], 1, IX)[0]
check(not refused(q), f"a notable has no number to compare ({refused(q)})")

# ----- cluster jewels: the enchant is what is being bought -----
LARGE = item("Jewels", "Rare", "Corpse Bliss", "Large Cluster Jewel", body="""
Requirements:
Level: 54
--------
Item Level: 84
--------
Adds 8 Passive Skills (enchant)
2 Added Passive Skills are Jewel Sockets (enchant)
Added Small Passive Skills grant: 12% increased Cold Damage (enchant)
--------
{ Prefix Modifier "Notable" (Tier: 1) — Damage }
1 Added Passive Skill is Feed the Fury
{ Suffix Modifier "of Potency" (Tier: 3) — Attribute }
Added Small Passive Skills also grant: +5(4-5) to Strength
--------
Place into an allocated Large Jewel Socket on the Passive Skill Tree.
""")
r, used, skipped = ask(LARGE)
check(r["type"] == "Large Cluster Jewel" and "category" not in r["f"], f"cluster base ({r['type']}, {r['f']})")
check("enchant.stat_3948993189|15" in r["stats"], f"what the small passives grant ({r['stats']})")
check(r["stats"].get("enchant.stat_3086156145") == {"min": 8, "max": 8}, f"the number of passives ({r['stats']})")
check(r["stats"].get("explicit.stat_3944525413", 1) is None, f"the notable ({r['stats']})")
check(not skipped, f"nothing on it is unknown to the site ({skipped})")
MEDIUM = item("Jewels", "Normal", "Medium Cluster Jewel", body="""
Item Level: 68
--------
Adds 5 Passive Skills (enchant)
1 Added Passive Skill is a Jewel Socket (enchant)
Added Small Passive Skills grant: 12% increased Damage with Bows (enchant)
Added Small Passive Skills grant: 12% increased Damage Over Time with Bow Skills (enchant)
""")
r, _u, _s = ask(MEDIUM)
check("enchant.stat_3948993189|4" in r["stats"], f"a white cluster jewel, with the site's two-line text ({r['stats']})")
check(r["stats"].get("enchant.stat_3086156145") == {"min": 4, "max": 5}, "4 and 5 passives are equally good (wiki)")
check(r["f"].get("ilvl") == {"min": 68}, f"a white base is worth its item level ({r['f']})")

# ----- gems -----
def gem(name, extra="", level=20, end=""):
    return item("Skill Gems", "Gem", name, body=f"""
Lightning, Spell, Chaining
Level: {level} (Max)
Quality: +20% (augmented)
--------
Requirements:
Level: 70
--------
An arc of lightning reaches from the caster.
{extra}{end}""")
r, _u, _s = ask(gem("Arc of Oscillating"))
check(r["type"] == {"option": "Arc", "discriminator": "alt_y"}, f"a transfigured gem ({r['type']})")
check(r["f"].get("corrupted") == {"option": "false"}, "an uncorrupted gem isn't priced by the cheaper corrupted ones")
r, _u, _s = ask(gem("Arc of Oscillating", "--------\nVaal Arc\n--------\nSouls Per Use: 25\n", end="--------\nCorrupted\n"))
check(r["type"] == {"option": "Vaal Arc", "discriminator": "alt_y"}, f"its Vaal version ({r['type']})")
check(r["f"].get("corrupted") == {"option": "true"}, "corrupted gem")
r, _u, _s = ask(gem("Arc"))
check(r["type"] == "Arc" and r["f"].get("gem_transfigured") == {"option": "false"}, f"a normal gem isn't a transfigured one ({r})")
check(r["f"].get("gem_level") == {"min": 20} and r["f"].get("quality") == {"min": 20}, "level and quality")

# ----- maps: by tier and totals. The site has no base called "Map (Tier 16)" -----
def map_(*names, rarity="Rare", totals="", tail=""):
    return item("Maps", rarity, *names, body=f"""
{totals}
--------
Item Level: 84
--------
{tail}""".replace("\n\n", "\n"))
TOTALS = "Atlas Drops: +55% (augmented)\nItem Rarity: +87% (augmented)\nMonster Pack Size: +21% (augmented)\nMore Maps: +40% (augmented)"
MODS = """{ Prefix Modifier "Burning" (Tier: 1) }
Monsters deal 100(90-110)% extra Physical Damage as Fire
{ Suffix Modifier "of Smothering" (Tier: 1) }
Players have 60% less Recovery Rate of Life and Energy Shield
"""
r, used, skipped = ask(map_("Pain Desire", "Map (Tier 16)", totals=TOTALS, tail=MODS))
check(r["type"] == {"option": "Map", "discriminator": "map"}, f"map base ({r['type']})")
check(r["f"].get("map_tier") == {"min": 16, "max": 16}, f"map tier ({r['f']})")
check(r["f"].get("map_bonus") == {"min": 50} and r["f"].get("map_packsize") == {"min": 19}, f"its totals at 90% ({r['f']})")
check(r["f"].get("map_blighted") == {"option": "false"} and r["f"].get("map_uberblighted") == {"option": "false"}, "not blighted")
check(not r["stats"] and skipped == ["More Maps 40%"], f"the monsters' modifiers aren't what is sold ({r['stats']}, {skipped})")
check("Atlas Drops 55%" in " ".join(used), f"the player sees what was compared ({used})")
check(T.price_note(T.parse_item(map_("Pain Desire", "Map (Tier 16)", totals=TOTALS, tail=MODS))), "and that the modifiers weren't")
ORIG = "{ Implicit Modifier }\nArea is Influenced by the Originator's Memories (implicit)\n--------\n" + MODS
r, _u, _s = ask(map_("Doom Toil", "Map (Tier 16)", totals=TOTALS + "\nMore Threads: +30% (augmented)", tail=ORIG))
check("implicit.stat_2696470877" in r["stats"], f"an Originator map ({r['stats']})")
check(r["stats"].get("pseudo.pseudo_map_more_scarab_drops") == {"min": 27}, f"more threads ({r['stats']})")
r, _u, _s = ask(map_("Burning Map of Smothering (Tier 16)", rarity="Magic", tail=MODS))
check(r["type"] == {"option": "Map", "discriminator": "map"} and r["f"].get("map_tier") == {"min": 16, "max": 16}, f"a magic map ({r['type']})")
r, _u, _s = ask(map_("Map (Tier 5)", rarity="Normal"))
check(r["f"].get("map_tier") == {"min": 5, "max": 5}, "a white map")
r, _u, _s = ask(map_("Grim Lands", "Blighted Map (Tier 14)", tail="Map Area: Strand\n"))
check(r["type"] == {"option": "10021", "discriminator": "blighted"}, f"a blighted map of its own area ({r['type']})")
r, _u, _s = ask(map_("Grim Lands", "Blighted Map (Tier 14)", tail="Map Area: Nowhere\n"))
check(r["type"] == {"option": "Map", "discriminator": "map"} and r["f"].get("map_blighted") == {"option": "true"}, f"any blighted map ({r})")
r, _u, _s = ask(map_("Acton's Nightmare", "Map (Tier 16)", rarity="Unique"))
check(r["name"] == "Acton's Nightmare" and r["type"] == {"option": "Map", "discriminator": "map"}, f"a unique map ({r})")
r, _u, _s = ask(map_("Map (Tier 16)", rarity="Unique", tail="Unidentified\n"))
check(r["f"].get("rarity") == {"option": "unique"} and r["f"].get("identified") == {"option": "false"} and r["name"] is None,
      f"an unidentified unique map isn't any tier 16 map ({r})")
# a Valdo map is worth its reward, and more when dying in it doesn't cost the character
VALDO = map_("Arid Territory", "Valdo Map", totals="Reward: Foil Willclash", tail=MODS)
r, _u, _s = ask(VALDO)
check(r["type"] == "Valdo Map" and r["f"].get("map_completion_reward") == {"option": "Willclash"}, f"Valdo map ({r})")
check(r["not"] == ["explicit.stat_1095765106"], f"one without the Void isn't priced by those with it ({r['not']})")
r, _u, _s = ask(map_("Arid Territory", "Valdo Map", totals="Reward: Foil Willclash", tail="Players who Die in area are sent to the Void\n"))
check(not r["not"], "one with the Void may be compared with any")

# ----- names the game dresses up: the site knows only the plain base -----
r, _u, _s = ask(item("Body Armours", "Normal", "Superior Vaal Regalia", body="Quality: +20% (augmented)\n--------\nItem Level: 100"))
check(r["type"] == "Vaal Regalia" and r["f"].get("ilvl") == {"min": 86}, f"Superior, and levels over 86 add nothing ({r})")
r, _u, _s = ask(item("Body Armours", "Rare", "Superior Vaal Regalia", body="Item Level: 85\n--------\nUnidentified"))
check(r["type"] == "Vaal Regalia" and r["f"].get("identified") == {"option": "false"}, f"an unidentified rare ({r})")
r, _u, _s = ask(item("Body Armours", "Unique", "Superior Glorious Plate", body="Item Level: 85\n--------\nUnidentified"))
check(r["name"] is None and r["type"] == "Glorious Plate" and r["f"].get("rarity") == {"option": "unique"}
      and r["f"].get("identified") == {"option": "false"}, f"an unidentified unique has no name yet ({r})")
r, _u, _s = ask(RING.replace("Amethyst Ring", "Synthesised Amethyst Ring").replace("Hunter Item", "Synthesised Item"))
check(r["type"] == "Amethyst Ring" and r["f"].get("synthesised_item") == {"option": "true"}, f"synthesised ({r})")
r, _u, _s = ask(RING.replace("Rarity: Rare\r\n", "Rarity: Rare\r\nYou cannot use this item. Its stats will be ignored\r\n--------\r\n"))
check(r["type"] == "Amethyst Ring", f"a warning line above the name ({r['type']})")

# ----- uniques: the same version of it (which passive, which mods), whatever the rolls -----
KAOM = item("Body Armours", "Unique", "Kaom's Heart", "Glorious Plate", body="""
Item Level: 85
--------
{ Unique Modifier }
Has no Sockets
{ Unique Modifier — Life }
+500 to maximum Life
""")
r, _u, _s = ask(KAOM)
check(r["name"] == "Kaom's Heart" and r["type"] == "Glorious Plate" and r["f"].get("mutated") == {"option": "false"}, f"a unique ({r})")
check(r["stats"].get("explicit.stat_3299347043", 1) is None, f"its rolls aren't compared ({r['stats']})")
check(T.price_note(T.parse_item(KAOM.replace("+500 to", "+500(450-550) to"))), "and the player is told so")
r, _u, _s = ask(KAOM.replace("Kaom's Heart", "Foulborn Kaom's Heart"))
check(r["name"] == "Kaom's Heart" and r["f"].get("mutated") == {"option": "true"}, f"a Foulborn unique ({r})")
FLAME = item("Jewels", "Unique", "Forbidden Flame", "Crimson Jewel", body="""
Item Level: 84
--------
{ Unique Modifier }
Allocates Berserker if you have the matching modifier on Forbidden Flesh
""")
r, _u, _s = ask(FLAME)
check(list(r["stats"]) == ["explicit.stat_1190333629|4194"], f"which passive a Forbidden jewel gives ({r['stats']})")
TIMELESS = item("Jewels", "Unique", "Elegant Hubris", "Timeless Jewel", body="""
Item Level: 84
--------
{ Unique Modifier }
Commissioned 81720(2000-160000) coins to commemorate Cadiro
""")
r, _u, _s = ask(TIMELESS)
check(r["stats"] == {"explicit.pseudo_timeless_jewel_cadiro": {"min": 81720, "max": 81720}}, f"a timeless jewel is its number ({r['stats']})")

# ----- the rest -----
r, _u, _s = ask(item("Jewels", "Magic", "Vivid Cobalt Jewel of Fire", body="""
Item Level: 84
--------
{ Prefix Modifier "Vivid" (Tier: 1) — Life }
+44(40-50) to maximum Life
{ Suffix Modifier "of Fire" (Tier: 1) — Resistance }
+15(12-15)% to Fire Resistance
"""))
check(r["type"] == "Cobalt Jewel" and r["f"].get("rarity") == {"option": "magic"}, f"magic jewels are bought as magic ones ({r})")
r, _u, _s = ask(item("Utility Flasks", "Magic", "Alchemist's Quartz Flask of the Cheetah", body="Item Level: 85"))
check(r["type"] == "Quartz Flask", f"a magic item's base from the site's list when the affixes aren't named ({r['type']})")
q = T.build_query(T.parse_item(item("Utility Flasks", "Magic", "Superior Quartz Flask", body="Item Level: 85\n--------\nUnidentified")), IX)[0]
check(q["query"].get("type") == "Quartz Flask", f"unidentified: the whole name is the base ({q})")
LEG = item("Viscera", "", "Greater Infected Leg", body="""
Lower Limb
--------
Item Level: 83
--------
{ Implicit Modifier }
Damaging Ailments inflicted by Minions deal damage 20(15-20)% Faster
--------
Take this to the Wickerman in a town or hideout to attach it.
""")                                                                                                          # real
r, _u, skipped = ask(LEG)
check(r["type"] is None and r["f"].get("category") == {"option": "viscera.leg"}, f"a body part goes by its limb ({r})")
check(r["stats"] == {"implicit.stat_3188898882": {"min": 18}}, f"and by what it does ({r['stats']}, {skipped})")
r, _u, _s = ask(item("Contracts", "Rare", "Vile Work", "Contract: Bunker", body="""
Client: The Fence
Area Level: 83
Requires Lockpicking (Level 5)
--------
Item Level: 83
--------
{ Prefix Modifier "Burning" (Tier: 1) }
Monsters deal 100(90-110)% extra Physical Damage as Fire
"""))
check(r["type"] == "Contract: Bunker" and r["f"].get("area_level") == {"min": 83} and not r["stats"], f"a contract ({r})")
r, _u, _s = ask(item("Stackable Currency", "Currency", "Chaos Orb", body="Stack Size: 7/20"))
check(r["type"] == "Chaos Orb" and not r["f"] and not r["stats"], f"currency ({r})")
r, _u, _s = ask(item("Wombgifts", "Currency", "Provisioning Wombgift", body="Item Level: 81\n--------\nStack Size: 1/1"))
check(r["f"].get("ilvl") == {"min": 81}, f"a Wombgift is worth its level ({r})")
# nobody sells the unique at all: that isn't "the cheapest of any version"
class Nobody:
    def search(self, q, league, n=10): return 0, [], "id"
q = T.build_query(T.parse_item(FLAME), IX, names=NAMES)[0]
check(T.search_item(Nobody(), q, "x") == (0, [], False), "no listings of any version")
# the planner's cluster jewels: the enchant joins the other stats, since the site refuses many separate groups
q = T.finished_query("Enchant: Bow Damage", "Large Cluster Jewels", [["1 Added Passive Skill is Feed the Fury"]], 1, IX,
                     enchants={"Large Cluster Jewels": {"Bow Damage": "12% increased Damage with Bows / 12% increased Damage Over Time with Bow Skills"}})[0]
check(not refused(q) and [(g["type"], len(g["filters"])) for g in q["query"]["stats"]] == [("and", 2)], f"one group ({q['query']['stats']})")
# ----- both ways of copying an item (Ctrl+C, Ctrl+Alt+C) ask for the same thing. With Alt the game lists each
# modifier by itself, at its own roll: two with one stat have to be added up, and catalyst quality ("20% Increased")
# added on. It rounds down: 78 raised by 20% shows as 93 -----
def same(long_, short, why):
    a, _u, s1 = ask(long_)
    b, _u, s2 = ask(short)
    check(a == b and not s1 and not s2, f"{why}: {a['stats']} {s1} / {b['stats']} {s2}")
    return a["stats"]
st = same(item("Bows", "Rare", "Doom Thirst", "Spine Bow", body="""
Item Level: 84
--------
{ Prefix Modifier "Merciless" (Tier: 1) — Damage, Physical, Attack }
179(170-179)% increased Physical Damage
{ Prefix Modifier "Dictator's" (Tier: 1) — Damage, Physical, Attack }
79(75-79)% increased Physical Damage
+180(175-200) to Accuracy Rating
{ Prefix Modifier "Flaring" (Tier: 1) — Damage, Physical, Attack }
Adds 30(26-35) to 50(46-55) Physical Damage
"""), item("Bows", "Rare", "Doom Thirst", "Spine Bow", body="""
Item Level: 84
--------
258% increased Physical Damage
+180 to Accuracy Rating
Adds 30 to 50 Physical Damage
"""), "two modifiers with one stat")
check({"min": 233} in st.values(), f"258% physical, so at least 233% ({st})")
st = same(item("Rings", "Rare", "Woe Nail", "Amethyst Ring", body="""
Quality (Life and Mana Modifiers): +20% (augmented)
--------
Item Level: 83
--------
{ Prefix Modifier "Virile" (Tier: 1) — Life  — 20% Increased }
+78(70-79) to maximum Life (fractured)
{ Master Crafted Prefix Modifier "Elreon's" — Mana  — 20% Increased }
Non-Channelling Skills have -7(-7--6) to Total Mana Cost (crafted)
{ Suffix Modifier "of the Volcano" (Tier: 2) — Elemental, Fire, Resistance }
+44(42-45)% to Fire Resistance
"""), item("Rings", "Rare", "Woe Nail", "Amethyst Ring", body="""
Quality (Life and Mana Modifiers): +20% (augmented)
--------
Item Level: 83
--------
+93 to maximum Life (fractured)
Non-Channelling Skills have -8 to Total Mana Cost (crafted)
+44% to Fire Resistance
"""), "catalyst quality")
check(st.get("pseudo.pseudo_total_life") == {"min": 84}, f"93 life, so at least 84 ({st})")
check(st.get("fractured.stat_3299347043") == {"min": 84}, f"a fractured modifier is asked for as one, besides the total ({st})")
check(st.get("crafted.stat_677564538") == {"max": -8}, f"a minus roll counts from below ({st})")
# ----- lines the game marks as fixed, versions that are a number, and other wordings -----
r, _u, sk = ask(FLAME.replace("on Forbidden Flesh", "on Forbidden Flesh \u2014 Unscalable Value"))
check(list(r["stats"]) == ["explicit.stat_1190333629|4194"] and not sk, f"'Unscalable Value' isn't part of the line ({r['stats']}, {sk})")
r, _u, _s = ask(FLAME.replace("{ Unique Modifier }\r\n", ""))
check(list(r["stats"]) == ["explicit.stat_1190333629|4194"], f"a plain copy has no headings ({r['stats']})")
def uniq(line, base="Large Cluster Jewel", name="Voices"):
    return ask(item("Jewels", "Unique", name, base, body=f"Item Level: 84\n--------\n{{ Unique Modifier }}\n{line}\n"))[0]["stats"]
check(uniq("Adds 3 Small Passive Skills which grant nothing") == {"explicit.stat_1085446536": {"min": 3, "max": 3}}, "Voices with 3")
check(uniq("Adds 1 Small Passive Skill which grants nothing") == {"explicit.stat_1085446536": {"min": 1, "max": 1}}, "Voices with 1")
check(uniq("Has 1 Abyssal Socket (implicit)") == {"implicit.stat_3527617737": {"min": 1, "max": 1}}, "one abyssal socket")
def rare(line, cls="Rings", base="Amethyst Ring", **kw):
    r, _u, sk = ask(item(cls, "Rare", "Doom Knot", base, body=f"Item Level: 84\n--------\n{{ Prefix Modifier \"X\" (Tier: 1) }}\n{line}\n"), **kw)
    return r["stats"], sk
check(rare("Projectiles Pierce 2 additional Targets", "Bows", "Spine Bow")
      == ({"explicit.stat_2067062068": {"min": 2}, "explicit.stat_3640956958": None}, []), "a roll the site also lists written out: either")
check(rare("Projectiles Pierce an additional Target", "Bows", "Spine Bow")[0] == {"explicit.stat_2067062068": {"min": 1}}, "an additional Target is 1")
check(rare("Enemies within 6 metres have -9(-12--9)% to Lightning Resistance")[0] == {"explicit.stat_1849749435": {"max": -9}}, "the roll, not the 6 metres")
check(rare("25(23-25)% reduced Charges per use", "Utility Flasks", "Quartz Flask")[0] == {"explicit.stat_388617051": {"max": -23}},
      f"the site lists 'reduced' as a minus 'increased' ({rare('25(23-25)% reduced Charges per use', 'Utility Flasks', 'Quartz Flask')})")
check(rare("Gain 3 Charges when you are Hit by an Enemy", "Utility Flasks", "Quartz Flask")[0] == {"explicit.stat_1582728645": {"min": 3}}, "charges")
check(rare("+44(46)% to Fire Resistance", use_pseudo=False)[0] == {"explicit.stat_3372524247": {"min": 40}}, "a roll beside its fixed value: 44(46)%")
r, _u, sk = ask(item("Utility Flasks", "Magic", "Continuous Quartz Flask", body="""
Lasts 6 Seconds
Consumes 20 of 40 Charges on use
Currently has 0 Charges
--------
Item Level: 85
--------
25% reduced Charges per use
"""))
check(not sk and list(r["stats"]) == ["explicit.stat_388617051"], f"a flask's own numbers aren't modifiers ({sk}, {r['stats']})")
# ----- nothing to compare: no price instead of the cheapest one on that base -----
try:
    ask(item("Rings", "Rare", "Doom Knot", "Amethyst Ring", body='Item Level: 84\n--------\n{ Prefix Modifier "X" (Tier: 1) }\nSome new stat 5\n'))
    check(False, "a rare with no known modifier has no price")
except T.TradeError as e:
    check("could be compared" in str(e), f"and it says why ({e})")
# ----- the rest of the versions -----
r, _u, _s = ask(KAOM.replace("Item Level: 85", "Item Level: 85\r\n--------\r\nFoil Unique (Verdant)"))
check(r["f"].get("rarity") == {"option": "uniquefoil"}, f"a foil unique among foils ({r['f']})")
r, _u, _s = ask(gem("Arc", "--------\nSupported by Level 1 Inspiration\n", end="--------\nCorrupted\n"))
check(r["f"].get("gem_imbued") == {"option": "true"} and "imbued.pseudo_built_in_support|282207976" in r["stats"], f"an imbued gem ({r})")
check(ask(gem("Arc", end="--------\nCorrupted\n"))[0]["f"].get("gem_imbued") == {"option": "false"}, "and one that isn't")
check("whichever" in T.price_note(T.parse_item(item("Body Armours", "Unique", "Glorious Plate", body="Item Level: 85\n--------\nUnidentified"))),
      "an unidentified unique: the price is of any")
check("original" in T.price_note(T.parse_item(item("Enshrouded Items", "", "Enshrouded Body Armour", body="Original Unique: Kaom's Heart"))).lower(),
      "an enshrouded item: its original unique isn't compared")
# ----- real texts, copied in the game on 2026-12-22 (3.30.0f) -----
r, _u, sk = ask(item("Jewels", "Unique", "Brutal Restraint", "Timeless Jewel", body="""
Limited to: 1 Historic
Radius: Large
--------
Item Level: 84
--------
{ Unique Modifier }
Denoted service of 2820(500-8000) dekhara in the akhara of Balbala(...)
Passives in radius are Conquered by the Maraketh
(Conquered Passive Skills cannot be modified by other Jewels)
Historic \u2014 Unscalable Value
--------
They believed themselves the most ordered, but that tradition turned their forests to salt.
"""))
check(r["stats"] == {"explicit.pseudo_timeless_jewel_balbala": {"min": 2820, "max": 2820}} and not sk,
      f"the names it could have had are '(...)' ({r['stats']}, {sk})")
r, _u, sk = ask("""Item Class: Jewels
Rarity: Normal
Medium Cluster Jewel
--------
Item Level: 83
--------
Adds 5 Passive Skills (enchant)
(Added Passive Skills are never considered to be in Radius by other Jewels) (enchant)
(All Added Passive Skills are Small unless otherwise specified) (enchant)
1 Added Passive Skill is a Jewel Socket (enchant)
Added Small Passive Skills grant: 10% increased Area Damage (enchant)
(Passive Skills that are not Notable, Masteries, Keystones, or Jewel Sockets are Small) (enchant)
""")
check(not sk and r["stats"].get("enchant.stat_3086156145") == {"min": 4, "max": 5}, f"help lines carry '(enchant)' too ({r['stats']}, {sk})")
r, _u, sk = ask("""Item Class: Gloves
Rarity: Rare
Plague Fist
Thwarting Gauntlets
--------
Quality: +20% (augmented)
Armour: 311 (augmented)
--------
Requirements:
Level: 70
Str: 101 (unmet)
--------
Sockets: R-W-R-W 
--------
Item Level: 83
--------
{ Searing Exarch Implicit Modifier (Lesser) }
Freezes you inflict spread to other Enemies within 1.2 metres
{ Eater of Worlds Implicit Modifier (Lesser) }
Projectiles Pierce an additional Target
--------
{ Prefix Modifier "Athlete's" (Tier: 1) \u2014 Life }
+118(115-129) to maximum Life
{ Suffix Modifier "of the Magma" (Tier: 2) \u2014 Elemental, Fire, Resistance }
+45(42-45)% to Fire Resistance
Searing Exarch Item
Eater of Worlds Item
""")
check(not sk and r["f"].get("searing_item") == r["f"].get("tangled_item") == {"option": "true"}, f"marks below the modifiers aren't modifiers ({sk}, {r['f']})")
r, _u, sk = ask("""Item Class: Quivers
Rarity: Rare
Penetrating Arrow Quiver
--------
Item Level: 85
--------
{ Implicit Modifier \u2014 Attack }
Arrows Pierce an additional Target
--------
Unidentified (Tier 2)
--------
Warlord Item
""")
check(r["type"] == "Penetrating Arrow Quiver" and r["f"].get("identified") == {"option": "false"} and r["f"].get("unidentified_tier") == {"min": 2}
      and r["f"].get("ilvl") == {"min": 85}, f"unidentified, tier 2 ({r['type']}, {r['f']})")
st = ask("""Item Class: Rings
Rarity: Rare
Bramble Hold
Two-Stone Ring
--------
Quality (Attribute Modifiers): +20% (augmented)
--------
Requirements:
Level: 65
--------
Item Level: 85
--------
{ Implicit Modifier \u2014 Elemental, Fire, Cold, Resistance }
+13(12-16)% to Fire and Cold Resistances
--------
{ Suffix Modifier "of the Wind" (Tier: 1) \u2014 Attribute  \u2014 20% Increased }
+53(51-55) to Dexterity
{ Suffix Modifier "of the Genius" (Tier: 1) \u2014 Attribute  \u2014 20% Increased }
+54(51-55) to Intelligence
""")[0]["stats"]
check(st.get("explicit.stat_3261801346") == {"min": 57} and st.get("explicit.stat_328541901") == {"min": 58}, f"the game shows +63 and +64 ({st})")
# ----- found by the review of 2026-12-22 -----
HELM = """
Item Level: 84
--------
{ Prefix Modifier "Virile" (Tier: 1) \u2014 Life }
+78(70-79) to maximum Life
{ Suffix Modifier "of the Elder" (Tier: 1) \u2014 Elemental, Fire, Cold, Ailment }
Your Cold Damage can Ignite \u2014 Unscalable Value
"""
st = same(item("Helmets", "Rare", "Doom Crown", "Hubris Circlet", body=HELM),
          item("Helmets", "Rare", "Doom Crown", "Hubris Circlet", body="Item Level: 84\n--------\n+78 to maximum Life\nYour Cold Damage can Ignite\n"),
          "a modifier without a number")
check(any(i.startswith("explicit.stat_3573591118") for i in st), f"is asked for ({st})")
r, _u, sk = ask(item("Helmets", "Rare", "Doom Crown", "Hubris Circlet",
                     body="Item Level: 84\n--------\n+78 to maximum Life\n--------\nA line of flavour text\nplaced below the item\n"))
check(not sk, f"a line the site doesn't know may just be help text ({sk})")
HUNGRY = """
Item Level: 84
--------
Consumes Socketed Uncorrupted Support Gems when they reach Maximum Level
Can Consume 4 additional Uncorrupted Support Gems
Socketed Gems are Supported by Level 20 Inspiration
"""
st = ask(item("Rings", "Unique", "The Hungry Loop", "Unset Ring", body=HUNGRY))[0]["stats"]
check("explicit.indexable_support_24" in st, f"'Consumes ...' is only skipped on a flask ({st})")
r, _u, _s = ask(item("Helmets", "Unique", "Subsume the Source", "Faithful Helmet", body="Item Level: 84\n--------\n{ Unique Modifier \u2014 178% Increased }\nHas 4 Abyssal Sockets\n"))
check(r["stats"].get("explicit.stat_3527617737") == {"min": 4, "max": 4}, f"a number without a range isn't raised ({r['stats']})")
r, _u, sk = ask(item("Amulets", "Rare", "Doom Charm", "Onyx Amulet", body="""
Item Level: 84
--------
{ Prefix Modifier "Warlord's" (Tier: 1) \u2014 Damage  \u2014 20% Increased }
1% increased Damage per 15 Strength
+78(70-79) to maximum Life
"""))
check(r["stats"].get("explicit.stat_3948776386") == {"min": 1} and not sk, f"nor the 15 in 'per 15 Strength' ({r['stats']}, {sk})")
def groups(text):
    return [sorted(f["id"] for f in g["filters"]) for g in T.build_query(T.parse_item(text), IX, names=NAMES)[0]["query"]["stats"] if g["type"] == "count"]
PLATE = item("Body Armours", "Rare", "Doom Shell", "Astral Plate", body="""
Item Level: 84
--------
{ Eater of Worlds Implicit Modifier (Exquisite) }
18(17-18)% increased Armour
--------
{ Prefix Modifier "Virile" (Tier: 1) \u2014 Life }
+78(70-79) to maximum Life
""")
check(groups(PLATE) == [["implicit.stat_1062208444", "implicit.stat_2866361420"]], f"armour: the item's own or yours, either will do ({groups(PLATE)})")
STAFF = item("Warstaves", "Unique", "Disintegrator", "Maelstr\u00f6m Staff", body="Item Level: 84\n--------\n{ Unique Modifier }\n+20% Chance to Block Attack Damage while wielding a Staff\n")
check(groups(STAFF) == [["explicit.stat_1001829678", "explicit.stat_1778298516"]], f"listed once more for staves ({groups(STAFF)})")
SHOCK = item("Gloves", "Rare", "Doom Paw", "Carnal Mitts", body="Item Level: 84\n--------\n{ Eater of Worlds Implicit Modifier (Grand) }\nShocks you inflict spread to other Enemies within 1.5 metres\n")
check(groups(SHOCK) == [["implicit.stat_1640259660", "implicit.stat_424549222"]], f"written out or as a roll: either ({groups(SHOCK)})")
_r, _u, sk = ask(item("Amulets", "Rare", "Doom Charm", "Onyx Amulet", body="Item Level: 84\n--------\nAllocates Whispers of Doom (enchant)\n--------\n+78 to maximum Life\n"))
check(sk == ["Allocates Whispers of Doom (enchant)"], f"an anointment isn't compared, and it says so ({sk})")
_r, _u, sk = ask(FLAME.replace("--------\r\nItem Level", "--------\r\nAllocates Whispers of Doom (enchant)\r\n--------\r\nItem Level"))
check("Allocates Whispers of Doom (enchant)" in sk, f"the same on a unique ({sk})")
# one id with two wordings: both are found, and the number counts
ix = T.StatIndex({"entries": [{"id": "a", "text": "Area contains # additional Strongboxes", "type": "explicit"},
                              {"id": "a", "text": "Area contains an additional Strongbox", "type": "explicit"}]})
check(ix.match("Area contains 3 additional Strongboxes") == [("a", 3.0)] and ix.match("Area contains an additional Strongbox") == [("a", None)],
      f"two wordings of one stat ({ix.match('Area contains 3 additional Strongboxes')}, {ix.match('Area contains an additional Strongbox')})")
# a number the site writes out isn't the roll: "Allies within 5 metres gain 3% increased ..." is 3, not 5
ix = T.StatIndex({"entries": [{"id": "x", "text": "Allies within 5 metres gain #% increased Mana Regeneration Rate", "type": "explicit"}]})
q = T.build_query(T.parse_item(item("Rings", "Rare", "A", "Amethyst Ring", body="""
Item Level: 84
--------
{ Suffix Modifier "of X" (Tier: 1) }
Allies within 5 metres gain 30(20-30)% increased Mana Regeneration Rate
""")), ix)[0]
check(q["query"]["stats"][0]["filters"][0].get("value") == {"min": 27}, f"the rolled number ({q['query']['stats']})")

# --- numbers review and live test, 2026-12-22
# real (a T16 map of 3.30.0f, shortened). Two totals aren't asked for, as in Awakened PoE Trade: buyers don't pay for More
# Maps, and where a map drops more Threads or currency they don't look at its rarity. Now the player is told
T16 = item("Maps", "Rare", "Ancient Bearings", "Map (Tier 16)", body="""
Atlas Drops: +61% (augmented)
Item Rarity: +36% (augmented)
Monster Pack Size: +51% (augmented)
More Maps: +35% (augmented)
--------
Item Level: 83
--------
Monster Level: 83
--------
{ Implicit Modifier }
Area is Influenced by the Originator's Memories \u2014 Unscalable Value
--------
{ Prefix Modifier "Impaling" }
Monsters' Attacks have 60% chance to Impale on Hit
(When an Impaled enemy is hit, the Impale reflects 10% of the physical damage of the Impaling hit to that enemy)
{ Suffix Modifier "of Exposure" (Tier: 1) }
Players have -20% to all maximum Resistances
""")
r, _u, sk = ask(T16)
check(r["f"].get("map_iir") == {"min": 33} and r["f"].get("map_tier") == {"min": 16, "max": 16} and sk == ["More Maps 35%"], f"More Maps is named ({r}, {sk})")
r, _u, sk = ask(T16.replace("More Maps", "More Threads"))
check("map_iir" not in r["f"] and r["stats"].get("pseudo.pseudo_map_more_scarab_drops") == {"min": 32} and sk == ["Item Rarity 36%"], f"so is the rarity ({r}, {sk})")
check(ask(T16.replace("+61%", "+1,061%"))[0]["f"].get("map_bonus") == {"min": 955}, "a total above a thousand has a comma")
_r, _u, sk = ask(T16.replace("More Maps", "More Corpses"))
check(sk == ["More Corpses 35%"], f"a drop bonus the site has no filter for is named ({sk})")
# a map with eight modifiers sells as one (Awakened PoE Trade asks for it too)
EIGHT = T16.replace("{ Suffix", "{ Prefix Modifier \"Y\" (Tier: 1) }\r\nMonsters fire 2 additional Projectiles\r\n" * 6 + "{ Suffix", 1)
NINE = EIGHT.replace("{ Suffix", "{ Prefix Modifier \"Z\" (Tier: 1) }\r\nMonsters are Hexproof\r\n{ Suffix", 1)
check(ask(NINE)[0]["stats"].get("pseudo.pseudo_number_of_affix_mods") == {"min": 9}, "nine modifiers: that many")
check(ask(EIGHT)[0]["stats"].get("pseudo.pseudo_number_of_affix_mods") == {"min": 8} and "pseudo.pseudo_number_of_affix_mods" not in ask(T16)[0]["stats"],
      f"eight modifiers ({ask(EIGHT)[0]['stats']})")
# the foil ones are listed as a rarity of their own
FOIL = item("Boots", "Unique", "Wool Shoes", body="Item Level: 84\n--------\nUnidentified\n--------\nFoil Unique (Ruby)\n")
check(ask(FOIL)[0]["f"].get("rarity") == {"option": "uniquefoil"} and ask(FOIL.replace("Foil Unique (Ruby)\r\n", ""))[0]["f"].get("rarity") == {"option": "unique"},
      f"an unidentified foil unique ({ask(FOIL)[0]['f']})")
# things listed once per area or build: the plain name finds the cheapest of any (layouts from Awakened PoE Trade)
ORB = item("Stackable Currency", "Currency", "Scrying Orb", body="Stack Size: 1/1\n--------\nMap Area: Strand\n--------\nRight click on this item then left click a Map on your Atlas.\n")
check(ask(ORB)[0]["type"] == {"option": "10021", "discriminator": "scrying_orb"} and not T.price_note(T.parse_item(ORB)), f"a Scrying Orb of its own area ({ask(ORB)[0]['type']})")
odd = T.parse_item(ORB.replace("Strand", "Nowhere"))
q, _u, sk = T.build_query(odd, IX, names=NAMES)
check(q["query"]["type"] == "Scrying Orb" and sk == ["Map Area: Nowhere"], f"an area the site doesn't know is named ({q['query']['type']}, {sk})")
WARRANT = item("Map Fragments", "Normal", "Mercenary Warrant", body="Mercenary Level: 83\nBuild: Warpriest\n--------\nSmite of Divine Judgement\nSupported by Level 20 Multistrike\n")
r, _u, sk = ask(WARRANT)
check(r["type"] == {"option": "AurasMinionsTemplarSmite", "discriminator": "mercenary_warrant"}, f"a warrant's own build ({r['type']})")
check("build" in T.price_note(T.parse_item(WARRANT)), f"... and that its gems aren't compared ({T.price_note(T.parse_item(WARRANT))!r})")
# Memory Strands make a white base worth more; on a finished item they are only named
WHITE = item("Rings", "Normal", "Vermillion Ring", body="Memory Strands: 90\n--------\nItem Level: 86\n--------\n{ Implicit Modifier \u2014 Life }\n6(5-7)% increased maximum Life\n")
check(ask(WHITE)[0]["f"].get("memory_level") == {"min": 81}, f"Memory Strands on a base ({ask(WHITE)[0]['f']})")
RARE_MS = item("Rings", "Rare", "Doom Loop", "Vermillion Ring", body="Memory Strands: 90\n--------\nItem Level: 86\n--------\n{ Prefix Modifier \"Virile\" (Tier: 1) }\n+78(70-79) to maximum Life\n")
r, _u, sk = ask(RARE_MS)
check("memory_level" not in r["f"] and sk == ["Memory Strands 90"], f"... and on a rare ({r['f']}, {sk})")
# help text can go over several lines, and only the first starts with a bracket
HELP = item("Gloves", "Rare", "Doom Paw", "Carnal Mitts", body="""
Item Level: 84
--------
{ Prefix Modifier "X" (Tier: 1) }
+78(70-79) to maximum Life
(Life is what keeps you standing
It is lost to damage and comes back with Flasks)
{ Suffix Modifier "of Y" (Tier: 1) }
+53(51-55) to Dexterity
""")
_r, u, sk = ask(HELP)
check(not sk and len(u) == 2, f"help text over two lines is no modifier ({u}, {sk})")
# a timeless jewel copied with Ctrl+C asks for the same as with Ctrl+Alt+C
JEWEL = item("Jewels", "Unique", "Brutal Restraint", "Timeless Jewel", body="""
Limited to: 1 Historic
Radius: Large
--------
Item Level: 84
--------
Denoted service of 2820 dekhara in the akhara of Balbala
Passives in radius are Conquered by the Maraketh
Historic
""")
r, u, sk = ask(JEWEL)
check(r["stats"] == {"explicit.pseudo_timeless_jewel_balbala": {"min": 2820, "max": 2820}} and not sk, f"timeless jewel, plain copy ({r['stats']}, {u}, {sk})")

# "Monster Level: 83" stands alone on a normal map; on this one it is a modifier among others (real, 2023)
MEMORY = item("Maps", "Unique", "Altered Distant Memory", "Synthesised Map", body="""
Map Tier: 11
--------
Item Level: 83
--------
100% increased Experience gain
Map has 4 additional random Modifiers
Monster Level: 80
""")
check([l for l, _k in T.parse_item(MEMORY)["mods"]] == ["100% increased Experience gain", "Map has 4 additional random Modifiers", "Monster Level: 80"],
      f"a modifier called Monster Level ({T.parse_item(MEMORY)['mods']})")
# Intangibility (on a real quiver, 2026-08-30) is a property the site can filter by. It isn't asked for, so it is named, in both kinds of copy
QUIVER = item("Quivers", "Rare", "Honour Flight", "Primal Arrow Quiver", body="""
Intangibility: 10%
--------
Item Level: 87
--------
{ Prefix Modifier "Fecund" (Tier: 1) }
+134(130-144) to maximum Life
""")
check(ask(QUIVER)[2] == ["Intangibility 10%"] == ask(QUIVER.replace('{ Prefix Modifier "Fecund" (Tier: 1) }\r\n', "").replace("(130-144)", ""))[2], f"Intangibility ({ask(QUIVER)[2]})")
# the note under a price says what wasn't compared, and only that: it is what puts the "?" behind a price
def note(text):
    return T.price_note(T.parse_item(text))
UNI = item("Jewels", "Unique", "X", "Crimson Jewel", body="Item Level: 84\n--------\n{ Unique Modifier }\n%s\n")
check("good roll" in note(UNI % "+58(0-60) to maximum Life") and "good roll" in note(UNI % "+1.5(1-2)% to Critical Strike Chance"), "rolls of a unique")
check("good roll" in note(UNI % "15(20)% increased Movement Speed"), "a number that is another one today")
check(not note(UNI % "Allocates Berserker if you have the matching modifier on Forbidden Flesh"), "a unique without rolls has nothing left out")
check("good roll" in note(UNI.replace("{ Unique Modifier }\r\n", "") % "+58 to maximum Life"), "Ctrl+C doesn't show which numbers are rolls")
check(not note(JEWEL) and not note(JEWEL.replace("2820", "2820(500-8000)").replace("Denoted", "{ Unique Modifier }\nDenoted")), "a timeless jewel's number is asked for")
check(not note(UNI.replace("X\r\n", "Voices\r\n") % "Adds 3(1-7) Small Passive Skills which grant nothing"), "so is that of Voices")
check(note(T16) and not note(item("Maps", "Normal", "Map (Tier 16)", body="Item Level: 83\n--------\nMonster Level: 83\n")), "a white map is compared whole")

if fails:
    print("\n".join("FAIL: " + m for m in fails))
    raise SystemExit(1)
print("ALL PASSED")
