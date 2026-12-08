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
for k in range(1, 7):
    check(f"table row {k} sums to 1", sum(m.RECOMB_COUNTS[k].values()), 1.0, 0.0001)
print("ALL PASSED" if ok else "FAILURES")
sys.exit(0 if ok else 1)
