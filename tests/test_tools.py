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
check(S.ninja_name({"rarity": "Normal", "base": "Ambush Scarab of Containment"}) == "Ambush Scarab of Containment", "scarab")
cur = "Item Class: Stackable Currency\nRarity: Currency\nChaos Orb\n"
g2 = S.group_items({(0, 0): cur, (0, 1): cur, (1, 0): "Item Class: Body Armours\nX", (2, 0): "Item Class: Body Armours\nX"})
check(len(g2) == 3, f"currency stacks stay apart {g2}")
print("ALL PASSED")
