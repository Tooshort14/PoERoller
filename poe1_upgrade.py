"""Upgrade paths of the Build crafter: which item of an earlier stage a later one can be crafted on, what finishing it costs, and what a
stage costs in all. Every figure is an estimate in Chaos Orbs. An unknown price stays unknown: it never counts as nothing.

What an orb does to a rare item (3.30, poedb.tw and the PoE wiki, read 2026-12-21 and 22): an Exalted Orb adds one random modifier, an Orb
of Annulment takes one away at random, the crafting bench rerolls one random modifier for 8 Chaos Orbs, a station craft adds one modifier of a
kind and takes another away. A fractured modifier is never taken away. Each influence has an Exalted Orb that adds it with one of its modifiers
(Shaper's and Elder's since 3.26), only on an item without influence, fractured modifier or Eldritch implicits that isn't synthesised (PoE wiki
and poedb.tw, read 2026-12-25). Chaos Orbs, essences, fossils and reforges reroll everything else on the item, so an item that went wrong
can be started over on the same base."""
import math
import operator
import random

MIN_SELLERS = 3                   # fewer sellers than this isn't a market price
COUNTING = "25 Dec 2026"          # part of every saved price: a new date when prices are worked out another way, and the old ones are asked for again
BENCH_CHAOS = 8
LIMIT = 30000                     # more different items than this on the way: not counted
USE = {"exalt": "Exalted Orb", "annul": "Orb of Annulment", "bench": "One modifier rerolled at the bench"}
MOVE_OF = {v: k for k, v in USE.items()}


# ------------------------------------------------------------------------------- which item can become which
def kept(old, new):
    """The stats of an earlier item that can stay for a later one: wanted there too, at a tier that is good enough. old, new: info()."""
    return {k for k, tier in old["has"].items() if tier <= new["floors"].get(k, 0)}


def can_become(e, it, info):
    """The number of stats that stay when item e is crafted on to become item it, 0 when it isn't possible or not worth it."""
    if e.rarity != "rare" or it.rarity != "rare" or e.base != it.base or getattr(e, "corrupted", False):
        return 0
    old, new = info(e), info(it)
    stay = kept(old, new)
    if not stay or not set(old["fractured"]) <= stay:              # a fractured stat stays for good, wanted or not
        return 0
    if set(e.influences) != set(it.influences) and (e.influences or old["fractured"] or len(it.influences) != 1 or getattr(e, "eldritch", False)
                                                    or getattr(e, "synthesised", False)):
        return 0
    if not old["fractured"] and (2 * len(stay) < len(old["has"]) or (len(stay) < 2 and len(stay) < len(old["has"]))):
        return 0
    return len(stay)


def upgrade_map(stages, info):
    """{id(later item): (earlier stage's title, earlier item)}: what can be kept and crafted on. stages: [(title, [items])] in order. info(item):
    {"has": {stat: tier it has}, "floors": {stat: the worst tier that is good enough}, "fractured": stats}. Same base, and enough of it stays:
    its fractured stat, half its stats, or all of them. One item becomes at most one other; the latest stage before comes first (that's
    the item the player has by then), then the most shared stats."""
    out, used = {}, set()
    for i, (_title, items) in enumerate(stages):
        pairs = []
        for back, (title, old) in enumerate(reversed(stages[:i])):
            for e in old:
                for it in items if id(e) not in used else ():
                    n = can_become(e, it, info)
                    if n:
                        pairs.append((back, -n, len(pairs), it, title, e))
        for _back, _n, _k, it, title, e in sorted(pairs, key=lambda x: x[:3]):
            if id(it) not in out and id(e) not in used:
                out[id(it)] = (title, e)
                used.add(id(e))
    return out


# ------------------------------------------------------------------------------- finishing an item
class Board:
    """What can come onto one item: the modifiers that matter for the target one by one, the rest as a number of unwanted ones per side.
    An unwanted modifier keeps its own group off the item too: the weight that this takes away is counted at its average. For a station craft,
    which has only a few modifiers, that isn't good enough: each miss is one of those few, and with it on the item the next craft is better.
    follow() plays the plan on items whose every modifier is known and writes down the chances they really have at each step (seen)."""

    def __init__(self, entries, excl, rows, caps, frozen=None, conqueror=None, tags=None, there=()):
        self.side = [e[1] for e in entries]
        self.caps = dict(zip("PS", caps))
        gone = None
        if frozen is not None:
            gone = excl[frozen]
            self.caps[self.side[frozen]] -= 1
        matter = ({excl[i] for i, r in enumerate(rows) if any(b for _w, b in r)} | {excl[i] for i, b in there if b}) - {gone}
        self.cells, self.cell_of = [], {}                    # (group, side, bits), and {(pool index, bits): its number}
        ids = {}

        def cell(i, bits):
            key = (excl[i], self.side[i], bits)
            if key not in ids:
                ids[key] = len(self.cells)
                self.cells.append(key)
            self.cell_of[(i, bits)] = ids[key]
            return ids[key]
        free = [i for i in range(len(entries)) if excl[i] != gone]
        for i in free:
            if excl[i] in matter:
                for _w, bits in rows[i] or ((entries[i][3], 0),):
                    cell(i, bits)
                cell(i, 0)
        for i, bits in there:
            if excl[i] in matter:
                cell(i, bits)
        own = [i for i in free if conqueror is None or entries[i][5] != conqueror]
        self.seen, self.of_tag = {}, {}
        kinds = {("all", 0): own, ("all", 1): free}
        if conqueror is not None:
            kinds[("conqueror", 0)] = [i for i in free if entries[i][5] == conqueror]
        for name, (_cost, those) in (tags or {}).items():
            kinds[(name, 0)] = kinds[(name, 1)] = [i for i in own if i in those]
        by_group = {s: {} for s in "PS"}
        for i in own:
            if excl[i] not in matter:
                g = by_group[self.side[i]]
                g[excl[i]] = g.get(excl[i], 0.0) + entries[i][3]
        self.draws = {}
        for kind, those in kinds.items():
            hits, junk, groups = {}, {"P": 0.0, "S": 0.0}, {"P": {}, "S": {}}
            for i in those:
                s = self.side[i]
                if excl[i] in matter:
                    for w, bits in rows[i] or ((entries[i][3], 0),):
                        c = cell(i, bits)
                        hits[c] = hits.get(c, 0.0) + w
                else:
                    junk[s] += entries[i][3]
                    groups[s][excl[i]] = groups[s].get(excl[i], 0.0) + entries[i][3]
            block = {s: sum(w * groups[s].get(g, 0.0) for g, w in by_group[s].items()) / (sum(by_group[s].values()) or 1.0) for s in "PS"}
            self.draws[kind] = (sorted(hits.items()), junk, block)
            if kind[0] in (tags or {}):
                self.of_tag[kind[0]] = groups
        self.those = {k: list(v) for k, v in kinds.items()}
        self.entries, self.excl, self.rows, self.matter = entries, excl, rows, matter

    def can_hit(self, state, kind):
        """([(weight, state with it)] of the modifiers that matter and can still come, {side: is there room for one more})."""
        cells, n_p, n_s, z = state
        on, used = {"P": n_p, "S": n_s}, set()
        for c in cells:
            used.add(self.cells[c][0])
            on[self.cells[c][1]] += 1
        room, after = {s: on[s] < self.caps[s] for s in "PS"}, 1 if kind == "conqueror" else z
        return [(w, (tuple(sorted(cells + (c,))), n_p, n_s, after)) for c, w in self.draws[(kind, z)][0]
                if room[self.cells[c][1]] and self.cells[c][0] not in used], room

    def add(self, state, kind):
        """[(chance, state after one more modifier)], [] when there is no room for one."""
        cells, n_p, n_s, z = state
        hits, room = self.can_hit(state, kind)
        _hits, junk, block = self.draws[(kind, z)]
        seen = self.seen.get(state, {}).get(kind)
        if seen:
            part, left = seen[0], dict(zip("PS", seen[1:]))
        else:
            part, left = 1.0, {s: max(0.0, junk[s] - n * block[s]) if room[s] else 0.0 for s, n in (("P", n_p), ("S", n_s))}
        after = 1 if kind == "conqueror" else z
        out = [(w * part, s) for w, s in hits] + [(left[s], (cells, n_p + (s == "P"), n_s + (s == "S"), after)) for s in "PS" if left[s] > 0]
        total = sum(w for w, _s in out)
        return [(w / total, s) for w, s in out] if total > 0 else []

    def follow(self, begin, step, seed, most=40000):
        """The plan (step: state -> move, None = it's over) on items whose every modifier is known, for so many orbs. begin: [(chance, state, the
        unwanted modifiers that are known)]. Writes down in seen, for every state and station craft, the average over the items that came up of (1 / the
        weight that can come, the chance of an unwanted prefix, of an unwanted suffix); a state that hardly came up stays near what add() says."""
        side, excl, entries, rows, rnd = self.side, self.excl, self.entries, self.rows, random.Random(seed)
        total, orbs = {}, 0

        def draw(mods, those):
            used, on = {excl[m[0]] for m in mods}, {"P": 0, "S": 0}
            for m in mods:
                on[side[m[0]]] += 1
            can = [i for i in those if on[side[i]] < self.caps[side[i]] and excl[i] not in used]
            if not can:
                return None
            i = rnd.choices(can, [entries[k][3] for k in can])[0]
            if excl[i] not in self.matter:
                return i, None
            ways = rows[i] or ((entries[i][3], 0),)
            return i, self.cell_of[(i, rnd.choices(ways, [w for w, _b in ways])[0][1])]
        first_of = {}
        for (i, _bits), c in self.cell_of.items():
            first_of.setdefault(c, i)
        plain = {s: [i for i in self.those[("all", 0)] if side[i] == s and excl[i] not in self.matter] for s in "PS"}
        chance = [p for p, _s, _k in begin]
        while orbs < most:
            orbs += 1
            _p, (cells, n_p, n_s, z), known = rnd.choices(begin, chance)[0]
            mods = [(first_of[c], c) for c in cells] + [(i, None) for i in known]
            for s, n in (("P", n_p), ("S", n_s)):
                for _k in range(n - sum(side[i] == s for i in known)):
                    used = {excl[m[0]] for m in mods}
                    can = [i for i in plain[s] if excl[i] not in used]
                    if can:
                        mods.append((rnd.choices(can, [entries[i][3] for i in can])[0], None))
            for _step in range(400):
                junk = [i for i, c in mods if c is None]
                state = (tuple(sorted(c for _i, c in mods if c is not None)), sum(side[i] == "P" for i in junk), sum(side[i] == "S" for i in junk), z)
                row = total.get(state)
                if row is None:                              # what add() goes by counts as five items
                    row = total[state] = {}
                    for t in self.of_tag:
                        hits, room = self.can_hit(state, t)
                        _hits, whole, block = self.draws[(t, z)]
                        w = sum(x for x, _s in hits)
                        guess = [max(0.0, whole[s] - n * block[s]) if room[s] else 0.0 for s, n in zip("PS", state[1:3])]
                        all_ = w + sum(guess)
                        row[t] = [w, [whole[s] if room[s] else 0.0 for s in "PS"], [5 * x / all_ for x in (1.0, *guess)] if all_ > 0 else [0.0] * 3]
                for t, (w, whole, sums) in row.items():
                    left = whole[:]
                    for i in junk:
                        at = side[i] == "S"
                        if left[at]:
                            left[at] = max(0.0, left[at] - self.of_tag[t][side[i]].get(excl[i], 0.0))
                    all_ = w + sum(left)
                    if all_ > 1e-9:                          # else the station has nothing to add to this one
                        sums[0] += 1 / all_
                        sums[1] += left[0] / all_
                        sums[2] += left[1] / all_
                move, orbs = step(state), orbs + 1
                if move is None:
                    break
                if move in ("annul", "bench"):
                    mods.pop(rnd.randrange(len(mods)))
                    new = draw(mods, self.those[("all", z)]) if move == "bench" else None
                else:
                    new = draw(mods, self.those[("all" if move == "exalt" else move, z)])
                    if new is None:
                        break
                    if move not in ("exalt", "conqueror"):
                        mods.pop(rnd.randrange(len(mods)))
                    z = 1 if move == "conqueror" else z
                if new:
                    mods.append(new)
        self.seen = {s: {t: sums for t, (_w, _whole, sums) in row.items() if sums[0]} for s, row in total.items()}

    def take(self, state):
        """[(chance, state after one modifier less)]."""
        cells, n_p, n_s, z = state
        n = len(cells) + n_p + n_s
        out = [(1 / n, (cells[:k] + cells[k + 1:], n_p, n_s, z)) for k in range(len(cells))]
        if n_p:
            out.append((n_p / n, (cells, n_p - 1, n_s, z)))
        if n_s:
            out.append((n_s / n, (cells, n_p, n_s - 1, z)))
        return out


def joined(rows):
    out = {}
    for p, s in rows:
        out[s] = out.get(s, 0.0) + p
    return [(p, s) for s, p in out.items()]


def ready_items(entries, excl, rows, mods, k_dist, caps, frozen=None, conqueror=None):
    """An earlier item as it is when it's ready: [(chance, state)]. mods: its own stats, (pool index, bits) for those that matter to the
    later item, (None, side) for the others. A reroll leaves 4 to 6 modifiers (k_dist), and one with more of them hits more often. The rest came
    with it at random, so one of them can be a stat of the later item already. frozen: its fractured modifier (a pool index), conqueror: the
    influence that it doesn't have yet."""
    cells = [m for m in mods if m[0] is not None]
    board = Board(entries, excl, rows, caps, frozen, conqueror, None, set(cells))
    name = {}                                                # a board's number for a modifier: one that stands for it
    for i_bits, c in board.cell_of.items():
        name.setdefault(c, i_bits)
    rest = [c for c in cells if c not in board.cell_of]     # known, but nothing to the later item
    r_p, r_s = (sum(1 for i, _b in rest if board.side[i] == s) for s in "PS")
    first = (tuple(sorted(board.cell_of[c] for c in cells if c in board.cell_of)), r_p + mods.count((None, "P")), r_s + mods.count((None, "S")), 0)
    m, count = len(mods), {}
    for k, p in k_dist.items():
        k -= int(frozen is not None)
        if k >= m:
            ways = 1.0
            for x in range(m):
                ways *= k - x
            count[k - m] = count.get(k - m, 0.0) + p * ways
    count = count or {0: 1.0}
    total, now, out = sum(count.values()), [(1.0, first)], {}
    for n in range(max(count) + 1):
        for p, s in now if n in count else ():
            out[s] = out.get(s, 0.0) + p * count[n] / total
        now = joined((p * q, t) for p, s in now for q, t in board.add(s, "all") or [(1.0, s)])
    return sorted(((p, (tuple(sorted([name[c] for c in s[0]] + rest)), s[1] - r_p, s[2] - r_s)) for s, p in out.items()), key=lambda x: x[1])


def solve(rows, start, small):
    """x with x[k] = start[k] + the sum of p * x[t] over the (p, t) in rows[k], each place right to within small; None when it isn't found. BiCGSTAB:
    going round and round until nothing changes takes thousands of rounds when a plan takes hundreds of orbs."""
    def dot(u, v):
        return sum(map(operator.mul, u, v))

    def gone(v):
        return [a - sum([p * v[t] for p, t in row]) for a, row in zip(v, rows)]
    x = start[:]
    for _again in range(40):
        r = [b - a for b, a in zip(start, gone(x))]
        if max(map(abs, r), default=0.0) <= small:
            return x
        first = d = r
        rho = dot(first, r)
        for _round in range(150):
            v = gone(d)
            low = dot(first, v)
            if not low:
                break
            alpha = rho / low
            s = [a - alpha * b for a, b in zip(r, v)]
            t = gone(s)
            omega = dot(t, s) / (dot(t, t) or 1.0)
            x = [a + alpha * b + omega * c for a, b, c in zip(x, d, s)]
            r = [a - omega * b for a, b in zip(s, t)]
            now = dot(first, r)
            if max(map(abs, r)) <= small / 2 or not omega or not now or not math.isfinite(now):
                break
            beta, rho = now / rho * alpha / omega, now
            d = [a + beta * (b - omega * c) for a, b, c in zip(r, d, v)]
        if not all(map(math.isfinite, x)):
            return None
    return None


class Job:
    """One target for one item, and what each orb with a price does on the way to it.
    entries, excl: the pool (HortiPool). rows[i]: ((weight, bits), ...) of modifier i, which wanted terms it meets as it is rolled; bit n = an
    avoided one. need: how many terms are enough. price: {"exalt", "annul", "bench": chaos each, "tags": {name: (chaos, pool indices)}, "conqueror":
    (chaos, influence)}; a part without a price is left out. there: the modifiers that the item can start with."""

    def __init__(self, entries, excl, rows, n, need, caps, price, frozen, frozen_bits, there):
        self.n, self.need, self.frozen, self.frozen_bits = n, need, frozen, frozen_bits
        self.conq = price.get("conqueror")
        self.tags = {k: v for k, v in (price.get("tags") or {}).items() if v[0] is not None}
        self.single = [(k, price[k]) for k in ("exalt", "annul", "bench") if price.get(k) is not None]
        self.board = Board(entries, excl, rows, caps, frozen, self.conq[1] if self.conq else None, self.tags, there)

    def state(self, s):
        """An item as it is given: modifiers that have nothing to do with the target count as unwanted ones."""
        cell_of, side = self.board.cell_of, self.board.side
        rest = [side[c[0]] for c in s[0] if c not in cell_of]
        return (tuple(sorted(cell_of[c] for c in s[0] if c in cell_of)), s[1] + rest.count("P"), s[2] + rest.count("S"), s[3] if len(s) > 3 else 0)

    def met(self, s):
        """How many wanted terms it meets, -1 with an avoided one on it."""
        bits = self.frozen_bits
        for c in s[0]:
            bits |= self.board.cells[c][2]
        return -1 if bits >> self.n & 1 else bin(bits).count("1")

    def done(self, s):
        return self.met(s) >= self.need

    def steps(self, s):
        """[(name, chaos, [(chance, state after it)])]"""
        board, out = self.board, []
        less = board.take(s)
        for name, cost in self.single:
            if name == "exalt":
                then = board.add(s, "all")
            elif name == "annul":
                then = less
            else:
                then = joined((p * q, t) for p, r in less for q, t in board.add(r, "all"))
            if then:
                out.append((name, cost, then))
        if self.conq and not s[3] and self.frozen is None and self.conq[0] is not None:
            then = board.add(s, "conqueror")
            if then:
                out.append(("conqueror", self.conq[0], then))
        for name, (cost, _those) in self.tags.items() if less and not (self.conq and s[3]) else ():
            then = []
            for p, t in board.add(s, name):
                new = [c for c in t[0] if t[0].count(c) > s[0].count(c)]
                for q, r in less:                               # one of the others goes
                    if new:
                        then.append((p * q, (tuple(sorted(r[0] + (new[0],))), r[1], r[2], r[3])))
                    else:
                        then.append((p * q, (r[0], r[1] + t[1] - s[1], r[2] + t[2] - s[2], r[3])))
            if then:
                out.append((name, cost, joined(then)))
        return out


def one_step(entries, excl, rows, n, need, caps, item, price, frozen=None, frozen_bits=0):
    """[(chance that it finishes the item, step, chaos, chance that it takes a wanted stat away)]: first what takes nothing away, the best chance
    first. For an item that no known way makes again, so that nobody can say what a miss costs. Everything as for finish; item: one of its
    starts."""
    job = Job(entries, excl, rows, n, need, caps, price, frozen, frozen_bits, set(item[0]))
    s = job.state(item)
    out = [(sum(p for p, t in then if job.done(t)), name, cost, sum(p for p, t in then if not job.done(t) and 0 <= job.met(t) < job.met(s)))
           for name, cost, then in job.steps(s)] if not job.done(s) else []
    return sorted((x for x in out if x[0] > 0), key=lambda x: (x[3] > .02, -x[0], x[2]))


def finish(entries, excl, rows, n, need, caps, starts, price, reset, frozen=None, frozen_bits=0, draw=None, seed=5):
    """The cheapest way to turn an item into the target with orbs that keep the rest of it, one decision after each orb. None when it can't
    be counted (no price for any of it, or no price for starting over).

    The first six and price: see Job. starts: [(chance, (((pool index, bits), ...), unwanted prefixes, unwanted suffixes))]. reset: what starting
    over on the same item costs on average, draw(rnd): one such cost.
    Gives {cost, bad (9 in 10 cost less), again (chance that it's started over), lost (... before anything was used on it), uses {name: how many},
    first (the first step), chance (that it finishes the item), policy}."""
    if reset is None:
        return None
    job = Job(entries, excl, rows, n, need, caps, price, frozen, frozen_bits, {c for _p, s in starts for c in s[0]})
    board, least = job.board, min(.001, reset * 1e-7)       # a price of 0: a step still counts, or a plan could go round in circles for nothing
    chaos = {**dict(job.single), **{k: v[0] for k, v in job.tags.items()}, **({"conqueror": job.conq[0]} if job.conq and job.conq[0] is not None else {})}
    chaos = {k: max(least, c) for k, c in chaos.items()}
    small = max(1e-13 * reset, 1e-5 * min(chaos.values(), default=1.0))
    begin = [(p, job.state(s)) for p, s in starts]

    def plan():
        """(ids, pick, finished, value): the cheapest step for every item that can come up, by what the board says now."""
        ids, order, todo = {}, [], [s for _p, s in begin]

        def number(s):
            if s not in ids:
                ids[s] = len(order)
                order.append(s)
                todo.append(s)
            return ids[s]
        for s in list(todo):
            number(s)
        moves, seen = {}, set()                                 # number of a state -> its steps
        while todo:
            s = todo.pop()
            if s in seen:
                continue
            seen.add(s)
            if len(order) > LIMIT:
                return None
            for name, _cost, then in job.steps(s) if not job.done(s) else ():
                stay = sum(p for p, t in then if t == s)        # one unwanted modifier for another: the same step again, so all of them are one move
                if chaos[name] < reset and stay < 1 - 1e-9:
                    moves.setdefault(ids[s], []).append((name, chaos[name], stay, chaos[name] / (1 - stay), [(p / (1 - stay), number(t)) for p, t in then if t != s]))
        finished = [job.done(s) for s in order]
        value = [0.0 if d else reset for d in finished]
        for _round in range(12):                               # from above, so each round is a plan that comes to an end
            for k, ways in moves.items():
                value[k] = min(reset, min(all_ + sum([p * value[t] for p, t in then]) for _name, _cost, _stay, all_, then in ways))
        pick = {}
        for _round in range(80):                               # what the plan costs, then a better step wherever there is one, until there is none
            changed = 0
            for k, ways in moves.items():
                cost, way = min(((way[3] + sum([p * value[t] for p, t in way[4]]), way) for way in ways), key=lambda x: x[0])
                have = pick.get(k)
                if cost < reset * (1 - 1e-9) if _round == 0 else cost < value[k] - 1e-7 * (1 + value[k]) and way is not have:
                    pick[k], changed = way, changed + 1
            if not changed:
                break
            at = {k: n for n, k in enumerate(pick)}
            got = solve([[(p, at[t]) for p, t in way[4] if t in at] for way in pick.values()],
                        [way[3] + sum(p * (0.0 if finished[t] else reset) for p, t in way[4] if t not in at) for way in pick.values()], small)
            if got is None:
                return None
            value = [0.0 if d else reset for d in finished]
            for k, n in at.items():
                value[k] = got[n]
        return ids, pick, finished, value

    known = [[c[0] for c in s[0] if c not in board.cell_of] for _p, s in starts]
    ids, pick, finished, value = {}, {}, [], []
    for again_ in range(3):
        got = plan()
        if got is None:
            return None
        ids, pick, finished, value = got
        if again_ == 2 or not any(way[0] in job.tags for way in pick.values()):
            break
        board.follow([(p, s, k) for (p, s), k in zip(begin, known)], lambda s: pick[ids[s]][0] if ids.get(s) in pick else None, seed + again_)
    # what following that plan takes: how often each item comes up, so how often each step is used and it ends in starting over
    reach, todo = {}, [ids[s] for _p, s in begin]
    while todo:
        k = todo.pop()
        if k not in reach:
            reach[k] = len(reach)
            todo += [t for _p, t in pick[k][4]] if k in pick else []
    into, came = [[] for _k in reach], [0.0] * len(reach)
    for k in reach:
        for p, t in pick[k][4] if k in pick else ():
            into[reach[t]].append((p, reach[k]))
    for p, s in begin:
        came[reach[ids[s]]] += p
    comes = solve(into, came, 1e-7)
    if comes is None:
        return None
    uses = {}
    for k, (name, _cost, stay, _all, _then) in pick.items():
        if k in reach:
            uses[name] = uses.get(name, 0.0) + comes[reach[k]] / (1 - stay)
    p_again = sum(comes[at] for k, at in reach.items() if k not in pick and not finished[k])
    lost = sum(p for p, s in begin if not finished[ids[s]] and ids[s] not in pick)
    cost = sum(c * chaos[nm] for nm, c in uses.items()) + p_again * reset
    if abs(cost - sum(p * value[ids[s]] for p, s in begin)) > .01 * cost + 1e-6:       # two ways to the same number: they have to agree
        return None
    rnd = random.Random(seed)
    draw = draw or (lambda r: r.expovariate(1 / reset) if reset > 0 else 0.0)
    steps, runs = sum(comes[reach[k]] for k in pick if k in reach), []
    for _ in range(min(4000, int(2e6 / max(steps, 1))) if pick and steps <= 5000 else 0):
        x, spent = rnd.random(), 0.0
        for p, s in begin:
            x -= p
            k = ids[s]
            if x <= 0:
                break
        while k in pick:
            _name, c, stay, _all, then = pick[k]
            spent += c * (1 + int(math.log(1 - rnd.random()) / math.log(stay)) if stay > 0 else 1)
            x = rnd.random()
            for p, k in then:
                x -= p
                if x <= 0:
                    break
        runs.append(spent + (0.0 if finished[k] else draw(rnd)))
    if not pick:
        runs = [0.0 if p_again < .5 else draw(rnd) for _ in range(4000)]
    first = max(begin, key=lambda b: b[0])[1]

    def policy(s):
        k = ids.get(job.state(s))
        return pick[k][0] if k in pick else None
    # hundreds of orbs per hit: nine in ten are done by 2.3 times the average, like the wait for anything that comes by chance
    return {"cost": cost, "bad": sorted(runs)[int(.9 * len(runs))] if runs else cost * math.log(10), "again": p_again, "lost": lost, "uses": {USE.get(nm, nm): c for nm, c in uses.items() if c > 1e-9},
            "first": pick[ids[first]][0] if ids[first] in pick else None, "policy": policy,
            "chance": sum(p for p, t in pick[ids[first]][4] if finished[t]) * (1 - pick[ids[first]][2]) if ids[first] in pick else 0.0}


# ------------------------------------------------------------------------------- craft, buy or upgrade, and what a stage costs
def craft_known(p):
    """A craft estimate with every part of it priced."""
    return bool(p) and p.get("craft") is not None and not p.get("unknown")


def buy_known(p):
    return bool(p) and p.get("buy") is not None and p.get("sellers", 0) >= MIN_SELLERS


def upgrade_known(p):
    """Crafting on the item of an earlier stage, with everything it takes priced."""
    up = (p or {}).get("up")
    return bool(up) and up.get("cost") is not None and not up.get("unknown")


def item_choice(p):
    """("craft", "buy" or "upgrade", chaos) for the cheapest known way to get one item, or (None, None). A craft with an unpriced part costs
    at least its priced part: only what costs no more than that is the cheapest for sure."""
    if not p:
        return None, None
    ways = ([(p["craft"], "craft")] if craft_known(p) else []) + ([(p["buy"], "buy")] if buy_known(p) else []) + ([(p["up"]["cost"], "upgrade")] if upgrade_known(p) else [])
    if p.get("craft") is not None and not craft_known(p):
        ways = [w for w in ways if w[0] <= p["craft"]]
    if not ways:
        return None, None
    cost, how = min(ways)
    return how, cost


def save_up(rows):
    """What a stage costs. rows: [(label, price or None, done)]; a price has craft and bad (9 in 10 crafts cost less) in Chaos Orbs, unknown (parts
    without a price), uses {currency: count}, buy, sellers, and up for the upgrade of an earlier item (only the extra work: the item itself is
    paid in its own stage). Done items are left out. An item with no known price is listed in unknown and never counted as 0."""
    out = {"mix": 0.0, "mix_bad": 0.0, "buy_in_mix": 0.0, "currencies": {}, "unknown": [], "done": [], "swingy": [], "upgrades": []}
    all_craft, no_craft, all_buy, no_buy = 0.0, [], 0.0, []
    for label, p, done in rows:
        if done:
            out["done"].append(label)
            continue
        if craft_known(p):
            all_craft += p["craft"]
        else:
            no_craft.append(label)
        if buy_known(p):
            all_buy += p["buy"]
        else:
            no_buy.append(label)
        how, cost = item_choice(p)
        if how is None:
            out["unknown"].append(label)
            continue
        out["mix"] += cost
        if how == "buy":
            out["mix_bad"] += cost
            out["buy_in_mix"] += cost
            continue
        way = p["up"] if how == "upgrade" else p
        if how == "upgrade":
            out["upgrades"].append((label, way["stage"]))
        if way.get("bad") is None:                         # no 9-in-10 cost: said so, never the average
            out["swingy"].append(label)
        else:
            out["mix_bad"] += way["bad"]
        for name, c in (way.get("uses") or {}).items():
            out["currencies"][name] = out["currencies"].get(name, 0) + c
    out["craft_all"], out["buy_all"] = (all_craft, no_craft), (all_buy, no_buy)
    return out


def alone(rows):
    """The total for a player who starts at this stage and has nothing to craft on."""
    return save_up([(label, {k: v for k, v in (p or {}).items() if k != "up"} or None, d) for label, p, d in rows])
