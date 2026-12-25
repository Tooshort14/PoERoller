# Upgrade paths of the Build crafter: which item of an earlier stage can be crafted on, what finishing it costs (checked against pretend
# crafts that know every modifier on the item), and the save-up total. No window, no internet. Run: python tests/test_upgrade.py
import os
import random
import sys
import time
from types import SimpleNamespace as NS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import poe1_upgrade as UP

ok = 0


def check(cond, what):
    global ok
    if not cond:
        print("FAIL", what)
        raise SystemExit(1)
    ok += 1


# ---------------------------------------------------------------- which item can become which
def it(name, base, has, rarity="rare", corrupted=False, infl=(), frac=(), **more):
    """has: {stat: tier}"""
    return NS(name=name, base=base, rarity=rarity, corrupted=corrupted, influences=set(infl), has=dict(has), frac=set(frac), **more)


def info(x):
    return {"has": x.has, "floors": x.has, "fractured": x.frac}


def named(stages):
    by = {id(i): i.name for _t, its in stages for i in its}
    return {by[k]: (t, e.name) for k, (t, e) in UP.upgrade_map(stages, info).items()}


A, B, C = {"a": 1}, {"a": 1, "b": 2}, {"a": 1, "b": 2, "c": 1}
check(named([("One", [it("early", "Ruby Ring", B)]), ("Two", [it("late", "Ruby Ring", C)])]) == {"late": ("One", "early")}, "same base, two stats stay")
check(named([("One", [it("early", "Ruby Ring", B)]), ("Two", [it("late", "Topaz Ring", C)])]) == {}, "another base: nothing to keep")
check(named([("One", [it("early", "Ruby Ring", {"a": 1, "x": 1, "y": 1})]), ("Two", [it("late", "Ruby Ring", C)])]) == {}, "one stat of three stays: not worth it")
check(named([("One", [it("early", "Ruby Ring", A)]), ("Two", [it("late", "Ruby Ring", C)])]) == {"late": ("One", "early")}, "all of it stays, also when it's one stat")
check(named([("One", [it("early", "Ruby Ring", {"a": 5, "b": 5})]), ("Two", [it("late", "Ruby Ring", C)])]) == {}, "its tiers are too low for the later one: they would have to go")
check(named([("One", [it("early", "Ruby Ring", {"a": 5, "b": 2, "c": 1})]), ("Two", [it("late", "Ruby Ring", C)])]) == {"late": ("One", "early")}, "one tier too low, two stay")
check(named([("One", [it("early", "Ruby Ring", B, corrupted=True)]), ("Two", [it("late", "Ruby Ring", C)])]) == {}, "a corrupted item can't be crafted on")
check(named([("One", [it("early", "Ruby Ring", B, "unique")]), ("Two", [it("late", "Ruby Ring", C)])]) == {}, "a unique neither")
check(named([("One", [it("early", "Ruby Ring", {})]), ("Two", [it("late", "Ruby Ring", C)])]) == {}, "nothing the planner knows")
check(named([("One", [it("early", "Ruby Ring", B, infl=(1,))]), ("Two", [it("late", "Ruby Ring", C, infl=(1,))])]) == {"late": ("One", "early")}, "the same influence")
check(named([("One", [it("early", "Ruby Ring", B, infl=(1,))]), ("Two", [it("late", "Ruby Ring", C)])]) == {}, "an influence can't be taken off")
for k in range(1, 7):
    check(named([("One", [it("early", "Ruby Ring", B)]), ("Two", [it("late", "Ruby Ring", C, infl=(k,))])]) == {"late": ("One", "early")}, ("each influence has its own Exalted Orb", k))
check(named([("One", [it("early", "Ruby Ring", B)]), ("Two", [it("late", "Ruby Ring", C, infl=(1, 2))])]) == {}, "two influences can't be put on")
check(named([("One", [it("early", "Ruby Ring", B, infl=(1,))]), ("Two", [it("late", "Ruby Ring", C, infl=(3,))])]) == {}, "another influence neither")
check(named([("One", [it("early", "Ruby Ring", B, frac="a")]), ("Two", [it("late", "Ruby Ring", C, infl=(3,))])]) == {}, "nor any on a fractured item")
for k in ("eldritch", "synthesised"):
    check(named([("One", [it("early", "Ruby Ring", B, **{k: True})]), ("Two", [it("late", "Ruby Ring", C, infl=(3,))])]) == {}, (k, "that orb doesn't work on it"))
    check(named([("One", [it("early", "Ruby Ring", B, **{k: True})]), ("Two", [it("late", "Ruby Ring", C)])]) == {"late": ("One", "early")}, (k, "without an influence it can go on"))
check(named([("One", [it("early", "Ruby Ring", {"a": 1, "x": 1, "y": 1}, frac="a")]), ("Two", [it("late", "Ruby Ring", C)])]) == {"late": ("One", "early")},
      "its fractured stat is wanted: every reroll keeps it")
check(named([("One", [it("early", "Ruby Ring", {"a": 1, "b": 1, "y": 1}, frac="y")]), ("Two", [it("late", "Ruby Ring", C)])]) == {}, "a fractured stat that isn't wanted stays for good")
check(named([("One", [it("early", "Ruby Ring", {"a": 3, "b": 1, "c": 1}, frac="a")]), ("Two", [it("late", "Ruby Ring", C)])]) == {}, "a fractured stat at a lower tier neither")
l1, l2 = it("L1", "Ruby Ring", dict(C, d=1)), it("L2", "Ruby Ring", dict(C, e=1))
check(named([("One", [it("early", "Ruby Ring", {"a": 1, "b": 2, "d": 1})]), ("Two", [l2, l1])]) == {"L1": ("One", "early")}, "one item can only become one: the closest")
mid = it("mid", "Ruby Ring", C)
check(named([("One", [it("early", "Ruby Ring", B)]), ("Mid", [mid]), ("Two", [l1])]) == {"mid": ("One", "early"), "L1": ("Mid", "mid")}, "from stage to stage")
check(named([("One", [it("early", "Ruby Ring", B)]), ("Mid", [it("other", "Topaz Ring", C)]), ("Two", [l1])]) == {"L1": ("One", "early")}, "a stage without it in between")
check(named([("One", [it("early", "Ruby Ring", B)])]) == {} and UP.upgrade_map([], info) == {}, "nothing before the first stage")


# ---------------------------------------------------------------- finishing an item: Exalted Orbs, Annulments, one modifier at the bench
def pool(*mods):
    """mods: (name, side, weight, bits or ((weight part, bits), ...)); every modifier is a group of its own."""
    entries = [(nm, sd, 0, w, ((1, w, 1),), 0) for nm, sd, w, _b in mods]
    rows = [tuple((w * p, b) for p, b in bits) if isinstance(bits, tuple) else ((w, bits),) for _nm, _sd, w, bits in mods]
    return entries, [nm for nm, *_x in mods], rows


def start(P=0, S=0, *cells):
    """An item with these known modifiers ((index, bits), ...) and P and S unwanted ones."""
    return (tuple(sorted(cells)), P, S)


# one open suffix, only Exalted Orbs priced: hit with 100 of 1000, else the item is full and is started over
ent, exc, rows = pool(("life", "P", 1000, 1), ("fire", "S", 100, 2), ("s1", "S", 300, 0), ("s2", "S", 300, 0), ("s3", "S", 300, 0))
r = UP.finish(ent, exc, rows, 2, 2, (1, 1), [(1.0, start(0, 0, (0, 1)))], {"exalt": 10.0}, 1000.0)
check(abs(r["cost"] - (10 + .9 * 1000)) < 1.0 and abs(r["again"] - .9) < 1e-3 and abs(r["uses"]["Exalted Orb"] - 1) < 1e-3, ("one slam", r))
r = UP.finish(ent, exc, rows, 2, 2, (1, 1), [(1.0, start(0, 0, (0, 1)))], {"exalt": 200.0}, 1000.0)
check(r["cost"] == 1000 and r["again"] == 1 and r["lost"] == 1 and not r["uses"] and r["first"] is None, ("an orb that costs more than it can save isn't used", r))
r = UP.finish(ent, exc, rows, 2, 2, (1, 1), [(.7, start(0, 0, (0, 1))), (.3, start(0, 1, (0, 1)))], {"exalt": 10.0}, 1000.0)
check(abs(r["lost"] - .3) < 1e-9 and abs(r["again"] - (.3 + .7 * .9)) < 1e-3, ("a full item is started over before any orb", r["lost"], r["again"]))
r = UP.finish(ent, exc, rows, 2, 2, (1, 1), [(1.0, start(0, 0, (0, 1), (1, 2)))], {"exalt": 10.0}, 1000.0)
check(r["cost"] == 0 and r["again"] == 0 and r["lost"] == 0 and not r["uses"], "it has everything already")
check(UP.finish(ent, exc, rows, 2, 2, (1, 1), [(1.0, start(0, 0, (0, 1)))], {}, None) is None, "no price for anything: unknown, not free")
r = UP.finish(ent, exc, rows, 2, 2, (1, 1), [(1.0, start(0, 0, (0, 1)))], {"exalt": 10.0}, None)
check(r is None, "without a way back from a miss it can't be counted")
# a very rare stat, on an item whose other stat is locked: an Exalted Orb, and an Orb of Annulment after each miss, again and again. Worked out by
# hand: (10 + 12 * misses) / chance. Going round until nothing changed gave up on such long walks and said a hundredth of it (numbers review 2026-12-25)
for chance in (.01, 1e-4, 1e-6, 1e-8):
    ent, exc, rows = pool(("life", "P", 1000, 1), ("fire", "S", 1000 * chance, 2), ("s1", "S", 1000 * (1 - chance), 0))
    t = time.time()
    r = UP.finish(ent, exc, rows, 2, 2, (1, 1), [(1.0, start())], {"exalt": 10.0, "annul": 12.0}, 1e13, frozen=0, frozen_bits=1)
    real = (10 + 12 * (1 - chance)) / chance
    check(abs(r["cost"] / real - 1) < 1e-4 and abs(r["uses"]["Exalted Orb"] * chance - 1) < 1e-4 and r["again"] < 1e-6, (chance, "worked out by hand", real, "counted", r))
    check(abs(r["bad"] / real / 2.3026 - 1) < .15 and time.time() - t < 12, (chance, "9 in 10 cost less than 2.3 times that", r["bad"] / real, "seconds", time.time() - t))
ent, exc, rows = pool(("life", "P", 1000, 1), ("fire", "S", 10, 2), ("s1", "S", 990, 0))
r = UP.finish(ent, exc, rows, 2, 2, (1, 1), [(1.0, start())], {"exalt": 0.0, "annul": 0.0, "bench": 8.0}, 1000.0, frozen=0, frozen_bits=1)
check(r["cost"] < .1 and abs(r["uses"]["Exalted Orb"] - 100) < .1 and r["again"] == 0, ("orbs for nothing: as many as it takes, and it comes to an end", r))
# an avoided stat on the item has to go, also when everything wanted is there
ent, exc, rows = pool(("life", "P", 1000, 1), ("bad", "S", 100, 2), ("s1", "S", 900, 0))
r = UP.finish(ent, exc, rows, 1, 1, (3, 3), [(1.0, start(0, 0, (0, 1), (1, 2)))], {"annul": 5.0}, 100.0)
check(abs(r["cost"] - (5 + .5 * 100)) < .1, ("half the time the Annulment takes the wrong one", r))
# a low roll of the wanted stat blocks it: it has to go first
ent, exc, rows = pool(("life", "P", 1000, ((.5, 1), (.5, 0))), ("p1", "P", 1000, 0))
r = UP.finish(ent, exc, rows, 1, 1, (1, 0), [(1.0, start(0, 0, (0, 0)))], {"annul": 1.0, "exalt": 1.0}, 1000.0)
check(abs(r["cost"] - 8) < .05, ("Annulment and Exalted Orb until one in four hits: 4 x 2", r))


def brute(ent, exc, rows, n, need, caps, item, price, reset, runs, rnd, policy, most=10 ** 6):
    """Following the policy (state -> move, at most so many moves) with real items, every modifier known and its own group blocked: (mean
    cost, how often it was started over, {move: how many})."""
    side = [e[1] for e in ent]
    total, over, count = 0.0, 0, dict.fromkeys(price, 0)

    def add(mods):
        cnt = {"P": sum(side[i] == "P" for i, _b in mods), "S": sum(side[i] == "S" for i, _b in mods)}
        used = {exc[i] for i, _b in mods}
        can = [i for i in range(len(ent)) if exc[i] not in used and cnt[side[i]] < caps[side[i] == "S"]]
        i = rnd.choices(can, [ent[j][3] for j in can])[0]
        w, b = zip(*rows[i])
        return mods + [(i, rnd.choices(b, w)[0])]
    known = {i for i, r in enumerate(rows) if any(b for _w, b in r)}
    for _ in range(runs):
        mods, cost, steps = list(item), 0.0, 0
        while True:
            bits = 0
            for _i, b in mods:
                bits |= b
            if not bits >> n & 1 and bin(bits).count("1") >= need:
                break
            key = (tuple(sorted((i, b) for i, b in mods if i in known)), sum(side[i] == "P" for i, _b in mods if i not in known),
                   sum(side[i] == "S" for i, _b in mods if i not in known))
            move, steps = policy(key), steps + 1
            if move is None or steps > most:
                cost += reset
                over += 1
                break
            cost += price[move]
            count[move] += 1
            if move in ("annul", "bench"):
                mods.pop(rnd.randrange(len(mods)))
            if move in ("exalt", "bench"):
                mods = add(mods)
        total += cost
    return total / runs, over / runs, {k: c / runs for k, c in count.items()}


rnd = random.Random(7)
ent, exc, rows = pool(("life", "P", 1000, 1), ("fire", "S", 1000, 2), ("cold", "S", 500, ((.4, 4), (.6, 0))), ("mana", "P", 1000, 0), ("es", "P", 800, 0), ("armour", "P", 900, 0),
                      ("attack", "P", 700, 0), ("rarity", "S", 600, 0), ("light", "S", 1000, 0), ("chaos", "S", 400, 0), ("regen", "S", 900, 0), ("stun", "S", 1000, 0), ("dex", "S", 900, 0))
for price, label in (({"exalt": 10.0, "annul": 12.0}, "Exalted Orbs and Annulments"), ({"exalt": 10.0, "annul": 60.0, "bench": 8.0}, "one modifier at the bench"), ({"bench": 8.0}, "only the bench")):
    for item, what in (([(0, 1), (1, 2)], "two of three, nothing else"), ([(0, 1), (1, 2), (3, 0), (7, 0)], "two unwanted ones"), ([(0, 1), (1, 2), (2, 0), (3, 0), (4, 0), (7, 0)], "a full item with a low roll")):
        known = tuple(sorted((i, b) for i, b in item if i in (0, 1, 2)))
        s0 = start(sum(ent[i][1] == "P" for i, _b in item if i > 2), sum(ent[i][1] == "S" for i, _b in item if i > 2), *known)
        t = time.time()
        r = UP.finish(ent, exc, rows, 3, 3, (3, 3), [(1.0, s0)], price, 600.0)
        real, over, count = brute(ent, exc, rows, 3, 3, (3, 3), item, price, 600.0, 40000, rnd, r["policy"])
        check(abs(r["cost"] - real) < .01 * real, (label, what, "counted", round(r["cost"], 1), "pretend crafts", round(real, 1)))
        check(abs(r["again"] - over) < .012, (label, what, "started over", r["again"], over))
        check(all(abs(r["uses"].get(UP.USE[k], 0) - c) < .04 * c + .01 for k, c in count.items()), (label, what, r["uses"], count))
        check(r["cost"] <= 600 and time.time() - t < 20, (label, what, r["cost"]))
        spent = sum(price[UP.MOVE_OF[k]] * v for k, v in r["uses"].items()) + r["again"] * 600
        check(abs(spent - r["cost"]) < .01 * r["cost"], ("the orbs add up to the cost", spent, r["cost"], r["uses"]))
        check(r["bad"] >= r["cost"] * .8, ("nine in ten", r["bad"]))

        def always(k, move=next(iter(price))):
            return move if move != "exalt" or sum(1 for c in k[0]) + k[1] + k[2] < 6 else None
        lazy = brute(ent, exc, rows, 3, 3, (3, 3), item, price, 600.0, 4000, rnd, always, 20)
        check(r["cost"] < lazy[0] * 1.02, (label, what, "another way isn't cheaper", r["cost"], lazy))

# the station crafts that add one kind of modifier and take another away
COLD = {"tags": {"Add a new Cold modifier": (30.0, {2})}}
r = UP.finish(ent, exc, rows, 3, 3, (3, 3), [(1.0, start(0, 0, (0, 1), (1, 2)))], COLD, 600.0)
check(r["first"] is None and r["cost"] == 600, ("it would take one of the two away that have to stay", r))
r = UP.finish(ent, exc, rows, 3, 2, (3, 3), [(1.0, start(1, 0, (0, 1)))], COLD, 600.0)
check(abs(r["cost"] - (30 + .8 * 600)) < .1 and r["first"] == "Add a new Cold modifier" and abs(r["uses"]["Add a new Cold modifier"] - 1) < 1e-6,
      ("a good roll 4 times in 10, and half the time the unwanted one goes", r))

# a fractured modifier can't be annulled and takes its slot; its group can't come again
r = UP.finish(ent, exc, rows, 3, 2, (3, 3), [(1.0, start(1, 0))], {"annul": 5.0, "exalt": 10.0}, 600.0, frozen=0, frozen_bits=1)
f2 = UP.finish(ent, exc, rows, 3, 2, (3, 3), [(1.0, start(1, 0, (0, 1)))], {"annul": 5.0, "exalt": 10.0}, 600.0)
check(r["cost"] < f2["cost"], ("a locked modifier can't be lost", r["cost"], f2["cost"]))

# an item that can't be made again: no cost, but what one orb can do for it
one = UP.one_step(ent, exc, rows, 3, 3, (3, 3), start(1, 1, (0, 1), (1, 2)), {"exalt": 10.0, "annul": 12.0, "bench": 8.0, "tags": COLD["tags"], "conqueror": (None, 4)})
room = sum(e[3] for i, e in enumerate(ent) if i not in (0, 1)) - 820 - 850                # life and fire are on it, and one of the others per side, at their average
check([x[1] for x in one] == ["exalt", "Add a new Cold modifier", "bench"], ("what can't take one of its two good stats away comes first: such an item can't be made again", one))
check(abs(one[0][0] - 200 / room) < .002 and one[0][2:] == (10.0, 0.0), ("the chance of one Exalted Orb", one, 200 / room))
check(abs(one[1][0] - .4 / 2) < 1e-6 and abs(one[1][3] - .6 / 2) < 1e-6, ("a station craft: a good roll 4 times in 10; an unwanted one goes half the time, else a good one", one))
check(.4 < one[2][3] < .5, ("the bench: a good one goes half the time, and the new one can be as good", one))
check(UP.one_step(ent, exc, rows, 3, 3, (3, 3), start(0, 0, (0, 1)), {"exalt": 10.0}) == [], "two are missing: no single orb does it")

# a Conqueror's Exalted Orb: only on an item without influence, once
ent2 = ent + [("crit", "S", 0, 100, ((1, 100, 1),), 4), ("other", "S", 0, 300, ((1, 300, 1),), 4)]
r = UP.finish(ent2, exc + ["crit", "other"], rows + [((100, 4),), ((300, 0),)], 3, 3, (3, 3), [(1.0, start(0, 0, (0, 1), (1, 2)))], {"exalt": 1e6, "conqueror": (40.0, 4)}, 900.0)
check(r["first"] == "conqueror" and abs(r["cost"] - (40 + .75 * 900)) < 1, ("one in four, then it has its influence", r))

# ---------------------------------------------------------------- an earlier item as it is when it's ready
kd = {4: 2 / 3, 5: .25, 6: 1 / 12}
st = UP.ready_items(ent, exc, rows, [(0, 1), (1, 2)], kd, (3, 3))
check(abs(sum(w for w, _s in st) - 1) < 1e-9 and all({(0, 1), (1, 2)} <= set(s[0]) and 2 <= len(s[0]) - 2 + s[1] + s[2] <= 4 and s[1] <= 2 and s[2] <= 2 for _w, s in st), st)
two = sum(w for w, s in st if len(s[0]) - 2 + s[1] + s[2] == 2)
check(abs(two - (2 / 3 * 12) / (2 / 3 * 12 + .25 * 20 + 30 / 12)) < 1e-9, ("items with more modifiers hit more often", two))
st = UP.ready_items(ent, exc, rows, [(0, 1), (1, 2), (None, "P"), (None, "S")], kd, (3, 3))
check(all(s[1] >= 1 and s[2] >= 1 for _w, s in st), "stats that the later one doesn't want are unwanted modifiers there")
# its other modifiers can be a stat of the later one already (numbers review 2026-12-25: without that an upgrade came out 4 to 7% too dear)
rnd, seen, n = random.Random(11), {}, 0
while n < 5000:                                            # Chaos Orbs until life and fire resistance are there, as in the game
    k, mods, on = rnd.choices(list(kd), list(kd.values()))[0], [], {"P": 0, "S": 0}
    while len(mods) < k:
        can = [i for i in range(len(ent)) if i not in [x for x, _b in mods] and on[ent[i][1]] < 3]
        i = rnd.choices(can, [ent[x][3] for x in can])[0]
        w, b = zip(*rows[i])
        mods.append((i, rnd.choices(b, w)[0]))
        on[ent[i][1]] += 1
    if {(0, 1), (1, 2)} <= set(mods):
        n += 1
        key = start(sum(ent[i][1] == "P" for i, _b in mods if i > 2), sum(ent[i][1] == "S" for i, _b in mods if i > 2), *[x for x in mods if x[0] < 3])
        seen[key] = seen.get(key, 0) + 1
st = UP.ready_items(ent, exc, rows, [(0, 1), (1, 2)], kd, (3, 3))
for bits, what in ((4, "a cold resistance that is good enough"), (0, "one that is too low")):
    ours, real = (sum(w for w, s in got if (2, bits) in s[0]) for got in (st, [(c / n, s) for s, c in seen.items()]))
    check(abs(ours - real) < .02, (what, "counted", round(ours, 3), "pretend crafts", round(real, 3)))
for price in ({"exalt": 10.0, "annul": 12.0}, {"exalt": 60.0, "bench": 8.0}):
    ours, real = (UP.finish(ent, exc, rows, 3, 3, (3, 3), got, price, 600.0)["cost"] for got in (st, [(c / n, s) for s, c in seen.items()]))
    check(abs(ours / real - 1) < .03, ("what finishing it costs", price, round(ours, 1), "from pretend crafts", round(real, 1)))
st = UP.ready_items(ent, exc, rows, [(0, 1), (3, 0)], kd, (3, 3))
check(all({(0, 1), (3, 0)} <= set(s[0]) and s[1] <= 1 and 2 <= len(s[0]) - 2 + s[1] + s[2] <= 4 for _w, s in st), ("an own stat that the later one doesn't want is still known by name", st))
st = UP.ready_items(ent, exc, rows, [(1, 2)], kd, (3, 3), frozen=0)
check(all(not any(c[0] == 0 for c in s[0]) and s[1] <= 2 and s[2] <= 2 and len(s[0]) - 1 + s[1] + s[2] >= 2 for _w, s in st), ("with a fractured prefix: two more, and its group can't come again", st))
ent2 = ent + [("crit", "S", 0, 5000, ((1, 5000, 1),), 4)]
more = exc + ["crit"], rows + [((5000, 4),)]
check(any((len(ent), 4) in s[0] for _w, s in UP.ready_items(ent2, *more, [(0, 1)], kd, (3, 3))), "on an item with the influence")
check(not any((len(ent), 4) in s[0] for _w, s in UP.ready_items(ent2, *more, [(0, 1)], kd, (3, 3), conqueror=4)), "an item without the influence can't have its modifiers yet")

# ---------------------------------------------------------------- craft, buy or upgrade, and the save-up total
P = lambda **k: dict(dict(craft=None, bad=None, unknown=[], uses={}, buy=None, sellers=0), **k)
U = lambda **k: dict(dict(cost=10.0, bad=20.0, unknown=[], uses={"Exalted Orb": 3.0}, again=.2, stage="One", name="early ring"), **k)
check(UP.item_choice(P(craft=50.0, up=U())) == ("upgrade", 10.0) and UP.item_choice(P(craft=50.0, buy=5.0, sellers=9, up=U())) == ("buy", 5.0), "the cheapest of the three")
check(UP.item_choice(P(craft=50.0, buy=5.0, sellers=1)) == ("craft", 50.0), "one seller isn't a market")
check(UP.item_choice(P(craft=50.0, up=U(unknown=["Exalted Orb"]))) == ("craft", 50.0) and UP.item_choice(P(craft=50.0, up=U(cost=None))) == ("craft", 50.0), "unknown never wins")
check(UP.item_choice(P(craft=50.0, unknown=["base"])) == (None, None) and UP.item_choice(P(craft=50.0, unknown=["base"], buy=40.0, sellers=5)) == ("buy", 40.0), "a craft with an unknown part costs at least the known one")
check(UP.item_choice(P(craft=50.0, unknown=["base"], buy=60.0, sellers=5)) == (None, None), "that craft might still be cheaper or not: unknown")
# the same goes for an upgrade: one for 11,450 was the cheapest next to a craft of 807 and four rings without a price (numbers review 2026-12-25)
check(UP.item_choice(P(craft=807.0, unknown=["base"], up=U(cost=11450.0))) == (None, None), "a craft that is far cheaper but for an unknown part")
check(UP.item_choice(P(craft=50.0, unknown=["base"], buy=60.0, sellers=5, up=U(cost=100.0))) == (None, None), "buying or upgrading: that craft might be cheaper than both")
check(UP.item_choice(P(craft=50.0, unknown=["base"], buy=60.0, sellers=5, up=U(cost=40.0))) == ("upgrade", 40.0), "less than its known part: cheapest for sure")
check(UP.item_choice(P(craft=50.0, unknown=["base"], buy=30.0, sellers=5, up=U(cost=40.0))) == ("buy", 30.0), "... and of two such ways the cheaper one")
check(UP.item_choice(P(buy=60.0, sellers=5, up=U(cost=100.0))) == ("buy", 60.0), "no way to craft it at all: the cheapest that is known")
check(UP.item_choice(P(up=U(cost=0.0, uses={}))) == ("upgrade", 0.0) and UP.item_choice(None) == (None, None), "it has everything already; not priced")
t = UP.save_up([("Ring", P(craft=50.0, bad=90.0, uses={"Chaos Orb": 9.0}, up=U()), False), ("Boots", P(craft=20.0, bad=30.0, uses={"Exalted Orb": 1.0}), False)])
check(abs(t["mix"] - 30) < 1e-9 and abs(t["mix_bad"] - 50) < 1e-9 and t["currencies"] == {"Exalted Orb": 4.0} and t["upgrades"] == [("Ring", "One")], t)
check(t["craft_all"] == (70.0, []) and t["buy_all"] == (0.0, ["Ring", "Boots"]), "craft all: still from the start")
t = UP.save_up([("Ring", None, False), ("Boots", P(craft=20.0, bad=None), False), ("Belt", P(craft=5.0, bad=7.0), True), ("Gloves", P(buy=3.0, sellers=8), False)])
check(t["unknown"] == ["Ring"] and t["swingy"] == ["Boots"] and t["done"] == ["Belt"] and t["mix"] == 23.0 and t["buy_in_mix"] == 3.0, t)
al = UP.alone([("Ring", P(craft=50.0, bad=90.0, up=U()), False), ("Boots", None, False)])
check(al["mix"] == 50.0 and al["unknown"] == ["Boots"], ("a player who starts here has nothing to craft on", al))
print(ok, "checks passed")
