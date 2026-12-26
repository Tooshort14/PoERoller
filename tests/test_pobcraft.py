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
import re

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

# --- every number of a line counts. Ring lightning (3.30.0.6): T1 Adds (3-7) to (68-72), T4 Adds (1-4) to (40-43):
# "Adds 4 to 40" is T4 even though its first number fits T1
def one(base, lines, slot="Ring 1"):
    it = PC.PobItem(slot, "Rarity: RARE\nX\n%s\nItem Level: 86\nImplicits: 0\n%s" % (base, "\n".join(lines)))
    ms, left = PC.match_item(it, PC.families(pools, *PC.find_base(it, index)[:2]))
    return {mt.key: (mt.tier, mt.above) for mt in ms}, left
check("two-number line: tier from both numbers", one("Two-Stone Ring", ["Adds 4 to 40 Lightning Damage to Attacks"])[0],
      {"LightningDamage|P|0": (4, False)})
check("two-number line: over the best tier's top", one("Two-Stone Ring", ["Adds 7 to 75 Lightning Damage to Attacks"])[0],
      {"LightningDamage|P|0": (1, True)})
# Glorious Plate: the armour/life hybrid T1 +(97-144) Armour / +(34-38) Life, T2 +(49-96) / +(29-33). A hybrid's own
# lines that point at different tiers give the worse one, whatever order the lines are read in
check("hybrid: the worse tier of its own lines", one("Glorious Plate", ["+120 to Armour", "+30 to maximum Life"], "Body Armour")[0],
      {"BaseLocalDefencesAndLife#1|P|0": (2, False)})
# Both lines summed: flat armour T1 (401-500) + the hybrid, flat life (T1 175-189, T2 160-174) + the hybrid. +640
# armour needs the hybrid at T1 (500 + 96 is too little), so the life line is 200 - (34-38) = 162-166: flat life T2,
# nothing over the top (before, the hybrid was taken at its worst tier and life came out T1 'above')
check("summed lines: tiers worked out together", one("Glorious Plate", ["+640 to Armour", "+200 to maximum Life"], "Body Armour")[0],
      {"BaseLocalDefences#3|P|0": (1, False), "BaseLocalDefencesAndLife#1|P|0": (1, False), "IncreasedLife|P|0": (2, False)})
# +600 armour / +200 life: two single mods would both be over their top; the three-mod set fits every roll and wins
check("a set that fits every roll beats a smaller one over the top",
      one("Glorious Plate", ["+600 to Armour", "+200 to maximum Life"], "Body Armour")[0],
      {"BaseLocalDefences#3|P|0": (1, False), "BaseLocalDefencesAndLife#1|P|0": (1, False), "IncreasedLife|P|0": (2, False)})

# nearly tied summed readings are marked as a best guess: +450 armour / +200 life fits flat armour T1 + hybrid T4 +
# flat life T1 about as well as T2 + T2 + T2 (numbers review: 28.6% vs 28.0%); +640 / +200 fits one way only
def guesses(lines):
    it = PC.PobItem("Body Armour", "Rarity: RARE\nX\nGlorious Plate\nItem Level: 86\nImplicits: 0\n" + "\n".join(lines))
    return sorted((mt.key, mt.guess) for mt in PC.match_item(it, PC.families(pools, *PC.find_base(it, index)[:2]))[0])
check("a near tie is a guess", all(g for _k, g in guesses(["+450 to Armour", "+200 to maximum Life"])), True)
check("one way to read it is no guess", any(g for _k, g in guesses(["+640 to Armour", "+200 to maximum Life"])), False)
check("a guess shows a question mark", PC.tier_label(PC.Match(PC.families(pools, *PC.find_base(PC.PobItem(
    "Body Armour", "Rarity: RARE\nX\nGlorious Plate\nImplicits: 0"), index)[:2])[0], 2, [], guess=True)), "T2?")
# three mods adding into one line: the odds count every way the rolls add up (here 1 + 1 + 1 ways of 3 = 1 in 27...)
check("odds of three rolls adding up", round(PC._line_odds([(1, 3), (1, 3), (1, 3)], 3), 6), round(1 / 27, 6))
check("odds of three rolls adding up, middle", round(PC._line_odds([(1, 3), (1, 3), (1, 3)], 6), 6), round(7 / 27, 6))
check("odds of two rolls adding up (1+11, 2+10 of 9 pairs)", round(PC._line_odds([(1, 3), (10, 12)], 12), 6), round(2 / 9, 6))

# a number under every tier's lowest roll (ring life starts at +3): kept at the lowest tier and warned about
low_it = PC.PobItem("Ring 1", "Rarity: RARE\nX\nTwo-Stone Ring\nItem Level: 86\nImplicits: 0\n+1 to maximum Life")
low_ms, low_left = PC.match_item(low_it, PC.families(pools, *PC.find_base(low_it, index)[:2]))
check("under the lowest roll: flagged", [(mt.key, mt.below) for mt in low_ms], [("IncreasedLife|P|0", True)])
check("under the lowest roll: warned", any("under the lowest tier" in x for x in PC.warnings(low_it, low_ms, low_left)), True)

check("tier labels", [PC.tier_label(mt) for mt in low_ms] + [PC.tier_label(PC.Match(low_ms[0].fam, 1, [], above=True))],
      ["T%d (under)" % len(low_ms[0].fam.tiers), "T1 (above)"])

# --- an item copied in the game: Ctrl+Alt+C shows each roll's range after it and a { heading } per mod. Only the heading
# says that a mod is implicit, fractured or crafted: the lines have no "(fractured)" (seen in the game, 3.30.0f)
GAME = """Item Class: Rings
Rarity: Rare
Vortex Loop
Two-Stone Ring
--------
Requirements:
Level: 64
--------
Item Level: 84
--------
{ Implicit Modifier \u2014 Elemental, Fire, Cold, Resistance }
+14(12-16)% to Fire and Cold Resistances
--------
{ Prefix Modifier "Rotund" (Tier: 2) \u2014 Life }
+87(85-99) to maximum Life
{ Prefix Modifier "Thundering" (Tier: 4) \u2014 Damage, Elemental, Lightning, Attack }
Adds 4(1-4) to 40(40-43) Lightning Damage to Attacks
{ Fractured Suffix Modifier "of the Thunderhead" (Tier: 2) \u2014 Elemental, Lightning, Resistance }
+44(42-45)% to Lightning Resistance
{ Master Crafted Suffix Modifier "of Craft" (Rank: 2) \u2014 Elemental, Cold, Resistance }
+28(26-30)% to Cold Resistance
--------
Shaper Item
--------
Corrupted"""
gi = PC.game_item(GAME)
check("game copy: name, base, level, influence, corrupted", (gi.rarity, gi.name, gi.base, gi.ilvl, gi.influences, gi.corrupted),
      ("rare", "Vortex Loop", "Two-Stone Ring", 84, {1}, True))
check("game copy: implicit apart, ranges dropped", gi.implicits, [("+14% to Fire and Cold Resistances", {"implicit"})])
check("game copy: mods with their flags", gi.mods, [("+87 to maximum Life", set()), ("Adds 4 to 40 Lightning Damage to Attacks", set()),
                                                    ("+44% to Lightning Resistance", {"fractured"}),
                                                    ("+28% to Cold Resistance", {"crafted"})])
g_ms, g_left = PC.match_item(gi, PC.families(pools, *PC.find_base(gi, index)[:2], gi.influences))
check("game copy: tiers read like a build's", sorted((mt.key, mt.tier) for mt in g_ms),
      [("IncreasedLife|P|0", 2), ("LightningDamage|P|0", 4), ("LightningResistance|S|0", 2)])
g_cr = PC.match_item(gi, PC.families(pools, *PC.find_base(gi, index)[:2], gi.influences), crafted=True)
check("game copy: the bench craft on its own", ([mt.key for mt in g_cr[0]], g_cr[1]), (["ColdResistance|S|0"], []))
# Ctrl+C has no headings: there the lines say it themselves
gc = PC.game_item(re.sub(r"\{.*\}\n|\([\d-]+\)", "", GAME).replace("Fire and Cold Resistances", "Fire and Cold Resistances (implicit)")
                  .replace("to Lightning Resistance", "to Lightning Resistance (fractured)").replace("% to Cold Resistance", "% to Cold Resistance (crafted)"))
check("plain copy: the same item", (gc.implicits, gc.mods), (gi.implicits, gi.mods))
plain = PC.game_item("Rarity: Magic\nVirile Coral Ring of the Whelpling\n--------\nItem Level: 70\n--------\n+25 to maximum Life\n+5 to Dexterity")
check("game copy: a magic item's base is found in its name", (plain.rarity, plain.ilvl, len(plain.mods), PC.find_base(plain, index)[2]),
      ("magic", 70, 2, "Coral Ring"))

# --- a floor is a value: "maximum life" T1 only on Glorious Plate means flat life's T1 (175-189), so the armour/life
# hybrid (+34-38 life at best) can't meet it; T12 (10-24) lets every hybrid tier in (its life starts at 18)
gp = PC.PobItem("Body Armour", "Rarity: RARE\nX\nGlorious Plate\nImplicits: 0")
gp_f = {f.key: f for f in PC.families(pools, *PC.find_base(gp, index)[:2])}
lifes = {k_: gp_f[k_] for k_ in ("IncreasedLife|P|0", "BaseLocalDefencesAndLife#1|P|0")}
rx_life = re.compile("maximum life", re.I)
check("value floor T1: flat life T1 only, the hybrid none", PC.value_floor(lifes, 1, rx_life),
      {"IncreasedLife|P|0": {1}, "BaseLocalDefencesAndLife#1|P|0": set()})
check("value floor T12: every hybrid tier reaches 10", PC.value_floor(lifes, 12, rx_life)["BaseLocalDefencesAndLife#1|P|0"],
      {1, 2, 3, 4})
check("value floor: a mod the term finds in another unit keeps tier numbers",
      PC.value_floor({"IncreasedLife|P|0": gp_f["IncreasedLife|P|0"], "x": gp_f["DefencesPercent#6|P|0"]}, 2,
                     re.compile("life|armour", re.I))["x"], {1, 2})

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
check("data version noted", PC.DATA_VERSION, "3.30.0.9.2")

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
# a modifier whose words are all in another one too: found as lines of its own, on an item with any roll. Up to 1.5.0 the term was the
# list text with its numbers, "\+\(175\-189\)...", which no item has, and a run with it never stopped
flat, both = "+(175-189) to maximum Life", "+(97-144) to Armour / +(34-38) to maximum Life"
def finds(term, block):
    return bool(re.search(term, block, re.I | re.M))
own = {0: "Prime\n+180 to maximum Life\nof Fire\n+40% to Fire Resistance", 1: "Oyster's\n+100 to Armour\n+36 to maximum Life\nof Fire\n+40% to Fire Resistance"}
def hits4(term):
    return {i for i, block in own.items() if finds(term, block)}
check("term: a line of its own", hits4(PC.pick_term(flat, {0}, hits4)), {0})
check("term: two lines of one modifier", hits4(PC.whole_mod_term(both)), {1})
check("term: fractured and crafted ones too", finds(PC.whole_mod_term(flat), "Prime\n+180 to maximum Life (fractured)\nx\n+4 to y"), True)
check("term: nothing after it", finds(PC.whole_mod_term("(39-42)% increased Armour"), "x\n40% increased Armour\n17% increased Stun and Block Recovery"), False)
labels3 = ["(26-27)% increased Attack Speed", "(20-21)% increased Attack Speed", "(17-19)% increased Cast Speed"]
def hits3(term):
    return {i for i, lab in enumerate(labels3) if finds(term, "x\n" + re.sub(r"\((\d+)-\d+\)", r"\1", lab))}
check("term: none when only the numbers tell it apart", PC.pick_term(labels3[0], {0}, hits3), None)
check("closest term: none alone, so the fewest others", PC.closest_term(labels3[1], {1}, hits3)[1], {0, 1})
check("closest term: none at all", PC.closest_term("Nothing like it", {1}, hits3), (None, set()))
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
# --- real items from public 3.30 builds (pobb.in, read 2026-12-22): what they showed the reader got wrong
def tiers_of(text, game=False):
    it = PC.game_item(text) if game else PC.PobItem("Ring 1", text)
    ci, vi = PC.find_base(it, index)[:2]
    ms, left = PC.match_item(it, PC.families(pools, ci, vi, it.influences))
    return {PC.template(mt.lines[0]): PC.tier_label(mt) for mt in ms}, left, PC.warnings(it, ms, left)
GRASP = """Rarity: RARE
Dragon Road
Wyvernscale Boots
Item Level: 85
Implicits: 2
23% chance to Avoid Elemental Ailments
5% increased Action Speed
{fractured}+54 to Dexterity
+123 to maximum Life
+46% to Lightning Resistance
+31% to Chaos Resistance
30% increased Movement Speed
{crafted}74% increased Armour and Evasion
Fractured Item"""
check("'Fractured Item' is a mark, not a mod", tiers_of(GRASP)[1], [])
# catalyst quality is in an imported item's numbers: 66 is a 55 raised by 20% (T1), 47 a 40 (T3, not T1's 46-48)
WOE = """Rarity: RARE
Woe Finger
Amethyst Ring
Catalyst: {cat}
CatalystQuality: 20
Item Level: 85
Implicits: 1
+19% to Chaos Resistance
+66 to Dexterity
+47% to Fire Resistance"""
check("Intrinsic catalyst: only the attribute", tiers_of(WOE.replace("{cat}", "Intrinsic"))[0],
      {"# to dexterity": "T1", "#% to fire resistance": "T1"})
check("Prismatic catalyst: only the resistance", tiers_of(WOE.replace("{cat}", "Prismatic"))[0],
      {"# to dexterity": "T1 (above)", "#% to fire resistance": "T3"})
check("the player is told", any("Prismatic" in w for w in tiers_of(WOE.replace("{cat}", "Prismatic"))[2]), True)
check("a line made in PoB has the plain roll", tiers_of(WOE.replace("{cat}", "Prismatic").replace("+47%", "{tags:resistance}{range:0.5}+(46-48)%"))[0]["#% to fire resistance"], "T1")
# the base doubles its mods and the catalyst adds to that: 116 is a 53 raised by 120%, 66 a 30
WRATH = """Rarity: RARE
Wrath Charm
Simplex Amulet
Catalyst: Intrinsic
CatalystQuality: 20
Item Level: 85
Implicits: 5
{crafted}Allocates Discord Artisan
-2 Prefix Modifiers allowed
-1 Suffix Modifier allowed
Implicit Modifiers Cannot Be Changed
100% increased Explicit Modifier magnitudes
+66 to all Attributes
+116 to Dexterity"""
check("Simplex Amulet", tiers_of(WRATH)[0], {"# to all attributes": "T2", "# to dexterity": "T1"})
# copied in the game with Ctrl+Alt+C the numbers are the plain rolls, whatever the heading says they are raised by (the
# tooltip said +63 where the copy says 53: seen in the game 2026-12-22, 3.30.0f)
RAISED = """Item Class: Rings
Rarity: Rare
Woe Finger
Amethyst Ring
--------
Quality (Resistance Modifiers): +20% (augmented)
--------
Item Level: 85
--------
{ Suffix Modifier "of the Wind" (Tier: 1) \u2014 Attribute }
+52(51-55) to Dexterity
{ Suffix Modifier "of the Drake" (Tier: 3) \u2014 Elemental, Fire, Resistance  \u2014 20% Increased }
+40(36-41)% to Fire Resistance
"""
check("a catalysed item copied in the game", tiers_of(RAISED, True)[:2], ({"# to dexterity": "T1", "#% to fire resistance": "T3"}, []))
check("... needs no word about its catalyst", tiers_of(RAISED, True)[2], [])
CTRL_C = re.sub(r"\{.*\}\n|\(\d+-\d+\)", "", RAISED).replace("+40%", "+48%")
check("Ctrl+C has the tooltip's numbers", tiers_of(CTRL_C, True)[:2], ({"# to dexterity": "T1", "#% to fire resistance": "T3"}, []))
SIMPLEX = """Item Class: Amulets
Rarity: Rare
Wrath Charm
Simplex Amulet
--------
Item Level: 85
--------
{ Implicit Modifier }
-2 Prefix Modifiers allowed
-1 Suffix Modifier allowed
Implicit Modifiers Cannot Be Changed
100% increased Explicit Modifier magnitudes
--------
{ Prefix Modifier "Thirsty's" (Tier: 1)  \u2014 100% Increased }
You cannot be Hindered \u2014 Unscalable Value
{ Suffix Modifier "of the Wind" (Tier: 1) \u2014 Attribute  \u2014 100% Increased }
+53(51-55) to Dexterity
"""
check("the base's own raise is in the heading too", tiers_of(SIMPLEX, True)[:2], ({"# to dexterity": "T1"}, ["You cannot be Hindered"]))
# each heading is one mod: the prefix and the suffix with the same line stay apart, and the range names the tier
RARITY = """Item Class: Rings
Rarity: Rare
Woe Finger
Amethyst Ring
--------
Item Level: 85
--------
{ Prefix Modifier "Pirate's" (Tier: 4) \u2014 Drop }
+12(8-12)% to Item Rarity
{ Suffix Modifier "of Excavation" (Tier: 1) \u2014 Drop }
+21(21-26)% to Item Rarity
"""
def sides_of(text, game=True):
    it = PC.game_item(text) if game else PC.PobItem("Ring 1", text)
    ci, vi = PC.find_base(it, index)[:2]
    return [(mt.side, PC.tier_label(mt)) for mt in PC.match_item(it, PC.families(pools, ci, vi, it.influences))[0]]
check("prefix and suffix with one line", sides_of(RARITY), [("prefix", "T4"), ("suffix", "T1")])

# the reader the odds windows and cluster jewels use: it looked for "(fractured)" in the lines too
CLUSTER = """Item Class: Jewels
Rarity: Rare
Carrion Heart
Large Cluster Jewel
--------
Item Level: 84
--------
Adds 8 Passive Skills (enchant)
2 Added Passive Skills are Jewel Sockets (enchant)
Added Small Passive Skills grant: 12% increased Physical Damage (enchant)
--------
{ Prefix Modifier "Glowing" (Tier: 2) \u2014 Defences, Energy Shield }
Added Small Passive Skills also grant: +9(6-9) to Maximum Energy Shield
{ Fractured Suffix Modifier "of the Fox" (Tier: 1) \u2014 Attribute }
Added Small Passive Skills also grant: +5(4-5) to Dexterity
"""
by_class, ench_ = m.craft_data()
got_ = m.item_from_text(CLUSTER, by_class, ench_, "Rings")
one_ = m.item_from_text(CLUSTER.replace("Fractured Suffix", "Suffix"), by_class, ench_, "Rings")
check("a cluster jewel's fractured mod", (got_["cls"], [r[3] for r in got_["fractured_rows"]], one_["fractured_rows"], len(got_["rows"]) == len(one_["rows"]) > 0),
      ("Large Cluster Jewels", ["S"], [], True))
check("... with Ctrl+C", [r[3] for r in m.item_from_text(re.sub(r"\{.*\}\n|\([\d-]+\)", "", CLUSTER).replace("+5 to Dexterity", "+5 to Dexterity (fractured)"),
      by_class, ench_, "Rings")["fractured_rows"]], ["S"])
check("'Unscalable Value' isn't part of a mod", m.craft_norm_stat("1 Added Passive Skill is Blacksmith \u2014 Unscalable Value"), "# added passive skill is blacksmith")
# --- how much a mod is raised is worked out per mod
def shown(mods, base="Amethyst Ring", cat="", infl="", impl=()):
    """An imported item's text: these lines as the tooltip shows them."""
    return "\n".join(["Rarity: RARE", "Woe Finger", base] + ([infl] if infl else [])
                     + ([f"Catalyst: {cat}", "CatalystQuality: 20"] if cat else []) + ["Item Level: 85", f"Implicits: {len(impl)}"]
                     + list(impl) + list(mods))
check("T1 life regeneration starts at 48.1: raised by 20% it shows 57.7", sides_of(shown(["Regenerate 57.7 Life per second"], cat="Fertile"), False), [("suffix", "T1")])
check("... and T2 ends at 48: 57.6", sides_of(shown(["Regenerate 57.6 Life per second"], cat="Fertile"), False), [("suffix", "T2")])
# decimals: 1.7 raised by 20% shows 2, which T6 (from 2.1) can't; 64 raised by 14% shows 73; leech counts in 0.01%
check("a decimal that shows as a whole number", sides_of(shown(["Regenerate 2 Life per second"], cat="Fertile"), False), [("suffix", "T7")])
check("... at the top of a tier", sides_of(shown(["Regenerate 73 Life per second"], cat="Fertile").replace("CatalystQuality: 20", "CatalystQuality: 14"), False), [("suffix", "T1")])
check("... and in finer steps than its range", sides_of(shown(["0.22% of Physical Attack Damage Leeched as Life"], cat="Fertile").replace("CatalystQuality: 20", "CatalystQuality: 14"), False), [("suffix", "T1")])
check("a number of the wording isn't raised", sides_of(shown(["1% increased Damage per 15 Dexterity"], "Onyx Amulet", "Sinistral", "Shaper Item"), False), [("prefix", "T1")])
check("... though the base doubles the roll in front of it", sides_of(shown(["2% increased Damage per 15 Dexterity"], "Simplex Amulet", "", "Shaper Item",
      ["100% increased Explicit Modifier magnitudes"]), False), [("prefix", "T1")])
# the catalyst raises suffixes only: 58 is 28 + 25 raised to 30 or 27 + 26 raised to 31, both at their best tier
check("a line that adds up a raised and a plain mod", sides_of(shown(["+58% to Item Rarity"], cat="Dextral"), False), [("prefix", "T1"), ("suffix", "T1")])
# a base's own slots count when lines are read: five suffixes fit on a Ratcheting Ring, and one with four isn't warned about
RATCHET = shown(["+47% to Fire Resistance", "+47% to Cold Resistance", "+47% to Lightning Resistance", "+53 to Dexterity", "+32% to Chaos Resistance"],
                "Ratcheting Ring")
it = PC.PobItem("Ring 1", RATCHET)
fams_ = PC.families(pools, *PC.find_base(it, index)[:2])
ms, left = PC.match_item(it, fams_, m.horti_max_affixes("Rings", "Ratcheting Ring"))
check("five suffixes on a Ratcheting Ring", ([PC.tier_label(mt) for mt in ms], left), (["T1"] * 5, []))
check("... and no 'a rare holds 3'", PC.warnings(it, ms, left, caps=(0, 6)), [])
it.base = "Simplex Amulet"
check("but two prefixes on a Simplex Amulet are one too many", [w for w in PC.warnings(it, [mt for mt in g_ms if mt.side == "prefix"], [], caps=(1, 2))],
      ["2 prefixes: this base holds 1. These can't all be on one item: untick one."])
check("the planner reads them all", len(m.plan_item_read(re.sub("^Rarity: RARE.*?Implicits: 0", "Item Class: Rings\nRarity: Rare\nWoe Finger\nRatcheting Ring\n--------\nItem Level: 85\n--------",
      RATCHET, flags=re.S), m.HortiPool(23, 0, 85), 23, 0)[0]), 5)
# bases that take another number of prefixes and suffixes were worked out as 3 and 3
check("affix slots of a base", [m.horti_max_affixes("Amulets", b) for b in ("Simplex Amulet", "Focused Amulet", "Onyx Amulet")]
      + [m.horti_max_affixes("Rings", b) for b in ("Cogwork Ring", "Geodesic Ring", "Composite Ring", "Manifold Ring", "Ratcheting Ring", "Helical Ring")]
      + [m.horti_max_affixes("Jewels")], [(1, 2), (2, 1), (3, 3), (2, 4), (4, 2), (6, 0), (4, 1), (0, 6), (1, 4), (2, 2)])
check("a rare can't have more mods than slots", (m.horti_k_dist("Amulets", "Simplex Amulet"), m.horti_k_dist("Rings", "Helical Ring")),
      ({3: 1.0}, {4: 8 / 12, 5: 4 / 12}))
rp = m.HortiPool(23, 0, 84, ())
common = dict(tag="fire", trials=4000, min_trials=4000, k_dist=m.horti_k_dist("Rings", "Composite Ring"), max_p=6, max_s=0)
check("Composite Ring: no suffix, not even the guaranteed fire one",
      m.horti_simulate(rp, "reforge", {"FireResistance": None}, **common)["p"], 0.0)
tally = [0] * rp.n
m.horti_simulate(rp, "reforge", {"IncreasedLife": None}, tally=tally, **common)
check("only prefixes", sum(n for n, e in zip(tally, rp.entries) if e[1] == "S"), 0)
# --- the Atlas bases were missing from the lists: a build's Vermillion Ring had no base at all
def base_of(name, *props):
    return PC.find_base(PC.PobItem("Ring 1", "\n".join(["Rarity: RARE", "Woe Finger", name, *props, "Item Level: 85", "Implicits: 0"])), index)
check("Atlas bases", [base_of(b) for b in ("Vermillion Ring", "Convoking Wand", "Fingerless Silk Gloves", "Bone Helmet", "Artillery Quiver")],
      [(23, 0, "Vermillion Ring"), (8, 1, "Convoking Wand"), (19, 2, "Fingerless Silk Gloves"), (17, 4, "Bone Helmet"), (16, 0, "Artillery Quiver")])
check("... with their level", [m.base_info()[b][0] for b in ("Vermillion Ring", "Steel Ring", "Blue Pearl Amulet", "Vanguard Belt")], [80, 78, 77, 73])
# three bases share the name Two-Toned Boots: the defences tell which (Path of Building does the same)
check("Two-Toned Boots", [base_of("Two-Toned Boots", *p_)[1:] for p_ in (("Armour: 126", "Evasion: 126"), ("Armour: 126", "Energy Shield: 28"),
      ("Evasion: 126", "Energy Shield: 28"), ())] + [base_of("Two-Toned Boots (Armour/Evasion)")[1:]],
      [(3, "Two-Toned Boots (Armour/Evasion)"), (4, "Two-Toned Boots (Armour/Energy Shield)"), (5, "Two-Toned Boots (Evasion/Energy Shield)"),
       (4, "Two-Toned Boots (Armour/Energy Shield)"), (3, "Two-Toned Boots (Armour/Evasion)")])
BOOTS = """Item Class: Boots
Rarity: Magic
Stout Two-Toned Boots of the Lizard
--------
Evasion Rating: 126
Energy Shield: 28
--------
Item Level: 85
--------
{ Suffix Modifier "of the Lizard" (Tier: 10) \u2014 Attribute }
+9(8-12) to Dexterity
"""
check("... copied in the game", PC.find_base(PC.game_item(BOOTS), index), (20, 5, "Two-Toned Boots (Evasion/Energy Shield)"))
# the game's explanation of a mod can go over two lines
AVATAR = RAISED + """{ Suffix Modifier "of Fire" (Tier: 1) }
Avatar of Fire
(50% of Physical, Cold and Lightning Damage Converted to Fire Damage.
Deal no Non-Fire Damage)
"""
check("an explanation over two lines is no mod", [t for t, _f in PC.game_item(AVATAR).mods], [t for t, _f in PC.game_item(RAISED).mods] + ["Avatar of Fire"])
tq = m.TR.finished_query("Two-Toned Boots (Armour/Evasion)", "Boots", [], 0, m.TR.StatIndex({"entries": []}))[0]
check("the trade site has one name for them", tq["query"]["type"], "Two-Toned Boots")
print("ALL PASSED" if ok else "FAILURES")
sys.exit(0 if ok else 1)
