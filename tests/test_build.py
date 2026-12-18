import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import poe1_build as B
import poe1_trade as T

def check(c, m):
    if not c:
        raise SystemExit("FAIL: " + m)

XML = """<?xml version="1.0" encoding="UTF-8"?>
<PathOfBuilding>
  <Build level="95" className="Witch" ascendClassName="Necromancer"/>
  <Items activeItemSet="1">
    <Item id="1">
Rarity: RARE
Doom Visor
Hubris Circlet
Unique ID: abc
Item Level: 85
Quality: 20
Sockets: B-B-B-B
LevelReq: 69
Implicits: 0
{crafted}+40 to maximum Life
+80 to maximum Life
+30% to Fire Resistance
{fractured}+20% to Cold Resistance
    </Item>
    <Item id="2">
Rarity: RARE
Vortex Loop
Two-Stone Ring
Item Level: 84
Implicits: 1
+14% to Fire and Cold Resistances
+60 to maximum Life
    </Item>
    <ItemSet id="1">
      <Slot name="Helmet" itemId="1"/>
      <Slot name="Ring 1" itemId="2"/>
      <Slot name="Ring 2" itemId="0"/>
      <Slot name="Flask 1" itemId="2"/>
    </ItemSet>
  </Items>
</PathOfBuilding>"""
code = B.encode(XML)
b = B.load(code)
check(b["class"] == "Witch" and b["ascendancy"] == "Necromancer" and b["level"] == 95, f"build {b}")
check(set(b["items"]) == {"Helmet", "Ring 1"}, f"slots {list(b['items'])}")
h = b["items"]["Helmet"]
check(h["base"] == "Hubris Circlet" and len(h["mods"]) == 4, f"helmet {h['base']} {h['mods']}")
check(B.totals(h) == {"res_ele": 50.0, "res_chaos": 0.0, "life": 120.0}, f"totals {B.totals(h)}")
r = b["items"]["Ring 1"]
check(B.totals(r)["res_ele"] == 28 and r["mods"][0][1] == "implicit", f"ring {r['mods']}")
new = T.parse_item("Item Class: Helmets\nRarity: Rare\nX\nHubris Circlet\n--------\nItem Level: 84\n--------\n+100 to maximum Life\n+45% to Fire Resistance\n+40% to Lightning Resistance\n")
d = B.compare(new, b)
check(d == [("Helmet", {"res_ele": 35.0, "res_chaos": 0.0, "life": -20.0})], f"compare {d}")
check(B.compare_text(d) == "Against your Helmet: +35% elemental res, -20 life", B.compare_text(d))
check(B.fetch_code("  abc  ") == "abc", "plain code")
print("ALL PASSED")
