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
check("1 in 500" in m.results_text(1000, 2, "Alterations"), m.results_text(1000, 2, "Alterations"))
check("none in 50" in m.results_text(50, 0, "crafts"), "none")
print("ALL PASSED")
