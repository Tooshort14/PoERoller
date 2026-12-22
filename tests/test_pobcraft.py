# Build crafter engine (poe1_pobcraft): reading a PoB build, matching each rare's mods to the planner's pool and its
# tiers. Expected tiers are worked out by hand from the 3.30.0.6 game data (RePoE mods.json). Run:
#   python tests/test_pobcraft.py
import sys, types, os
from unittest import mock
class W(mock.MagicMock):
    def __init__(self,*a,**k): super().__init__()
    def _get_child_mock(self, **kw): return mock.MagicMock(**kw)
class Var:
    def __init__(self, master=None, value=None, **k): self.v=value if value is not None else ""
    def get(self): return self.v
    def set(self,x): self.v=x
    def trace_add(self,*a): pass
tk=types.ModuleType("tkinter"); ttk=types.ModuleType("tkinter.ttk"); mb=types.ModuleType("tkinter.messagebox")
for n in ("Frame","Label","Canvas","Text","Toplevel","Listbox","Button","Tk","Entry","Scrollbar","Menu","PhotoImage","Widget","Misc"): setattr(tk,n,W)
for n in ("BooleanVar","IntVar","DoubleVar","StringVar"): setattr(tk,n,Var)
for n in ("Style","Frame","Label","Button","Entry","Spinbox","Combobox","Checkbutton","Radiobutton","Notebook","Scrollbar","Progressbar","Treeview","Separator","Scale"): setattr(ttk,n,W)
tk.TclError=type("TclError",(Exception,),{})
for n in ("showinfo","showerror","askyesno","showwarning","askokcancel"): setattr(mb,n,lambda *a,**k:None)
tk.ttk=ttk; tk.messagebox=mb
for n,mod in (("tkinter",tk),("tkinter.ttk",ttk),("tkinter.messagebox",mb)): sys.modules[n]=mod
for n in ("filedialog","simpledialog","font","colorchooser"):
    sys.modules["tkinter."+n]=types.ModuleType("tkinter."+n); setattr(tk,n,sys.modules["tkinter."+n])
sys.modules["tkinter.font"].Font=W
pg=types.ModuleType("pyautogui"); pg.click=lambda *a,**k:None; pg.FAILSAFE=True; pg.PAUSE=0
pc=types.ModuleType("pyperclip"); pc.copy=lambda t:None; pc.paste=lambda:""
pn=types.ModuleType("pynput"); kb=types.ModuleType("pynput.keyboard"); kb.Listener=W; pn.keyboard=kb
sys.modules.update({"pyautogui":pg,"pyperclip":pc,"pynput":pn,"pynput.keyboard":kb})
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import chaos_map_ui as m
import poe1_build as PB
import poe1_pobcraft as PC

ok = True
def check(name, got, want):
    global ok
    good = got == want
    ok &= good
    print(("PASS " if good else "FAIL ") + name, repr(got), "" if good else f"expected {want!r}")

RING = """Rarity: RARE
Vortex Loop
Two-Stone Ring
Unique ID: 1a2b
Shaper Item
Item Level: 84
LevelReq: 64
Implicits: 1
{tags:resistance}+(12-16)% to Fire and Cold Resistances
{tags:life}+87 to maximum Life
+40 to Strength
{range:0.5}+(42-45)% to Lightning Resistance
+16% to all Elemental Resistances
{crafted}+(26-30)% to Cold Resistance"""

BODY = """Rarity: RARE
Carrion Shell
Glorious Plate
Item Level: 86
Quality: 20
Implicits: 0
+215 to maximum Life
+120 to Armour
40% increased Armour
16% increased Stun and Block Recovery
{fractured}+30% to Fire Resistance
Corrupted"""

UNIQUE = """Rarity: UNIQUE
Kaom's Heart
Glorious Plate
Implicits: 0
+500 to maximum Life"""

MAGIC = """Rarity: MAGIC
Virile Coral Ring of the Whelpling
Item Level: 70
Implicits: 1
+25 to maximum Life
+105 to maximum Life
+5 to Dexterity"""

TOO_MANY = """Rarity: RARE
Doom Knuckle
Two-Stone Ring
Item Level: 84
Implicits: 0
+87 to maximum Life
+60 to maximum Mana
Adds 7 to 14 Physical Damage to Attacks
Adds 10 to 20 Fire Damage to Attacks
+40 to Strength"""

VARIANT = """Rarity: RARE
Test Band
Coral Ring
Selected Variant: 2
Implicits: 0
{variant:1}+40 to Strength
{variant:2}+40 to Dexterity
+87 to maximum Life"""

XML = """<PathOfBuilding>
<Build level="92" className="Marauder" ascendClassName="Juggernaut"/>
<Tree activeSpec="2">
 <Spec title="Leveling"><Sockets><Socket nodeId="1" itemId="0"/></Sockets></Spec>
 <Spec title="Early maps {2}"><Sockets><Socket nodeId="7" itemId="5"/></Sockets></Spec>
</Tree>
<Items activeItemSet="2">
 <Item id="1">%s</Item><Item id="2">%s</Item><Item id="3">%s</Item><Item id="4">%s</Item>
 <Item id="5">Rarity: RARE
Grim Eye
Crimson Jewel
Implicits: 0
7%% increased maximum Life</Item>
 <ItemSet id="1" title="Leveling"><Slot name="Ring 1" itemId="4"/><Slot name="Body Armour" itemId="3"/></ItemSet>
 <ItemSet id="2" title="Early maps {2}"><Slot name="Body Armour" itemId="2"/><Slot name="Ring 1" itemId="1"/><Slot name="Flask 1" itemId="3"/></ItemSet>
</Items>
</PathOfBuilding>""" % (RING, BODY, UNIQUE, MAGIC)

pools = m.horti_data()
index = PC.base_index(pools)

# --- reading the build
b = PC.PobBuild(PB.encode(XML))
check("class is the ascendancy", b.cls, "Juggernaut")
check("level", b.level, 92)
check("one stage per item set, loadout tag dropped", [s.title for s in b.stages], ["Leveling", "Early maps"])
check("the active set is picked", b.stages[b.active].title, "Early maps")
check("slot order, flasks left out, tree jewel added", [it.slot for it in b.stages[1].items],
      ["Body Armour", "Ring 1", "Jewel"])
check("Leveling stage gets no jewels (its tree socket is empty)", [it.slot for it in b.stages[0].items],
      ["Body Armour", "Ring 1"])

ring = b.stages[1].items[1]
check("ring name and base", (ring.name, ring.base, ring.ilvl), ("Vortex Loop", "Two-Stone Ring", 84))
check("influence read", ring.influences, {1})
check("implicit kept apart", ring.implicits, [("+14% to Fire and Cold Resistances", set())])
check("crafted line flagged", ring.crafted, [("+28% to Cold Resistance", {"crafted"})])
check("{range:0.5} picks the middle", ring.mods[2][0], "+44% to Lightning Resistance")
body = b.stages[1].items[0]
check("corrupted and fractured read", (body.corrupted, body.mods[4]), (True, ("+30% to Fire Resistance", {"fractured"})))
v = PC.PobItem("Ring 1", VARIANT)
check("other variant's line left out", [t for t, _f in v.mods], ["+40 to Dexterity", "+87 to maximum Life"])

# --- bases
check("rare base", PC.find_base(ring, index)[2], "Two-Stone Ring")
check("magic base found inside its name", PC.find_base(PC.PobItem("Ring 1", MAGIC), index)[2], "Coral Ring")
check("unknown base", PC.find_base(PC.PobItem("Weapon 1", "Rarity: RARE\nX\nNot A Base\nImplicits: 0"), index), None)

# --- tiers. Rings 3.30.0.6: life (100-114) T1, (85-99) T2; Strength (51-55), (43-50), (38-42) T3;
# Lightning (46-48), (42-45) T2; all res (15-16) T1. The crafted cold res isn't matched.
def tiers_of(item):
    ci, vi, _b = PC.find_base(item, index)
    ms, left = PC.match_item(item, PC.families(pools, ci, vi, item.influences))
    return sorted((mt.key, mt.tier, mt.above) for mt in ms), left
got, left = tiers_of(ring)
check("ring tiers", got, [("AllResistances|S|0", 1, False), ("IncreasedLife|P|0", 2, False),
                          ("LightningResistance|S|0", 2, False), ("Strength|S|0", 3, False)])
check("ring: every rolled line explained", left, [])

# Glorious Plate (str_armour): +215 life = life T1 (175-189) + the armour/life hybrid's life (34-38, T1 with +120
# armour in 97-144); 40% armour + 16% stun recovery = the armour/stun hybrid T1 (39-42 / 16-17). Fire res is a suffix.
got, left = tiers_of(body)
keys = {k: t for k, t, _a in got}
check("body: summed life split into life + hybrid", (keys.get("IncreasedLife|P|0"), keys.get("BaseLocalDefencesAndLife#1|P|0")), (1, 1))
check("body: armour/stun hybrid", keys.get("DefencesPercentAndStunRecovery#6|P|0"), 1)
check("body: fractured fire res matched", "FireResistance|S|0" in keys, True)
check("body: nothing left over", left, [])
check("body: three prefixes", sum(1 for k in keys if "|P|" in k), 3)

# --- item level from tier floors: the build's tiers, then a floor of T1 on the ring's life (item level 44)
ci, vi, _b = PC.find_base(ring, index)
ms, _l = PC.match_item(ring, PC.families(pools, ci, vi, ring.influences))
lvl, why = PC.auto_ilvl(ms, {})
check("item level for the build's own tiers", (lvl, why.key if why else None), (72, "LightningResistance|S|0"))
# floors: Lightning T4 (30-35, level 49), Strength T4 (33-37, level 55), all res T2 (12-14, level 48); life stays T2 (36)
lvl, why = PC.auto_ilvl(ms, {"LightningResistance|S|0": 4, "Strength|S|0": 4, "AllResistances|S|0": 2})
check("lower floors need a lower item level", (lvl, why.key if why else None), (55, "Strength|S|0"))
check("never under the base's own level", PC.auto_ilvl([], {}, 60), (60, None))
check("floor labels", (PC.floor_label(1), PC.floor_label(3)), ("T1 only", "T3 or better"))

# --- warnings
w = PC.warnings(body, *PC.match_item(body, PC.families(pools, *PC.find_base(body, index)[:2])))
check("corrupted warned", any(x.startswith("It's corrupted") for x in w), True)
tm = PC.PobItem("Ring 1", TOO_MANY)
ci, vi, _b = PC.find_base(tm, index)
ms, left = PC.match_item(tm, PC.families(pools, ci, vi))
w = PC.warnings(tm, ms, left)
check("four prefixes can't all be matched to one rare", sum(1 for mt in ms if mt.side == "prefix") <= 3, True)
check("the line no rare can hold is reported", len(left) >= 1 and any("didn't match" in x for x in w), True)

# --- planner terms: the shortest run of words that finds only the wanted entry
labels = ["+(100-114) to maximum Life", "(5-8)% increased maximum Life", "(15-26)% increased Armour",
          "(15-26)% increased Armour and Evasion", "+(46-48)% to Fire Resistance"]
import re
def hits(term):
    rx = re.compile(term, re.I)
    return {i for i, lab in enumerate(labels) if rx.search(lab)}
check("term: flat life", PC.pick_term(labels[0], {0}, hits), "to maximum")
check("term: armour needs the end of the line", PC.pick_term(labels[2], {2}, hits), "armour$")
check("term: fire res", PC.pick_term(labels[4], {4}, hits), "fire")
check("term: none when nothing is unique", PC.pick_term("Armour", {7}, hits), None)

# --- a later stage wanting the same item
b2 = PC.PobBuild(PB.encode(XML.replace('<ItemSet id="1" title="Leveling"><Slot name="Ring 1" itemId="4"/>',
                                        '<ItemSet id="1" title="Leveling"><Slot name="Ring 1" itemId="1"/>')))
check("later stage note", PC.later_stage_note(b2, "Leveling", b2.stages[0].items[1]),
      "Early maps wants the same base and mods: one craft can cover both.")
check("data version noted", PC.DATA_VERSION, "3.30.0.6")

# --- the item box. Ring life: T1 (100-114) item level 44, T2 (85-99) item level 36
life = next(f for f in PC.families(pools, *PC.find_base(ring, index)[:2]) if f.key == "IncreasedLife|P|0")
check("box: T2 or better, lowest roll", PC.tier_lines(life, 2, 84, "low"), ["+85 to maximum Life"])
check("box: T2 or better, best roll", PC.tier_lines(life, 2, 84, "best"), ["+114 to maximum Life"])
check("box: T2 or better, range", PC.tier_lines(life, 2, 84, "range"), ["+(85-114) to maximum Life"])
check("box: below the floor's item level shows the floor tier", PC.tier_lines(life, 1, 40, "low"), ["+100 to maximum Life"])
check("box: hybrid lines", PC.tier_lines(next(f for f in PC.families(pools, *PC.find_base(body, index)[:2])
                                               if f.key == "BaseLocalDefencesAndLife#1|P|0"), 1, 86, "low"),
      ["+97 to Armour", "+34 to maximum Life"])
check("base defences read", PC.base_defences("EV 353-388 \u00b7 ES 103-113"), {"EV": (353.0, 388.0), "ES": (103.0, 113.0)})
# Glorious Plate AR 776-892 with +120 armour and 40% increased at 20% quality: (776+120) x 1.6 = 1434, (892+120) x 1.6 = 1619
check("defences: flat, increased and quality", PC.defences({"AR": (776.0, 892.0)}, ["+120 to Armour", "40% increased Armour"]),
      {"AR": (1434, 1619, True)})
check("defences: hybrid increased, no quality", PC.defences({"EV": (353.0, 388.0), "ES": (103.0, 113.0)},
                                                           ["50% increased Evasion and Energy Shield"], 0),
      {"EV": (530, 582, True), "ES": (155, 170, True)})
check("defence lines", PC.defence_lines({"AR": (776.0, 892.0)}, [], 0), ["Armour: 776-892"])
check("terms read well: no stop word at the edge when a run without one works",
      PC.pick_term("+(46-48)% to Lightning Resistance", {0}, lambda t: {0} if "lightning" in t else {0, 1}), "lightning")
labels2 = ["+(46-48)% to Lightning Resistance", "Adds (1-2) to (30-35) Lightning Damage to Attacks",
           "+(46-48)% to Fire Resistance"]
def hits2(term):
    rx = re.compile(term, re.I)
    return {i for i, lab in enumerate(labels2) if rx.search(lab)}
check("terms: 'lightning resistance' before 'to lightning'", PC.pick_term(labels2[0], {0}, hits2), "lightning resistance")
body_ms = PC.match_item(body, PC.families(pools, *PC.find_base(body, index)[:2]))[0]
life_m = next(mt for mt in body_ms if mt.key == "IncreasedLife|P|0")
check("a summed line is marked shared", life_m.shared, {"+215 to maximum Life"})
check("short mod names", PC.short_name(life_m.fam), "maximum Life")
# --- another code added as more stages (guides that export one stage per code)
b3 = PC.PobBuild(PB.encode(XML))
one = PC.PobBuild(PB.encode(XML.replace('<ItemSet id="1" title="Leveling">', '<ItemSet id="9" title="Gone">')
                             .replace('<ItemSet id="2" title="Early maps {2}">', '<ItemSet id="8" title="Gone2">')))
check("a two-set code keeps its titles after the given one", b3.add(one, "Bossing"), ["Bossing \u00b7 Gone", "Bossing \u00b7 Gone2"])
single = PC.PobBuild(PB.encode(XML.replace('<ItemSet id="1" title="Leveling"><Slot name="Ring 1" itemId="4"/><Slot name="Body Armour" itemId="3"/></ItemSet>', '')))
check("a one-set code takes the title", b3.add(single, "Late maps"), ["Late maps"])
check("a used title gets a number", b3.add(single, "Late maps"), ["Late maps (2)"])
check("all stages listed", len(b3.stages), 6)
print("ALL PASSED" if ok else "FAILURES")
sys.exit(0 if ok else 1)
