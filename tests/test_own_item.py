# The planner's route on the player's own item (Exalted Orbs, Annulments, one modifier at the bench, station crafts), against pretend crafts on
# the game's real modifier lists where every modifier on the item is known. Run: python tests/test_own_item.py
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins for tkinter and the pretend items come from test_plan_numbers.py
exec(open(os.path.join(HERE, "test_plan_numbers.py"), encoding="utf-8").read().split("\nCASES = ")[0])
UP, ok = m.UP, 0


def fine(cond, what):
    global ok
    if not cond:
        print("FAIL", what)
        raise SystemExit(1)
    ok += 1


def job(cls, regex, floors=None, infl=(), ilvl=84, have=(), **k):
    """A plan job for the first base of an item type. have: [(words of the modifier, tier)] on the item."""
    ci = next(int(c) for c, n in DATA["names"].items() if n == cls)
    base = DATA["c"][str(ci)]["v"][0][1][0]
    pool, label = m.plan_pool(ci, 0, ilvl, set(infl), base)
    raws = []
    sets, avoid, _d, gone = m.plan_wants(regex, pool, label, raws)
    fine(not gone, gone)
    on, tiers = [], {}
    for words, tier in have:
        i = next(i for i in range(pool.n) if words in label(i).lower())
        on.append(pool.entries[i][0])
        tiers[on[-1]] = tier
    text = ""
    if on:                                                   # as Ctrl+Alt+C copies it, so the planner reads the rolls from it
        rnd, rolls = random.Random(1), label.rolls
        text = f"Item Class: {cls}\nRarity: Rare\nDoom Loop\n{base}\n--------\nItem Level: {ilvl}\n--------\n" + "\n".join(
            shown(rnd, pool.entries[pool.by_group[g]][1], *next((n, t, x) for t, n, x in rolls(pool.by_group[g]) if t == tiers[g])) for g in on) + "\n"
    want, marks, _l, low = m.plan_targets(regex, floors or {}, pool, label, ci, 0, set(infl), sets, raws, on, text, tiers)
    j = dict(pool=pool, ci=ci, vi=0, cn=cls, sets=sets, want=want, avoid=avoid, need=len(sets), marks=marks, have=on, frac=None, have_tiers=tiers,
             kd=m.horti_k_dist(cls, base), mp=m.horti_max_affixes(cls, base)[0], ms=m.horti_max_affixes(cls, base)[1], fossil_price={}, reson_price={}, ess_price={},
             frac_price=None, base=2.0, horti_unit={}, infl=sorted(infl), labels={g: g for g in want}, fix=None, annul_price=8.0, exalt_price=12.0,
             infl_price={}, use={"fossil": False, "horti": False, "essence": False, "fracture": False}, **(m.own_item(text) if text else {}))
    j.update(k)
    j["text"] = text
    return j


def pretend(j, r, price, reset, runs, seed=3, tags={}):
    """The plan followed on real items: (mean cost, how often it's started over). tags: {station craft: (chaos, the modifiers it can add)}. The
    item has the influence of the plan from its Exalted Orb on ("conqueror"), when it had none before."""
    pool, marks, rnd = j["pool"], j["marks"], random.Random(seed)
    side, caps = [e[1] for e in pool.entries], {"P": j["mp"], "S": j["ms"]}
    rows = [m.mark_rows(marks, e) or ((e[3], 0),) for e in pool.entries]
    matter = {pool.excl[i] for i, x in enumerate(rows) if any(b for _w, b in x)} | {pool.excl[pool.by_group[g]] for g in j["have"] if marks["on"][g][0][1]}
    begin = [(pool.by_group[g], marks["on"][g][0][1]) for g in j["have"]]
    total = over = 0

    def one_of(mods, those):
        used = {pool.excl[i] for i, _b in mods}
        can = [i for i in those if pool.entries[i][3] > 0 and pool.excl[i] not in used and sum(side[x] == side[i] for x, _b in mods) < caps[side[i]]]
        if not can:
            return None
        i = rnd.choices(can, [pool.entries[x][3] for x in can])[0]
        return i, rnd.choices([b for _w, b in rows[i]], [w for w, _b in rows[i]])[0]
    shaped = [i for i in range(pool.n) if pool.entries[i][5]] if m.plan_plain(j) else []
    for _ in range(runs):
        mods, spent, z = list(begin), 0.0, 0
        while True:
            bits = 0
            for _i, b in mods:
                bits |= b
            if m.marks_met(marks, bits) >= j["need"]:
                break
            move = r["policy"]((tuple((i, b) for i, b in mods if pool.excl[i] in matter), sum(side[i] == "P" for i, _b in mods if pool.excl[i] not in matter),
                                sum(side[i] == "S" for i, _b in mods if pool.excl[i] not in matter), z))
            if move is None:
                spent, over = spent + reset, over + 1
                break
            new = one_of(mods, tags[move][1]) if move in tags else None
            if move in tags and new is None:                 # every modifier of that kind is on it: the station refuses, and the bench is next
                move = "bench"
            spent += tags[move][0] if move in tags else price[move]
            if move not in ("exalt", "conqueror"):
                mods.pop(rnd.randrange(len(mods)))
            if move in ("exalt", "bench"):
                new = one_of(mods, range(pool.n) if z else [i for i in range(pool.n) if i not in shaped])
            if move == "conqueror":
                new, z = one_of(mods, shaped), 1
            if new:
                mods.append(new)
        total += spent
    return total / runs, over / runs


for cls, regex, floors, have, need in (
        ("Rings", '"to maximum life" "to fire resistance" "to cold resistance"', {}, (("to maximum life", 2), ("to fire resistance", 1)), 0),
        ("Rings", '"to maximum life" "to fire resistance" "to cold resistance"', {"to cold resistance": 3}, (("to maximum life", 2), ("to fire resistance", 1), ("to maximum mana", 5), ("to dexterity", 4)), 0),
        ("Boots", '"to maximum life" "movement speed" "to cold resistance"', {"movement speed": 2}, (("to maximum life", 1), ("movement speed", 4), ("to cold resistance", 1)), 0),
        ("Amulets", '"to maximum life" "resistance" "to dexterity"', {}, (("to maximum life", 3), ("to dexterity", 1), ("to maximum mana", 2)), 0)):
    j = job(cls, regex, floors, have=have)
    fine(all(j["marks"]["on"][g] for g in j["have"]) and not j["marks"]["unread"], (cls, "the item was read", j["marks"]["on"]))
    price = {"exalt": 12.0, "annul": 8.0, "bench": 8.0}
    r = m.plan_finish(j, 900.0)
    real, over = pretend(j, r, price, 900.0, 20000)
    fine(abs(r["cost"] - real) < .02 * real + 1 and abs(r["again"] - over) < .015, (cls, regex, "counted", r["cost"], r["again"], "pretend crafts", real, over, r["uses"]))
    fine(r["first"] is not None, (cls, "there is a way", r["cost"]))

# ----- station crafts have only a few modifiers, and a miss is one of them: up to 11% too dear before, and 26% where a kind has two (numbers
# review 2026-12-25). A quiver has two of the kind Speed: with the unwanted one on it, the next craft can only bring the other
for cls, regex, have, exalt, unit, reset, kind, floors in (
        ("Rings", '"to maximum life" "to fire resistance" "to lightning resistance"', (("to maximum life", 2), ("to lightning resistance", 1), ("to maximum mana", 3)), 200.0, 30.0, 1200.0, "", {}),
        ("Rings", '"to maximum life" "to fire resistance" "to cold resistance"', (("to maximum life", 2), ("to fire resistance", 1)), 60.0, 15.0, 1500.0, "", {}),
        ("Amulets", '"to maximum life" "to fire resistance" "to cold resistance"', (("to maximum life", 2), ("to cold resistance", 1)), 200.0, 30.0, 1200.0, "", {}),
        ("Boots", '"to maximum life" "movement speed" "to cold resistance"', (("to maximum life", 2), ("movement speed", 1)), 60.0, 15.0, 1500.0, "", {}),
        ("Quivers", '"attack speed" "to maximum life"', (("to maximum life", 3), ("to fire resistance", 3)), 15.0, 80.0, 9000.0, "speed", {"attack speed": 2}),
        ("Quivers", '"attack speed" "to maximum life"', (("to maximum life", 3),), 200.0, 20.0, 9000.0, "speed", {"attack speed": 1})):
    crafts = [(i, c) for i, c in enumerate(m.HORTI_CRAFTS) if c["model"] and c["model"][0] == "augment" and kind in ("", c["model"][1])]
    j = job(cls, regex, floors, have=have, exalt_price=exalt, annul_price=30.0, horti_unit={i: unit for i, _c in crafts})
    j["use"]["horti"] = True
    r = m.plan_finish(j, reset)
    tags = {c["text"]: (unit, set(j["pool"].tagged(c["model"][1]))) for _i, c in crafts}
    real, over = pretend(j, r, {"exalt": exalt, "annul": 30.0, "bench": 8.0}, reset, 20000, tags=tags)
    fine(any(k in tags for k in r["uses"]) and abs(r["cost"] / real - 1) < .045, (cls, regex, "counted", round(r["cost"], 1), "pretend crafts", round(real, 1), r["uses"]))

# ----- in the planner: its own option, with the way it's started over in the price
m.FOSSILS = {}                                              # Chaos Orbs are the only other way: quicker
j = job("Rings", '"to maximum life" "to fire resistance" "to cold resistance"', have=(("to maximum life", 2), ("to fire resistance", 1)))
j["use"]["fossil"] = True
fine(not any(o["cat"] == "Your item" for o in m.run_plan(j)), "any roll of the three: 1 in 142 Chaos Orbs is cheaper than 1 in 18 Exalted Orbs at 12 Chaos")
j = job("Rings", '"to maximum life" "to fire resistance" "to cold resistance"', {"to maximum life": 2, "to fire resistance": 2},
        have=(("to maximum life", 2), ("to fire resistance", 1)))
j["use"]["fossil"] = True
opts = m.run_plan(j)
own = next(o for o in opts if o["cat"] == "Your item")
chaos = next(o for o in opts if o["cat"] == "Chaos Orbs")
fine(own["exp"] < chaos["exp"] and opts[0] is own and own["over"] is chaos, (own["exp"], chaos["exp"]))
fine(abs(m.plan_finish(j, chaos["exp"] - 2.0)["cost"] + 2.0 - own["exp"]) < 1e-6, "the base is paid once")
fine("It counts your item as one base (2 chaos)" in " ".join(own["extra"]) and "one base" not in " ".join(m.plan_own_option(own["finish"], chaos, 0.0, j)["extra"]), own["extra"])
uses = m.plan_uses(own, j)
spent = uses["Exalted Orb"] * 12 + uses.get("Orb of Annulment", 0) * 8 + uses["Chaos Orb"]
fine(abs(spent + 2 - own["exp"]) < .02 * own["exp"], ("the orbs add up to the price", uses, spent, own["exp"]))
steps = m.plan_next_steps(own, "", None, {}, "")
fine("Exalted Orb" in steps[0] and "after every orb" in steps[1] and len(steps) == 2, steps)
fine(m.plan_fastest(opts) is None, "no fastest way to compare it with")
fine(not any(o["cat"] == "Your item" for o in m.run_plan(dict(j, done_for="corrupted"))), "a corrupted item can't be crafted on")
fine(not any(o["cat"] == "Your item" for o in m.run_plan(dict(j, have=[]))), "no item, no such route")
fine(not any(o["cat"] == "Your item" for o in m.run_plan(dict(j, exalt_price=None, annul_price=None, have=j["have"][:1]))), "one of three stats: starting over is cheaper than the bench")
r = m.plan_finish(dict(j, exalt_price=None), 500.0)
fine("Exalted Orb" not in r["uses"], "an orb without a price isn't used")

# ----- influences: only what the item has can roll on it. An item without one can get one, by that influence's Exalted Orb (Shaper's and
# Elder's since 3.26), once: "a rare item with no influence" (their text)
planned, real_sim = j, m.horti_simulate
m.horti_simulate = lambda pl, **a: {"p": .0005, "trials": 10 ** 6}                  # rerolls hit 1 time in 2,000: quicker than trying
RING = (("to maximum life", 2), ("to fire resistance", 1))
CRIT = '"to maximum life" "to fire resistance" "increased global critical strike chance"'                # (21-25)% is a Shaper modifier
ALL = {k: 30.0 for k in range(1, 7)}


def own_ways(j):
    """The options of run_plan that work on the player's own item."""
    return sorted({(o["cat"], (o.get("infl_ex") or "")) for o in m.run_plan(j) if o.get("own")})


for infl, on, fits in (((), (), True), ((1,), (1,), True), ((1,), (), True), ((3,), (), True), ((1, 2), (), False), ((), (1,), False), ((2,), (1,), False), ((1, 2), (1,), False), ((1, 2), (1, 2), True),
                       ((1,), None, True)):
    j = job("Rings", '"to maximum life" "to fire resistance" "to cold resistance"', {"to maximum life": 2, "to fire resistance": 2}, infl=infl, have=RING, infl_price=ALL)
    j.update(have_infl=on)
    j["use"]["fossil"] = True
    fine(m.plan_own_fits(j) == fits, ("ticked", infl, "on the item", on))
    ways = own_ways(j)
    fine((("Your item", "") in ways) == fits, ("a way on the item itself: ticked", infl, "on the item", on, ways))
j = job("Rings", CRIT, {"to maximum life": 2, "to fire resistance": 2}, infl=(1,), have=RING, infl_price=ALL)
j["use"]["fossil"] = True
own = next(o for o in m.run_plan(j) if o["cat"] == "Your item")
fine(own["title"].endswith(" and Shaper's Exalted Orb") and own["finish"]["uses"]["conqueror"] > .5, (own["title"], own["extra"]))
real, over = pretend(j, own["finish"], {"exalt": 12.0, "annul": 8.0, "bench": 8.0, "conqueror": 30.0}, own["over"]["exp"], 20000)          # the base for starting over is in exp
fine(abs(own["finish"]["cost"] / real - 1) < .03 and abs(own["finish"]["again"] - over) < .015, ("with the orb of its influence: counted", own["finish"]["cost"], own["finish"]["again"], "pretend crafts", real, over))
j.update(exalt_price=500.0, annul_price=500.0)
own = next(o for o in m.run_plan(j) if o["cat"] == "Your item")
fine(own["finish"]["first"] == "conqueror" and "Use Shaper's Exalted Orb on your item" in m.plan_next_steps(own, "", None, {}, "Shaper")[0], (own["title"], own["extra"]))
ways = own_ways(j)
fine(ways == [("Your item", "")], ("that orb is one of its steps, not a way of its own", ways))
one = [o for o in m.run_plan(dict(j, infl_price={})) if o.get("own")]
fine([(o["cat"], o["infl_ex"], o["exp"]) for o in one] == [("Influence Exalt", "Shaper", None)], ("no price for the orb: only its chance is shown", one))
step = m.plan_next_steps(one[0], "", None, {}, "")[0]
fine("on your item" in step and "works once" in step and "another item" not in step and "tries" not in step, step)
j["have_infl"] = (1,)
fine(all(k != "Influence Exalt" for k, _i in own_ways(j)), "a Shaper item can't take the orb")
j = job("Rings", '"to maximum life" "to fire resistance"', have=RING[:1], infl=(1,))
j["horti_unit"] = {i: 5.0 for i, c in enumerate(m.HORTI_CRAFTS) if c["model"] and c["model"][0] in ("more", "less", "augment")}
j["use"]["horti"] = True
fine(("Horticrafting", "") in own_ways(dict(j, have_infl=(1,))) and ("Horticrafting", "") not in own_ways(j), "a station craft on the item can't bring modifiers of an influence that it doesn't have")
# without an item: each try takes another base, because the orb works once on each
j = job("Rings", '"increased global critical strike chance"', infl=(1,), base=10.0, infl_price=ALL)
o = next(o for o in m.run_plan(j) if o["cat"] == "Influence Exalt")
fine(o["infl_ex"] == "Shaper" and abs(o["exp"] - 40.0 / o["p"]) < 1e-6 and abs(o["tries"] - 1 / o["p"]) < 1e-9 and "another" in " ".join(o["extra"]), (o["p"], o["exp"], o["extra"]))
u = m.plan_uses(o, j)
fine(list(u) == ["Shaper's Exalted Orb"] and abs(u["Shaper's Exalted Orb"] - 1 / o["p"]) < 1e-9, u)
rnd = random.Random(4)
mean = sum(m.plan_draw(o, 10.0, j)(rnd) for _ in range(20000)) / 20000
fine(abs(mean - o["exp"]) < .03 * o["exp"], ("its cost is its average", mean, o["exp"]))
fine("another" in m.plan_next_steps(o, "", None, {}, "")[0], m.plan_next_steps(o, "", None, {}, ""))
fine("isn't in it" not in " ".join(o["extra"]) and "isn't in it" in " ".join(next(o for o in m.run_plan(dict(j, base=0.0)) if o["cat"] == "Influence Exalt")["extra"]),
     "without a price for the base it says that those items aren't in the cost")
# what the player is told about it
say = lambda **k: m.plan_infl_lines(dict({"have": ["x"], "infl": [], "have_infl": (), "base_name": "Ruby Ring"}, **k))
fine(say() == [] and say(infl=[1], have_infl=(1,)) == [] and say(have=[], infl=[1]) == [] and say(infl=[1], have_infl=None) == [], "nothing to say")
t = say(infl=[1])
fine(len(t) == 1 and "Your item has no influence yet" in t[0][0] and "Shaper" in t[0][0], t)
t = say(have_infl=(1,))
fine("Your item has Shaper influence" in t[0][0] and "without influence" in t[0][0] and "Tick" in t[0][0], t)
t = say(infl=[1, 3], have_infl=(2,))
fine("Your item has Elder influence" in t[0][0] and "Shaper and Crusader influence" in t[0][0], t)
fine(say(infl=[1, 2, 3, 4, 5, 6], base_name="Astrolabe Amulet") == [] and m.plan_own_fits({"have": ["x"], "infl": [1, 2, 3, 4, 5, 6], "have_infl": (), "base_name": "Astrolabe Amulet"}), "a base that always has all six")
fine(m.own_item("Doom Loop\nRuby Ring\n+75 to maximum Life\n").get("have_infl") is None, "a text that isn't from the game doesn't say that there's no influence")
# "Cannot be used on influenced, synthesised or fractured items, or items with Eldritch implicits" (PoE wiki on each influence's Exalted Orb, read 2026-12-25)
for line in ("Searing Exarch Item", "Eater of Worlds Item", "Synthesised Item"):
    got = m.own_item(planned["text"] + "--------\n" + line + "\n")
    fine(got["no_infl"] and not m.plan_own_fits(dict(got, have=["x"], infl=[1])) and m.plan_own_fits(dict(got, have=["x"], infl=[])), (line, got))
    t = m.plan_infl_lines(dict(got, have=["x"], infl=[1]))
    fine(len(t) == 1 and "no orb adds an influence to it" in t[0][0], t)
fine(not m.own_item(planned["text"])["no_infl"], "an ordinary ring")
j, m.horti_simulate = planned, real_sim

# ----- a rare result isn't an impossible one: no hit in the short try of plain Chaos Orbs, and "No method can make this" was the answer
RARE, real_sim = [], m.horti_simulate


def rare(pl, **a):
    RARE.append(a["trials"])
    return {"p": 2e-5 if a["trials"] > 10 ** 6 else 0.0, "trials": min(a["trials"], 300000)}


m.horti_simulate = rare
q = job("Rings", '"to maximum life" "to fire resistance"')
q["use"]["fossil"] = True
opts = m.run_plan(q)
fine([(o["cat"], o["p"]) for o in opts] == [("Chaos Orbs", 2e-5)] and max(RARE) > 10 ** 6, (opts, RARE))
m.horti_simulate = lambda pl, **a: {"p": 0.0, "trials": a["trials"]}
fine(m.run_plan(q) == [], "none in the long try either")
# an item that rerolls never make, and one orb finishes it: "No way found" was the answer (numbers review 2026-12-25)
q = job("Rings", CRIT, {"to maximum life": 1, "to fire resistance": 1}, infl=(1,), have=(("to maximum life", 1), ("to fire resistance", 1)), infl_price=ALL)
q["use"]["fossil"] = True
opts = m.run_plan(q)
one, pool_ = opts[0], q["pool"]
hand = next(e[3] for i, e in enumerate(pool_.entries) if e[5] == 1 and "global critical strike chance" in m.plan_pool(q["ci"], 0, 84, {1}, q["text"].split("\n")[3])[1](i).lower()) / \
    sum(e[3] for e in pool_.entries if e[5] == 1)
fine([(o["cat"], o["once"], o["exp"], o["ac"]) for o in opts] == [("Your item", "conqueror", None, 30.0)] and abs(one["p"] - hand) < 1e-9, ("Shaper's Exalted Orb: worked out by hand", hand, opts))
step = m.plan_next_steps(one, "", None, {}, "Shaper")
fine("Use Shaper's Exalted Orb on your item" in step[0] and f"{hand * 100:.3g}% to finish it right there" in step[0] and len(step) == 2 and "isn't known" in " ".join(one["extra"]), (step, one["extra"]))
q = job("Rings", '"to maximum life" "to fire resistance" "to cold resistance"', {"to maximum life": 1, "to fire resistance": 1}, have=(("to maximum life", 1), ("to fire resistance", 1)))
q["use"]["fossil"] = True
opts = m.run_plan(q)
fine([(o["cat"], o["once"], o["exp"]) for o in opts] == [("Your item", "exalt", None)] and .005 < opts[0]["p"] < .1 and opts[0]["title"] == "one Exalted Orb", opts)
fine(m.run_plan(dict(q, have=q["have"][:1])) == [], "two stats are missing: nothing does it")
# a full one: only the bench can still do it, and most of the time it takes a good stat away. That is said (numbers review 2026-12-25)
q = job("Rings", '"to maximum life" "to fire resistance" "to cold resistance" "to lightning resistance" "to maximum mana"', {"to maximum life": 1, "to maximum mana": 2},
        have=(("to maximum life", 1), ("to fire resistance", 1), ("to cold resistance", 1), ("to lightning resistance", 1)), have_sides={"P": 3, "S": 3})
q["use"]["fossil"] = True
one = m.run_plan(q)[0]
fine(one["once"] == "bench" and 0 < one["p"] < .05 and abs(one["risk"] - 4 / 6) < .06, (one["title"], one["p"], one["risk"]))
m.horti_simulate = real_sim

# ----- how many modifiers are on it: Ctrl+Alt+C names each, also the ones the planner doesn't know
extra = j["text"] + '{ Suffix Modifier "of Nothing" (Tier: 1) }\nSomething unknown to the planner\n{ Master Crafted Prefix Modifier "Upgraded" }\n+20 to maximum Mana\n'
got = m.own_item(extra)
fine(got["have_sides"] == {"P": 1, "S": 2} and got["have_infl"] == () and got["done_for"] == "", got)
fine(m.own_item(extra + "--------\nCorrupted\n")["done_for"] == "corrupted" and m.own_item(extra + "--------\nMirrored\n")["done_for"] == "mirrored", "done for")
one, two = m.plan_finish(j, 900.0), m.plan_finish(dict(j, have_sides={"P": 1, "S": 2}), 900.0)
fine(two["cost"] > one["cost"], ("a modifier that isn't known still takes its slot", one["cost"], two["cost"]))

# ----- 9 in 10 cost less than this: the ways that reroll the whole item
o = {"p": .01, "ac": 1.0, "exp": 100.0, "crafts": 100.0, "cat": "Chaos Orbs"}
fine(abs(m.plan_bad(o, 0.0, {}) - 229) < 12, ("nine in ten Chaos crafts of 1 in 100 are done after 229", m.plan_bad(o, 0.0, {})))
fr = {"stages": ((50.0, "a", {"fossils": ()}, .02), (80.0, "b", {"essence": "Deafening Essence of Greed"}, .05), "x"), "tries": 4.0, "exp": 4 * (50 + 300 + 2) + 80, "crafts": None}
rnd = random.Random(2)
mean = sum(m.plan_draw(fr, 2.0, {"frac_price": 300.0})(rnd) for _ in range(20000)) / 20000
fine(abs(mean - fr["exp"]) < .02 * fr["exp"], ("a fracture route costs what it says on average", mean, fr["exp"]))
u = m.plan_uses(fr, {})
fine(u == {"Chaos Orb": 200.0, "Fracturing Orb": 4.0, "Deafening Essence of Greed": 20.0}, u)
u = m.plan_uses({"cat": "Fossil", "fossils": ("Pristine Fossil", "Dense Fossil"), "crafts": 10.0, "p": .1}, {})
fine(u == {"Pristine Fossil": 10.0, "Dense Fossil": 10.0, "Potent Chaotic Resonator": 10.0}, u)
u = m.plan_uses({"cat": "Horticrafting", "horti_i": 0, "crafts": 10.0, "p": .1}, {})
fine(u == {"Wild lifeforce": 500.0}, u)
u = m.plan_uses({"cat": "Chaos Orbs", "fossils": (), "crafts": 10.0, "p": .1, "fix": {"p": .1, "ann": .5, "exa": .2}}, {})
fine(u == {"Chaos Orb": 10.0, "Orb of Annulment": 5.0, "Exalted Orb": 2.0}, u)
print(ok, "checks passed")
