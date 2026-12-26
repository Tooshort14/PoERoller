# Recombinator engine checks against the numbers in the community 3.30 post. Run: python tests/test_recomb.py
import sys, types, os, json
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

def M(s, t, w=1000, want=True, excl=False):
    return {"side": s, "text": t, "w": w, "want": want, "excl": excl}

def close(a, b, tol=0.002):
    return abs(a - b) <= tol

ok = True
def check(name, got, want, tol=0.002):
    global ok
    good = close(got, want, tol)
    ok &= good
    print(("PASS " if good else "FAIL ") + name, round(got, 4), "expected", want)

check("1+1 -> 2 (3.30)", m.recomb_odds([M("P", "a"), M("P", "b")])["p"], 0.04)
check("3 total, keep all 3", m.recomb_odds([M("P", "a"), M("P", "b"), M("P", "c")])["p"], 0.06)
check("pool 1 keeps its mod", m.recomb_odds([M("P", "a")])["p"], 0.47)
# 3.30.0e (November 2026): bench crafts count as exclusive, so two crafted mods are one slot (this model lets both be drawn).
# By hand: pool 2 + 1 = 3 -> 2 mods 43%: P(both wanted) = 2 * 1/4 * 1/3 = 1/6; 3 mods 6%: always both. 0.43/6 + 0.06
check("crafted doubling after 3.30.0e ~13%", m.recomb_doubling_odds(), 0.43 / 6 + 0.06, 0.0005)
# one crafted mod on one item: pool 3, 2 mods: P = 2 * 1/3 * 1/2 = 1/3 -> 0.43/3 + 0.06
check("one crafted mod on one item ~20%", m.recomb_one_craft_odds(), 0.43 / 3 + 0.06, 0.0005)
check("prefix and suffix are independent", m.recomb_odds([M("P", "a"), M("P", "b"), M("S", "c"), M("S", "d")])["p"], 0.0016, 0.0001)
check("pool 4, keep 3 of 4", m.recomb_odds([M("P", "a"), M("P", "b"), M("P", "c"), M("P", "d", want=False)])["p"], 0.075)
check("sqrt weighting", m.recomb_odds([M("P", "hi", 10000), M("P", "lo", 100, want=False)], need=1)["p"], 0.81 * 100 / 110 + 0.04)
same = m.recomb_odds([M("P", "+10 to Strength"), M("P", "+25 to Strength")], need=1)
check("same mod on both items counts once", same["p"], 0.81 + 0.04)
mods = m.recomb_parse_item('{ Prefix Modifier "Heavy" (Tier: 6) }\n+55(50-59) to maximum Life\n{ Master Crafted Suffix Modifier "of X" (Rank: 1) }\n+12 to Strength\n')
check("parse: two mods read", len(mods), 2, 0)
check("parse: crafted flagged", 1.0 if mods[1]["crafted"] and not mods[0]["crafted"] else 0.0, 1.0, 0)

def R(side, t, w=1000): return {"side": side, "text": t, "w": w}
r = m.recomb_route([R("P", "a"), R("P", "b")])
p1 = 0.43 / 3 + 0.06       # one crafted (exclusive) mod on one of the two items
check("route 2 prefixes with a spare crafted mod: combines", r["combines"], 1 / p1, 0.01)
check("route 2 prefixes with a spare crafted mod: items", r["items"], 2 / p1, 0.02)
check("route 2 prefixes: the crafted mod goes on one item only", r["crafts"], 1 / p1, 0.01)
r = m.recomb_route([R("P", "a"), R("P", "b")], allow_craft=False)
check("route 2 prefixes plain: combines", r["combines"], 25.0, 0.5)
check("route 2 prefixes plain: items", r["items"], 50.0, 1.0)
check("route one mod is trivial", 1.0 if m.recomb_route([R("P", "a")]).get("trivial") else 0.0, 1.0, 0)
r = m.recomb_route([R("P", "a"), R("S", "b")])
check("route prefix+suffix finishes", 1.0 if r["combines"] > 0 and r["steps"] else 0.0, 1.0, 0)
r = m.recomb_route([R("P", "a"), R("P", "b"), R("P", "c")])
check("route 3 prefixes is dearer than 2", 1.0 if r["combines"] > 2.5 else 0.0, 1.0, 0)
try:
    m.recomb_route([R("P", "a"), R("P", "b"), R("P", "c"), R("P", "d")]); check("route >3 prefixes refused", 0, 1, 0)
except ValueError:
    check("route >3 prefixes refused", 1, 1, 0)
sp = m.recomb_odds([dict(M("P", "a"), item="A"), dict(M("S", "b"), item="B")], need=1)
check("1p0s+0p1s keeps one 63%", sp["p"], 0.63)
sp = m.recomb_odds([dict(M("P", "a"), item="A"), dict(M("S", "b"), item="B")])
check("1p0s+0p1s never keeps both", sp["p"], 0.0, 0)
check("search terms parse", len(m.RecombTab._terms('"maximum life" "!cold" "fire|cold res"')), 2, 0)
secs = m.base_sections(["Despot Axe", "Abyssal Axe", "Stone Axe", "Apex Cleaver", "Nonexistent Axe"])
check("bases: best tier first", 1.0 if secs[0][1][0][0] == "Apex Cleaver" else 0.0, 1.0, 0)
check("bases: sorted by level inside a tier", 1.0 if [n for n, _l in secs[0][1]] == ["Apex Cleaver", "Despot Axe"] else 0.0, 1.0, 0)
check("bases: unknown base kept last", 1.0 if secs[-1][0] == "No level data" else 0.0, 1.0, 0)
check("bases: levels loaded", len(m.base_levels()) > 900, True, 0)
ns = m.base_table_from_repoe({"a": {"name": "Test Plate", "release_state": "released", "drop_level": 62, "properties": {"armour": {"min": 711, "max": 782}}, "requirements": {"level": 62, "strength": 180}},
                              "b": {"name": "Test Axe", "release_state": "released", "drop_level": 55, "properties": {"physical_damage_min": 81, "physical_damage_max": 121, "attack_time": 800, "critical_strike_chance": 500}, "requirements": {"level": 55}},
                              "c": {"name": "Old", "release_state": "unreleased", "drop_level": 1, "properties": {}, "requirements": {}}})
check("base table: armour text", 1.0 if ns["Test Plate"] == (62, "AR 711-782", "AR 711-782. Needs level 62, 180 Str") else 0.0, 1.0, 0)
check("base table: weapon text", 1.0 if ns["Test Axe"][1] == "Phys 81-121 \u00b7 1.25 APS \u00b7 5% crit" else 0.0, 1.0, 0)
check("base table: unreleased skipped", 1.0 if "Old" not in ns else 0.0, 1.0, 0)
check("base info has stats", 1.0 if m.base_info()["Despot Axe"][1].startswith("Phys") else 0.0, 1.0, 0)
labels, vmap, first, hints = m.base_picker_entries([("g", ["Despot Axe", "Abyssal Axe"], 2)])
check("picker label shows stats", 1.0 if any("Phys 90-122" in l for l in labels) else 0.0, 1.0, 0)
check("picker hint searchable", 1.0 if any("Needs level 66" in h for h in hints.values()) else 0.0, 1.0, 0)
class _Tab(m.RecombTab):
    def __init__(self): pass
PR = {"alt": 0.0, "item": 10.0, "craft": 2.0, "div": 100.0}
cost = m.RecombTab._cost_text({"items": 5.0, "crafts": 5.0}, PR)
check("route cost text", 1.0 if cost == "60 chaos (0.6 Divine)" else 0.0, 1.0, 0)
check("no price, no cost text", 1.0 if m.RecombTab._cost_text({"items": 5.0, "crafts": 5.0}, None) == "" else 0.0, 1.0, 0)
res = [(g, c, m.recomb_route([R("P", "a"), R("P", "b")], g, c)) for g in ("combines", "items") for c in (True, False)]
lines = _Tab()._compare_lines(res, PR)
check("compare lists options and marks cheapest", 1.0 if any("<- cheapest" in t for t, _ in lines) and len(lines) >= 4 else 0.0, 1.0, 0)
check("alts: even pool", m.recomb_alts(100, 1000, 1000), 1 / 0.075, 0.01)
check("alts: cannot roll", 1.0 if m.recomb_alts(0, 1000, 1000) is None else 0.0, 1.0, 0)
wa = [dict(R("P", "phys"), alts=400.0), dict(R("P", "speed"), alts=250.0)]
ra = m.recomb_route(wa)
PRA = {"alt": 0.5, "item": 0.0, "craft": 0.0, "div": 0.0}
ca = m.RecombTab._cost(ra, PRA)
check("alts: total alterations from the pieces", ca[1], sum(n * w["alts"] for _nm, n, w in ra["leaves"]), 0.01)
check("alts: chaos = alts x price", ca[0], ca[1] * 0.5, 0.01)
check("alts: phys costs more than speed", 1.0 if max((w["alts"], n) for _nm, n, w in ra["leaves"])[0] == 400.0 else 0.0, 1.0, 0)
guide = "\n".join(t for t, _ in m.RecombTab._route_lines(ra, wa, "combines", True, PRA))
check("alts: guide shows alterations each", 1.0 if "about 400 Alterations each" in guide and "in total" in guide else 0.0, 1.0, 0)
# --- numbers review of the 3.30.0e change (2026-12-21)
# 1. a wanted exclusive mod and a spare crafted mod share the one exclusive slot: no spare goes on that side
rx = m.recomb_route([dict(R("P", "a"), excl=True), R("P", "b")])
check("wanted exclusive: no spare crafted mod on its side", rx["crafts"], 0.0, 0)
check("wanted exclusive: plain 1 + 1 (4%)", rx["combines"], 25.0, 0.5)
# the page's own wanted list carries "Crafted / exclusive" to the planner
page_mods = [{"side": "P", "text": "+20 to a", "w": 1000.0, "excl": True, "want": True, "item": "A", "alts": None},
             {"side": "P", "text": "+20 to b", "w": 1000.0, "excl": False, "want": True, "item": "B", "alts": None},
             {"side": "P", "text": "+30 to b", "w": 1000.0, "excl": False, "want": True, "item": "A", "alts": None}]
pw = m.recomb_route_wants(page_mods)
check("page wants: exclusive kept, same mod once", 1.0 if [w["excl"] for w in pw] == [True, False] else 0.0, 1.0, 0)
# PoE wiki: the result keeps only one exclusive mod, so two wanted exclusive mods can't both be kept, and a spare
# craft (exclusive too) would compete with a wanted exclusive mod on either side
r2x = m.recomb_route([dict(R("P", "a"), excl=True), dict(R("S", "b"), excl=True)])
check("two wanted exclusive mods: refused", 1.0 if r2x.get("impossible") and "exclusive" in r2x.get("why", "") else 0.0, 1.0, 0)
# a spare (exclusive too) is kept out of every combine that holds the wanted exclusive mod, and only those:
# combines without it may still use spares (third review: switching spares off for the whole plan cost 10-16x)
wx = [dict(R("P", "+10 to Exclusive Thing"), excl=True), R("P", "+10 to Bravo"), R("S", "+10 to Charlie"),
      R("S", "+10 to Delta")]
r1x = m.recomb_route(wx)
with_ex = [st for st in r1x["steps"] if st["kind"] == "combine" and "Exclusive" in st["x"] + st["y"]]
check("no spare in a combine with the exclusive mod", 1.0 if with_ex and not any("spare" in st["x"] + st["y"] for st in with_ex) else 0.0, 1.0, 0)
check("spares still used where the exclusive mod isn't", 1.0 if r1x["crafts"] > 0 else 0.0, 1.0, 0)
check("far fewer combines than with no spares at all", 1.0 if r1x["combines"] < m.recomb_route(wx, allow_craft=False)["combines"] / 3 else 0.0, 1.0, 0)
rnx = m.recomb_route([dict(R("P", "+10 to Exclusive Thing"), excl=True), R("S", "+10 to Bravo")])
check("exclusive prefix + one suffix: refused with the reason", 1.0 if rnx.get("impossible") and "exclusive" in rnx.get("why", "") else 0.0, 1.0, 0)
cmp_x = _Tab()._compare_lines([(g, c, m.recomb_route(wx, g, c)) for g in ("combines", "items") for c in (True, False)], None)
check("compare labels a route by the crafts it uses", 1.0 if not any("with a spare" in t and " 0 bench crafts" in t for t, _ in cmp_x) else 0.0, 1.0, 0)
# 2. weights count: sqrt weights 10, 10 and 31.62 (the craft); 2 kept (43%): 2 x 10/51.62 x 10/41.62; 3 kept (6%)
w100 = 0.43 * 2 * (10 / 51.6228) * (10 / 41.6228) + 0.06
check("one craft with two weight-100 mods ~10%", m.recomb_one_craft_odds(100), w100, 0.0005)
mods_a = [{"side": "P", "text": "a", "w": 100.0, "want": True, "item": "A"},
          {"side": "P", "text": "b", "w": 100.0, "want": True, "item": "B"}]
adv = "\n".join(t for t, _tag in m.RecombTab._advice(None, mods_a, m.recomb_odds(mods_a)))
check("tip uses the player's weights (about 10%)", 1.0 if "about 10%" in adv and "about 20%" not in adv else 0.0, 1.0, 0)
check("tip: doubling is no better, no model number as fact", 1.0 if "no better" in adv and "compete" not in adv else 0.0, 1.0, 0)
# 3. a blank price is unknown, never 0
PRB = {"alt": 0.5, "item": None, "craft": None, "div": None}
cb = m.RecombTab._cost(ra, PRB)
check("blank prices listed as unpriced", 1.0 if cb[2] == ["items", "bench crafts"] else 0.0, 1.0, 0)
check("blank prices: only the priced part is added", cb[0], cb[1] * 0.5, 0.01)
cbt = m.RecombTab._cost_text(ra, PRB)
check("blank prices: cost text says at least", 1.0 if cbt.startswith("at least") and "no price for items, bench crafts" in cbt else 0.0, 1.0, 0)
wb = [dict(R("P", "phys"), alts=None), dict(R("P", "speed"), alts=250.0)]
cbb = m.RecombTab._cost(m.recomb_route(wb), {"alt": 0.5, "item": 1.0, "craft": 1.0, "div": None})
check("a piece without an Alterations count is unpriced", 1.0 if "pieces with no Alts count" in cbb[2] else 0.0, 1.0, 0)
lines_b = _Tab()._compare_lines(res, PRB)
check("compare with blank prices ranks by combines, not cost", 1.0 if any("blank" in t for t, _ in lines_b) else 0.0, 1.0, 0)
# 5. an in-between combine that keeps the spare too still made the piece: the spare comes off at the bench
r3 = m.recomb_route([R("P", "a"), R("P", "b"), R("P", "c")])
mid = [st for st in r3["steps"] if st["kind"] == "combine" and not st["final"] and "spare" in st["x"] + st["y"]]
check("in-between combine with a spare counts the spare-kept result (pool 3)", mid[0]["p"] if mid else 0.0, 0.43 / 3 + 0.06, 0.0005)
check("removing the spare is counted (Orbs of Scouring)", 1.0 if r3.get("removals", 0) > 0 else 0.0, 1.0, 0)
g3 = "\n".join(t for t, _ in m.RecombTab._route_lines(r3, [R("P", "a"), R("P", "b"), R("P", "c")], "combines", True, None))
check("steps say how to take the spare off", 1.0 if "Orb of Scouring" in g3 else 0.0, 1.0, 0)
check("the bench option's name", 1.0 if "Remove Crafted Mods" in g3 and "Modifiers" not in g3 else 0.0, 1.0, 0)
g_pr = "\n".join(t for t, _ in m.RecombTab._route_lines(ra, wa, "combines", True, PRB))
check("no double qualifier on a partial cost", 1.0 if "roughly at least" not in g_pr and "about at least" not in g_pr else 0.0, 1.0, 0)
check("blank Alts count named as such", 1.0 if "Alts count" in m.RecombTab._cost_text(m.recomb_route(wb), {"alt": 0.5, "item": 1.0, "craft": 1.0, "div": None}) else 0.0, 1.0, 0)
lines_c = _Tab()._compare_lines([(g, c, m.recomb_route([R("P", "a"), R("P", "b"), R("P", "c")], g, c)) for g in ("combines", "items") for c in (True, False)], None)
check("compare mentions the Scouring orbs", 1.0 if any("Scouring" in t for t, _ in lines_c) else 0.0, 1.0, 0)
# 6. the bench adds one crafted mod: no piece needs a spare prefix and a spare suffix
r22 = m.recomb_route([R("P", "a"), R("P", "b"), R("S", "c"), R("S", "d")])
both = [st for st in r22["steps"] if "spare prefix + spare suffix" in " ".join(str(v) for v in st.values())]
check("no piece needs two bench crafts", len(both), 0, 0)
ch = {"cat": "Essence", "title": "A", "exp": 33.0, "crafts": 400.0, "p": 0.0025, "extra": []}
fa = {"cat": "Fossil", "title": "B", "exp": 50.0, "crafts": 40.0, "p": 0.025, "extra": []}
sm = {"cat": "Fossil", "title": "C", "exp": 34.0, "crafts": 390.0, "p": 0.0026, "extra": []}
pf_ = m.plan_fastest([ch, fa, sm])
check("fastest shown when quicker and dearer", 1.0 if pf_ and pf_[1] is fa and pf_[0] is ch else 0.0, 1.0, 0)
check("fastest hidden when gap small", 1.0 if m.plan_fastest([ch, sm]) is None else 0.0, 1.0, 0)
check("fastest hidden when cheapest is also fastest", 1.0 if m.plan_fastest([fa, ch]) is None else 0.0, 1.0, 0)
mn = lambda c: f"{c:.0f}c"
st = m.plan_next_steps({"cat": "Fracture route", "title": "T", "extra": [],
                        "stages": ((20.0, "x", {"essence": "Screaming Essence of Greed", "mod": "+# to maximum Life"}, 0.1),
                                   (30.0, "y", {"horti_i": 2}, 0.05), "Life")}, "Open tab.", mn, {2: "Reforge cold"})
check("steps: fracture route ordered", 1.0 if len(st) == 5 and st[0] == "Open tab." and "Fracturing Orb" in st[2] else 0.0, 1.0, 0)
check("steps: names the essence and the mod", 1.0 if "Use Screaming Essence of Greed" in st[1] and "maximum Life" in st[1] and "10 tries" in st[1] else 0.0, 1.0, 0)
check("steps: names the bench craft", 1.0 if 'use "Reforge cold"' in st[4] else 0.0, 1.0, 0)
st2 = m.plan_next_steps({"cat": "Essence", "title": "Use X", "p": 0.08, "exp": 12.0, "essence": "Deafening Essence of Zeal", "mod": "Cast Speed", "extra": []}, "", mn)
check("steps: essence plan", 1.0 if len(st2) == 2 and "Deafening Essence of Zeal" in st2[0] and "Cast Speed" in st2[0] and "Ctrl+Alt+C" in st2[1] else 0.0, 1.0, 0)
st3 = m.plan_next_steps({"cat": "Essence", "title": "Use X", "p": 0.08, "exp": 12.0, "essence": "E", "mod": "M", "extra": []}, "", mn, None, "Shaper and Elder")
check("steps: influence note first", 1.0 if len(st3) == 3 and st3[0].startswith("Your item is Shaper and Elder influenced") else 0.0, 1.0, 0)
st4 = m.plan_next_steps({"cat": "Influence Exalt", "title": "T", "p": 0.2, "exp": 100.0, "infl_ex": "Hunter", "tries": 5.0, "extra": []}, "", mn)
check("steps: influence exalt named", 1.0 if "Hunter's Exalted Orb" in st4[0] and "5 tries" in st4[0] else 0.0, 1.0, 0)
# --- Craft planner tier floors (T1 only, T3 or better...)
raws = []
cn_ring = {n: int(k) for k, n in m.horti_data()["names"].items()}["Rings"]
ring_pool = m.HortiPool(cn_ring, 0, 84)
ring_lab = lambda i: {"IncreasedLife": "+(100-114) to maximum Life", "IncreasedMana": "+(60-64) to maximum Mana",
                      "ColdResistance": "+(46-48)% to Cold Resistance"}.get(ring_pool.entries[i][0], ring_pool.entries[i][0])
sets_r, _av, _det, _un = m.plan_wants('"maximum life" "!maximum mana" "cold res"', ring_pool, ring_lab, raws)
check("planner terms are kept beside their sets", 1.0 if raws == ["maximum life", "cold res"] and len(sets_r) == 2 else 0.0, 1.0, 0)
check("floors read from the saved text", 1.0 if m.plan_floors('{"a": 1, "b": "3", "c": 0}') == {"a": 1, "b": 3} else 0.0, 1.0, 0)
check("bad saved floors are no floors", 1.0 if m.plan_floors("{oops") == {} and m.plan_floors("[1]") == {} else 0.0, 1.0, 0)
wt = m.plan_want_tiers([["g1"], ["g1", "g2"]], ["x", "y"], {"x": 2})
check("a mod two terms match takes the looser floor", 1.0 if wt == {"g1": None, "g2": None} else 0.0, 1.0, 0)
wt = m.plan_want_tiers([["g1"], ["g1", "g2"]], ["x", "y"], {"x": 2, "y": 3})
check("floors accept every better tier", 1.0 if wt == {"g1": {1, 2, 3}, "g2": {1, 2, 3}} else 0.0, 1.0, 0)
# rings at item level 84 have 8 life tiers of weight 1000 each, so T1 only is about 1 in 8 of any life tier
p_any = m.horti_simulate(ring_pool, "chaos", {"IncreasedLife": None}, need=1, trials=120000, min_trials=120000, rel_err=0.0001, time_cap=60)["p"]
p_t1 = m.horti_simulate(ring_pool, "chaos", {"IncreasedLife": {1}}, need=1, trials=120000, min_trials=120000, rel_err=0.0001, time_cap=60)["p"]
check("T1 only is about 1/8 of any life tier (8 equal tiers)", p_t1 / p_any, 1 / 8, 0.01)
# --- fossils, by the PoE wiki's table (Fossil page, read 2026-12-21): each fossil changes a mod once
check("Prismatic: x6 on elemental, fire, cold or lightning", m.fossil_factor("Prismatic Fossil", {"fire", "resistance"}), 6.0, 0)
check("Prismatic: no physical ailment mods", m.fossil_factor("Prismatic Fossil", {"physical", "ailment", "bleed"}), 0.0, 0)
check("Prismatic: physical without ailment untouched", m.fossil_factor("Prismatic Fossil", {"physical", "damage"}), 1.0, 0)
check("Corroded: x10 on chaos ailment", m.fossil_factor("Corroded Fossil", {"chaos", "ailment", "poison"}), 10.0, 0)
check("Corroded: once, not x100, with bleed and poison", m.fossil_factor("Corroded Fossil", {"physical", "chaos", "ailment", "bleed", "poison"}), 10.0, 0)
check("Corroded: no lightning mods (even without the elemental tag)", m.fossil_factor("Corroded Fossil", {"lightning", "damage"}), 0.0, 0)
check("Bound: once for a minion aura mod", m.fossil_factor("Bound Fossil", {"minion", "aura"}), 10.0, 0)

check("Aetheric: x0.15 on attack mods", m.fossil_factor("Aetheric Fossil", {"attack", "damage"}), 0.15, 0)
check("Opulent: no tagless mods", m.fossil_factor("Opulent Fossil", set()), 0.0, 0)
rings_i = {n: int(k) for k, n in m.horti_data()["names"].items()}["Rings"]
fpool = m.HortiPool(rings_i, 0, 84)
fp = m.fossil_pool(fpool, ["Prismatic Fossil"])
cold_i, cold_f = fpool.by_group["ColdResistance"], fp.by_group["ColdResistance"]
check("Prismatic on rings: cold resistance weight x6", fp.entries[cold_f][3] / fpool.entries[cold_i][3], 6.0, 0.0001)
# a fossil scales every tier of a mod, so "T1 only" keeps its share of the mod (1 in 8 for ring cold res: 8 equal tiers)
fpp = m.fossil_pool(fpool, ["Prismatic Fossil"])
pa = m.horti_simulate(fpp, "chaos", {"ColdResistance": None}, need=1, trials=120000, min_trials=120000, rel_err=0.0001, time_cap=60)["p"]
p1 = m.horti_simulate(fpp, "chaos", {"ColdResistance": {1}}, need=1, trials=120000, min_trials=120000, rel_err=0.0001, time_cap=60)["p"]
check("Prismatic: T1 cold res is still 1 in 8 of any cold res", p1 / pa, 1 / 8, 0.012)
# --- a pool entry is found by its own name: an influenced copy of a normal group gets its influence in the name, so
# the planner can tell "attack speed" from the Shaper one (both were looked up as the last entry before)
# Attack modifiers come up half as often on caster weapons (generation weights in the game data, RePoE 3.30.0.6; Path of Building
# multiplies them in the same way). Sums of all weights at item level 100, worked out from that data
def weights_(cls_, base_, ilvl_=100):
    ci_ = next(int(k) for k, n in m.horti_data()["names"].items() if n == cls_)
    vi_ = next(i for i, v in enumerate(m.horti_data()["c"][str(ci_)]["v"]) if base_ in v[1])
    return m.HortiPool(ci_, vi_, ilvl_, (), base_)


for cls_, base_, pre_, suf_ in (("Rune Daggers", "Ezomyte Dagger", 65582, 64190), ("Sceptres", "Void Sceptre", 68444, 67905),
                                ("Wands", "Imbued Wand", 64986, 66842), ("Staves", "Eclipse Staff", 78020, 78575)):
    p_ = weights_(cls_, base_)
    check(f"{cls_}: weight of all prefixes", sum(x[3] for x in p_.entries if x[1] == "P"), pre_, 0.5)
    check(f"{cls_}: weight of all suffixes", sum(x[3] for x in p_.entries if x[1] == "S"), suf_, 0.5)
of_ = lambda p_, g: next(x[3] for x in p_.entries if x[0] == g)
check("attack modifiers: half on a caster wand", of_(weights_("Wands", "Imbued Wand"), "LocalPhysicalDamagePercent"),
      of_(weights_("Wands", "Somatic Wand"), "LocalPhysicalDamagePercent") / 2, 0)
check("... in full on a claw", of_(weights_("Claws", "Imperial Claw"), "LocalPhysicalDamagePercent"), of_(weights_("Wands", "Kinetic Wand"), "LocalPhysicalDamagePercent"), 0)
check("... and on a warstaff", of_(weights_("Warstaves", "Judgement Staff"), "LocalPhysicalDamagePercent"), 2 * of_(weights_("Warstaves", "Eventuality Rod"), "LocalPhysicalDamagePercent"), 0)

# The Alteration odds of the item regex editor have a weights table of their own (tools/build_alt_odds.py). It was from an older game
# version than the planner's pools, which come from the same game data: on every base the two have to add up to the same
m.craft_data()
alt_, classes_ = m.craft_weights()["t"], m._craft_cache["classes"]
check("Alteration odds: weights of game version 3.30", float(str(m.craft_weights().get("v"))[:4] == "3.30"), 1, 0)
off_, n_ = [], 0
for ci_, c_ in m.horti_data()["c"].items():
    for vi_, v_ in enumerate(c_["v"]):
        for base_ in v_[1]:
            p_ = m.HortiPool(int(ci_), vi_, 100, (), base_)
            sums_ = tuple(sum(e[3] for e in p_.entries if e[1] == s_) for s_ in "PS")
            n_ += 1
            if base_ != "Avian Slippers" and sums_ not in {tuple(sum(w for _l, w in t_.get("", {}).get(s_, [])) for s_ in "PS") for t_ in alt_[ci_].values()}:
                off_.append((classes_[int(ci_)], base_, sums_))
check(f"Alteration odds: same total weights as the planner's pools on {n_} bases {off_[:4]}", len(off_), 0, 0)


def row_(cls, typ, side=None, src="Regular"):
    return next(r for r in m.craft_data()[0][cls] if r[4] == typ and r[2] == src and side in (None, r[3]))


def odds_(rows, mode="any", ilvl=86, sub="", tiers=9):
    return m.craft_calc(rows, {m.craft_row_key(r): "want" for r in rows}, tiers, mode, ilvl, sub).get("q", 0)


check("Alteration odds: Dexterity on claws has half its old weight", m.craft_odds(row_("Claws", "Dexterity"), 100)[0], 4500, 0)
check("... an influence's modifier takes the weights of its own item type", m.craft_odds(row_("Belts", "MaximumLifeIncreasePercent", src="Elder"), 100)[0],
      sum(e[3] for e in m.HortiPool(24, 0, 100, (2,)).entries if e[5] == 2 and e[0].startswith("MaximumLifeIncreasePercent")), 0)
minion_, attack_, spell_ = row_("Wands", "MinionDamageOnWeapon"), row_("Wands", "LocalPhysicalDamagePercent"), row_("Wands", "WeaponSpellDamage")
subs_, first_ = m.craft_base_types("Wands")
check("wands: the editor asks which kind and starts with caster wands", float(len(subs_) == 3 and first_ == "Caster wands" == subs_[0]), 1, 0)
named_ = {k: next(x for x in subs_ if x.startswith(k)) for k in ("Caster", "Attack", "Minion")}
check("... minion modifiers can only roll on the minion ones", float([bool(m.craft_odds(minion_, 86, named_[k])[0]) for k in ("Caster", "Attack", "Minion")] == [False, False, True]), 1, 0)
check("... spell damage can't roll on the attack ones", float([bool(m.craft_odds(spell_, 86, named_[k])[0]) for k in ("Caster", "Attack", "Minion")] == [True, False, True]), 1, 0)
check("... physical damage has twice the weight on the attack ones", m.craft_odds(attack_, 86, named_["Attack"])[0], 2 * m.craft_odds(attack_, 86, named_["Caster"])[0], 1)
check("claws: nothing to ask", float(m.craft_base_types("Claws") == ([], "")), 1, 0)
subs_, first_ = m.craft_base_types("Helmets")
check(f"helmets: base types have readable names {subs_}", float(first_ == "All base types" == subs_[0] and "Ward (Runic)" in subs_ and not any("not_for" in x for x in subs_)), 1, 0)
# picks are saved under the sheet's own text for a row, base column included: another text there and the pick is silently gone
# (helmets, gloves and boots, 83 rows, found before release 2026-12-23)
import base64, zlib
raw_ = json.loads(zlib.decompress(base64.b64decode("".join(m._CRAFT_DATA_B64))))
names_ = {m.craft_row_key(r) for rs in m.craft_data()[0].values() for r in rs}
gone_ = [k for r in raw_["f"] for k in (f"{r[2]}|{r[3]}|{r[4]}|{r[1]}",) if k not in names_]
check(f"saved picks are still found ({len(gone_)} of {len(raw_['f'])} are not, e.g. {gone_[:1]})", len(gone_), 0, 0)
# "Shorten names" looked only at the names in the list (tier 1 and 2), so its regex found lower tiers and other stats too: boots with
# 35% movement speed were "hel", which is in "of the Whelpling" as well (298 of 1,290 stats, number check 2026-12-23)
wrong_, unsaid_, tried_ = [], [], 0
for ci_, cls_ in m.horti_data()["names"].items():
    rows_ = m.craft_data()[0].get(cls_, [])
    if cls_ in m.CRAFT_CLUSTERS or not rows_:
        continue
    every_ = {n for e in m.horti_data()["c"][ci_]["m"] for n in e[6]}
    for r in (r for r in rows_ if r[2] not in ("Essence", "Veiled", "Delve (Fossil)")):
        for tiers_ in (1, 2):
            rx_, shared_ = m.craft_regex(rows_, {m.craft_row_key(r): "want"}, tiers_, "any", True)
            if not rx_:
                continue
            tried_ += 1
            picked_ = {m.craft_term_of(t) for t in m.craft_ts(r, tiers_)}
            find_ = m.parse_terms(rx_, m.craft_match_text)[0][0]
            other_ = [n for n in every_ - picked_ if find_.search(f'{{ Prefix Modifier "{n}" (Tier: 5) }}\n1 to #')]
            if other_ or not all(find_.search(f'{{ Prefix Modifier "{n}" (Tier: 1) }}\n1 to #') for n in picked_):
                wrong_.append((cls_, rx_, sorted(picked_), other_))
check(f"shortened names match only the picked affixes: {len(wrong_)} of {tried_} regexes don't, e.g. {wrong_[:2]}", len(wrong_), 0, 0)
# modifiers of Shaper's and Elder's items were missing in that list: critical strike multiplier on a rune dagger was "tru", which is also in "Controlled Destruction"
# (game data of 3.30.0f, 2026-12-25)
gems_ = {}
for cls_, line_ in (("Rune Daggers", "socketed gems are supported by level # controlled destruction support"), ("Wands", "grants level # convocation"), ("Rings", "grants level # herald of ice")):
    gems_[cls_] = line_ in m.craft_weights()["n"][str(m._craft_cache["classes"].index(cls_))]
check(f"the names that a short piece must not hit have the gem modifiers, too ({gems_})", float(all(gems_.values())), 1.0, 0)
# cluster jewels, as the game writes them: "1 Added Passive Skill is Unholy Grace \u2014 Unscalable Value" (16 of 16 notables on the owner's jewels).
# "Unspeakable Gifts" became "uns", which is in that mark, so a run stopped at any notable (number check 2026-12-23)
wrong_, unsaid_, tried_ = [], [], 0
block_of_ = lambda r, t, i: (f'{{ {"Prefix" if r[3] == "P" else "Suffix"} Modifier "{t[2]}" (Tier: {i}) \u2014 Damage }}\n{t[0]}' + (" \u2014 Unscalable Value" if "Added Passive Skill is" in t[0] else ""))
for cls_ in m.CRAFT_CLUSTERS:
    for en_ in m.craft_data()[1][cls_]:
        rows_ = [r for r in m.craft_data()[0][cls_] if r[1] in ("", "All") or en_ in r[1].split("; ")]
        blocks_ = {(m.craft_row_key(r), i): block_of_(r, t, i) for r in rows_ for i, t in enumerate(r[6:10], 1) if t}
        for r in rows_:
            for tiers_ in ({1}, {1, 2}, {3}, {4}):
                rx_, shared_ = m.craft_regex(rows_, {m.craft_row_key(r): "want"}, tiers_, "any", True, m.craft_data()[1][cls_])
                find_, tried_ = m.parse_terms(rx_, m.craft_match_text)[0][0], tried_ + 1
                mine_ = [(m.craft_row_key(r), r[6:10].index(t) + 1) for t in m.craft_ts(r, tiers_)]
                hits_ = [k for k, b in blocks_.items() if k not in mine_ and find_.search(b)] if find_.search("\n".join(b for k, b in blocks_.items() if k not in mine_)) else []
                if not all(find_.search(blocks_[k]) for k in mine_) or hits_ and not shared_:
                    (unsaid_ if hits_ and all(blocks_[k].split('"')[1] in blocks_[mine_[0]] for k in hits_) else wrong_).append((cls_, en_, rx_, r[6][0][:60], hits_[:2]))
check(f"cluster jewels: {len(wrong_)} of {tried_} regexes match other modifiers, e.g. {wrong_[:2]}", len(wrong_), 0, 0)
check(f"... and a name that two modifiers have is said so ({len(unsaid_)} aren't, e.g. {unsaid_[:1]})", len(unsaid_), 0, 0)
check("abyss jewels: each jewel by itself", float(m.craft_base_types("Abyss Jewels")[0][:2] == ["All base types", "Murderous Eye Jewel"]), 1, 0)
# two tiers of one stat that both need item level 1 are two tiers: tier 1 alone is half of it (it was counted as both)
block_ = row_("Abyss Jewels", "SpellBlockChanceIfHitRecently")
check("abyss jewels: spell block after a hit, tier 1 and 2", odds_([block_], 86, sub="Hypnotic Eye Jewel", tiers=1) / odds_([block_], 86, sub="Hypnotic Eye Jewel", tiers=2), 500 / 750, 1e-9)
check("... on a ranged jewel tier 1 is the rarer one", odds_([block_], 86, sub="Searching Eye Jewel", tiers=1) / odds_([block_], 86, sub="Searching Eye Jewel", tiers=2), 250 / 750, 1e-9)
# the table has every jewel and flask, so a stat either has odds or can't roll
unknown_ = [(cls_, r[4]) for cls_ in ("Jewels", "Abyss Jewels", "Utility Flasks", "Life Flasks") for r in m.craft_data()[0][cls_] if r[2] == "Regular"
            for v in [""] + m.craft_base_types(cls_)[0] if m.craft_odds(r, 86, v) is None]
check(f"jewels and flasks: no stat without an answer ({len(unknown_)}, {unknown_[:3]})", len(unknown_), 0, 0)
check("abyss jewels: the stat is in the list once", sum(r[4] in ("SpellBlockChanceIfHitRecently", "AbyssSpellDodgeAndDodgeChanceIfHitRecentlyJewel") for r in m.craft_data()[0]["Abyss Jewels"]), 1, 0)
# no base type picked: the average of those that can roll it, not of all of them (energy shield on an armour helmet is no try at all), and
# each counts for as many bases as it has: 2 odd body armours weighed as much as 20 ordinary ones of a kind
es_, life_ = row_("Helmets", "LocalBaseEnergyShieldAndLife"), row_("Helmets", "IncreasedLife")
count_ = m.craft_weights()["b"][str(classes_.index("Helmets"))]
each_ = {v: x for v, x in ((v, odds_([es_], sub=v)) for v in subs_[1:]) if x}
mean_ = lambda d: sum(count_[v] * x for v, x in d.items()) / sum(count_[v] for v in d)
check(f"no base type picked: the average of the {len(each_)} that can roll it", odds_([es_]) * (len(each_) == 3), mean_(each_), 1e-9)
check("... the list says the same", m.craft_odds(es_, 86)[1], mean_({v: m.craft_odds(es_, 86, v)[1] for v in each_}), 1e-9)
calc_ = lambda want_, mode="any", ilvl=86, sub="", **k: m.craft_calc(want_, {m.craft_row_key(r): "want" for r in want_}, 2, mode, ilvl, sub, **k)
check("... and the window can say which those are", float(dict(calc_([es_])["per"]) == {v: odds_([es_], sub=v, tiers=2) for v in each_}), 1, 0)
# modifiers of one group are never together on an item, whatever their weights say (number check 2026-12-23)
trap_, spell2_ = row_("Jewels", "TrapDamageForJewel"), row_("Jewels", "SpellDamageForJewel")
got_ = calc_([trap_, spell2_], "all", sub="Cobalt Jewel")
check(f"jewels: trap damage and spell damage are never together ({got_.get('error')})", float(got_["q"] == 0 and "never" in got_.get("error", "")), 1, 0)
chaos_, light_ = row_("Staves", "GlobalIncreaseChaosSpellSkillGemLevel"), row_("Staves", "GlobalIncreaseLightningSpellSkillGemLevel")
fin_ = lambda held, fins, mode="all", ilvl=86, sub="", tiers=2: m.craft_finish(held + fins, {m.craft_row_key(r): "want" for r in held}, fins, tiers, ilvl, sub, mode)
check("Regal: a second modifier of the same group never lands", fin_([chaos_], [light_])["p_re"], 0, 0)
check("... nor do two of one group from the Regal and the Exalt", fin_([row_("Staves", "IncreasedMana")], [chaos_, light_])["p_re"], 0, 0)
# full craft on "All base types": only a base that can have every picked stat counts
evas_, flat_ = row_("Body Armours", "LocalEvasionAndEnergyShield"), row_("Body Armours", "LocalEnergyShield")
got_ = calc_([evas_], also=[flat_])
check(f"full craft: no base has both, so there are no odds ({got_.get('error')})", float(got_["q"] == 0 and "base type" in got_.get("error", "") and fin_([evas_], [flat_])["p_re"] == 0), 1, 0)
hybrid_ = row_("Body Armours", "LocalBaseEnergyShieldAndLife")
check("... else both parts are of the bases that have both", float({v for v, _q in calc_([hybrid_], also=[flat_])["per"]} == {"Int (Energy Shield)", "Str/Dex/Int"}), 1, 0)
# Regal odds against the planner's pools, which come from another table: every modifier of a held one's group is out of the draw
off_, cases_ = [], 0
for cls_ in ("Claws", "Staves", "Amulets", "Belts", "Bows", "Sceptres"):
    pool_ = m.HortiPool(classes_.index(cls_), 0, 86)
    rows_ = [(r, pool_.index_of(r[4], r[3])) for r in m.craft_data()[0][cls_] if r[2] == "Regular"]
    rows_ = [(r, i) for r, i in rows_ if i is not None and pool_.entries[i][3] == m.craft_picked(r, "", 99, 86)]      # else it holds more than this row
    for a_, i in rows_:
        for b_, j_ in rows_:
            if a_ is b_:
                continue
            left_ = sum(e[3] for k_, e in enumerate(pool_.entries) if pool_.excl[k_] != pool_.excl[i])
            want_ = 0 if pool_.excl[i] == pool_.excl[j_] else pool_.entries[j_][3] / left_
            got_, cases_ = m.craft_finish([a_, b_], {m.craft_row_key(a_): "want"}, [b_], 99, 86), cases_ + 1
            if not close(got_["p_regal"], want_, 1e-6):
                off_.append((cls_, a_[4], b_[4], got_["p_regal"], want_))
check(f"Regal odds match the planner's pools in {cases_} pairs (off: {off_[:2]})", len(off_), 0, 0)
# one of several is enough: the item holds only the one it hit, so the others can still come from the Regal
life2_, mana2_, str_ = row_("Amulets", "IncreasedLife"), row_("Amulets", "IncreasedMana"), row_("Amulets", "Strength")
one_ = [fin_([x], [str_], tiers=9)["p_regal"] for x in (life2_, mana2_)]
check("Regal odds after ANY ONE of two stats are between those after each", float(min(one_) <= fin_([life2_, mana2_], [str_], mode="any", tiers=9)["p_regal"] <= max(one_)), 1, 0)
# OR: a wanted stat that can't roll here (another base, a tier that needs a higher item level) doesn't take the others with it
check("OR with a stat that can't roll on this base", odds_([life_, es_], sub="Str (Armour)"), odds_([life_], sub="Str (Armour)"), 1e-9)
t1_ = row_("Helmets", "ColdResistance")                                    # its best tier needs item level 84
check("... or at this item level", odds_([life_, t1_], ilvl=70, sub="Str (Armour)", tiers=1), odds_([life_], ilvl=70, sub="Str (Armour)", tiers=1), 1e-9)
check("... unless none of them can", odds_([t1_], ilvl=70, sub="Str (Armour)", tiers=1), 0, 0)
check("AND with a stat that can't roll: no odds", odds_([row_("Helmets", "ColdResistance"), es_], "all", sub="Str (Armour)"), 0, 0)
# a flask is made with Alterations too
check("flasks have odds", float((m.craft_odds(next(r for r in m.craft_data()[0]["Utility Flasks"] if r[2] == "Regular"), 86) or (0,))[0] > 0), 1, 0)

p_sh = m.HortiPool(cls_g := {n: int(k) for k, n in m.horti_data()["names"].items()}["One Hand Swords"], 0, 86, {1, 2})
check("every entry is found by its own name", 1.0 if all(p_sh.by_group[e[0]] == i for i, e in enumerate(p_sh.entries)) else 0.0, 1.0, 0)
check("the normal entry keeps its group name", 1.0 if any(e[0] == "IncreasedAttackSpeed" and e[5] == 0 for e in p_sh.entries)
      and any(e[0] == "IncreasedAttackSpeed (Shaper)" and e[5] == 1 for e in p_sh.entries) else 0.0, 1.0, 0)
check("index_of finds an influenced entry by group, side and influence",
      1.0 if p_sh.entries[p_sh.index_of("IncreasedAttackSpeed", "S", 2)][5] == 2 else 0.0, 1.0, 0)
# every item type, base and influence: no two entries share a name (a prefix and a suffix of one group too, e.g.
# abyss jewels' minion regeneration, or gloves' two Crusader leech-rate mods), and index_of finds each one
dup_pools, miss_idx = [], 0
hd = m.horti_data()
for k_, nm_ in hd["names"].items():
    nv_ = max((len(ws) for e in hd["c"][k_]["m"] for _l, ws in e[4]), default=1)
    for vi_ in range(nv_):
        for inf_ in ((), (1,), (2,), (3,), (1, 2, 3)):
            p_ = m.HortiPool(int(k_), vi_, 100, set(inf_))
            if len(p_.by_group) != p_.n:
                dup_pools.append((nm_, vi_, inf_))
            miss_idx += sum(1 for i, e in enumerate(p_.entries) if p_.index_of(p_.data_group[i], e[1], e[5]) != i)
check("no two pool entries share a name, any item type, base or influence", float(len(dup_pools)), 0.0, 0)
check("index_of finds every entry by its data group, side and influence", float(miss_idx), 0.0, 0)
# a mod has one name in every pool of its item type (any base, influence or item level): "Find the best base"
# and saved rows carry names from one base to another (jewels' DamageForm#0 is a suffix on Crimson, a prefix on
# Viridian)
two_names = []
for k_, nm_ in hd["names"].items():
    nv_ = max((len(ws) for e in hd["c"][k_]["m"] for _l, ws in e[4]), default=1)
    seen_ = {}
    for vi_ in range(nv_):
        for inf_ in ((), (1,), (2,), (3,), (1, 2, 3)):
            for lv_ in (40, 84, 100):
                p_ = m.HortiPool(int(k_), vi_, lv_, set(inf_))
                for i, e in enumerate(p_.entries):
                    seen_.setdefault((p_.data_group[i], e[1], e[5]), set()).add(e[0])
    two_names += [(nm_, key, sorted(v)) for key, v in seen_.items() if len(v) > 1]
check("one name per mod in every pool of its item type", float(len(two_names)), 0.0, 0)
fp_ = m.fossil_pool(m.HortiPool({n: int(k) for k, n in hd["names"].items()}["Rings"], 0, 84), ["Scorched Fossil"])
i_fr = fp_.index_of("FireResistance", "S", 0)
check("a fossil pool finds its mods by data group too", 1.0 if i_fr is not None and fp_.entries[i_fr][0] == "FireResistance" else 0.0, 1.0, 0)
cls_aj = {n: int(k) for k, n in hd["names"].items()}["Abyss Jewels"]
aj = m.HortiPool(cls_aj, 3, 84)
import poe1_tiertext as TT_
tt_aj = TT_.tier_text()[str(cls_aj)]
sets_aj, _a, _d, _u = m.plan_wants('"minions regenerate"', aj, lambda i: (tt_aj.get(
    f"{aj.data_group[i]}|{aj.entries[i][1]}|{aj.entries[i][5]}") or [["", aj.entries[i][0]]])[0][1] or aj.entries[i][0])
check("a stat that rolls as a prefix or a suffix is wanted either way",
      1.0 if sets_aj and sorted(aj.entries[aj.by_group[g]][1] for g in sets_aj[0]) == ["P", "S"] else 0.0, 1.0, 0)
# --- pools only hold mods the game data says can roll there: RePoE 3.30.0.6 has no elder "chance to Bleed" suffix on
# two-hand swords (its elder tag is 2h_sword_elder; the mod spawns on sword_elder = one-hand swords)
cls_ = {n: int(k) for k, n in m.horti_data()["names"].items()}
p2h = m.HortiPool(cls_["Two Hand Swords"], 0, 100, {2})
p1h = m.HortiPool(cls_["One Hand Swords"], 0, 100, {2})
check("elder bleed suffix not on two-hand swords", 1.0 if not any(e[0] == "LocalChanceToBleed" and e[5] == 2 for e in p2h.entries) else 0.0, 1.0, 0)
check("elder bleed suffix still on one-hand swords", 1.0 if any(e[0] == "LocalChanceToBleed" and e[5] == 2 for e in p1h.entries) else 0.0, 1.0, 0)
# Crusader's Exalted Orb on a ring (item level 86): one random Crusader mod by weight. Crit chance is 3 tiers of 500
# out of 10400, so any tier is 1500/10400 (14.4%)
cru = m.HortiPool({n: int(k) for k, n in m.horti_data()["names"].items()}["Rings"], 0, 86, {3})
crit = [[cru.entries[cru.index_of("CriticalStrikeChanceIncrease", "S", 3)][0]]]
check("influence exalt: any tier", m.plan_infl_exalt_p(cru, crit, {}, [], [], 1, 3), 1500 / 10400, 1e-9)
# a mod on the item blocks its whole group, the Crusader copy of it too: on a one-hand sword with the normal
# physical/accuracy hybrid the Crusader pool is 9100, not 10150 (numbers review 2026-12-21)
ohs = m.HortiPool({n: int(k) for k, n in m.horti_data()["names"].items()}["One Hand Swords"], 0, 86, {3})
hyb = "LocalIncreasedPhysicalDamagePercentAndAccuracyRating"
blocked = {ohs.excl[i] for i, x in enumerate(ohs.entries) if x[0] == hyb}
tot_right = sum(x[3] for i, x in enumerate(ohs.entries) if x[5] == 3 and ohs.excl[i] not in blocked)
want_one = next(x[0] for i, x in enumerate(ohs.entries) if x[5] == 3 and ohs.excl[i] not in blocked)
w_one = ohs.entries[ohs.by_group[want_one]][3]
check("influence exalt: a group on the item is out of the pool, every copy of it",
      m.plan_infl_exalt_p(ohs, [[want_one]], {}, [hyb], [], 1, 3), w_one / tot_right, 1e-9)
check("influence exalt: that pool is 9100", float(tot_right), 9100.0, 0)
# it fills an open slot: with three prefixes on the ring only a suffix can come, with three suffixes no suffix can
def cru_total(sides, on=()):
    bl = {cru.excl[cru.by_group[g]] for g in on}
    return sum(x[3] for i, x in enumerate(cru.entries) if x[5] == 3 and x[1] in sides and cru.excl[i] not in bl)
pre3, suf3 = ([x[0] for x in cru.entries if x[1] == s_ and not x[5] and x[0] != "CriticalStrikeChanceIncrease"][:3] for s_ in "PS")
check("influence exalt: three prefixes on the item", m.plan_infl_exalt_p(cru, crit, {}, pre3, [], 1, 3), 1500 / cru_total("S", pre3), 1e-9)
check("influence exalt: three suffixes on it", 1.0 if m.plan_infl_exalt_p(cru, crit, {}, suf3, [], 1, 3) is None else 0.0, 1.0, 0)
check("influence exalt: a base without prefixes", m.plan_infl_exalt_p(cru, crit, {}, [], [], 1, 3, slots=(0, 6)), 1500 / cru_total("S"), 1e-9)
check("influence exalt: the two sides together", float(cru_total("PS")), 10400.0, 0)
# a mod already on the item (fractured, or kept) meets a floor only at an accepted tier. Ring life (3.30.0.6):
# T4 is +(55-69), so a fractured +60 life is T4 and can't meet "T1 only"; rings have no other life mod
GAME_RING = ("Item Class: Rings\nRarity: Rare\nX\nTwo-Stone Ring\n--------\nItem Level: 84\n--------\n"
             "+60 to maximum Life (fractured)\n+40% to Cold Resistance\n")
ring84 = m.HortiPool(cn_ring, 0, 84)
check("the tiers of a copied item's mods", 1.0 if m.plan_item_tiers(GAME_RING, ring84, cn_ring, 0) .get("IncreasedLife") == 4
      else 0.0, 1.0, 0)
check("weak: a mod on the item below its floor", 1.0 if m.plan_weak({"IncreasedLife": 4, "ColdResistance": 1},
      {"IncreasedLife": {1}, "ColdResistance": {1, 2}}) == {"IncreasedLife"} else 0.0, 1.0, 0)
check("weak: a floor on a mod whose tier couldn't be read isn't met", 1.0 if m.plan_weak({}, {"IncreasedLife": {1}},
      ["IncreasedLife"]) == {"IncreasedLife"} else 0.0, 1.0, 0)
# the item already has every wanted stat only when each one is at an accepted tier
two = [["IncreasedLife"], ["ColdResistance"]]
on_it = ["IncreasedLife", "ColdResistance"]
check("has it all: below a floor, no", 1.0 if not m.plan_has_all(two, [], 2, on_it, {"IncreasedLife": 4, "ColdResistance": 1},
      {"IncreasedLife": {1}, "ColdResistance": None}) else 0.0, 1.0, 0)
check("has it all: no floor, yes", 1.0 if m.plan_has_all(two, [], 2, on_it, {"IncreasedLife": 4},
      {"IncreasedLife": None, "ColdResistance": None}) else 0.0, 1.0, 0)
check("has it all: an unread tier under a floor, no", 1.0 if not m.plan_has_all(two, [], 2, on_it, {},
      {"IncreasedLife": {1, 2}, "ColdResistance": None}) else 0.0, 1.0, 0)
# an item read in the game is read like a build's item: +300 armour and +90 life are flat armour and flat life, not
# the armour/life hybrid, so the wanted stats made from it never ask for the hybrid (numbers review 2026-12-21)
import poe1_pobcraft as PCB_
GAME_GP = ("Item Class: Body Armours\nRarity: Rare\nX\nGlorious Plate\n--------\nItem Level: 86\n--------\n"
           "+300 to Armour\n+90 to maximum Life\n+40% to Cold Resistance\n")
gp_ci, gp_vi, _b = PCB_.find_base(PCB_.game_item(GAME_GP), PCB_.base_index(m.horti_data()))
gp_pool = m.HortiPool(gp_ci, gp_vi, 86)
read_gp = m.plan_item_read(GAME_GP, gp_pool, gp_ci, gp_vi)
check("an item's mods read the build crafter's way", 1.0 if read_gp and sorted(gp_pool.data_group[gp_pool.by_group[g]]
      for g in read_gp[0]) == ["BaseLocalDefences#3", "ColdResistance", "IncreasedLife"] and read_gp[1] is None else 0.0, 1.0, 0)
read_ring = m.plan_item_read(GAME_RING, ring84, cn_ring, 0)
check("... and its fractured mod", 1.0 if read_ring and read_ring[1] == "IncreasedLife" and read_ring[2]["IncreasedLife"] == 4 else 0.0, 1.0, 0)
check("text that can't be read that way: None", 1.0 if m.plan_item_read("nothing here", ring84, cn_ring, 0) is None else 0.0, 1.0, 0)
# a bench craft is on the item too (it takes a slot), but it has no rolled tier, so it doesn't meet a floor
read_cr = m.plan_item_read(GAME_RING + "+28% to Fire Resistance (crafted)\n", ring84, cn_ring, 0)
check("a bench craft is one of the item's mods", 1.0 if read_cr and "FireResistance" in read_cr[0] and "FireResistance" in read_cr[3]
      and "FireResistance" not in read_cr[2] else 0.0, 1.0, 0)
wl3 = m.plan_weak_lines({"have": ["FireResistance"], "frac": None, "want": {"FireResistance": {1}}, "have_tiers": {},
                         "have_crafted": ["FireResistance"]}, lambda g: "+(46-48)% to Fire Resistance")
check("why: a bench craft", 1.0 if wl3 and "bench craft" in wl3[0] else 0.0, 1.0, 0)
# the plan says why a mod on the item doesn't count: its tier, or that its tier couldn't be read
wl = m.plan_weak_lines({"have": ["IncreasedLife"], "frac": "ColdResistance", "want": {"IncreasedLife": {1}, "ColdResistance": {1, 2}},
                        "have_tiers": {"IncreasedLife": 4}}, lambda g: {"IncreasedLife": "+(100-114) to maximum Life",
                                                                         "ColdResistance": "+(46-48)% to Cold Resistance"}[g])
check("why: below the floor, with its tier", 1.0 if any("T4" in x and "maximum Life" in x for x in wl) else 0.0, 1.0, 0)
check("why: a kept mod can be rerolled away", 1.0 if any("maximum Life" in x and "reroll" in x and "blocks" not in x
      for x in wl) else 0.0, 1.0, 0)
check("why: a fractured mod whose tier couldn't be read stays", 1.0 if any("couldn't be read" in x and "Cold Resistance" in x
      and "fractured" in x and "can't be changed" in x for x in wl) else 0.0, 1.0, 0)
wl2 = m.plan_weak_lines({"have": ["H"], "frac": None, "want": {"H": set()}, "have_tiers": {"H": 2}}, lambda g: "the hybrid")
check("why: a mod whose roll can't reach the wanted value at any tier", 1.0 if wl2 and "any tier" in wl2[0]
      and "below a tier it can't roll" not in wl2[0] else 0.0, 1.0, 0)
# weak mods count only in a simulation of the player's own item, never on a fresh base the plan starts from
check("weak: the player's fractured mod", 1.0 if m.plan_sim_weak(
      {"IncreasedLife"}, {"have": [], "fracture": "IncreasedLife"}, "IncreasedLife") == ["IncreasedLife"] else 0.0, 1.0, 0)
check("weak: a fracture the plan makes on a fresh base", 1.0 if m.plan_sim_weak(
      {"IncreasedLife"}, {"have": [], "fracture": "IncreasedLife"}, None) == [] else 0.0, 1.0, 0)
check("weak: a kept mod in a craft on the item", 1.0 if m.plan_sim_weak(
      {"IncreasedLife"}, {"have": ["IncreasedLife"]}, None) == ["IncreasedLife"] else 0.0, 1.0, 0)
sim_kw = dict(need=1, trials=20000, min_trials=20000, rel_err=0.0001, time_cap=60, fracture="IncreasedLife")
check("a fractured life at an accepted tier meets the stat", m.horti_simulate(ring84, "chaos", {"IncreasedLife": {1}}, **sim_kw)["p"], 1.0, 0)
check("a fractured life below the floor never meets it (its group is blocked)",
      m.horti_simulate(ring84, "chaos", {"IncreasedLife": {1}}, weak=["IncreasedLife"], **sim_kw)["p"], 0.0, 0)
# what a planned craft sells for is searched at the worst tier the plan accepts (it searched T1 rolls for an
# "any tier" plan, live 2026-12-21). Ring life at item level 84 (3.30.0.6): any tier starts at +3, T2 at +85
rg_ = m.HortiPool(cn_ring, 0, 84)
check("sell price: any tier = the lowest roll", 1.0 if m.plan_sell_labels(rg_, cn_ring, 0, [["IncreasedLife"]], {"IncreasedLife": None})
      == [["+(3-9) to maximum Life"]] else 0.0, 1.0, 0)
check("sell price: T2 or better = T2", 1.0 if m.plan_sell_labels(rg_, cn_ring, 0, [["IncreasedLife"]], {"IncreasedLife": {1, 2}})
      == [["+(85-99) to maximum Life"]] else 0.0, 1.0, 0)
def ck_(name, good):
    check("sell price: " + name, 1.0 if good else 0.0, 1.0, 0)
# a tier only an essence reaches (above the item level's rolls) stays in the search (numbers review 2026-12-21)
rg80 = m.HortiPool(cn_ring, 0, 80)
top_ = next(e for e in rg80.entries if not e[5] and min(t[2] for t in e[4]) > 1)
got_ = m.plan_sell_labels(rg80, cn_ring, 0, [[top_[0]]], {top_[0]: {1}})
ck_("a tier above the item level is kept", got_ and got_[0] and got_[0][0])
# a stat with no game text (cluster jewels) uses the planner's own label; it never drops out silently
ck_("no game text = the planner's label", m.plan_sell_labels(rg_, cn_ring, 0, [["NotAMod"]], {}, labels=[["+(9-10) Some / stat"]])
    == [["+(9-10) Some and stat (its tiers' rolls are not known)"]])       # never searched: the label is T1
ck_("no text at all = the term itself", m.plan_sell_labels(rg_, cn_ring, 0, [["NotAMod"]], {}, terms=["some stat"])
    == [["some stat (its tiers' rolls are not known)"]])
# "any tier" of a stat a hybrid also gives, lower than the plain mod: the cost counts the hybrid, so the search must
sw_ = next(int(k) for k in m.horti_data()["c"] if m.HortiPool(int(k), 0, 84).by_group.get("LocalPhysicalDamagePercent") is not None
           and any(e[0].startswith("LocalIncreasedPhysicalDamagePercentAndAccuracyRating") for e in m.HortiPool(int(k), 0, 84).entries))
ps_ = m.HortiPool(sw_, 0, 84)
hy_ = next(e[0] for e in ps_.entries if e[0].startswith("LocalIncreasedPhysicalDamagePercentAndAccuracyRating"))
got_ = m.plan_sell_labels(ps_, sw_, 0, [["LocalPhysicalDamagePercent", hy_]], {}, terms=["increased physical damage"])[0]
ck_("a hybrid's lower roll counts too", len(got_) == 2 and all("Physical" in t and "Accuracy" not in t for t in got_))
# a fractured T1 is on every finished item, so it is searched at T1
ck_("a fractured mod at its own tier", m.plan_sell_labels(rg_, cn_ring, 0, [["IncreasedLife"]], {"IncreasedLife": None},
                                                         frac="IncreasedLife", have_tiers={"IncreasedLife": 1}) == [["+(100-114) to maximum Life"]])
# only a hybrid's wanted line: a chest with armour and no life is not a life chest
ck_("only the wanted line of a hybrid", m.plan_sell_lines("+(20-32) to Armour / +(18-23) to maximum Life", "maximum life")
    == "+(18-23) to maximum Life")
# "T2 or better" of a stat two mods can give needs the lowest item level either one starts its T2-or-better at
check("floor item level: the lowest that can roll it", m.plan_floor_level([[80, 75, 68], [86, 84]], 2), 75, 0)
check("floor item level: a mod with fewer tiers counts all of them", m.plan_floor_level([[86]], 3), 86, 0)
check("floor item level: no floor needs nothing", m.plan_floor_level([[80, 75]], None), 0, 0)
# with floors as values: the lowest item level of any accepted tier (body armour T1 life: flat life's 86, the
# hybrid's T1 at 78 can't meet it)
check("floor item level from accepted tiers", m.plan_floor_need({"A": [86, 81, 73], "B": [78, 62]}, {"A": {1}, "B": set()}), 86, 0)
check("floor item level: the lowest accepted tier", m.plan_floor_need({"A": [86, 81], "B": [78, 62]}, {"A": {1, 2}, "B": {1}}), 78, 0)
# a T1-only floor on the Crusader ring crit counts its T1 only: 500/10400 (4.8%), not 1500/10400
check("influence exalt: the tier floor counts", m.plan_infl_exalt_p(cru, crit, {crit[0][0]: {1}}, [], [], 1, 3),
      500 / 10400, 1e-9)
# two wanted stats, one already on the item but below its floor: one exalt can't finish the item
cold_g = cru.entries[cru.index_of("ColdResistance", "S", 0)][0]
check("influence exalt: never on a fractured item (Conqueror's Exalted Orbs can't be used on one)",
      1.0 if m.plan_infl_exalt_p(cru, crit, {}, [], [], 1, 3, frac="ColdResistance") is None else 0.0, 1.0, 0)
check("influence exalt: a mod below its floor isn't met", 1.0 if m.plan_infl_exalt_p(
    cru, [[cold_g], crit[0]], {}, [cold_g], [], 2, 3, weak={cold_g}) is None else 0.0, 1.0, 0)
check("influence exalt: ... and is met at an accepted tier", m.plan_infl_exalt_p(cru, [[cold_g], crit[0]], {}, [cold_g], [], 2, 3),
      m.plan_infl_exalt_p(cru, crit, {}, [cold_g], [], 1, 3), 1e-12)

for k in range(1, 7):
    check(f"table row {k} sums to 1", sum(m.RECOMB_COUNTS[k].values()), 1.0, 0.0001)
print("ALL PASSED" if ok else "FAILURES")
sys.exit(0 if ok else 1)
