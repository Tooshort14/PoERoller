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
rolled_("Orb of Alteration", False, changed=False)        # the same item again, and the next orb works: a roll can come twice (1 in 11 on a Blessed Orb)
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
rows_ = [(r["with"], m.results_item(r["item"]), r["tries"], r["hits"]) for r in own.rows if r["tries"]]
check(rows_ == [("Orb of Alteration", item_, 5, 1), ("Chaos Orb", "Coral Ring, item level 60", 1, 0),
                ("Orb of Alteration", "Coral Ring, item level 60", 1, 1)], f"own results: tries and hits per orb and item ({rows_})")
lines_ = m.results_note("essence", '"life"|at least 1', own.rows + [dict(own.rows[0])], "orb", "the fix-up")
check(len(lines_) == 3 and lines_[0].startswith(f"Your own results for this target with Orb of Alteration and the fix-up on {item_}: 2 in 10 orbs")
      and lines_[1] == "Your own results for this target with Chaos Orb and the fix-up on Coral Ring, item level 60: none in 1 orb so far.", f"own results: one line each ({lines_})")
check(m.results_get("essence", '"life"|at least 1') == (0, 0) and m.results_get("essence", '"life"|at least 1', f"with Chaos Orb and the fix-up on Coral Ring, item level 60") == (1, 0),
      "own results: filed under the orb and the item")
check(m.results_note("alt", "x", [{"with": "", "item": "", "tries": 2, "hits": 0}], "Alteration") == ["Your own results for this target: none in 2 Alterations so far."],
      "own results: nothing known about the orb and the item")
check(m.results_note("alt", "x", [], "Alteration") == [], "own results: nothing tried, no line")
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
        bad_ = [n for n in more_ if find_ and find_.search(n) and n not in {m.craft_term_of(t).lower() for t in m.craft_ts(r, 2)}]
        stale_ += bool(bad_)
        if bool(bad_) != bool(m.craft_loose(old_, cls_)):
            missed_.append((cls_, old_, bad_[:2], m.craft_loose(old_, cls_)))
        if m.craft_loose(m.craft_regex(rows_, key_, 2)[0], cls_):
            wrong_.append((cls_, m.craft_regex(rows_, key_, 2)[0]))
check(stale_ > 50 and not missed_ and not wrong_, f"old regexes with such a piece: {stale_} of them, missed {missed_[:3]}, new ones named too: {wrong_[:3]}")
print("ALL PASSED")
