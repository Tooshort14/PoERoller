# The Build crafter's prices: craft, buy or upgrade the item of an earlier stage, and what a stage costs in all. Stubbed window, poe.ninja and
# trade site; the search for the best way is a quick stand-in, except in one place. Run: python tests/smoke_upgrade.py
import os

HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins for tkinter, the pretend game and the started program come from smoke_app.py
exec(open(os.path.join(HERE, "smoke_app.py"), encoding="utf-8").read().replace("__file__", repr(os.path.join(HERE, "smoke_app.py")))
     .split('\nHIT = "12% increased Pack Size"\n')[0])
import poe1_build as PB_
import poe1_pobcraft as PCB_
UP, ok = m.UP, 0
SHOWN = []
W.config = W.configure = lambda self, **k: SHOWN.append(k["text"]) if "text" in k else None


def item(name, base, *mods, ilvl=84, head="", rarity="RARE"):
    return f"Rarity: {rarity}\n{name}\n{base}\n{head}Item Level: {ilvl}\nImplicits: 0\n" + "\n".join(mods)


LIFE, FIRE, COLD, LIGHT = "+75 to maximum Life", "+46% to Fire Resistance", "+20% to Cold Resistance", "+46% to Lightning Resistance"
STAGES = (("Early", (("Ring 1", item("Dread Loop", "Ruby Ring", LIFE, FIRE)), ("Amulet", item("Doom Beads", "Onyx Amulet", "+50 to maximum Life", COLD)),
                     ("Body Armour", item("Kaom's Heart", "Glorious Plate", "+500 to maximum Life", rarity="UNIQUE")))),
          ("Late", (("Ring 1", item("Gale Knot", "Ruby Ring", LIFE, FIRE, COLD)), ("Ring 2", item("Rune Coil", "Topaz Ring", LIFE, LIGHT)),
                    ("Amulet", item("Doom Beads", "Onyx Amulet", "+50 to maximum Life", COLD)))))


def xml(stages):
    items, sets = [], []
    for k, (title, gear) in enumerate(stages, 1):
        slots = ""
        for slot, text in gear:
            items.append(f'<Item id="{len(items) + 1}">{text}</Item>')
            slots += f'<Slot name="{slot}" itemId="{len(items)}"/>'
        sets.append(f'<ItemSet id="{k}" title="{title}">{slots}</ItemSet>')
    return ('<PathOfBuilding><Build level="90" className="Marauder" ascendClassName="Juggernaut"/><Items activeItemSet="1">' + "".join(items + sets)
            + "</Items></PathOfBuilding>")


bt = a.build_tab
for k_ in ("bc_floors", "bc_prices"):
    a.vars[k_].set("{}")
a.vars["bc_done"].set("[]")
check(bt._use(PB_.encode(xml(STAGES)), save=False), "the build is read")
slot = lambda stage, name: next(i for i in bt.build.stage(stage).items if i.slot == name)
ring, amulet, ring2, ring0 = slot("Late", "Ring 1"), slot("Late", "Amulet"), slot("Late", "Ring 2"), slot("Early", "Ring 1")
ups = bt._ups()
check(ups[id(ring)][0] == "Early" and ups[id(ring)][1] is ring0 and ups[id(amulet)][1].slot == "Amulet" and id(ring2) not in ups, "which item can become which")
check(bt._later(ring0)[1] is ring and bt._later(ring) is None, "and the other way round")
check("the ring (Gale Knot) of Late can be crafted on it" in bt._later_note(ring0), bt._later_note(ring0))
check("same base and stats" in bt._later_note(slot("Early", "Amulet")), "one craft covers both")
check(bt._later_note(ring) == "", "nothing comes after the last stage")

# ----- poe.ninja, the trade site and the search: stand-ins that write down what they were asked
ASKED, PLANS, DONE = [], [], []
PRICES = {"errors": [], "fossil": {}, "reson": {}, "ess": {}, "frac": 300.0, "life": None, "league": "Standard", "annul": 8.0, "exalt": 12.0, "infl_exalt": {}}
m.planner_prices = lambda league="", get=None: dict(PRICES)
a._trade_lists = lambda: ("stats", None)
a._league = lambda: "Standard"
a._currency_rates = lambda league: {"Divine Orb": 200.0}
SELL = {}


class Site:
    def search(self, q, league, n=10):
        base = q["query"]["type"]
        kind = "base" if "fractured_item" in q["query"]["filters"]["misc_filters"]["filters"] else "item"
        ASKED.append((kind, base, q))
        got = SELL.get((kind, base), [])
        return len(got), [{"amount": c, "currency": "chaos", "seller": who} for c, who in got], "id"


a.trade = Site()
m.TR.patient = lambda client, look, tick, stopped, **k: look()
m.TR.finished_query = lambda base, cls, wanted, need, index, status="x", ilvl=0, enchants=None: (
    {"query": {"type": base, "filters": {"misc_filters": {"filters": {}}}, "wanted": wanted}}, wanted, [])
real_plan = m.run_plan


def quick(job, progress=None):
    """A search that always finds Chaos Orbs, 1 in 4000 (1 in 100 with a fractured modifier)."""
    PLANS.append(job)
    p = .01 if job.get("frac") else .00025
    return [{"cat": "Chaos Orbs", "title": "Chaos", "p": p, "ac": 1.0, "exp": 1 / p + job["base"], "crafts": 1 / p, "extra": [], "fossils": ()}]


m.run_plan = quick
CHAOS = lambda *prices: [(c, f"seller {n}") for n, c in enumerate(prices)]
SELL.update({("base", "Ruby Ring"): CHAOS(2, 2, 2), ("item", "Ruby Ring"): CHAOS(5000, 5200, 5400), ("base", "Topaz Ring"): CHAOS(3, 3, 3), ("item", "Topaz Ring"): CHAOS(90)})


class Now:
    def __init__(self, target=None, daemon=None, args=()):
        self.t, self.a = target, args

    def start(self):
        self.t(*self.a)


real_thread = m.threading.Thread
m.threading.Thread = Now
bt.after = lambda ms, fn=None, *x: fn(*x) if fn else None
bt.stage_var.set("Late")
bt._stage_picked()
check(bt.price_lines(ring) == [("Not priced yet.", m.MUTED)], "nothing is made up before it was asked for")
rows = bt.save_up_rows()
check([r[1].split(":")[0] for r in rows] == ["Amulet", "Ring", "Ring"] and not any(r[2] for r in rows), f"the stage's rares {rows}")
SHOWN.clear()
bt.price_stage()
check(not bt._pricing and len(PLANS) == 3, f"one search per rare, the earlier one's pool is the same ({len(PLANS)})")
check([k for k, _b, _q in ASKED] == ["base", "item"] * 3, f"two searches on the trade site each ({ASKED})")
b_ = next(q for k, b, q in ASKED if (k, b) == ("base", "Ruby Ring"))["query"]["filters"]["misc_filters"]["filters"]
check(b_["ilvl"]["min"] == 84, "a base of the item level it needs")
p = bt._price_of(ring)
check(abs(p["craft"] - 4002) < 1e-6 and p["base"] == 2.0 and p["buy"] == 5200.0 and p["sellers"] == 3 and not p["unknown"], p)
check(p["uses"] == {"Chaos Orb": 4000.0, "Ruby Ring (the base)": 1}, p["uses"])
up = p["up"]
check(up["stage"] == "Early" and 0 < up["cost"] < 4000 and up["again"] < 1 and up["bad"] > up["cost"] * .8 and UP.item_choice(p)[0] == "upgrade", ("less than starting over: the base and two stats are there", up))
check(up["uses"]["Chaos Orb"] >= up["again"] * 4000 - 1, "what starting over takes is in the list")
lines = [t for t, _c in bt.price_lines(ring)]
check(lines[0].startswith("Craft: about 4,002 c (9 in 10 cost less than ") and "3 sellers" in lines[1] and "Upgrade the one from Early" in lines[2] and lines[3] == "Cheapest: upgrade", lines)
p = bt._price_of(amulet)
check(p["up"]["cost"] == 0 and UP.item_choice(p) == ("upgrade", 0.0) and any("has it all: keep it" in t for t, _c in bt.price_lines(amulet)), ("the same amulet in both stages", p["up"]))
check(p["base"] is None and p["unknown"] == ["the base (Onyx Amulet)"] and not UP.craft_known(p) and "nobody sells one" in p["why_buy"], "no price for the base: unknown, not free")
p = bt._price_of(ring2)
check("up" not in p and p["sellers"] == 1 and not UP.buy_known(p) and UP.item_choice(p) == ("craft", 4003.0), "one seller isn't a market")
check("only 1 seller" in " ".join(t for t, _c in bt.price_lines(ring2)), bt.price_lines(ring2))
t = UP.save_up([(r[1], r[2], r[3]) for r in bt.save_up_rows()])
check(abs(t["mix"] - (up["cost"] + 4003)) < 1e-6 and len(t["upgrades"]) == 2 and not t["unknown"], t)
al = UP.alone([(r[1], r[2], r[3]) for r in bt.save_up_rows()])
check(abs(al["mix"] - 8005) < 1e-6 and len(al["unknown"]) == 1, ("starting here: the amulet's price isn't known", al))

# ----- "I have it" leaves an item out, also from the next round of prices
bt._toggle_have(ring2)
check(bt._have(ring2) and UP.save_up([(r[1], r[2], r[3]) for r in bt.save_up_rows()])["done"] == [bt._item_label(ring2)], "left out")
PLANS.clear()
bt.price_stage()
check(len(PLANS) == 2, "not priced again")
bt._toggle_have(ring2)
check(not bt._have(ring2), "and back")

# ----- a price holds only for what it was worked out for
key = next(mt.key for mt in bt._read(ring)[1] if mt.fam.group == "ColdResistance")
bt._select(ring)
check(bt.item is ring, "a click in the list picks the item")
bt.floor_vars[key].set(PCB_.floor_label(1))
bt._changed(save=True)
check(bt._price_of(ring) is None, "another tier: an old price")
bt.floor_vars[key].set(PCB_.floor_label(next(mt.tier for mt in bt.matches if mt.key == key)))
bt._changed(save=True)
check(bt._price_of(ring) is not None, "the same again")
bt.want_vars[key].set(False)
bt._changed(save=True)
check(key not in bt._picks(ring) and bt._price_of(ring) is None, "a stat left out")
bt._select(ring2), bt._select(ring)
check(key not in bt._picks(ring) and not bt.want_vars[key].get(), "it's still left out when the player comes back")
check(bt._ups()[id(ring)][1] is ring0, "and the earlier one has it all now")
bt.want_vars[key].set(True)
bt._changed(save=True)
a.vars["pl_use_fossil"].set(False)
check(bt._price_of(ring) is None, "other methods in the planner")
a.vars["pl_use_fossil"].set(True)
a.vars["trade_league"].set("Hardcore")
check(bt._price_of(ring) is None, "another league")
a.vars["trade_league"].set("")
check(bt._price_of(ring) is not None, "back")
fire = next(mt.key for mt in bt._read(ring0)[1] if mt.fam.group == "FireResistance")
d = bt._saved_floors()
d[bt._key(ring0)] = dict({mt.key: mt.tier for mt in bt._read(ring0)[1]}, **{fire: 2})
a.vars["bc_floors"].set(m.json.dumps(d))
bt._ups_cache = None
check("up" not in bt._price_of(ring) and bt._price_of(ring)["craft"] == 4002, "another tier on the earlier one: only the upgrade is old")
a.vars["bc_floors"].set("{}")
bt._ups_cache = None

# ----- Plan this item takes the base's price along and says that the earlier one can be used
bt._select(ring)
SHOWN.clear()
bt._to_planner()
check(a.vars["pl_base_cost"].get() == "2" and any("craft on the one from Early" in str(t) for t in SHOWN), SHOWN[-3:])

# ----- the item level that a later stage needs counts for the earlier item
HIGH = (("Early", (("Ring 1", item("Dread Loop", "Ruby Ring", LIFE, FIRE)),)), ("Late", (("Ring 1", item("Gale Knot", "Ruby Ring", LIFE, FIRE, "+60% to Cold Resistance", ilvl=86)),)))
bt._use(PB_.encode(xml(HIGH)), save=False)
e_, l_ = bt.build.stages[0].items[0], bt.build.stages[1].items[0]
real_level = bt._own_level
bt._own_level = lambda it: 86 if it is l_ else real_level(it)
check(bt._later_level(e_)[0] == 86 and bt._plan_of(e_)["need"] == 86 and bt._plan_of(e_, least=0)["need"] < 86, "made on a lower one, it could never become the later ring")
check("item level 86" in bt._later_note(e_), bt._later_note(e_))
bt._own_level = real_level

# ----- a fractured modifier stays through rerolls: starting over keeps it, and that search is made with it
FRAC = (("Early", (("Ring 1", item("Dread Loop", "Ruby Ring", "{fractured}" + LIFE, "+15 to Strength", "+15 to Dexterity")),)),
        ("Late", (("Ring 1", item("Gale Knot", "Ruby Ring", LIFE, FIRE, COLD)),)))
bt._use(PB_.encode(xml(FRAC)), save=False)
bt.stage_var.set("Late")
bt._stage_picked()
late_ = bt.build.stage("Late").items[0]
PLANS.clear()
bt.price_stage(only=late_)
check([j.get("frac") for j in PLANS] == [None, "IncreasedLife"], [j.get("frac") for j in PLANS])
p = bt._price_of(late_)
check(p["craft"] == 4002 and p["up"]["cost"] <= 100 and p["up"]["stage"] == "Early", ("a fraction of the price with the life locked", p["up"]))

# ----- starting over by fracturing first takes more bases: they are in the price and in the list, and without a price for the base that way isn't
# compared as if they were free (numbers review 2026-12-25)
def routes(*which, p=.00025):
    """A search that finds these: "chaos", 1 in 4,000, and "fracture": less work, but 4 items on average until the right modifier locks."""
    def plan(job, progress=None):
        PLANS.append(job)
        B, one, two = job["base"], (100.0, "land it", {"fossils": ()}, .01), (200.0, "the rest", {"fossils": ()}, .005)
        out = {"chaos": {"cat": "Chaos Orbs", "title": "Chaos", "p": p, "ac": 1.0, "exp": 1 / p + B, "crafts": 1 / p, "extra": [], "fossils": ()},
               "orb": {"cat": "Influence Exalt", "title": "Crusader's Exalted Orb on a rare item without influence", "p": .25, "ac": 40 + B, "exp": 4 * (40 + B), "crafts": 4.0, "extra": [],
                       "infl_ex": "Crusader", "own": True, "tries": 4.0},
               "fracture": {"cat": "Fracture route", "title": "Fracture life first", "p": None, "ac": None, "exp": 4 * (100 + 300 + B) + 200, "crafts": None, "extra": [],
                            "stages": (one, two, "life"), "tries": 4.0}}
        return sorted((out[k] for k in which), key=lambda o: o["exp"])
    return plan


def priced(stages, base, way, name="Ring 1"):
    """The price of the last stage's ring. base: what the base costs, None = nobody sells one."""
    bt._use(PB_.encode(xml(stages)), save=False)
    bt.stage_var.set(stages[-1][0])
    bt._stage_picked()
    a.vars["bc_prices"].set("{}")
    m.run_plan, SELL[("base", "Ruby Ring")] = way, CHAOS(base, base, base) if base else []
    it = bt.build.stage(stages[-1][0]).items[0]
    bt.price_stage(only=it)
    return it, bt._price_of(it)


def paid(uses, base=0.0):
    """What a list of orbs and bases costs."""
    return sum(n * {"Chaos Orb": 1, "Exalted Orb": 12, "Orb of Annulment": 8, "Fracturing Orb": 300, "Crusader's Exalted Orb": 40, "Ruby Ring (the base)": base}[k] for k, n in uses.items())


SAVED = dict(SELL), dict(PRICES)
TWO = tuple((t, tuple(x for x in gear if x[0] == "Ring 1")) for t, gear in STAGES)
_it, p = priced(TWO, 30, routes("chaos", "fracture"))
up = p["up"]
check(p["craft"] == 1920 and p["uses"]["Ruby Ring (the base)"] == 4 and abs(paid(p["uses"], 30) - 1920) < 1, p["uses"])
check(abs(up["uses"]["Ruby Ring (the base)"] - 3 * up["again"]) < 1e-6 and abs(up["uses"]["Fracturing Orb"] - 4 * up["again"]) < 1e-6 and not up["unknown"], ("three more bases each time it's started over", up))
check(abs(paid(up["uses"], 30) - up["cost"]) < .02 * up["cost"], ("the orbs and bases add up to the price", up, paid(up["uses"], 30)))
_it, plain = priced(TWO, None, routes("chaos"))
it_, p = priced(TWO, None, routes("chaos", "fracture"))
up = p["up"]
check(p["unknown"] == ["the base (Ruby Ring)"] and up["cost"] == plain["up"]["cost"] and not up["unknown"] and "Fracturing Orb" not in up["uses"] and "Ruby Ring (the base)" not in up["uses"],
      ("no price for the base: started over by a way that needs no other one", up, plain["up"]))
_it, p = priced(TWO, None, routes("fracture"))
check(p["up"]["unknown"] == ["the base (Ruby Ring)"] and not UP.upgrade_known(p) and UP.item_choice(p) == (None, None), ("no other way: unknown, not free", p["up"]))

# ----- a later ring with an influence that the earlier one doesn't have: its orb adds it once, so starting over takes a base that has it
CRUSADER = "Curse Enemies with Conductivity on Hit"
INFLUENCED = (TWO[0], ("Late", (("Ring 1", item("Gale Knot", "Ruby Ring", LIFE, FIRE, CRUSADER, head="Crusader Item\n")),)))
PRICES["infl_exalt"] = {3: 40.0}
it_, p = priced(INFLUENCED, 30, routes("chaos"))
up = p["up"]
check(it_.influences == {3} and up["uses"].get("Crusader's Exalted Orb", 0) > .5 and abs(up["uses"]["Ruby Ring (the base)"] - up["again"]) < 1e-6, up)
check(abs(paid(up["uses"], 30) - up["cost"]) < .02 * up["cost"], ("... which adds up as well", up, paid(up["uses"], 30)))
_it, p = priced(INFLUENCED, 30, routes("chaos", "fracture"))
check(abs(p["up"]["uses"]["Ruby Ring (the base)"] - 4 * p["up"]["again"]) < 1e-6, ("four bases each time by the other way", p["up"]))
_it, p = priced(INFLUENCED, None, routes("chaos"))
check(p["up"]["unknown"] == ["the base (Ruby Ring)"], ("no price for that base: unknown", p["up"]))

# ----- the influence's own orb needs a base without influence, and the price that was asked for is of one with it (numbers review 2026-12-25)
it_, p = priced(INFLUENCED, 900, routes("chaos", "orb"))
check(p["craft"] == 160 and p["unknown"] == ["a Ruby Ring without influence"] and p["uses"] == {"Crusader's Exalted Orb": 4.0, "Ruby Ring without influence": 4.0} and p["bad"] < 160 * 2.6,
      ("four orbs, and four rings that nobody was asked about", p))
check("+ unknown (a Ruby Ring without influence has no price)" in bt.price_lines(it_)[0][0], bt.price_lines(it_)[0])

# ----- rerolling the earlier ring from the start is no upgrade: nothing of it stays, and it was called the cheapest way (numbers review 2026-12-25)
it_, p = priced(TWO, 30, routes("chaos", p=.3))
lines = [t for t, _c in bt.price_lines(it_)]
check(p["up"].get("no") and p["up"]["cost"] is None and UP.item_choice(p)[0] == "craft" and any("not worth it" in t and "Early" in t for t in lines) and lines[-1] == "Cheapest: craft it", (p["up"], lines))
LOCKED = (("Early", (("Ring 1", item("Dread Loop", "Ruby Ring", "{fractured}" + LIFE, "+15 to Strength", "+15 to Dexterity")),)), TWO[1])
it_, p = priced(LOCKED, 30, routes("chaos", p=.3))
check(not p["up"].get("no") and p["up"]["cost"] is not None and p["up"]["stage"] == "Early", ("rerolling keeps a fractured modifier: that is an upgrade", p["up"]))
SELL.clear(), PRICES.clear()
SELL.update(SAVED[0]), PRICES.update(SAVED[1])
m.run_plan = quick

# ----- Stop, a busy trade site, no prices at all, nothing to price
bt._use(PB_.encode(xml(STAGES)), save=False)
bt.stage_var.set("Late")
bt._stage_picked()
a.vars["bc_prices"].set("{}")


class Busy(Site):
    def search(self, q, league, n=10):
        ASKED.append("x")
        raise m.TR.RateLimited("the trade site asks to wait 10 minutes")


a.trade, real_site = Busy(), a.trade
ASKED.clear()
bt.price_stage()
check(len(ASKED) == 1 and all("10 minutes" in r[2]["why_buy"] and r[2]["craft"] for r in bt.save_up_rows()), ("it isn't asked again and again, and the crafts are still worked out", ASKED))
a.trade = real_site
a.vars["bc_prices"].set("{}")
m.run_plan = lambda job, progress=None: bt._price_stop() or quick(job)
bt.price_stage()
check(sum(1 for r in bt.save_up_rows() if r[2]) == 1 and not bt._pricing, "Stop: the item it was at is kept, the others aren't started")
m.run_plan = lambda job, progress=None: [dict(o, exp=None, ac=None) for o in quick(job)]
a.vars["bc_prices"].set("{}")
bt.price_stage()
p = bt._price_of(slot("Late", "Ring 1"))
check(p["craft"] is None and "no way with a known price" in p["why_craft"] and p["up"]["cost"] is None, p)
check(any("unknown (no way with a known price)" in t for t, _c in bt.price_lines(slot("Late", "Ring 1"))), "said so")


def broken(job, progress=None):
    raise ValueError("x")


m.run_plan = broken
a.vars["bc_prices"].set("{}")
real_log, m.log_error = m.log_error, lambda *x: DONE.append(x[0])
bt.price_stage()
check("the planner failed" in bt._price_of(slot("Late", "Ring 1"))["why_craft"] and DONE and not bt._pricing, "an error doesn't stop the round")
m.log_error = real_log
bt.stage_var.set("Early")
bt._stage_picked()
SHOWN.clear()
bt.price_stage(only=next(i for i in bt.items if i.rarity == "unique"))
check(any("Nothing here to price" in str(t) for t in SHOWN), "a unique is bought")

# ----- the real search in one place: the earlier ring is less work than a new one
m.run_plan, real_f = real_plan, dict(m.FOSSILS)
m.FOSSILS.clear()
for k_ in ("pl_use_horti", "pl_use_essence", "pl_use_fracture"):
    a.vars[k_].set(False)
a.vars["bc_floors"].set(m.json.dumps({bt._key(i): {mt.key: 2 for mt in bt._read(i)[1]} for i in (slot("Early", "Ring 1"), slot("Late", "Ring 1"))}))
bt._ups_cache = None
bt.stage_var.set("Late")
bt._stage_picked()
ring = slot("Late", "Ring 1")
bt.price_stage(only=ring)
p = bt._price_of(ring)
check(p["craft"] > 2000 and p["up"]["cost"] < p["craft"] and p["up"]["uses"].get("Exalted Orb", 0) > 0, (p["craft"], p["up"]))
m.FOSSILS.update(real_f)
m.threading.Thread = real_thread
print(ok, "checks passed")
