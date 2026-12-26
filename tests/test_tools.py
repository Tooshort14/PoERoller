import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import poe1_tools as S

def check(c, m):
    if not c:
        raise SystemExit("FAIL: " + m)

cen = S.grid_centers((100, 200), (210, 310), 12, 12)
check(cen[(0, 0)] == (100, 200) and cen[(11, 11)] == (210, 310) and cen[(0, 1)] == (110, 200), f"centers {cen[(0,1)]}")
texts = {(0, 0): "A", (0, 1): "A", (1, 0): "A", (1, 1): "A", (0, 2): "B", (3, 3): "A", (5, 5): ""}
g = S.group_items(texts)
check(len(g) == 3 and g[0]["cells"] == [(0, 0), (0, 1), (1, 0), (1, 1)] and g[1]["text"] == "B", f"groups {g}")
# empty detection on a synthetic picture: flat dark background, one bright noisy cell
from PIL import Image, ImageDraw
img = Image.new("RGB", (200, 200), (12, 12, 14))
d = ImageDraw.Draw(img)
for k in range(0, 14, 2):
    d.line((43 + k, 43, 57, 57 - k), fill=(200, 160, 90))
cells = S.grid_centers((10, 10), (190, 190), 10, 10)
got = S.filled_cells(img, cells, (0, 0), S.cell_size((10, 10), (190, 190), 10, 10))
check(got == {(2, 2)}, f"filled {got}")
def it(cls, ilvl, idx, unid=False):
    return {"rarity": "Rare", "cls": cls, "ilvl": ilvl, "idx": idx, "unidentified": unid}
items = [it("Helmets", 70, 1), it("Body Armours", 80, 2), it("Gloves", 80, 3), it("Boots", 80, 4), it("Belts", 80, 5),
         it("Amulets", 80, 6), it("Rings", 80, 7), it("Rings", 80, 8), it("Two Hand Swords", 80, 9),
         it("Helmets", 80, 10), it("Body Armours", 76, 11), it("Gloves", 76, 12), it("Boots", 76, 13), it("Belts", 76, 14),
         it("Amulets", 76, 15), it("Rings", 76, 16), it("Rings", 76, 17), it("Wands", 76, 18), it("Wands", 77, 19),
         it("Helmets", 50, 20)]
r = S.recipe_sets(items)
check(len(r["regal"]) == 1 and 1 not in r["regal"][0] and 20 not in r["regal"][0], f"regal {r}")
check(len(r["chaos"]) == 1 and 1 in r["chaos"][0], f"chaos {r}")
check(S.advice(1) == "vendor" and S.advice(5) == "sell" and S.advice(None) == "?" and S.advice(500, keep_above=100) == "keep", "advice")
check(S.ninja_name({"rarity": "Currency", "base": "Divine Orb"}) == "Divine Orb", "ninja name")
check(S.ninja_name({"rarity": "Normal", "cls": "Map Fragments", "base": "Ultimatum Thread"}) == "Ultimatum Thread", "a Thread")
check(S.ninja_name({"rarity": "Normal", "cls": "Vault Keys", "base": "Voidborn Reliquary Key"}) == "Voidborn Reliquary Key", "a key: 2,105 chaos, and no price was shown")
cur = "Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n"
g2 = S.group_items({(0, 0): cur, (0, 1): cur, (1, 0): "Item Class: Body Armours\nX", (2, 0): "Item Class: Body Armours\nX"})
check(len(g2) == 3, f"currency stacks stay apart {g2}")
# dark items (live 2026-12-22): the game tints a filled cell blue, or red when you can't wear it, so a corner without
# any of the picture isn't empty. Greater Infected Leg was found in two of its four cells and listed twice
d.rectangle((60, 100, 79, 119), fill=(7, 6, 30))
d.rectangle((120, 100, 139, 119), fill=(34, 8, 8))
got = S.filled_cells(img, cells, (0, 0), S.cell_size((10, 10), (190, 190), 10, 10))
check(got == {(2, 2), (5, 3), (5, 6)}, f"tinted cells are filled {got}")
# identical items side by side are told apart by their size (live 2026-12-22: 12 Enshrouded Gloves counted as 10)
def cells_(w, h, r=0, c=0):
    return {(r + i, c + j) for i in range(h) for j in range(w)}
ENSH = "Item Class: Enshrouded Items\nEnshrouded Gloves\n--------\nOriginal Unique: Null and Void\n"
for text, w, h, n in ((ENSH, 4, 2, 2), (ENSH, 4, 4, 4), (ENSH.replace("Gloves\n", "Body Armour\n"), 2, 6, 2), ("Item Class: Belts\nX", 2, 2, 2),
                      ("Item Class: Body Armours\nX", 2, 3, 1), ("Item Class: Utility Flasks\nX", 3, 2, 3), ("Item Class: Tinctures\nX", 1, 2, 1),
                      ("Item Class: Viscera\nX", 2, 2, 1), ("Item Class: Two Hand Axes\nX", 2, 4, 1), ("Item Class: Two Hand Axes\nX", 4, 4, 2)):
    g3 = S.group_items(dict.fromkeys(cells_(w, h), text))
    check(len(g3) == n and sum(len(i["cells"]) for i in g3) == w * h, f"{w} x {h} cells of {text[:40]!r}: {n} item(s), not {len(g3)}")
check([i["cells"] for i in S.group_items(dict.fromkeys(cells_(4, 2), ENSH))] == [[(0, 0), (0, 1), (1, 0), (1, 1)], [(0, 2), (0, 3), (1, 2), (1, 3)]],
      "each item keeps its own cells")
# an unidentified unique has no name yet
check(S.item_label({"rarity": "Unique", "name": "Golden Plate", "base": "Golden Plate"}) == "Golden Plate", "the base isn't said twice")
# sizes from the 3.30 game data (RePoE base_items.json). One stack of 10 Prime Resonators was listed as 4 items, 240 chaos
def cur_(cls, name):
    return f"Item Class: {cls}\r\nRarity: Currency\r\n{name}\r\n--------\r\nStack Size: 10/10\r\n"
RESO = "Delve Stackable Socketable Currency"
for text, w, h, n in ((cur_(RESO, "Prime Chaotic Resonator"), 2, 2, 1), (cur_(RESO, "Powerful Chaotic Resonator"), 4, 2, 2), (cur_(RESO, "Potent Chaotic Resonator"), 1, 2, 1),
                      (cur_(RESO, "Potent Chaotic Resonator"), 2, 2, 2), (cur_(RESO, "Primitive Chaotic Resonator"), 2, 1, 2), (cur_("Wombgifts", "Provisioning Wombgift"), 2, 4, 8),
                      (ENSH.replace("Gloves\n", "Shield\n"), 2, 8, 4), (ENSH.replace("Gloves\n", "Quiver\n"), 2, 6, 2), (cur_("Map Fragments", "Divine Vessel"), 1, 2, 1), (cur_("Stackable Currency", "Divine Vessel"), 1, 2, 2),
                      (cur_("Map Fragments", "Sacrifice at Dusk"), 1, 2, 2), ("Item Class: Corpses\nX", 3, 2, 1), ("Item Class: Heist Targets\nX", 2, 2, 1),
                      (cur_("Stackable Currency", "Grand Sun Artifact"), 1, 2, 1), (cur_("Stackable Currency", "Chaos Orb"), 2, 2, 4), ("Item Class: Two Hand Maces\nX", 4, 4, 2)):
    g3 = S.group_items(dict.fromkeys(cells_(w, h), text))
    check(len(g3) == n, f"{w} x {h} cells of {text.splitlines()[2 if 'Rarity' in text else 1]!r}: {n} item(s), not {len(g3)}")
# a cell that didn't answer the copy doesn't split an item in two
GLOVES = "Item Class: Gloves\nX"
for gone in ((0, 0), (0, 1), (1, 0), (1, 1)):
    check(len(S.group_items(dict.fromkeys(cells_(2, 2) - {gone}, GLOVES))) == 1, f"gloves without an answer from cell {gone}")
    check(len(S.group_items(dict.fromkeys(cells_(4, 2) - {gone}, GLOVES))) == 2, f"two pairs of gloves without cell {gone}")
check(len(S.group_items({**dict.fromkeys(cells_(2, 2, 1, 0), GLOVES), **dict.fromkeys(cells_(2, 2, 0, 2), GLOVES)})) == 2, "two pairs of gloves one step apart")
full = S.group_items(dict.fromkeys(cells_(12, 12), GLOVES))
check(len(full) == 36 and all(len(i["cells"]) == 4 for i in full), f"a tab full of the same gloves ({len(full)})")
for gone in ((1, 0), (2, 0)):                              # one cell wide: the rest hangs apart
    check(len(S.group_items(dict.fromkeys(cells_(1, 4) - {gone}, "Item Class: Thrusting One Hand Swords\nX"))) == 1, f"a sword without cell {gone}")
check(len(S.group_items(dict.fromkeys(cells_(1, 3) - {(1, 0)}, "Item Class: Wands\nX"))) == 1, "a wand without its middle cell")
check(len(S.group_items({(0, 0): "Item Class: Wands\nX", (1, 0): "Item Class: Rings\nY", (2, 0): "Item Class: Wands\nX"})) == 3, "another item in between keeps them apart")
# shields come in three sizes, by their kind
for base, w, h, n in (("Enameled Buckler", 2, 4, 2), ("Alloyed Spiked Shield", 2, 4, 2), ("Mosaic Kite Shield", 2, 6, 2), ("Cardinal Round Shield", 2, 6, 2), ("Colossal Tower Shield", 2, 4, 1)):
    check(len(S.group_items(dict.fromkeys(cells_(w, h), f"Item Class: Shields\r\nRarity: Normal\r\n{base}\r\n--------\r\nX"))) == n, f"{base}: {n} in {w} x {h} cells")
# the stash sweep: names, keepers and the search for them
import re
ADV = ("Item Class: Rings\r\nRarity: Rare\r\nDoom Loop\r\nCoral Ring\r\n--------\r\nItem Level: 84\r\n--------\r\n{ Prefix Modifier \"Virile\" (Tier: 2) \u2014 Life }\r\n"
       "+72(70-79) to maximum Life\r\n{ Suffix Modifier \"of the Magma\" (Tier: 1) \u2014 Elemental, Fire, Resistance }\r\n+46(46-48)% to Fire Resistance\r\n")
MAGIC = "Item Class: Rings\nRarity: Magic\nVirile Coral Ring of the Magma\n--------\nItem Level: 84\n--------\n+72 to maximum Life\n"
CASH = "Item Class: Stackable Currency\nRarity: Currency\nDivine Orb\n--------\nStack Size: 3/20\n--------\nx\n"
got = [S.search_name(x) for x in (ADV, MAGIC, CASH, "", "Rarity: Rare")]
check(got == ["Doom Loop", "Virile Coral Ring of the Magma", "Divine Orb", "", ""], f"names {got}")
check([S.top_tiers(ADV), S.top_tiers(ADV, 2), S.top_tiers(MAGIC)] == [1, 2, 0], "how many top tiers")
# the game writes "Tier: 1" on a modifier that has one tier only as well: every one of a map, nearly every one of a jewel (seen on the owner's items, 25 Dec 2026).
# rungs: how many tiers each modifier has, in the item's order (None = not known). One that can't be worse is no reason to keep an item
check([S.top_tiers(ADV, 1, [13, 8]), S.top_tiers(ADV, 1, [13, 1]), S.top_tiers(ADV, 2, [2, 8]), S.top_tiers(ADV, 2, [None, None]), S.top_tiers(ADV, 2, [0, 0]), S.top_tiers(ADV, 2, [])]
      == [1, 0, 1, 2, 0, 2], "a tier counts when there are lower ones")
check(S.sweep_row(ADV, None, 5, 1, 1, None, [13, 8])["why"] == "1 x tier 1" and not S.sweep_row(ADV, None, 5, 1, 1, None, [13, 1])["keep"], "... in the sweep too")
row = S.sweep_row(CASH, 600.0, 5)
check(row["keep"] and row["why"] == "worth about 600 chaos" and row["label"] == "Divine Orb x3", f"{row}")
check(not S.sweep_row(CASH, 600.0, 0)["keep"] and not S.sweep_row(CASH, None, 5)["keep"] and not S.sweep_row(CASH, 4.0, 5)["keep"], "only what is known to be worth it")
check(S.sweep_row(ADV, None, 5, 2, 2)["why"] == "2 x tier 1 or 2" and not S.sweep_row(ADV, None, 5, 2, 1)["keep"] and S.sweep_row(ADV, None, 5, 1)["why"] == "1 x tier 1", "rares by their tiers")
check(S.sweep_row(ADV, None, 0, 0, 1, lambda t: "Fire" in t)["why"] == "matches your search" and not S.sweep_row(ADV, None)["keep"], "the player's own search")
rows = [{"keep": True, "name": "Doom Loop", "price": 5}, {"keep": False, "name": "Gale Grip", "price": 500}, {"keep": True, "name": "Divine Orb", "price": 200}, {"keep": True, "name": "Divine Orb", "price": 200}]
check(S.keeper_searches(rows) == [('"divine orb|doom loop"', 3)], f"one search {S.keeper_searches(rows)}")
many = [{"keep": True, "name": f"Name (number) {i:03}", "price": i} for i in range(40)]
parts = S.keeper_searches(many)
check(len(parts) > 2 and all(len(t) <= 250 for t, _n in parts) and sum(n for _t, n in parts) == 40, f"more than fit in one: {parts[:1]}")
check(all(any(re.search(t.strip('"'), r["name"].lower()) for t, _n in parts) for r in many) and S.keeper_searches([]) == [], "every keeper lights up, brackets in names too")
# share codes: a plan, a map search or a craft as one line of text
plan = {"cls": "Rings", "base": "Opal Ring", "ilvl": 84, "regex": '"to maximum life" "4.% to fire res"', "need": 0, "floors": {"to maximum life": 2}, "infl": []}
code = S.make_code("plan", plan)
check(code.startswith("P1R1-P-") and code.endswith("~") and len(code) < 300 and "\n" not in code, code)
check(S.read_code(code, "plan") == plan, "there and back")
check(S.read_code(f"try this:\n> {code[:40]}\n{code[40:]} good luck", "plan") == plan, "text around it and line breaks don't matter")
check(S.read_code(S.make_code("map", {"regex": "\u00e4\u2014"}), "map") == {"regex": "\u00e4\u2014"}, "any letters")


def refused(text, kind="plan"):
    try:
        S.read_code(text, kind)
    except ValueError as e:
        return str(e)
    return ""


check("no share code" in refused("hello") and "no share code" in refused("") and "no share code" in refused(None), refused("hello"))
check("cut off" in refused(code[:30] + "~") and "cut off" in refused(code[:-9]), refused(code[:-9]))
check("PoE2" in refused("P2R1-G-eNqrVkrOKVayUlAqTi1RslKoBQAp6QTG~"), refused("P2R1-G-eNqrVg~"))
check("Map chaos" in refused(S.make_code("map", {"regex": "x"})), "a code for another page says which one")
check("newer" in refused("P1R1-Z-eNqrVkrOKVayUlAqTi1RslKoBQAp6QTG~"), refused("P1R1-Z-eNqrVg~"))
import base64, json, zlib
bomb = "P1R1-P-" + base64.urlsafe_b64encode(zlib.compress(b'{"a":"' + b"a" * 9_000_000 + b'"}')).decode().rstrip("=") + "~"
check(refused(bomb) != "" and refused("P1R1-P-" + base64.urlsafe_b64encode(zlib.compress(b"[1]")).decode().rstrip("=") + "~") != "", "one that unpacks to megabytes, or isn't a craft")
print("ALL PASSED")
