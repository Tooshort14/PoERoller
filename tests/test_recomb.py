# Recombinator engine checks against the numbers in the community 3.30 post. Run: python tests/test_recomb.py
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
check("crafted doubling ~40%", m.recomb_doubling_odds(), 0.40)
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
check("route 2 prefixes with doubling: combines", r["combines"], 2.5, 0.01)
check("route 2 prefixes with doubling: items", r["items"], 5.0, 0.01)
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
st4 = m.plan_next_steps({"cat": "Influence Exalt", "title": "T", "p": 0.2, "exp": 100.0, "infl_ex": "Hunter", "extra": []}, "", mn)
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
for k in range(1, 7):
    check(f"table row {k} sums to 1", sum(m.RECOMB_COUNTS[k].values()), 1.0, 0.0001)
print("ALL PASSED" if ok else "FAILURES")
sys.exit(0 if ok else 1)
