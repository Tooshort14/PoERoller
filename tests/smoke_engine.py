# The Damage check: Path of Building's engine in a process of its own, and the page that asks it. Stubbed window; the engine is the real one when the
# library "lupa" is installed (it is in requirements.txt), and a stand-in for everything that can go wrong. The builds in tests/builds were made
# for this test with the engine itself. Run: python tests/smoke_engine.py
import os

HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins for tkinter, the pretend game and the started program come from smoke_app.py
exec(open(os.path.join(HERE, "smoke_app.py"), encoding="utf-8").read().replace("__file__", repr(os.path.join(HERE, "smoke_app.py")))
     .split('\nHIT = "12% increased Pack Size"\n')[0])
import threading as threads
import poe1_build as PB_
EN, ok = m.EN, 0
CODE = {n: open(os.path.join(HERE, "builds", n + ".txt"), encoding="utf-8").read().strip() for n in ("melee", "jewels", "old_tree")}


def item(name, base, *mods, rarity="RARE", implicits=0):
    return f"Rarity: {rarity}\n{name}\n{base}\nItem Level: 84\nImplicits: {implicits}\n" + "\n".join(mods)


COPIED = """Item Class: Rings
Rarity: Rare
Storm Grip
Amethyst Ring
--------
Item Level: 84
--------
+20% to Chaos Resistance (implicit)
--------
Adds 11 to 21 Physical Damage to Attacks
+78 to maximum Life
+44% to Fire Resistance
+12% to Cold Resistance
"""
DETAILED = """Item Class: Rings
Rarity: Rare
Storm Grip
Amethyst Ring
--------
Item Level: 84
--------
{ Implicit Modifier \u2014 Chaos, Resistance }
+20(17-23)% to Chaos Resistance (implicit)
--------
{ Prefix Modifier "Flaring" (Tier: 2) \u2014 Damage, Physical, Attack }
Adds 11(11-15) to 21(22-26) Physical Damage to Attacks
{ Prefix Modifier "Rotund" (Tier: 4) \u2014 Life }
+78(70-79) to maximum Life
{ Suffix Modifier "of the Volcano" (Tier: 3) \u2014 Elemental, Fire, Resistance }
+44(42-45)% to Fire Resistance
{ Master Crafted Suffix Modifier "of Craft" (Rank: 1) \u2014 Elemental, Cold, Resistance }
+12(11-15)% to Cold Resistance (crafted)
"""
WORN = item("Dread Loop", "Ruby Ring", "+30% to Fire Resistance", "+75 to maximum Life", "Adds 9 to 15 Physical Damage to Attacks", "+45% to Cold Resistance", implicits=1)

# ----- the numbers in words
now = {"CombinedDPS": 1000, "TotalEHP": 5000, "Life": 4000, "FireResist": 75, "MissingFireResist": 0, "ReqStr": 100, "Str": 120, "ManaUnreserved": 10}
new = {"CombinedDPS": 1100, "TotalEHP": 4500, "Life": 3900, "FireResist": 61, "MissingFireResist": 14, "ReqStr": 100, "Str": 90, "ManaUnreserved": -5}
check([round(x, 6) for x in EN.verdict(now, new)] == [10.0, -10.0], "damage and survivability in percent")
check([EN.percent(x) for x in (None, 0.01, 4.24, -12.0, 1234.5)] == ["unknown", "no change", "+4.2%", "-12.0%", "+1,234%"], "and how they are written")
check(EN.rows(now, new) == [("Life", 4000, 3900, ""), ("Fire resistance", 75, 61, "%"), ("Strength", 120, 90, "")], "what changes")
check(EN.warnings(now, new) == ["Your fire resistance falls to 61% (14% under the cap).", "You'd be 10 Strength short for your gear or gems.",
                                "You'd be 5 mana short for what you reserve: an aura would switch off."], str(EN.warnings(now, new)))
check(EN.warnings(new, new) == [], "nothing is said about what was so before")
check(EN.warnings({"FireResist": 80, "MissingFireResist": 0}, {"FireResist": 76, "MissingFireResist": 0}) == ["Your fire resistance falls to 76%, because its maximum gets lower."], "a lower maximum costs something, too")
check(EN.warnings({"FireResist": 75}, {"FireResist": 61}) == ["Your fire resistance falls to 61%."], "without the engine's word on the maximum nothing is made up")
check(EN.damage({"MinionDPS": 5, "CombinedDPS": 9}) == 5 and EN.damage({"AverageDamage": 7}) == 7 and EN.damage({}) == 0.0, "which number is the damage")
check(EN.verdict({}, {"CombinedDPS": 5}) == (None, None), "nothing to compare with: unknown, not 0")
check(EN.middle("+(100-119) to maximum Life / Regenerate (1.5-2.5) Life per second") == "+110 to maximum Life\nRegenerate 2 Life per second", "a modifier in the middle of its range")
check(EN.middle("Adds (11-15) to (22-26) Physical Damage to Attacks") == "Adds 13 to 24 Physical Damage to Attacks", "with two ranges")
check([x[1:] for x in EN.ranking({"CombinedDPS": 100, "TotalEHP": 1}, [{"CombinedDPS": 104}, False, {"CombinedDPS": 109}, {"CombinedDPS": 100}], [("P", "a"), ("S", "b"), ("S", "c"), ("P", "d")], 0)]
      == [("S", "c"), ("P", "a")], "the best line first, without those that do nothing or can't be read")
check(EN.check({"Life": 100.0, "Mana": 50.0, "Armour": 7.0}, {"Life": 100.4, "Mana": 60, "Evasion": 1}) == (2, [("Mana", 50.0, 60)]), "the code's numbers against the engine's")

# ----- the engine itself
real = EN.missing() == ""
if not real:
    check(EN.missing() == "library", f"the packed files are there ({EN.missing()})")
    print("the library lupa isn't installed here: the tests with the real engine are left out")


def asked(method, *args, patience=60):
    """Asks and waits: (answer, error)."""
    got, here = [], threads.Event()
    method(*args, lambda r, err: (got.append((r, err)), here.set()))
    check(here.wait(patience), "the engine answers")
    return got[0]


if real:
    xml = {k: PB_.decode(c) for k, c in CODE.items()}
    en = EN.Engine()
    r, err = asked(en.load, xml["melee"])
    check(not err and en.version, f"the engine reads a build ({err})")
    n, apart = EN.check(EN.saved_numbers(xml["melee"]), r["now"])
    check(n >= 10 and not apart, f"and gives the numbers that are in its code ({n}, {apart})")
    check(sorted(r["slots"]) == ["Amulet", "Body Armour", "Boots", "Helmet", "Ring 1", "Weapon 1", "Weapon 2"] and r["slots"]["Ring 1"]["base"] == "Ruby Ring", str(r["slots"]))
    check(r["tree"] == "3_30" and r["uncounted"] == [] and r["average"] is False, "its tree, and nothing that isn't counted")
    r, err = asked(en.ask, "item", {"text": WORN})
    one = next(p for p in r["places"] if p["slot"] == "Ring 1")
    check([p["slot"] for p in r["places"]] == ["Ring 1", "Ring 2"] and one["old"].startswith("Dread Loop"), "a ring fits in two places")
    check(EN.verdict(r["now"], one["new"]) == (0.0, 0.0) and not EN.rows(r["now"], one["new"]), "the item you wear changes nothing")
    two = next(p for p in r["places"] if p["slot"] == "Ring 2")
    check(two["old"] == "" and min(EN.verdict(r["now"], two["new"])) > 0, "a second one in the empty place helps")
    r, err = asked(en.ask, "item", {"text": COPIED})
    one = next(p for p in r["places"] if p["slot"] == "Ring 1")
    check(EN.warnings(r["now"], one["new"]) == ["Your cold resistance falls to 33% (42% under the cap)."] and ("Chaos resistance", -60, -40, "%") in EN.rows(r["now"], one["new"]),
          f"an item copied in the game: {EN.rows(r['now'], one['new'])}")
    detailed, _err = asked(en.ask, "item", {"text": DETAILED})
    check(detailed["places"] == r["places"] and detailed["left"] == [], "the detailed copy (Ctrl+Alt+C) gives the same")
    # the maximum isn't 75 for everybody (found 2026-12-25: the app asked the engine for a number that it doesn't have, and took 75)
    r, err = asked(en.ask, "item", {"text": item("Hot One", "Ruby Ring", "+1% to maximum Fire Resistance")})
    one = next(p for p in r["places"] if p["slot"] == "Ring 1")
    check(f"Your fire resistance falls to {one['new']['FireResist']:.0f}% ({76 - one['new']['FireResist']:.0f}% under the cap)." in EN.warnings(r["now"], one["new"]), f"a ring with +1% to the maximum: {EN.warnings(r['now'], one['new'])}")
    high, low = (next(p["new"] for p in asked(en.ask, "item", {"text": item("Hot One", "Ruby Ring", "+200% to Fire Resistance", f"+{k}% to maximum Fire Resistance")})[0]["places"] if p["slot"] == "Ring 1") for k in (5, 1))
    check((high["FireResist"], low["FireResist"]) == (80, 76) and "Your fire resistance falls to 76%, because its maximum gets lower." in EN.warnings(high, low), f"from 80% to 76% ({EN.warnings(high, low)})")
    # a weapon for both hands takes the off hand away, in the numbers and in the words. So does a bow (Path of Building leaves the shield on there)
    held = asked(en.load, xml["melee"])[0]["slots"]["Weapon 2"]["name"]
    for kind, weapon in (("a two-handed sword", "Exquisite Blade"), ("a staff", "Maelstr\u00f6m Staff"), ("a bow", "Thicket Bow")):
        r, err = asked(en.ask, "item", {"text": item("Big One", weapon, "Adds 100 to 200 Physical Damage", implicits=0)})
        one = r["places"][0]
        check([p["slot"] for p in r["places"]] == ["Weapon 1"] and one["off"] == held and (r["now"].get("EffectiveBlockChance") or 0) > 0 and not (one["new"].get("EffectiveBlockChance") or 0),
              f"{kind}: {held} comes off ({one['off']!r}, block {r['now'].get('EffectiveBlockChance')} -> {one['new'].get('EffectiveBlockChance')})")
    # a wand only goes with another wand (Path of Building knows that rule for its own drop-downs, not for the numbers): beside a shield it stays
    def holding(*two):
        """The melee build with other things in its hands: (main hand, off hand), None leaves what is there."""
        x = xml["melee"]
        for id_, base in zip(("1", "2"), two):
            if base:
                x = re.sub(rf'(<Item id="{id_}">).*?(</Item>)', lambda mt_: f"{mt_[1]}\nRarity: RARE\nHeld Thing\n{base}\nImplicits: 0\n+60 to maximum Life\n{mt_[2]}", x, flags=re.S)
        return x
    for main_, off_, new_, why_ in (("Imbued Wand", "Imbued Wand", "Void Sceptre", "wand"), ("Void Sceptre", "Void Sceptre", "Imbued Wand", "wand"), ("Imbued Wand", "Imbued Wand", "Prophecy Wand", ""),
                                    ("Void Sceptre", "Void Sceptre", "Platinum Kris", ""), (None, None, "Imbued Wand", "")):
        was_ = asked(en.load, holding(main_, off_))[0]
        one = next(p for p in asked(en.ask, "item", {"text": item("New One", new_, "+60 to maximum Life", implicits=0)})[0]["places"] if p["slot"] == "Weapon 1")
        check("Weapon 2" in was_["slots"] and one["why"] == why_ and bool(one["off"]) == bool(why_), f"{new_} with {off_ or 'a shield'} in the off hand: {one['off']!r}, {one['why']!r}")
        check(not main_ or (was_["now"]["Life"] - one["new"]["Life"] > 50) == bool(why_), f"... and its life counts or not ({was_['now']['Life']} -> {one['new']['Life']})")
    asked(en.load, xml["melee"])
    r, err = asked(en.ask, "item", {"text": item("Small One", "Jewelled Foil", "Adds 10 to 20 Physical Damage", implicits=0)})
    check(all(p["off"] == "" for p in r["places"]) and r["now"]["EffectiveBlockChance"] == r["places"][0]["new"]["EffectiveBlockChance"], f"a one-handed sword leaves it ({r['places'][0]['off']!r})")
    r, err = asked(en.ask, "item", {"text": COPIED + "\nHas a line that nobody knows\n"})
    check(r["left"] == ["Has a line that nobody knows"], f"a line that isn't counted is named ({r['left']})")
    check(asked(en.ask, "item", {"text": "Rarity: Rare\nThing\nNo Such Base\n"})[0].get("unknown"), "an item it doesn't know")
    r, err = asked(en.ask, "item", {"text": item("Vortex Eye", "Large Cluster Jewel", "Adds 8 Passive Skills", "Added Small Passive Skills grant: 12% increased Physical Damage", implicits=0)})
    check(r["cluster"] and not r["places"], f"a cluster jewel isn't compared ({r})")
    r, err = asked(en.ask, "lines", {"slot": "Ring 1"})
    gain = {x["line"]: EN.verdict(x["new"], r["now"]) for x in r["lines"]}
    check(len(gain) == 3 and gain["Adds 9 to 15 Physical Damage to Attacks"][0] > 1 and gain["+45% to Cold Resistance"][1] > 1, f"what each line of the ring gives ({gain})")
    check(gain["Adds 9 to 15 Physical Damage to Attacks"][1] == 0 and gain["+45% to Cold Resistance"][0] == 0, "and what it doesn't")
    check(asked(en.ask, "lines", {"slot": "Belt"})[0] == {"lines": []}, "nothing worn, nothing to say")
    r, err = asked(en.ask, "worth", {"slot": "Belt", "base": item("New Item", "Leather Belt"), "lines": ["+110 to maximum Life", "+47% to Cold Resistance", "Nonsense"]})
    v = [EN.verdict(r["now"], x) for x in r["worth"]]
    check(v[0][1] > 1 and v[1][1] > 1 and v[2] == (0.0, 0.0) and v[0][0] == 0, f"what a line would bring on a new item ({v})")
    first = asked(en.ask, "skills", {})[0]
    names = {x["label"]: x for x in first["skills"]}
    check(first["main"] == 1 and "Cyclone" in names and "Leap Slam" in names, f"the skills of the build ({list(names)})")
    r, err = asked(en.pick_skill, names["Leap Slam"]["index"])
    leap = EN.damage(r["now"])
    check(leap == EN.damage(names["Leap Slam"]["now"]) != EN.damage(names["Cyclone"]["now"]), "another skill, another damage")
    # its process dies: a new one gets the build and the skill again
    en.p.kill()
    r, err = asked(en.ask, "item", {"text": WORN})
    check(not err and EN.damage(r["now"]) == leap, f"the engine comes back with the same build and skill ({err})")
    # an old league's tree, and jewels
    r, err = asked(en.load, xml["old_tree"])
    n, apart = EN.check(EN.saved_numbers(xml["old_tree"]), r["now"])
    check(r["tree"] == "3_25" and n >= 10 and not apart, f"a build on the tree of an older league ({r['tree']}, {apart})")
    r, err = asked(en.load, xml["jewels"])
    n, apart = EN.check(EN.saved_numbers(xml["jewels"]), r["now"])
    check(r["uncounted"] == ["Glorious Vanity"] and n >= 10 and not apart, f"a Lethal Pride counts, a Glorious Vanity is named ({r['uncounted']}, {apart})")
    check("not a build" not in asked(en.load, "<PathOfBuilding><Build/></PathOfBuilding>")[1], "an empty build doesn't stop it")
    check(asked(en.load, "nonsense")[1] and not asked(en.load, xml["melee"])[1], "nor does something that isn't one")
    p = en.p
    en.IDLE = 0.2
    asked(en.ask, "skill", {"index": 1})
    for _ in range(100):
        time.sleep(0.05)
        if en.p is None and p.poll() is not None:
            break
    check(p.poll() is not None and en.p is None, "it ends when nobody asks")
    en.IDLE = 300
    check(not asked(en.ask, "lines", {"slot": "Ring 1"})[1], "and starts again for the next question")
    p = en.p
    en.close()
    check(p.wait(20) == 0, "closing the window ends it, quietly")


# ----- the page
class Node(W):
    """A widget that knows its children and its words, so that the test can read the page."""
    def __init__(self, master=None, *a, **k):
        super().__init__()
        self.master, self.kids, self.opts = master, [], dict(k)
        if hasattr(master, "kids"):
            master.kids.append(self)

    def config(self, **k):
        self.opts.update(k)
    configure = config

    def winfo_children(self):
        return list(self.kids)

    def destroy(self):
        if hasattr(self.master, "kids") and self in self.master.kids:
            self.master.kids.remove(self)

    def winfo_viewable(self):
        return True


class Pick(Node):
    """A dropdown: what is in it and what is chosen."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.at, self.text = -1, ""

    def current(self, i=None):
        if i is None:
            return self.at
        self.at = i

    def set(self, text):
        self.at, self.text = -1, text


old = {n: (mod, getattr(mod, n)) for mod, names_ in ((tk, ("Frame", "Label")), (ttk, ("Combobox",))) for n in names_}
tk.Frame = tk.Label = Node
ttk.Combobox = Pick
labels, buttons = ttk.Label, ttk.Button
ttk.Label = ttk.Button = ttk.Frame = Node
page = a.damage = m.DamageTab(a.tabs, a)
page.winfo_viewable = lambda: True
m.tk.Frame, m.tk.Label, ttk.Combobox = old["Frame"][1], Node, old["Combobox"][1]
tk.Frame = Node


def said(box):
    """Every text in a part of the page, in order."""
    out = []
    for w in box.winfo_children():
        out += [w.opts["text"]] if w.opts.get("text") else []
        out += said(w)
    return out


def pump(until=lambda: False, patience=30):
    """The window's own loop: answers of the engine come through the queue."""
    end = time.time() + patience
    while time.time() < end and not until():
        try:
            msg = a.q.get(timeout=0.05)
        except Exception:
            continue
        if msg[0] == "engine":
            msg[1]()
    return until()


note = lambda: page.note.opts["text"]
if os.path.exists(m.BUILD_FILE):
    os.remove(m.BUILD_FILE)
page.new_build()
check(page.need() is False and page.engine is None and "Paste a Path of Building code" in note(), "no build: nothing is started")
check(page.go.opts["state"] == "disabled", "and nothing can be compared")
check(page.ask_item(COPIED) is None, "a price check doesn't ask then")
page.entry.set("  ")
page._load()
check("Paste a Path of Building code or" in note(), "an empty box says what to do")


def use(name):
    """A build comes in through the Build crafter, as from the page's own Load button."""
    open(m.BUILD_FILE, "w", encoding="utf-8").write(CODE.get(name, name))
    page.new_build()


asked_for, NEXT = [], []
a.build_tab.after = lambda ms, call, *x: NEXT.append(call)


def fetch(raw):
    asked_for.append(raw)
    if "gone" in raw:
        raise OSError("404")
    return CODE["melee"] if "good" in raw else "nonsense"


def loads(link):
    """What the page says after Load with this link."""
    page.entry.set(link)
    page._load()
    check(note() == "Reading the build...", "it says that it's busy")
    end = time.time() + 10
    while not NEXT and time.time() < end:
        time.sleep(0.01)
    NEXT.pop()()
    return note()


fetch_, m.PB.fetch_code = m.PB.fetch_code, fetch
check(loads("https://pobb.in/gone") == "Could not download it: 404" and asked_for == ["https://pobb.in/gone"], f"a link that doesn't work ({note()})")
check(loads("https://pobb.in/odd").startswith("Could not read that build"), f"a page that isn't a build ({note()})")
Real, EN.Engine = EN.Engine, None                     # nothing starts here
EN.Engine = type("Quiet", (), {"load": lambda *x, **k: None, "ask": lambda *x, **k: None, "close": lambda s_: None})
missing_, EN.missing = EN.missing, lambda: ""
check(loads("https://pobb.in/good").startswith("Starting Path of Building's engine") and open(m.BUILD_FILE, encoding="utf-8").read() == CODE["melee"], f"a build: both pages have it ({note()})")
check(a.build_tab.build.cls and page.entry.get() == "", "the Build crafter too")
m.PB.fetch_code, EN.missing, EN.Engine, page.engine = fetch_, missing_, Real, None
del a.build_tab.after
os.remove(m.BUILD_FILE)
page.new_build()

missing_ = EN.missing
EN.missing = lambda: "library"
use("melee")
check("lupa" in note() and "Start_RollsOfExile1.bat" in note() and page.engine is None, "without the library it says what to do")
EN.missing = lambda: "file"
page.new_build()
check("GitHub" in note() and page.engine is None, "without its files too")
EN.missing = lambda: ""
use("not a code")
check("Could not read that build" in note() and page.engine is None, "a build that can't be read")


# ----- with a stand-in: everything that can go wrong
class Fake:
    version = "9.9"

    def __init__(self):
        self.jobs, self.closed = [], False

    def load(self, xml_, then):
        self.jobs.append(("load", {}, then))

    def pick_skill(self, index, then):
        self.jobs.append(("skill", {"index": index}, then))

    def ask(self, what, with_, then):
        self.jobs.append((what, with_, then))

    def close(self):
        self.closed = True

    def answer(self, what, r=None, err=""):
        """Answers the oldest question of this kind."""
        i = next(i for i, j in enumerate(self.jobs) if j[0] == what)
        job = self.jobs.pop(i)
        job[2](r, err)
        pump(lambda: a.q.empty(), 5)
        return job[1]


EN.Engine = Fake
N = {"CombinedDPS": 1000.0, "TotalEHP": 5000.0, "Life": 4000}
LOAD = {"now": N, "slots": {"Ring 1": {"name": "Gale Knot, Ruby Ring", "base": "Ruby Ring", "type": "Ring", "rarity": "RARE"},
                            "Belt": {"name": "Some Unique, Nobody's Belt", "base": "Nobody's Belt", "type": "Belt", "rarity": "UNIQUE"}},
        "tree": "3_30", "main": 2, "level": 90, "average": False, "uncounted": []}
use("melee")
fake = page.engine
check("Starting Path of Building's engine" in note() and [j[0] for j in fake.jobs] == ["load", "skills"], "the engine gets the build once")
page.need()
check(len(fake.jobs) == 2, "looking again doesn't ask again")
first_load = fake.jobs[0]
page.saved = {}
fake.answer("load", LOAD)
check(note() == "Path of Building 9.9 is ready." and page.go.opts["state"] == "normal", note())
check([v.split(":")[0] for v in page.slot_cb.opts["values"]] == ["Belt", "Ring 1"], "the gear to choose from")
check([j[0] for j in fake.jobs] == ["skills", "lines"], "a base that only a unique has isn't asked about")
fake.answer("lines", {"now": N, "lines": []})
check(said(page.lines_f) == ["No lines on it to compare."], str(said(page.lines_f)))
page.slot_cb.current(1)
page._show_slot()
q_ = fake.answer("lines", {"now": N, "lines": [{"line": "+20 to maximum Life", "new": dict(N, TotalEHP=4950.0), "extra": False}, {"line": "+40% to Fire  Resistance", "new": dict(N, TotalEHP=4000.0), "extra": False},
                                               {"line": "Something odd", "new": N, "extra": True}]})
check(q_ == {"slot": "Ring 1"}, "the item that is chosen")
t_ = said(page.lines_f)
check([x for x in t_ if x in ("+40% to Fire Resistance", "+20 to maximum Life", "Something odd")] == ["+40% to Fire Resistance", "+20 to maximum Life", "Something odd"]
      and "+25.0%" in t_ and "+1.0%" in t_, f"what gives most comes first ({t_})")
worth_ = next(j for j in fake.jobs if j[0] == "worth")
stats_ = page.stats_for("Ruby Ring", *page.index["Ruby Ring"])
check(len(worth_[1]["lines"]) == len(stats_) > 30 and not any("(" in x and "-" in x.split("(")[1][:4] for x in worth_[1]["lines"]), "every modifier a ring can roll, in the middle of its best tier")
life_ = next(i for i, x in enumerate(stats_) if "to maximum Life" in x[1])
fake.answer("worth", {"now": N, "worth": [dict(N, TotalEHP=5500.0) if i == life_ else N for i in range(len(stats_))]})
t_ = said(page.look_f)
check(stats_[life_][1] in t_ and "+10.0%" in t_ and "Nothing on this base helps here." in t_, f"what to look for ({t_})")
S = [{"index": 1, "label": "Leap Slam", "now": {"CombinedDPS": 50.0}, "average": False}, {"index": 2, "label": "Cyclone", "now": N, "average": False},
     {"index": 3, "label": "Determination", "now": {}, "average": False}, {"index": 4, "label": "Boneshatter", "now": {"AverageDamage": 70.0}, "average": True}]
fake.answer("skills", {"skills": S, "main": 2})
check([v.split("   ")[0] for v in page.skill_cb.opts["values"]] == ["Leap Slam", "Cyclone", "Boneshatter"] and page.skill_cb.at == 1, f"skills with damage, the build's own is chosen ({page.skill_cb.opts})")
check(page.skill_cb.opts["values"][0].endswith("50 a second") and page.skill_cb.opts["values"][2].endswith("70 a hit"), "with what they do")
fake.jobs.clear()
page.skill_cb.current(2)
page._pick_skill()
check(a.vars["dmg_skill"].get() == "Boneshatter" and page.unit == " a hit" and [j[0] for j in fake.jobs][:2] == ["skill", "lines"], "the picked skill is kept, and the page asks again")

# ----- comparing
fake.jobs.clear()
pc.paste = lambda: "some text"
page._clip()
check("There is no item on the clipboard" in said(page.box)[0] and not fake.jobs, "nothing copied")
pc.paste = lambda: COPIED
page._clip()
check(said(page.box) == ["Calculating for your build..."] and fake.jobs[0][1] == {"text": COPIED.replace("\n", "\n")}, "the copied item goes to the engine")
two_ = {"now": N, "places": [{"slot": "Ring 1", "old": "Gale Knot, Ruby Ring", "new": dict(N, CombinedDPS=900.0)}, {"slot": "Ring 2", "old": "", "new": dict(N, CombinedDPS=1200.0, Life=4100)}],
        "left": ["Odd line"], "name": "x", "type": "Ring", "cluster": False}
fake.answer("item", two_)
t_ = said(page.box)
check(t_.index("Ring 2") < t_.index("Ring 1") and "nothing there yet" in t_ and "instead of Gale Knot, Ruby Ring" in t_ and "Damage a hit" in t_, f"the better place comes first ({t_})")
check([m.instead_of({"slot": "Weapon 1", "old": old_, "off": off_, "why": why_}) for old_, off_, why_ in (("Dusk Edge, Jewelled Foil", "", ""), ("Dusk Edge, Jewelled Foil", "Doom Ward, Titanium Spirit Shield", "hands"),
      ("", "Doom Ward, Titanium Spirit Shield", "hands"), ("Far Song, Thicket Bow", "Dread Nock, Blunt Arrow Quiver", "quiver"), ("Soul Spell, Imbued Wand", "Soul Goad, Imbued Wand", "wand"), ("", "", ""))]
      == ["instead of Dusk Edge, Jewelled Foil", "instead of Dusk Edge, Jewelled Foil and Doom Ward, Titanium Spirit Shield (the new weapon needs both hands)", "instead of Doom Ward, Titanium Spirit Shield (the new weapon needs both hands)",
          "instead of Far Song, Thicket Bow and Dread Nock, Blunt Arrow Quiver (a quiver needs a bow)",
          "instead of Soul Spell, Imbued Wand and Soul Goad, Imbued Wand (a wand can't be held beside another kind of weapon)", "nothing there yet"], "the page says when the off hand comes off, too")
check("+20.0%" in t_ and "-10.0%" in t_ and any("Life 4,000 \u2192 4,100" in x for x in t_) and "Path of Building doesn't count: Odd line." in t_, str(t_))
for r_, err_, want in (({"places": [], "unknown": True}, "", "doesn't know this item"), (None, "boom", "Couldn't calculate it: boom"),
                       (dict(two_, places=[], cluster=True), "", "Cluster jewels aren't compared"), (dict(two_, places=[], type="Flask"), "", "Flasks and tinctures aren't compared"),
                       (dict(two_, places=[], type="Quiver"), "", "no place for this item")):
    page._clip()
    fake.answer("item", r_, err_)
    check(want in said(page.box)[0], f"{want}: {said(page.box)}")
check(m.slot_name("Jewel 12345") == "Jewel socket" and m.slot_name("Weapon 2") == "Off hand" and m.slot_name("Helmet") == "Helmet", "the names of the places")

# ----- another build: answers for the old one are dropped, what the engine can't read is said
page._clip()
late = fake.jobs[-1]
use("old_tree")
check(page.engine is fake and [j[0] for j in fake.jobs][-2:] == ["load", "skills"], "the same engine gets the new build")
late[2](two_, "")
pump(lambda: a.q.empty(), 5)
check(said(page.box) == [], "an answer that belongs to the build before isn't shown")
fake.jobs[:] = fake.jobs[-2:]
fake.answer("load", None, "bad tree")
check("can't read this build: bad tree" in note() and page.go.opts["state"] == "disabled", note())
use("jewels")
fake.jobs[:] = fake.jobs[-2:]
page.saved = {"Life": 4000.0, "Mana": 100.0, "TotalEHP": 9000.0}
fake.answer("load", dict(LOAD, uncounted=["Glorious Vanity"], now=dict(N, Mana=100)))
check("Not counted: what Glorious Vanity changes" in note() and "survivability 5,000 instead of 9,000" in note(), note())

# ----- the price check: the price comes at once, what the item does to the build when the engine has it
BOX = Node()


def shown(later):
    """The rows as a pop-up shows them."""
    BOX.kids.clear()
    later.show(BOX)
    return [(w.opts["text"], w.opts["fg"]) for w in BOX.kids]


fake.jobs.clear()
use("melee")
fake.jobs.clear()
later = page.ask_item(COPIED)
check(shown(later) == [("Your build: calculating...", m.MUTED)] and not fake.jobs, "nothing waits for the engine")
pump(lambda: bool(fake.jobs), 5)
fake.answer("item", two_)
WANT = [("Your build (Ring 2): damage +20.0%, survivability no change", m.GREEN)]
check([(w.opts["text"], w.opts["fg"]) for w in BOX.kids] == WANT and shown(later) == WANT, f"one line for the better place, also in a window that is already open ({shown(later)})")
later = page.ask_item(COPIED)
shown(later)
pump(lambda: bool(fake.jobs), 5)
low_ = dict(N, CombinedDPS=1500.0, TotalEHP=4000.0, FireResist=20.0, MissingFireResist=55.0, ColdResist=10.0, MissingColdResist=65.0)
fake.answer("item", dict(two_, places=[{"slot": "Helmet", "old": "", "new": low_}], now=dict(N, FireResist=75.0, ColdResist=75.0)))
check(shown(later) == [("Your build (Helmet): damage +50.0%, survivability -20.0%", m.GREEN), ("Your fire resistance falls to 20% (55% under the cap).", m.ORANGE)], f"with the first warning ({shown(later)})")
later = page.ask_item(COPIED)
shown(later)
pump(lambda: bool(fake.jobs), 5)
fake.answer("item", dict(two_, places=[{"slot": "Weapon 1", "old": "Dusk Edge, Jewelled Foil", "off": "Doom Ward, Titanium Spirit Shield", "why": "hands", "new": low_}], now=dict(N, FireResist=75.0, ColdResist=75.0)))
check(shown(later)[1:] == [("Doom Ward, Titanium Spirit Shield comes off, because the new weapon needs both hands.", m.ORANGE), ("Your fire resistance falls to 20% (55% under the cap).", m.ORANGE)],
      f"... and with what comes off before it ({shown(later)})")
for r_, err_ in ((None, "boom"), (dict(two_, places=[]), "")):
    later = page.ask_item(COPIED)
    pump(lambda: bool(fake.jobs), 5)
    shown(later)
    fake.answer("item", r_, err_)
    check(BOX.kids == [] and shown(later) == [], "nothing to say: the line goes away")
later = page.ask_item(COPIED)
pump(lambda: bool(fake.jobs), 5)
old_ = fake.jobs[-1]
use("old_tree")
old_[2](two_, "")
pump(lambda: a.q.empty(), 5)
check(shown(later) == [], "the build was changed meanwhile: no line instead of a wrong one")
use("not a code")
later = page.ask_item(COPIED)
pump(lambda: later.rows is not None, 5)
check(shown(later) == [], "a build that can't be read")

# through the price check itself
ITEM_Q = {}
a._trade_lists = lambda: ({}, {})
a._league = lambda: "Standard"
a._currency_rates = lambda league: {"Divine Orb": 200.0}
a._bulk_price = lambda item_, league: None
m.TR.build_query = lambda *x, **k: ({}, ["+78 to maximum Life"], [])
m.TR.search_page = lambda q, league: "https://www.pathofexile.com/trade"
POPS = []
a.overlay.popup = lambda title, rows, *x, **k: POPS.append(rows)
a.price.r_dmg = Node()
use("melee")


def checked(total=5, prices=(10, 11, 12), fail=None, text=COPIED):
    """A whole price check: the rows of its pop-up."""
    POPS.clear(), fake.jobs.clear()

    def look(site, q, league):
        if fail:
            raise fail
        return total, [{"amount": c, "currency": "chaos"} for c in prices], False
    m.TR.search_item = look
    a.price_check(text)
    end = time.time() + 20
    while time.time() < end and not POPS:
        try:
            msg = a.q.get(timeout=0.05)
        except Exception:
            continue
        msg[1]() if msg[0] == "engine" else a._price_result(msg[1]) if msg[0] == "price_result" else None
    return POPS[0]


rows_ = checked()
check(rows_[0][0].startswith("11 c ") and isinstance(rows_[2], m.Later) and rows_[2].rows is None, f"the price doesn't wait for the engine ({rows_})")
fake.answer("item", two_)
check(shown(rows_[2]) == WANT and [w.opts["text"] for w in a.price.r_dmg.kids] == [WANT[0][0]], "then the line comes, in the pop-up and on the page")
for what_, more_ in (("no listings", dict(total=0, prices=())), ("the site says no", dict(fail=RuntimeError("busy")))):
    rows_ = checked(**more_)
    check([type(x) for x in rows_] == [tuple, m.Later], f"{what_}: the build's line comes anyway ({rows_})")
a.vars["pc_damage"].set(False)
check(not [x for x in checked() if isinstance(x, m.Later)] and not fake.jobs and a.price.r_dmg.kids == [], "ticked off: the engine isn't asked")
a.vars["pc_damage"].set(True)
check(not [x for x in checked(text=COPIED.replace("Rarity: Rare", "Rarity: Currency")) if isinstance(x, m.Later)] and not fake.jobs, "nor for something nobody wears")
page.close()
check(fake.closed, "closing the window closes the engine")

# ----- the page with the real engine
if real:
    EN.Engine, page.engine = Real, None
    a.vars["dmg_skill"].set("Leap Slam")
    use("melee")
    check(pump(lambda: page.ready and page.skill_cb.at >= 0 and len(said(page.look_f)) > 10, 60), "the page fills itself")
    check("It gives the same numbers as your code." in note() and page.skill_cb.opts["values"][page.skill_cb.at].startswith("Leap Slam"), f"with the skill picked last time ({note()})")
    page._clip()
    check(pump(lambda: len(said(page.box)) > 3, 30) and "Ring 2" in said(page.box) and "Your cold resistance falls to 33% (42% under the cap)." in said(page.box), str(said(page.box)))
    later = page.ask_item(COPIED)
    check(pump(lambda: later.rows is not None, 20) and later.rows[0][0].startswith("Your build (Ring 2): damage +"), f"and the price check's line ({later.rows})")
    # Plan this craft: the Craft planner gets the base and the stats of the build's own item
    a.build_tab._use(CODE["melee"], save=False)
    page.slot_cb.current(sorted(page.slots).index("Ring 1"))
    page._show_slot()
    a.vars["pl_regex"].set("")
    check(page.plan_btn.opts["state"] == "normal", "a rare of the build can be planned")
    page._plan_slot()
    check("to maximum Life" in a.vars["pl_regex"].get() or "life" in a.vars["pl_regex"].get().lower(), f"the planner has its stats ({a.vars['pl_regex'].get()})")
    check(a.vars["pl_base"].get() == "Ruby Ring", f"and its base ({a.vars['pl_base'].get()})")
    page.slot_cb.current(sorted(page.slots).index("Body Armour"))
    page._show_slot()
    check(page.plan_btn.opts["state"] == "disabled", "a unique can't")
    p = page.engine.p
    page.close()
    check(p.wait(20) == 0, "nothing is left running")
print(f"ALL PASSED ({ok} checks)")
