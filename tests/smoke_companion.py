# What 1.6.0 took over from the PoE2 app, in the window: the craft luck card, share codes, "Is it safe?" and alerts. Stubbed window, game and
# internet. Run: python tests/smoke_companion.py
import os

HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins for tkinter, the pretend game and the started program come from smoke_app.py
exec(open(os.path.join(HERE, "smoke_app.py"), encoding="utf-8").read().replace("__file__", repr(os.path.join(HERE, "smoke_app.py")))
     .split('\nHIT = "12% increased Pack Size"\n')[0])
import io
import threading
HIT, NEVER = "12% increased Pack Size", [f"bad {i}" for i in range(40)]
MAGIC_ = "Item Class: Rings\nRarity: Magic\nRing\n--------\n{}\n"
pl = a.planner
ok = 0

# the craft luck card (PoE2 0.15.0): after a run that found its target once on one item
cards_, shown_, sv_card, sv_win, sv_thread, sv_file = [], [], m.luck_card, m.LuckCard, m.threading.Thread, m.CRAFT_RESULTS_FILE
Now_ = type("Now", (), {"__init__": lambda s_, target=None, **k: setattr(s_, "t", target), "start": lambda s_: s_.t()})
m.luck_card, m.LuckCard, m.threading.Thread = lambda *x: cards_.append(x) or {"headline": "x"}, lambda app, c: shown_.append(c), Now_
m.CRAFT_RESULTS_FILE = os.path.join(tempfile.mkdtemp(), "results.jsonl")


def lucky_(page, game, rx='"pack size"', **cfg):
    """A run of the pretend game, with what the window does with its messages. Returns the luck cards it made."""
    GAME[0], m._real_click = game, game.click
    for ev in (a.stop_event, a.pause_event):
        ev.clear()
    while not a.q.empty():
        a.q.get_nowait()
    cards_.clear(), shown_.clear()
    base = {"hold": False, "slots": [("Item", MAP, None)], "orbs": dict.fromkeys(m.CRAFT_COUNT_KEYS, ORB), "max": dict.fromkeys(m.CRAFT_COUNT_KEYS, 20), "action": "stop",
            "smart": False, "prep": False, "orb_check": False, "target_class": "", "final_regex": "", "settle_p": 0, "settle_s": 0, "sides": "", "have": {}} if page is a.craft else {
            "ess": ORB, "scour": (30, 30), "item": MAP, "max": 20, "mode": "direct", "chaos": True, "fx_on": False}
    base.update({"stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0, "adv": False, "focus": False, "settle": 0, "budget": None, "regex": rx}, **cfg)
    page.counts = dict.fromkeys(m.CRAFT_COUNT_KEYS, 0)
    page._run(*((m.parse_terms(rx)[0], [], base) if page is a.craft else (m.parse_terms(rx)[0], base)))
    a._poll()
    return list(cards_)


got_ = lucky_(a.craft, Game("bad 1", "bad 2", HIT, "ruined", name="Orb of Alteration", text=MAGIC_))
check(len(got_) == 1 and got_[0][0] == "alt" and got_[0][2]["tries"] == 2 and got_[0][2]["hits"] == 1 and got_[0][3] == "Alteration" and shown_ == [{"headline": "x"}], f"a hit on Alteration crafting ({got_}, {shown_})")
got_ = lucky_(a.essence, Game("bad 1", "bad 2", "bad 3", HIT, "ruined", name="Chaos Orb"))
check(len(got_) == 1 and got_[0][0] == "essence" and got_[0][2]["tries"] == 3 and got_[0][2]["with"] == "Chaos Orb", f"a hit with Chaos Orbs ({got_})")
check(lucky_(a.craft, Game(*NEVER, name="Orb of Alteration", text=MAGIC_)) == [], "no hit, no card")
check(lucky_(a.craft, Game(HIT, "ruined", name="Orb of Alteration", text=MAGIC_)) == [], "the target was on it already: nothing was used")
a.vars["luck_card"].set(False)
check(lucky_(a.craft, Game("bad 1", HIT, "ruined", name="Orb of Alteration", text=MAGIC_)) == [], "switched off in Settings")
a.vars["luck_card"].set(True)
m.DRY["on"] = True
check(lucky_(a.craft, Game("bad 1", HIT, "ruined", name="Orb of Alteration", text=MAGIC_)) == [], "never in a dry run")
m.DRY["on"] = False
WON_ = {"with": "", "item": MAGIC_, "tries": 9, "hits": 1, "won": True, "adv": True}
m.luck_after(a, "alt", '"x"', [dict(WON_, hits=2)], "Alteration")
m.luck_after(a, "alt", '"x"', [WON_, dict(WON_, item="other", tries=1, hits=0)], "Alteration")
m.luck_after(a, "essence", '"x"', [dict(WON_, **{"with": "Chaos Orb"})], "orb", "the fix-up")
m.luck_after(a, "alt", '"x"', [dict(WON_, won=False)], "Alteration")
m.luck_after(a, "alt", '"x"', [dict(WON_, part=True)], "Alteration")
check(cards_ == [], "several hits, another item in between, a fix-up or more tries after the hit: no card")
a._factory = True
m.luck_after(a, "alt", '"x"', [WON_], "Alteration")
check(cards_ == [], "not during a factory run: it could lie over the next click")
a._factory = False
m.luck_after(a, "alt", '"x"', [WON_], "Alteration")
check(len(cards_) == 1, "and after it there is one")
# runs that ended at their limit count as well: without them every card would look lucky (numbers review 2026-12-24)
cards_.clear()
m.CRAFT_RESULTS_FILE = os.path.join(tempfile.mkdtemp(), "results.jsonl")
for _ in range(2):
    check(lucky_(a.essence, Game(*NEVER, name="Chaos Orb"), max=5) == [], "a run without a hit")
got_ = lucky_(a.essence, Game("bad 1", "bad 2", "bad 3", HIT, "ruined", name="Chaos Orb"), max=5)
check(len(got_) == 1 and got_[0][2]["tries"] == 3 and got_[0][-1] == (10, 2), f"three of this run and ten before it ({got_})")
got_ = lucky_(a.essence, Game("bad 1", "bad 2", HIT, "ruined", name="Chaos Orb"), max=5)
check(got_[0][-1] == (0, 0), f"after a hit it starts anew ({got_})")
# a hit that was lost again, and then the limit: the card would count every orb after it as well
SCOUR_ = Game("bad 1", HIT, *NEVER, name="Orb of Alteration", text=MAGIC_)
check(lucky_(a.craft, SCOUR_, action="annul", slots=[("Item", MAP, (0, 0)), ("Item 2", MAP, (0, 1))]) == [], "0 matched at the end: no card")
# clicks that did nothing are no orbs
row_ = m.OwnRuns(type("S_", (), {"waits": 0, "before": "one"})())
row_.item("one")
for text_, hit_ in (("two", False), ("two", False), ("three", False), ("three", False), ("four", True)):
    row_.tried()
    row_.judge(text_, hit_)
    row_.slot.before = text_
check(row_.done()[0]["tries"] == 3 and row_.done()[0]["won"], f"five clicks, three rerolls ({row_.done()})")
row_.tried(), row_.judge("five", False)
check(not row_.done()[0]["won"] and row_.done()[0]["hits"] == 1, "the last one wasn't a hit")
check(row_.done()[0]["adv"] is False, "plain copies: no smart Augmentation was possible, so none is counted")
a.luck = type("Card", (), {"destroy": lambda s_: shown_.append("closed")})()
shown_.clear()
a.dry_begin()
check(shown_ == ["closed"] and a.luck is None, "a new run closes the last card: it stays on top and could lie over an orb")
m.luck_card, m.LuckCard, m.threading.Thread, m.CRAFT_RESULTS_FILE = sv_card, sv_win, sv_thread, sv_file
# share codes (PoE2 0.13.0): a map search, a craft and a plan as one line of text
board_, sv_clip, sv_ask = {"t": ""}, (a.clipboard_clear, a.clipboard_append, pl.clipboard_clear, pl.clipboard_append, a.craft.clipboard_clear, a.craft.clipboard_append), m.messagebox.askyesno
for w_ in (a, pl, a.craft):
    w_.clipboard_clear, w_.clipboard_append = lambda: board_.update(t=""), lambda t: board_.update(t=board_["t"] + t)
said_ = {}
a.regex_status.config = lambda **k: said_.update(k)
sv_presets, sv_builder, sv_text = list(a.presets), a.builder_state, a.regex_text.typed
maps_ = sorted(m.build_rows())
SEARCH_ = '"!of bul|r at t" "m q.*(1[2-9].|[2-9]..)%"'
a.regex_text.typed = SEARCH_
a.builder_state = {"regex": SEARCH_, "avoid": maps_[:2], "want": [maps_[5]], "and": True, "opt10": True, "short": False, "nums": {"Item Quantity": "", "Pack Size": "30"}, "nums_or": False, "want_pieces": ["x"], "odds_on": True}
a.vars["m_pre"].set("2"), a.vars["m_odds_tier"].set("T17"), a.preset_var.set("My maps")
a.copy_code()
code_ = board_["t"]
check(code_.startswith("P1R1-M-") and code_.endswith("~") and "copied" in said_["text"], f"a map search as a code ({code_[:20]}, {said_})")
# somebody else: another regex that was never saved, other picks
a.presets, a.builder_state, a.regex_text.typed = [("Mine", '"mine"')], {"want": [maps_[9]]}, '"not saved anywhere"'
a.vars["m_pre"].set("Any"), a.vars["m_odds_tier"].set("T16")
clip["text"], asked_ = "Try this one " + code_ + " :)", []
m.messagebox.askyesno = lambda *x, **k: asked_.append(x) or False
a.paste_code()
check(len(asked_) == 1 and a.regex_text.typed == '"not saved anywhere"' and a.builder_state == {"want": [maps_[9]]} and len(a.presets) == 1, "it asks first, and No changes nothing")
m.messagebox.askyesno = lambda *x, **k: asked_.append(x) or True
a.paste_code()
check(a.regex_text.typed == SEARCH_ and a.vars["m_pre"].get() == "2" and a.vars["m_odds_tier"].get() == "T17", f"the search is there ({a.regex_text.typed})")
check([n for n, _r in a.presets] == ["Mine", "Before the code", "My maps"] and dict(a.presets)["Before the code"] == '"not saved anywhere"' and a.preset_var.get() == "My maps", f"the player's own regex is kept ({a.presets})")
check(a.builder_state["avoid"] == maps_[:2] and a.builder_state["want"] == [maps_[5]] and a.builder_state["nums"] == {"Pack Size": "30"} and len(a.builder_state["want_pieces"]) == 1 and a.builder_state["want_pieces"] != ["x"],
      f"... with the picks in the builder ({a.builder_state})")
a.paste_code()
check([n for n, _r in a.presets] == ["Mine", "Before the code", "My maps"], "the same code again makes no copy")
# what a stranger could put in a code
for what_, bad_ in (("no regex", {}), ("a regex that isn't text", {"regex": 5}), ("a broken regex", {"regex": '"(("'}), ("a very long one", {"regex": "x" * 5000})):
    clip["text"], asked_[:] = m.ST.make_code("map", bad_), []
    a.paste_code()
    check(a.regex_text.typed == SEARCH_ and not asked_ and said_["foreground"] == m.RED, f"{what_} is refused ({said_})")
got_ = a.clean_map_code({"regex": '"x"', "name": 7, "boxes": {"m_pre": "9", "m_suf": ["1"], "chaos_x": "5", "m_odds_tier": "T3"}, "picks": {"want": "abc", "avoid": [1, "a", None], "nums": {"Pack Size": "5x", "Other": "3"}, "and": 1}})
check(got_[0] == "7" and got_[2] == {"m_odds_tier": "T3"} and got_[3]["want"] == [] and got_[3]["avoid"] == ["a"] and got_[3]["nums"] == {} and got_[3]["and"] is True, f"values of the wrong kind are left out ({got_})")
a.presets, a.builder_state, a.regex_text.typed = sv_presets, sv_builder, sv_text
del a.regex_status.config
# a craft: like an imported one, but the orb limits stay the player's own
cv_ = a.vars
cv_["c_regex"].set('"to maximum life"'), cv_["c_action"].set("regal_exalt"), cv_["c_max"].set(77), cv_["c_max_exalt"].set(3), a.craft.cpreset_var.set("")
a.craft.copy_code()
code_, sv_crafts = board_["t"], list(a.craft_presets)
check(m.ST.read_code(code_, "craft")["regex"] == '"to maximum life"' and "max" not in m.ST.read_code(code_, "craft"), "a craft without its limits")
cv_["c_regex"].set('"other"'), cv_["c_action"].set("stop"), cv_["c_max"].set(500), cv_["c_max_exalt"].set(1)
clip["text"], logs_, sv_log = code_, [], a.craft._log
a.craft._log = lambda t, c=None: logs_.append(t)
a.craft.paste_code()
check(cv_["c_regex"].get() == '"to maximum life"' and cv_["c_action"].get() == "regal_exalt" and cv_["c_max"].get() == 500 and cv_["c_max_exalt"].get() == 1, "loaded, with the player's own limits")
check(len(a.craft_presets) == len(sv_crafts) + 1 and "Regal + Exalt" in logs_[-1], f"... among the saved crafts, and it says what happens after a hit ({logs_})")
clip["text"] = m.ST.make_code("plan", {"regex": "x"})
a.craft.paste_code()
check("Craft planner" in logs_[-1] and len(a.craft_presets) == len(sv_crafts) + 1, f"a plan's code belongs on its own page ({logs_[-1]})")
a.craft._log, a.craft_presets = sv_log, sv_crafts
cv_["c_regex"].set(""), cv_["c_action"].set("stop")
# a plan
pl.cls_var.set("Body Armours"), pl._class_changed(), pl.base_cb.choose("Vaal Regalia"), pl._base_picked()
cv_["pl_regex"].set('"to maximum life" "3.% to fire res"'), cv_["pl_ilvl"].set(86), cv_["pl_need"].set(1), cv_["pl_floors"].set('{"to maximum life": 2}'), cv_["h_o_inf2"].set(True)
pl.copy_code()
code_ = board_["t"]
pl.cls_var.set("Rings"), pl._class_changed()
cv_["pl_regex"].set('"x"'), cv_["pl_ilvl"].set(70), cv_["pl_need"].set(0), cv_["pl_floors"].set("{}"), cv_["h_o_inf2"].set(False)
clip["text"], pl.have = code_, ["something"]
pl.paste_code()
check((pl.cls_var.get(), pl.base_cb.name(), cv_["pl_regex"].get(), cv_["pl_ilvl"].get(), cv_["pl_need"].get(), json.loads(cv_["pl_floors"].get()), cv_["h_o_inf2"].get(), pl.have)
      == ("Body Armours", "Vaal Regalia", '"to maximum life" "3.% to fire res"', 86, 1, {"to maximum life": 2}, True, []), f"a plan there and back ({pl.cls_var.get()}, {pl.base_cb.name()}, {cv_['pl_regex'].get()})")
for bad_ in ({"cls": "Rings"}, {"cls": "Swords of Doom", "regex": '"x"'}, {"cls": "Rings", "regex": '"(("'}, {"cls": ["Rings"], "regex": '"x"'}):
    clip["text"] = m.ST.make_code("plan", bad_)
    try:
        pl.paste_code()
    except Exception as e_:
        check(False, f"{bad_}: {e_!r}")
    check(pl.cls_var.get() == "Body Armours", f"{bad_} changes nothing")
clip["text"] = m.ST.make_code("plan", {"cls": "Rings", "regex": '"to maximum life"', "ilvl": "84", "need": 99, "floors": [1], "infl": 3, "base": 5})
pl.paste_code()
check(pl.cls_var.get() == "Rings" and cv_["pl_ilvl"].get() == 84 and cv_["pl_need"].get() == 0 and cv_["pl_floors"].get() == "{}", "odd values fall back to the normal ones")
cv_["pl_regex"].set(""), cv_["h_o_inf2"].set(False)
a.clipboard_clear, a.clipboard_append, pl.clipboard_clear, pl.clipboard_append, a.craft.clipboard_clear, a.craft.clipboard_append = sv_clip
m.messagebox.askyesno = sv_ask
# the loot filter for the base in the planner
fdir_, sv_folder, said_ = tempfile.mkdtemp(), m.FL.filter_folder, {}
m.FL.filter_folder = lambda: fdir_
open(os.path.join(fdir_, "Mine.filter"), "w").write("Hide\n")
pl.fl_note.config = lambda **k: said_.update(k)
check(pl._filters() == ["Mine", pl.NO_FILTER], f"the player's filters are offered ({pl._filters()})")
pl.write_filter()
check(said_["foreground"] == m.RED and len(os.listdir(fdir_)) == 1, "none picked yet: nothing is written")
pl.cls_var.set("Rings"), pl._class_changed(), pl.base_cb.choose("Opal Ring"), pl._base_picked(), a.vars["pl_ilvl"].set(83), a.vars["h_o_inf1"].set(True)
pl.fl_var.set("Mine"), pl.write_filter()
made_ = open(os.path.join(fdir_, "Mine + RollsOfExile1.filter"), encoding="utf-8").read()
check('"Opal Ring"' in made_ and "ItemLevel >= 83" in made_ and "HasInfluence Shaper\n" in made_ and made_.endswith("Hide\n") and said_["foreground"] == m.GREEN and "Opal Ring" in said_["text"], f"{made_[:300]} {said_}")
pl.fl_var.set(pl.NO_FILTER), pl.write_filter()
check(os.path.exists(os.path.join(fdir_, "RollsOfExile1.filter")), "without a filter of his own")
os.makedirs(os.path.join(fdir_, "OnlineFilters"))
open(os.path.join(fdir_, "OnlineFilters", "G4AtJ5"), "w").write("#name:Theirs\nHide\n")
check(pl._filters() == ["Mine", "Theirs (followed)", pl.NO_FILTER], f"so are the ones he follows on the website ({pl._filters()})")
pl.fl_var.set("Mine"), pl.write_filter()
check("update" not in said_["text"], f"his own file: nothing to explain ({said_})")
pl.fl_var.set("Theirs (followed)"), pl.write_filter()
check(said_["foreground"] == m.GREEN and "Theirs + RollsOfExile1" in said_["text"] and "update" in said_["text"], f"the game updates that filter, but not the copy ({said_})")
m.FL.filter_folder = lambda: None
pl.fl_var.set("Mine"), pl.write_filter()
check(said_["foreground"] == m.RED and "wasn't found" in said_["text"], f"no folder: it says so ({said_})")
m.FL.filter_folder = sv_folder
a.vars["h_o_inf1"].set(False)
# "Is it safe?" (PoE2 0.20.0): what the app does, a check of this copy, the websites it contacts
check(m.NAV_PAGES["Is it safe?"] == "bottom" and m.NAV_ICONS["Is it safe?"], "the page has its place in the menu")
said_, sv_thread, sv_folder = {}, m.threading.Thread, m.TU.check_folder
a.trust.note = type("L", (), {"config": lambda s_, **k: said_.update(k), "grid": lambda s_, **k: None})()
m.threading.Thread = type("Now", (), {"__init__": lambda s_, target=None, **k: setattr(s_, "t", target), "start": lambda s_: s_.t()})
for state_, color_ in (("real", m.GREEN), ("changed", m.RED), ("unknown", m.ORANGE)):
    m.TU.check_folder = lambda folder, version, get=None: (state_, f"{state_} {version} {os.path.basename(folder)}")
    a.trust.check()
    a._poll()
    check(said_.get("fg") == color_ and said_.get("text", "").startswith(f"{state_} {m.APP_VERSION}"), f"the check of this copy: {said_}")
m.TU.check_folder = lambda *x: 1 / 0
a.trust.check()
a._poll()
check(said_["fg"] == m.ORANGE and "division" in said_["text"], f"an error is no verdict ({said_})")
m.threading.Thread, m.TU.check_folder = sv_thread, sv_folder
page_ = a.trust.as_text()
check("own risk" in page_ and "poe.ninja" in page_ and m.APP_VERSION in page_ and m.GGG_NOTICE in page_, page_)
check(not re.search(r"ntfy\.sh/\w", page_), "the player's own address for alerts isn't in the text he can copy")
# alerts: the address counts as his own, and a name in a message never pings anybody
posted_, sv_open, sv_thread = [], m.urllib.request.urlopen, m.threading.Thread
m.threading.Thread = type("Now", (), {"__init__": lambda s_, target=None, **k: setattr(s_, "t", target), "start": lambda s_: s_.t()})
m.urllib.request.urlopen = lambda req, timeout=0: posted_.append(req) or io.BytesIO(b"")
check(m.send_notify("https://discord.com/api/webhooks/1/abc", "@everyone hit") and m.send_notify("https://my.ntfy.example/topic", "hit") and not m.send_notify("nothing", "x"), "sent")
m.threading.Thread, m.urllib.request.urlopen = sv_thread, sv_open
body_ = json.loads(posted_[0].data)
check(body_["content"] == "@everyone hit" and body_["allowed_mentions"] == {"parse": []}, body_)
check(posted_[1].data == b"hit" and m.TU.site_of("my.ntfy.example").name == m.TU.ALERTS, "an address of his own belongs to Your alerts")
print(ok, "checks passed")
