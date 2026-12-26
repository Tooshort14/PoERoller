# Small pure helpers from the 1.4 work (ntfy commands, regex library). Run: python tests/test_helpers.py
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

import json, re

def check(c, msg):
    if not c:
        raise SystemExit("FAIL: " + msg)

check(m.ntfy_topic("https://ntfy.sh/my-topic_1") == ("https://ntfy.sh", "my-topic_1"), "ntfy topic")
check(m.ntfy_topic("https://discord.com/api/webhooks/1/abc") is None, "discord is not ntfy")
lines = [json.dumps({"event": "open"}),
         json.dumps({"event": "message", "time": 100, "message": "STOP", "title": ""}),
         json.dumps({"event": "message", "time": 101, "message": "Map matched", "title": "PoE Roller"}),
         json.dumps({"event": "message", "time": 50, "message": "pause"}),
         json.dumps({"event": "message", "time": 102, "message": " status "}),
         "not json"]
check(m.ntfy_commands(lines, 60) == [(100, "stop"), (102, "status")], f"commands {m.ntfy_commands(lines, 60)}")
# what the station takes (poedb.tw/us/Horticrafting and the PoE wiki's list of Harvest crafts, both read 2026-12-25, 3.30): a swap costs 300 of the lifeforce of
# each of its two elements. Here Cold is Primal and Lightning is Vivid, the other way round than for a reforge: the app had 8 of the 12 wrong
swap_ = {"Fire": "W", "Cold": "P", "Lightning": "V"}
for c_ in m.HORTI_CRAFTS:
    hit_ = re.fullmatch(r"Change a modifier that grants (\w+) (Resistance|Damage) into a similar-tier modifier that grants (\w+) \2", c_["text"])
    if hit_:
        want_ = dict({swap_[hit_[1]]: 300, swap_[hit_[3]]: 300}, **({"R": 1} if hit_[2] == "Damage" else {}))
        check(c_["cost"] == want_, f"{c_['text']}: {c_['cost']}, not {want_}")
check(sum("similar-tier" in c_["text"] for c_ in m.HORTI_CRAFTS) == 12, "all twelve swaps")
check(next(c_["cost"] for c_ in m.HORTI_CRAFTS if c_["text"].startswith("Sacrifice up to half a stack of Divination Cards")) == {"W": 1000, "V": 1000, "P": 1000}, "the divination card gamble takes 1,000 of each")
check([next(c_["cost"] for c_ in m.HORTI_CRAFTS if c_["model"] == ("reforge", t_)) for t_ in ("fire", "cold", "lightning")] == [{"W": 50}, {"V": 50}, {"P": 50}], "a reforge takes the other two")
# the regex library entries must compile and match what they say
samples = {"Any 3 linked sockets": "Sockets: R-G-B B", "Any 4 linked sockets": "Sockets: R-R-G-B",
           "Red, green and blue linked (chromatic recipe)": "Sockets: B-R-G", "Movement speed": "30% increased Movement Speed",
           "Item level 86 or more": "Item Level: 86", "Item level 84 or more": "Item Level: 100",
           "Tier 16 maps": "Map Tier: 16", "Level 20 or more gems": "Level: 21"}
for g, n, rx in m.REGEX_LIBRARY:
    r = re.compile(rx.strip('"'), re.I)       # the outer quotes are the game's own: they keep a phrase together
    if n in samples:
        check(r.search(samples[n]), f"{n} should match {samples[n]}")
check(not re.search(m.REGEX_LIBRARY[1][2], "Sockets: R-G-B B", re.I), "4-link must not match a 3-link")
check(not re.search(dict((n, rx) for _g, n, rx in m.REGEX_LIBRARY)["Item level 86 or more"].strip('"'), "Item Level: 85", re.I), "ilvl 85")
import tempfile
m.CRAFT_RESULTS_FILE = os.path.join(tempfile.mkdtemp(), "r.jsonl")
m.results_add("alt", '"life"', 400, 1)
m.results_add("alt", '"life"', 600, 1)
m.results_add("alt", '"other"', 50, 0)
m.results_add("horti", '"life"', 0, 0)
check(m.results_get("alt", '"life"') == (1000, 2), f"results {m.results_get('alt', chr(34) + 'life' + chr(34))}")
check("1 in 500" in m.results_text(1000, 2, "Alteration"), m.results_text(1000, 2, "Alteration"))
check("none in 50" in m.results_text(50, 0, "craft"), "none")
check(m.results_text(1, 0, "essence").endswith("none in 1 essence so far."), m.results_text(1, 0, "essence"))
# another orb or another item has other odds for the same target, so its tries are kept apart (seen in the game 2026-12-23:
# 6 essences and 8 Eldritch Embers were added up as "none in 14 orbs")
RING = "Item Class: Rings\nRarity: Magic\nVirile Coral Ring of the Whelpling\n--------\nItem Level: 84\n--------\n+25 to maximum Life (implicit)\n--------\n+90 to maximum Life\n"
item_ = m.results_item(RING)
check(item_ == "Coral Ring, item level 84", f"own results: the item ({item_!r})")
check(m.results_item(RING.replace("Virile Coral Ring of the Whelpling", "Coral Ring").replace("Magic", "Normal")) == item_, "... whatever its rarity and mods")
got_ = m.results_item("Item Class: Body Armours\nRarity: Rare\nDoom Shell\nVaal Regalia\n--------\nEnergy Shield: 171\n--------\nItem Level: 86\n--------\n+70 to maximum Life (fractured)\n"
                      "+30% to Fire Resistance\n--------\nShaper Item\n--------\nFractured Item\n")
check(got_ == "Vaal Regalia, item level 86, Shaper, fractured +70 to maximum Life", f"own results: influence and a fractured modifier change what it can roll ({got_!r})")
got_ = m.results_item("Gegenstandsklasse: Ringe\nSeltenheit: Magisch\nKorallenring\n--------\nGegenstandsstufe: 84\n")
check(got_ == "Ringe", f"own results: the item class in another language ({got_!r})")
check(m.results_item("") == "", "own results: nothing read, no item")
# bases that the planner's pools don't have: every cluster jewel was "Jewels" and every utility flask "Utility Flasks", so a Chaos and a Minion
# cluster jewel, or a flask of level 60 and one of 85, were added up (number check 2026-12-23)
CLUSTER_ = ("Item Class: Jewels\nRarity: Magic\nNotable Large Cluster Jewel of the Cloud\n--------\nItem Level: 84\n--------\nAdds 8 Passive Skills (enchant)\n2 Added Passive Skills are Jewel Sockets (enchant)\n"
            "Added Small Passive Skills grant: 12% increased Chaos Damage (enchant)\n--------\n{ Prefix Modifier \"Notable\" (Tier: 1) \u2014 Damage, Chaos }\n1 Added Passive Skill is Unholy Grace \u2014 Unscalable Value\n"
            "{ Suffix Modifier \"of the Cloud\" (Tier: 3) }\nAdded Small Passive Skills also grant: +4 to All Attributes\n--------\nPlace into an allocated Large Jewel Socket.\n")
FLASK_ = ("Item Class: Utility Flasks\nRarity: Magic\nChemist's Granite Flask of the Armadillo\n--------\nLasts 6.00 Seconds\n--------\nRequirements:\nLevel: 27\n--------\nItem Level: 85\n--------\n"
          "{ Prefix Modifier \"Chemist's\" (Tier: 3) }\n24(23-25)% reduced Charges per use\n{ Suffix Modifier \"of the Armadillo\" (Tier: 4) }\n44(41-45)% increased Armour during Effect\n")
for text_, want_ in ((CLUSTER_, "Large Cluster Jewel (Chaos Damage), item level 84"),
                     (CLUSTER_.replace("12% increased Chaos Damage", "Sword Attacks deal 12% increased Damage with Hits and Ailments (enchant)\nAdded Small Passive Skills grant: Axe Attacks deal 12% increased Damage with Hits and Ailments"),
                      "Large Cluster Jewel (Axe and Sword Damage), item level 84"),
                     (re.sub(r"\{.*\}\n", "", CLUSTER_).replace("Magic\nNotable Large Cluster Jewel of the Cloud", "Rare\nDoom Creed\nLarge Cluster Jewel"), "Large Cluster Jewel (Chaos Damage), item level 84"),
                     (CLUSTER_.replace("{ Prefix", "{ Fractured Prefix"), "Large Cluster Jewel (Chaos Damage), item level 84, fractured 1 Added Passive Skill is Unholy Grace"),
                     (FLASK_, "Granite Flask, item level 85"), (re.sub(r"\{.*\}\n", "", FLASK_), "Granite Flask, item level 85"),
                     (FLASK_.replace("Chemist's Granite Flask of the Armadillo", "Superior Quicksilver Flask").replace("Magic", "Normal"), "Quicksilver Flask, item level 85"),
                     (FLASK_.replace("Utility Flasks", "Life Flasks").replace("Granite", "Divine Life"), "Divine Life Flask, item level 85"),
                     (FLASK_.replace("Utility Flasks", "Tinctures").replace("Granite Flask", "Ironwood Tincture"), "Ironwood Tincture, item level 85"),
                     (FLASK_.replace("Utility Flasks", "Idols").replace("Granite Flask", "Noble Idol"), "Noble Idol, item level 85")):
    got_ = m.results_item(text_)
    check(got_ == want_, f"own results: {want_!r} ({got_!r})")


class Slot_:
    waits, before = 0, None                               # before: the item's text right before the last orb


def rolled_(orb, hit, changed=True):
    """An orb is used on the ring in the slot, which is read again after it."""
    Slot_.before = f"{RING}roll {rolled_.n}"
    own.tried(orb)
    rolled_.n += changed
    own.judge(f"{RING}roll {rolled_.n}", hit)


rolled_.n = 0
own = m.OwnRuns(Slot_)
own.item(RING)
own.judge(RING, True)                                     # matched before any orb was used: not a result of this run
for hit in (False, True, False):
    rolled_("Orb of Alteration", hit)
rolled_("Orb of Alteration", False, changed=False)        # the same item again, and the next orb works: a click that missed, no Alteration was used
rolled_("Orb of Alteration", False)
for _ in range(4):
    rolled_("Orb of Alteration", False, changed=False)    # nothing changes any more: no orbs or lifeforce left, so these were no tries
own.tried("Orb of Alteration")
Slot_.waits += 1                                    # paused: the item there now can be another one, so this try is not known
own.judge(RING, True)
own.tried("Orb of Alteration")                      # stopped before the item was read again: not known either
own.item(RING.replace("84", "60"))
rolled_("Chaos Orb", False)
rolled_("Chaos Orb", False, changed=False)                # the last one of these did nothing, then another orb is used
rolled_("Orb of Alteration", True)
own.item(RING)
for hit, changed in ((False, True), (False, False), (True, True)):
    rolled_("Blessed Orb", hit, changed)                  # here the same roll can come twice (1 in 11): it counts
rows_ = [(r["with"], m.results_item(r["item"]), r["tries"], r["hits"]) for r in own.rows if r["tries"]]
check(rows_ == [("Orb of Alteration", item_, 4, 1), ("Chaos Orb", "Coral Ring, item level 60", 1, 0),
                ("Orb of Alteration", "Coral Ring, item level 60", 1, 1), ("Blessed Orb", item_, 3, 1)], f"own results: tries and hits per orb and item ({rows_})")
# the menu on the left: 19 pages don't fit into every window. With text at 150% (many laptops) Settings was cut off, seen on 2026-12-25 before 1.6.0 went out
rows_, heads_ = [(27, 25)] * 19, [21] * 5
high_ = lambda k, rows=rows_, heads=heads_: sum(max(t + 2 * m.SIDE_ROWS[k][0], i) + 2 * m.SIDE_ROWS[k][1] for t, i in rows) + sum(h + sum(m.SIDE_ROWS[k][2]) for h in heads) + 140
check(m.menu_spacing([(17, 17)] * 19, [13] * 5, 110, 940) == 0, "100%, the usual window: as wide as it was")
check(0 < m.menu_spacing(rows_, heads_, 140, 940) < len(m.SIDE_ROWS) - 1 and high_(m.menu_spacing(rows_, heads_, 140, 940)) <= 940 < high_(0), "150%: tighter, and all of it is there")
check(all(m.menu_spacing(rows_, heads_, 140, h) >= m.menu_spacing(rows_, heads_, 140, h + 1) for h in range(500, 1200)), "a lower window is never looser")
check(m.menu_spacing(rows_, heads_, 140, 300) == len(m.SIDE_ROWS) - 1 and m.menu_spacing([(17, 17)] * 19, [13] * 5, 110, 668) < len(m.SIDE_ROWS), "too low for all of it: the tightest")
# the widest is what Windows drew before 1.6.0: 4, 1, (10, 2), and the edge it puts around every label by itself
check([m.SIDE_ROWS[0]] == [(6, 1, (13, 5))] and all(sum((2 * a_[0], 2 * a_[1], *a_[2])) > sum((2 * b_[0], 2 * b_[1], *b_[2])) for a_, b_ in zip(m.SIDE_ROWS, m.SIDE_ROWS[1:])), "each step is tighter")
# heights of the letters with Windows' own window library (2026-12-25): a laptop with 1366 x 768 at 125%, and a window made low at 150%
for name_h, icon_h, head_h, rest_h, room in ((22, 20, 17, 115, 668), (27, 24, 21, 125, 760)):
    r_, h_ = [(name_h, icon_h)] * 19, [head_h] * 5
    check(high_(m.menu_spacing(r_, h_, rest_h, room), r_, h_) - 140 + rest_h <= room, f"every page is there in a window {room} high")

# a pause starts a new row, because the item can be another one: the run still uses smart Augmentations (numbers review 2026-12-25: the luck card then
# said "average 64" for a target that takes 32)
smart_, sv_own = {"sides": {"x": ("P",)}, "pair": True, "open": True}, own
own = m.OwnRuns(Slot_)
own.item(RING)
own.go(smart=smart_, how="smart Augmentations")
own.tried("Orb of Alteration")
Slot_.waits += 1                                    # paused right after the first orb
own.judge(RING + "two", False)
rolled_("Orb of Alteration", True)
own.item(RING.replace("84", "60"))                  # the next item
rolled_("Orb of Alteration", False)
check([(r["tries"], r.get("smart")) for r in own.done()] == [(1, smart_), (1, smart_)], f"own results: every row knows about smart Augmentations ({own.done()})")
check(own.done()[0].get("part") and not own.done()[1].get("part"), f"own results: the first orb went into a pause, so the row isn't the whole run and gets no luck card ({own.done()})")
# ... and when the run goes on without them in the middle, the two ways are kept apart, because the odds are others: a try that isn't judged at that moment goes on in the new one
own, alone_ = m.OwnRuns(Slot_), dict(smart_, open=False)
own.item(RING)
own.go(smart=smart_, how="smart Augmentations")
rolled_("Orb of Alteration", False)
rolled_("Orb of Alteration", False)
own.tried("Orb of Alteration")
own.back()                                          # a missed click: it was no try
Slot_.before = f"{RING}roll {rolled_.n}"
own.tried("Orb of Alteration")
own.go(smart=alone_, how="")
rolled_.n += 1
own.judge(f"{RING}roll {rolled_.n}", False)
own.go(smart=alone_, how="")                        # the same as before: no new row
rolled_("Orb of Alteration", True)
rows_ = own.done()
check([(r["tries"], r["hits"], r["won"], r["smart"], m.results_made(r)) for r in rows_] == [
    (2, 0, False, smart_, "with Orb of Alteration and smart Augmentations on Coral Ring, item level 84"), (2, 1, True, alone_, "with Orb of Alteration on Coral Ring, item level 84")],
      f"own results: another way in the middle of a run ({rows_})")
own = sv_own
lines_ = m.results_note("essence", '"life"|at least 1', own.rows + [dict(own.rows[0])], "orb", "the fix-up")
check(len(lines_) == 4 and lines_[0].startswith(f"Your own results for this target with Orb of Alteration and the fix-up on {item_}: 2 in 8 orbs")
      and lines_[1] == "Your own results for this target with Chaos Orb and the fix-up on Coral Ring, item level 60: none in 1 orb so far.", f"own results: one line each ({lines_})")
check(m.results_get("essence", '"life"|at least 1') == (0, 0) and m.results_get("essence", '"life"|at least 1', f"with Chaos Orb and the fix-up on Coral Ring, item level 60") == (1, 0),
      "own results: filed under the orb and the item")
check(m.results_note("alt", "x", [{"with": "", "item": "", "tries": 2, "hits": 0}], "Alteration") == ["Your own results for this target: none in 2 Alterations so far."],
      "own results: nothing known about the orb and the item")
check(m.results_note("alt", "x", [], "Alteration") == [], "own results: nothing tried, no line")
check(m.results_open("alt", "x") == (2, 1), "tries since the last hit: the run before")
m.results_add("alt", "x", 7, 0), m.results_add("alt", "x", 3, 0, "with another orb"), m.results_add("alt", "y", 3, 0)
check(m.results_open("alt", "x") == (9, 2), f"... with this target, orb and item only ({m.results_open('alt', 'x')})")
m.results_add("alt", "x", 4, 1)
check(m.results_open("alt", "x") == (0, 0) and m.results_get("alt", "x") == (13, 1), "after a hit they start anew")
# a regex that the item regex editor made before 2026-12-23: a piece can be in other modifiers too, and the regex is saved
boots_ = m.craft_data()[0]["Boots"]
speed_ = m.craft_regex(boots_, {m.craft_row_key(next(r for r in boots_ if r[4] == "MovementVelocity")): "want"}, 1)[0]
for rx_, want_ in (('"hel"', True), ('"!hel" "fire res"', True), ('"zzz|hel"', True), ('"HEL"', True), (speed_, False), ('"movement speed"', False), ('"life"', False), ('"e"', False),
                   ("\"(?m)^hellion's$\"", False), ("", False), ('"("', False)):
    got_ = m.craft_loose(rx_, "Boots")
    check(("of the whelpling" in got_ and '"hel"' in got_) if want_ else got_ == "", f"{rx_}: a piece that another modifier has too: {want_} ({got_!r})")
check(m.craft_loose('"hel"', "") == m.craft_loose('"hel"', "Skill Gems") == "", "no item type, or one without a list: nothing to say")
cfg_ = {"action": "regal_check", "orbs": {}, "max": {}, "target_class": "Boots", "regex": '"hel"', "final_regex": '"fire res"'}
some_ = m.parse_terms('"x"')[0]
check(["whelpling" in w for w in m.validate_craft_setup(cfg_, some_, some_)[1]] == [True], "... asked before an Alteration run")
cfg_.update(regex='"fire res"', final_regex='"hel"')
check(["whelpling" in w for w in m.validate_craft_setup(cfg_, some_, some_)[1]] == [True] and m.validate_craft_setup(dict(cfg_, action="stop"), some_, [])[1] == [], "... about the final regex when it is used")
# every regex that version 1.3.8's editor made with such a piece is found, and none that is made now
sv_w, stale_, missed_, wrong_ = m.craft_weights()["n"], 0, [], []
for cls_, en_ in [(c, "") for c in ("Boots", "Rings", "Wands", "Jewels", "Body Armours", "Utility Flasks", "Large Cluster Jewels")] + [("Small Cluster Jewels", e) for e in ("Life", "Mana", "Chaos Resistance")]:
    rows_ = [r for r in m.craft_data()[0][cls_] if not en_ or r[1] in ("", "All") or en_ in r[1].split("; ")]
    more_ = sv_w[str(rows_[0][0])]
    for r in rows_:
        key_ = {m.craft_row_key(r): "want"}
        m.craft_weights()["n"] = {}
        old_ = m.craft_regex(rows_, key_, 2)[0]
        m.craft_weights()["n"] = sv_w
        find_ = m.parse_terms(old_, lambda t: t)[0][0].rx if old_ else None
        bad_ = [n for n in more_ if find_ and find_.search(n) and n not in {m.craft_term_of(t).lower() for t in m.craft_ts(r, 2)}
                and not (r[4] == "MinionGrantsConvocation" and "convocation" in n)]          # the sheet's "Grants Convocation lvl 1" is the game's "Grants Level 1 Convocation"
        stale_ += bool(bad_)
        if bool(bad_) != bool(m.craft_loose(old_, cls_)):
            missed_.append((cls_, old_, bad_[:2], m.craft_loose(old_, cls_)))
        if m.craft_loose(m.craft_regex(rows_, key_, 2)[0], cls_):
            wrong_.append((cls_, m.craft_regex(rows_, key_, 2)[0]))
check(stale_ > 50 and not missed_ and not wrong_, f"old regexes with such a piece: {stale_} of them, missed {missed_[:3]}, new ones named too: {wrong_[:3]}")

# a player's regex means the same as in the game's stash search (tried in the game, 2026-12-24): ^ and $ are the start and end of any
# line, and the ranges that Ctrl+Alt+C puts behind the numbers aren't there. The runs rolled past such items before
RARE_ = ("Item Class: Rings\r\nRarity: Rare\r\nDread Turn\r\nTwo-Stone Ring\r\n--------\r\nItem Level: 84\r\n--------\r\n"
         "{ Implicit Modifier \u2014 Elemental, Fire, Cold, Resistance }\r\n+16(12-16)% to Fire and Cold Resistances (implicit)\r\n--------\r\n"
         "{ Prefix Modifier \"Virile\" (Tier: 3) \u2014 Life }\r\n+75(70-79) to maximum Life\r\n"
         "{ Prefix Modifier \"Annealed\" (Tier: 5) \u2014 Damage, Physical, Attack }\r\nAdds 4(3-4) to 7(6-7) Physical Damage to Attacks\r\n"
         "{ Suffix Modifier \"of the Volcano\" (Tier: 3) \u2014 Elemental, Fire, Resistance }\r\n+38(36-41)% to Fire Resistance\r\n"
         "{ Suffix Modifier \"of Leeching\" (Tier: 1) }\r\n-9(-10--8)% to Damage taken, 0.35(0.3-0.4)% of it leeched\r\n")
PLAIN_ = re.sub(r"(?m)^\{.*\r\n", "", re.sub(r"(?<=\d)\([^)]*\)", "", RARE_))         # the same ring with Ctrl+C
for rx_, want_ in (('"7. to maximum life"', True), ('"8. to maximum life"', False), ('"79.*maximum life"', False), (r'"\+75 to max"', True), ('"adds 4 to 7 phys"', True),
                   ('"3[6-9]% to fire res"', True), ('"0.35% of it"', True), ('"-9% to damage"', True), ('"!7. to maximum life"', False), ('"!79.*maximum life"', True),
                   (r'"^\+75"', True), ('"^adds 4"', True), ('"^damage"', False), ('"to fire resistance$"', True), ('"to attacks$"', True), ('"physical$"', False),
                   (r'"^\+38% to fire resistance$"', True), ('"life.*fire"', False), ('"!^adds"', False)):
    for copy_, text_ in (("Ctrl+Alt+C", RARE_), ("Ctrl+C", PLAIN_)):
        for page_, prep_ in (("map", True), ("crafting", m.craft_match_text)):
            got_ = m.terms_match(m.parse_terms(rx_, prep_)[0], text_)
            check(bool(got_) == want_, f"{rx_} on the {page_} page, {copy_}: {got_}")
# a regex made for the detailed copy asks for the range itself, and still finds it
for rx_, want_ in ((r'"\(70-79\) to maximum life"', True), (r'"7.\(\d+-\d+\) to max"', True), ('"7..70-79. to max"', True), (r'"\(80-89\) to maximum life"', False),
                   (r'"!\(70-79\) to maximum life"', False), ('"[(]70"', True), (r'"79\) to maximum life"', True), ('"-79. to maximum life"', True), ('"70-"', True),
                   (r'"89\) to maximum life"', False)):
    check(bool(m.terms_match(m.parse_terms(rx_, m.craft_match_text)[0], RARE_)) == want_, f"{rx_}: a regex with the range in it")
for text_, want_ in (("Kaom(Kaom-Akoya) leads 12345(10000-18000)", "Kaom leads 12345"), ("Map (Tier 16)", "Map (Tier 16)"), ("+5% (augmented)", "+5% (augmented)"),
                     ("58(0-60)", "58"), ("(30-40)% chance", "(30-40)% chance")):
    check(m.without_ranges(text_) == want_, f"ranges taken out of {text_!r}: {m.without_ranges(text_)!r}")
check(m.wanted_counts(RARE_, [r"^\+75 to maximum life$", "^adds 4 to 7 "]) == (2, 0), f"wanted prefixes with ^ and numbers: {m.wanted_counts(RARE_, ['^.75 to maximum life$', '^adds 4 to 7 '])}")
# the odds take the same regex for the same stats: a hybrid's lines are lines of their own
class Pool_:
    n, entries = 3, [("a",), ("b",), ("c",)]
labs_ = ["+(20-30) to Armour / +(10-20) to maximum Life", "+(70-79) to maximum Life", "(30-40)% chance"]
for rx_, want_ in (('"life$"', [["a", "b"]]), (r'"^\+.. to maximum life"', [["a", "b"]]), ('"armour$"', [["a"]]), ('"to armour.*to maximum life"', [["a"]]), ('"^chance"', [])):
    got_ = m.plan_wants(rx_, Pool_, lambda i: labs_[i])[0]
    check(got_ == want_, f"odds of {rx_}: {got_}")

# the planner's own words for a modifier with two lines go to the crafting pages too (linked pages): a run could never stop on them
HYBRID_ = ("Item Class: Body Armours\nRarity: Rare\nx\nPlate Vest\n--------\nItem Level: 84\n--------\n{ Prefix Modifier \"Urchin's\" (Tier: 3) }\n"
           "+25(20-30) to Armour\n+15(10-20) to maximum Life\n")
APART_ = ("Item Class: Body Armours\nRarity: Rare\nx\nPlate Vest\n--------\nItem Level: 84\n--------\n{ Prefix Modifier \"Layered\" (Tier: 3) }\n"
          "+25(20-30) to Armour\n{ Prefix Modifier \"Virile\" (Tier: 3) }\n+75(70-79) to maximum Life\n")
both_ = m.plan_terms_from_labels([labs_[0]])
check(m.plan_wants(both_, Pool_, lambda i: labs_[i])[0] == [["a"]], f"the plan finds the two-line modifier by {both_}")
check([bool(m.terms_match(m.parse_terms(both_, m.craft_match_text)[0], x_)) for x_ in (HYBRID_, APART_)] == [True, False], f"a run stops on it with {both_}, and not on two modifiers")

# what the item regex editor makes also works in the game's search, which finds nothing with (?m) in it (tried there 2026-12-24)
pinned_ = 0
for cls_, rows_ in m.craft_data()[0].items():
    for r in rows_:
        made_ = m.craft_regex(rows_, {m.craft_row_key(r): "want"}, 2)[0]
        pinned_ += "$" in made_
        check("(?" not in made_, f"{cls_}: {made_}")
check(pinned_ > 0, f"regexes pinned to a line: {pinned_}")
OLD_RX = '"(?m)^hellion\'s$|life" "!(?m)^of ice$"'
check(m.game_regex(OLD_RX) == '"^hellion\'s$|life" "!^of ice$"' and m.game_regex("") == "", f"an older one is copied without it: {m.game_regex(OLD_RX)}")
check(m.terms_match(m.parse_terms('"(?m)^virile$"', m.craft_match_text)[0], RARE_), "an older one still works in the app")
import tempfile
sv_f, m.CRAFT_RESULTS_FILE = m.CRAFT_RESULTS_FILE, os.path.join(tempfile.mkdtemp(), "r.jsonl")
def before_(key, tries, hits):               # a line as 1.5.0 wrote it
    with open(m.CRAFT_RESULTS_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps({"tab": "alt", "key": key, "made": "", "tries": tries, "hits": hits, "t": "2026-12-01 10:00"}) + "\n")
before_('"(?m)^virile$"', 30, 1)
m.results_add("alt", '"^virile$"', 20, 2)
check(m.results_get("alt", '"^virile$"') == (50, 3) and m.results_get("alt", '"(?m)^virile$"') == (50, 3), f"your own results count for both: {m.results_get('alt', chr(34) + '^virile$' + chr(34))}")
# up to 1.5.0 a run rolled past hits when the regex had a number, ^ or $ in it: those tries say nothing about it. The file stays as it is
for key_ in ('"7. to maximum life"', '"^adds"', '"to fire resistance$"|at least 1', r'"\d+ to maximum life"', r'"\+.. to maximum life"'):
    before_(key_, 400, 0)
    m.results_add("alt", key_, 50, 5)
    check(m.results_get("alt", key_) == (50, 5), f"your own results for {key_}: {m.results_get('alt', key_)}")
before_('"life" "fire res"|at least 1', 40, 2)
check(m.results_get("alt", '"life" "fire res"|at least 1') == (40, 2) and m.results_get("alt", '"^virile$"') == (50, 3), "results of all other regexes count as before")
MIXED_ = '"(?m)^virile$" "life$"'
before_(MIXED_, 30, 0)
check(m.results_get("alt", MIXED_) == (0, 0), "a regex with one such term too")
check(sum(1 for _l in open(m.CRAFT_RESULTS_FILE, encoding="utf-8")) == 14, "nothing is taken out of the file")
m.CRAFT_RESULTS_FILE = sv_f

# "Find" next to every Pick: 1.5.0 found an orb it had just learned in 8 of 18 tries, because the place has to fit to the pixel
import random, time
from PIL import Image, ImageDraw, ImageEnhance
CELL, GAME_ = 74, (3440, 1440)


def orb_(seed, shift=0):
    """A pretend orb for a cell of 74 by 74 pixels, drawn at four times the size. shift: the same shape in other colours."""
    rnd, big = random.Random(seed), Image.new("RGB", (CELL * 4, CELL * 4), (4, 5, 22))
    d, base = ImageDraw.Draw(big), [rnd.randrange(60, 230) for _ in range(3)]
    base = base[shift:] + base[:shift]
    d.ellipse((50, 50, 250, 250), fill=tuple(base))
    for _ in range(26):
        x, y, r = rnd.randrange(60, 230), rnd.randrange(60, 230), rnd.randrange(8, 40)
        col = tuple(max(0, min(255, c + rnd.randrange(-90, 90))) for c in base)
        if rnd.random() < 0.5:
            d.ellipse((x - r, y - r, x + r // 2, y + r), fill=col)
        else:
            d.polygon([(x, y), (x + r, y + r // 3), (x - r // 2, y + r)], fill=col)
    for _ in range(300):                      # engravings and glints a pixel or two wide, as on the real ones: they are what gets lost
        x, y = rnd.randrange(56, 240), rnd.randrange(56, 240)
        up = rnd.choice((-1, 1)) * rnd.randrange(60, 150)
        d.line((x, y, x + rnd.randrange(-14, 15), y + rnd.randrange(-14, 15)), fill=tuple(max(0, min(255, c + up)) for c in base), width=rnd.randrange(4, 9))
    return big


def tab_(orbs, counts, size=1.0, dx=0, dy=0, light=None):
    """The game's window with the orbs in rows of eight in the stash. Returns the picture and the middle of each orb."""
    pic, at = Image.new("RGB", GAME_, (18, 26, 27)), []
    grain = random.Random(1)
    for _ in range(4000):
        x, y = grain.randrange(1000), grain.randrange(100, 1100)
        pic.paste((grain.randrange(10, 50),) * 3, (x, y, x + grain.randrange(2, 30), y + 2))
    n = round(CELL * size)
    for i, (o, c) in enumerate(zip(orbs, counts)):
        x, y = 70 + dx + (i % 8) * (n + 8), 200 + dy + (i // 8) * (n + 14)
        cell = o.copy()
        ImageDraw.Draw(cell).text((14, 0), str(c), fill="white", font_size=76, stroke_width=6, stroke_fill="black")
        cell = cell.resize((n, n), Image.LANCZOS)
        pic.paste(ImageEnhance.Brightness(cell).enhance(1.25) if light == i else cell, (x, y))
        at.append((x + n // 2, y + n // 2))
    return pic, at


def find_(orbs, i, before, after, area="stash", **now):
    """Learn orb i from one picture, find it in the next."""
    pic, at = tab_(orbs, before)
    pic.crop((at[i][0] - 20, at[i][1] - 20, at[i][0] + 20, at[i][1] + 20)).save(ICON_)
    shot, at = tab_(orbs, after, **now)
    if area == "inventory":
        shot.paste(shot.crop((0, 115, 1000, 1100)), (2430, 700))
        at = [(x + 2430, y + 585) for x, y in at]
    pg.screenshot = lambda region=None: shot.crop((region[0], region[1], region[0] + region[2], region[1] + region[3]))
    return m.find_icons("c_alt_x", area), at


ICON_ = os.path.join(tempfile.mkdtemp(), "c_alt.png")
sv_icon, sv_rect, m._icon_file, m._game_rect = m._icon_file, m._game_rect, lambda xk: ICON_, lambda: (0, 0, *GAME_)
ORBS_ = [orb_(s_) for s_ in range(1, 9)] + [orb_(3, 1), orb_(5, 2)]             # the last two: the shape of another in other colours
OLD_N, NEW_N = [220, 34, 126, 43, 5, 96, 18, 285, 64, 7], [212, 33, 9, 143, 4, 100, 1, 77, 65, 11]
near_ = lambda got, want, by=3: len(got) == len(want) and all(abs(g[0] - w_[0]) <= by and abs(g[1] - w_[1]) <= by for g, w_ in zip(got, want))
t0_ = time.time()
for i in range(len(ORBS_)):
    got_, at_ = find_(ORBS_, i, OLD_N, NEW_N, dx=i % 4, dy=(i * 2) % 3)
    check(near_(got_, [at_[i]]), f"Find in stash, orb {i}, moved by {i % 4} and {(i * 2) % 3} pixels: {got_}, it's at {at_[i]}")
each_ = (time.time() - t0_) / len(ORBS_)
for i, size_ in ((0, 0.87), (4, 0.87), (6, 0.95), (2, 1.15), (7, 0.75), (3, 1.05)):
    got_, at_ = find_(ORBS_, i, OLD_N, NEW_N, size=size_, dx=1)
    check(near_(got_, [at_[i]], 4), f"Find with the orbs drawn at {size_} of the size: {got_}, it's at {at_[i]}")
got_, at_ = find_(ORBS_, 1, OLD_N, NEW_N, light=1)
check(near_(got_, [at_[1]]), f"Find with the mouse on the orb, which lights it up: {got_}")
got_, at_ = find_(ORBS_[:3] + [ORBS_[1]] + ORBS_[4:], 1, OLD_N, NEW_N)
check(near_(got_, [at_[1], at_[3]]), f"Find with two stacks: {got_}, they're at {at_[1]} and {at_[3]}")
got_, at_ = find_(ORBS_, 5, OLD_N, NEW_N, area="inventory", dx=2)
check(near_(got_, [at_[5]]), f"Find in the inventory: {got_}, it's at {at_[5]}")
for i in (0, 2, 4):                          # not there: nothing, never another orb
    pic, at_ = tab_(ORBS_, OLD_N)
    pic.crop((at_[i][0] - 20, at_[i][1] - 20, at_[i][0] + 20, at_[i][1] + 20)).save(ICON_)
    shot_ = tab_([o for k, o in enumerate(ORBS_) if k != i], NEW_N[:-1], dx=1)[0]
    pg.screenshot = lambda region=None: shot_.crop((region[0], region[1], region[0] + region[2], region[1] + region[3]))
    check(m.find_icons("c_alt_x", "stash") == [], f"Find for an orb that isn't there: {m.find_icons('c_alt_x', 'stash')}")
check(each_ < 4, f"Find takes {each_:.1f} s")
m._icon_file, m._game_rect = sv_icon, sv_rect
# "Lifeforce you have": a swap's lifeforce is for each one in the stack, so the note counts items, not crafts ("a stack of 10 is 0 crafts")
swap_, one_ = next(c for c in m.HORTI_CRAFTS if c.get("each")), next(c for c in m.HORTI_CRAFTS if not c.get("each"))
for craft_, n_, says_ in ((swap_, 100, "Enough lifeforce for 100 items: 10 swaps of a stack of 10. The run stops before it runs out."),
                          (swap_, 12, "Enough lifeforce for 12 items: 1 swap of a stack of 10. The run stops before it runs out."),
                          (swap_, 3, "Enough lifeforce for 3 items. The run stops before it runs out."),
                          (swap_, 1, "Enough lifeforce for 1 item. The run stops before it runs out."),
                          (one_, 3, "Enough lifeforce for 3 crafts; the run stops there."),
                          (one_, 1, "Enough lifeforce for 1 craft; the run stops there."),
                          (swap_, 0, "Not enough lifeforce for even one craft."), (one_, None, "")):
    check(m.have_text(craft_, n_) == says_, f"lifeforce note for {n_}: {m.have_text(craft_, n_)!r}")
print("ALL PASSED")
