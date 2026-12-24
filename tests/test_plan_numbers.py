# The planner's chance for a regex with numbers against pretend crafts: items with real names, tiers and rolls, written the way Ctrl+Alt+C
# copies them, and counted by the matching that the runs use. Run: python tests/test_plan_numbers.py
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins for tkinter come from test_helpers.py
exec(open(os.path.join(HERE, "test_helpers.py"), encoding="utf-8").read().split("\ncheck(m.ntfy_topic(")[0])

DATA, ILVL = m.horti_data(), 84


def bench(cls, ilvl=ILVL, infl=()):
    """(pool, label function as the planner has it, item type index, base index) of the first base of an item type."""
    ci = next(k for k, c in DATA["c"].items() if DATA["names"][k] == cls)
    pool, own = m.HortiPool(ci, 0, ilvl, infl), m.pool_own_texts(ci, 0)
    key = lambda i: (pool.data_group[i], pool.entries[i][1], pool.entries[i][5])
    label = lambda i: own[key(i)][0] if key(i) in own else pool.entries[i][0]
    label.extra = lambda i: own[key(i)][2] + own[key(i)][1] if key(i) in own else []
    label.rolls, label.essences = m.plan_rolls(pool, ci, 0), m.plan_essences(cls, ci, 0)
    return pool, label, ci


def number(rnd, a, b, text):
    fine = (" Leeched as " in text or "Minions Leech" in text or "% to" in text and "Critical Strike Chance" in text) and "increased" not in text     # in hundredths
    places = 2 if fine else max(len(x.partition(".")[2]) for x in (a, b))
    n = round((float(b) - float(a)) * 10 ** places)
    x = f"{float(a) + rnd.randint(min(n, 0), max(n, 0)) / 10 ** places:.{places}f}"
    return x.rstrip("0").rstrip(".") if fine else x


def shown(rnd, side, name, tier, text):
    """A modifier as Ctrl+Alt+C shows it, with a roll."""
    text = re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", lambda g: number(rnd, *g.groups(), text) + g.group(0), text)
    return f'{{ {"Prefix" if side == "P" else "Suffix"} Modifier "{name or "x"}" (Tier: {tier}) }}\n' + text.replace(" / ", "\n")


def crafted(rnd, pool, rolls, k_dist, caps, essence=None):
    """One item as Ctrl+Alt+C copies it, rerolled with a Chaos Orb or an essence."""
    k, cnt, used, out = rnd.choices(list(k_dist), list(k_dist.values()))[0], {"P": 0, "S": 0}, set(), []
    if essence:
        group, side, tier, name, text = essence
        out, k = [shown(rnd, side, name, tier, text)], k - 1
        cnt[side] += 1
        used.add(pool.excl[pool.by_group[group]])
    while k > 0:
        can = [i for i, e in enumerate(pool.entries) if pool.excl[i] not in used and cnt[e[1]] < caps[e[1]]]
        if not can:
            break
        i = rnd.choices(can, [pool.entries[j][3] for j in can])[0]
        e = pool.entries[i]
        tier = rnd.choices([t for _l, _w, t in e[4]], [w for _l, w, _t in e[4]])[0]
        name, text = next(((n, x) for t, n, x in rolls(i) if t == tier), ("", "nothing known"))
        out.append(shown(rnd, e[1], name, tier, text))
        used.add(pool.excl[i])
        cnt[e[1]] += 1
        k -= 1
    return "Item Class: x\nRarity: Rare\nThing\nBase\n--------\nItem Level: 84\n--------\n" + "\n".join(out) + "\n"


CASES = (("Rings", "", ('"to maximum life"', '"[789]. to maximum life"', '"7. to maximum life"', r'"^\+[67]. to maximum life"', '"to maximum life" "3.% to fire res"',
                        '"to cold res" "!7. to maximum life"', r'"\d\d\d to maximum life"', r'"\(70-84\) to max"', '"^virile$"', '"iri"', '"adds 1. to 2"', '"!to maximum life" "to cold res"',
                        '"4.% to (fire|cold|lightning) res"', r'"\+. to maximum life"', '"[5-9]. to maximum life" "![5-7]. to maximum life"', '"to maximum life" "[89]. to maximum life"',
                        ('"7. to maximum life" "8. to maximum life"', 1), ('"7. to maximum life" "to fire res" "to cold res"', 2), '"0.2[2-9]% of physical attack damage leeched as life"')),
         ("Boots", "", ('"30% increased movement"', '"[23].% increased movement" "to maximum life"', '"!1.% increased movement" "to fire res"')),
         ("Body Armours", "", (r'"to armour\n.*to maximum life"', '"1.. to maximum life"', '"[89].% increased armour"')),
         ("Belts", "Deafening Essence of Dread", ('"(4[89].|5..) to armour"', '"4[89]. to armour"', '"!4[89]. to armour" "to maximum life"', '"^essences$"')),
         ("Rings", "Deafening Essence of Greed", ('"to maximum life"', '"[789]. to maximum life"', '"to maximum life" "to fire res"', '"1.. to maximum life"')),
         ("Two Hand Axes", "", (r'"6[789]% increased physical damage"',)),
         ("Rings", ("Sanctified Fossil",), ('"[89]. to maximum life"', '"[89]. to maximum life" "4.% to fire res"')),
         ("Rings", ("Pristine Fossil", "Metallic Fossil"), ('"[789]. to maximum life"', '"1.. to maximum life" "![5-9].% increased"')),
         ("Body Armours", ("Aberrant Fossil", "Dense Fossil"), ('"1.. to maximum life" "3.% to (fire|cold|lightning) res"', '"3.% to (fire|cold|lightning) res"')))
TRIES = 30000
for cls, essence, regexes in CASES:
    pool, label, ci = bench(cls)
    k_dist, caps = m.horti_k_dist(cls, "", "essence" if isinstance(essence, str) and essence else ""), dict(zip("PS", m.horti_max_affixes(cls)))
    fossils, essence = (essence, "") if isinstance(essence, tuple) else ((), essence)
    rolled = m.fossil_pool(pool, fossils) if fossils else pool              # a pool of its own: other weights, some modifiers gone
    k_ess = next((k for k in label.essences if DATA["ess"][k][0] == essence), None)
    check(bool(essence) == (k_ess is not None), f"{essence} on {cls}")
    rnd = random.Random(7)
    texts = {pool.entries[i][0]: label.rolls(i) for i in range(pool.n)}
    items = [crafted(rnd, rolled, lambda i: texts[rolled.entries[i][0]], k_dist, caps, label.essences.get(k_ess)) for _ in range(TRIES)]
    for rx in regexes:
        rx, need = rx if isinstance(rx, tuple) else (rx, 0)
        terms = m.parse_terms(rx, m.craft_match_text)[0]
        real = sum(m.terms_match(terms, x, need) for x in items) / TRIES
        raws = []
        sets, _avoid, _details, unmatched = m.plan_wants(rx, pool, label, raws)
        check(not unmatched, f"{cls} {rx}: found")
        marks = m.plan_marks(rx, pool, label, sets, raws, {})
        said = m.horti_simulate(rolled, "essence" if essence else "chaos", {}, need=need or len(sets), marks=dict(marks, fixed=marks["ess"].get(k_ess)), k_dist=k_dist,
                                fixed=label.essences[k_ess][:3] if essence else None, max_p=caps["P"], max_s=caps["S"], trials=400000, min_trials=120000, rel_err=0.01, time_cap=6)["p"]
        off = 4 * (real * (1 - real) / TRIES) ** 0.5 + 0.02 * real + 2 / TRIES
        print(f"{cls:13}{rx:62}{need or '':2} crafts {real:8.3%}  planner {said:8.3%}")
        check(abs(said - real) <= off, f"{cls} {essence or fossils} {rx}: {real:.3%} of {TRIES:,} crafts match, the planner says {said:.3%}")
check(m.fine_ranges("(0.2-0.4)% of Physical Attack Damage Leeched as Life") == [0] and not m.fine_ranges("(15-25)% increased Maximum total Life Recovery per second from Leech")
      and m.tier_rolls("0.2", "0.23", True) == ["0.2", "0.21", "0.22", "0.23"], "leech rolls in hundredths, what is only about leech doesn't")
# a mod on the player's item is judged by its own lines, and one picked by hand by what every roll of it meets
pool, label, ci = bench("Rings")
ON_ = ("Item Class: Rings\nRarity: Rare\nx\nRuby Ring\n--------\nItem Level: 84\n--------\n{ Fractured Suffix Modifier \"of the Yeti\" (Tier: 6) }\n+20(18-23)% to Cold Resistance (fractured)\n"
       "{ Suffix Modifier \"of the Storm\" (Tier: 2) }\n+45(42-45)% to Lightning Resistance\n{ Prefix Modifier \"Robust\" (Tier: 3) }\n+72(70-84) to maximum Life\n")
PLAIN_ = re.sub(r"(?m)^\{.*\n", "", re.sub(r"(?<=\d)\([^)]*\)", "", ON_))
for rx, group, text, want in (('"4.% to (fire|cold|lightning) res" "to maximum life"', "ColdResistance", ON_, 0), ('"4.% to (fire|cold|lightning) res" "to maximum life"', "LightningResistance", ON_, 1),
                              ('"4.% to (fire|cold|lightning) res" "to maximum life"', "LightningResistance", PLAIN_, 1), ('"4.% to (fire|cold|lightning) res" "to maximum life"', "ColdResistance", PLAIN_, 0),
                              ('"7. to maximum life"', "IncreasedLife", ON_, 1), ('"7. to maximum life"', "IncreasedLife", PLAIN_, 1), ('"8. to maximum life"', "IncreasedLife", ON_, 0),
                              ('"to cold res" "!7. to maximum life"', "IncreasedLife", ON_, -1), ('"to maximum life" "4.% to fire res"', "IncreasedLife", "", 1),
                              ('"7. to maximum life"', "IncreasedLife", "", 0), ('"^robust$"', "IncreasedLife", ON_, 1)):
    raws = []
    sets = m.plan_wants(rx, pool, label, raws)[0]
    marks = m.plan_marks(rx, pool, label, sets, raws, {}, None, [group], text, {"IncreasedLife": 3, "ColdResistance": 6, "LightningResistance": 2} if text else {})
    got = m.marks_met(marks, m.marks_now(marks, [group]))
    check(got == want and (group in marks["unread"]) == (not text and "7." in rx), f"{group} on the item, {rx}, {'detailed' if text == ON_ else 'plain' if text else 'no'} copy: {got}, {marks['unread']}")
# affix names belong to their own tier: the item regex editor has them from another list (the modifier sheet), so the two are compared
right = other = 0
for ci, cls in DATA["names"].items():
    if ci not in DATA["c"] or cls not in m.craft_data()[0]:
        continue
    pool, label, _ci = bench(cls, 100)
    texts = {}
    for i in range(pool.n):
        for tier, name, text in label.rolls(i):
            texts.setdefault(name.lower(), set()).add(re.sub(r"[^a-z%]+", " ", text.lower()).strip() + "|" + "".join(re.findall(r"\d+", text)[:2]))
    for row in m.craft_data()[0][cls]:
        for t in m.craft_ts(row, 1):
            name = m.craft_term_of(t).lower()
            if name in texts and re.search(r"\d", t[0]):
                mine = re.sub(r"[^a-z%]+", " ", t[0].lower()).strip() + "|" + "".join(re.findall(r"\d+", t[0])[:2])
                right += mine in texts[name]
                other += mine not in texts[name]
print(f"names of best tiers: {right} with the same roll in both lists, {other} not")
check(right > 400 and other < right * 0.1, f"affix names on the wrong tier: {other} of {right + other}")
# "Plan this item" gives the planner, and with linked pages the crafting pages, one term for each modifier: a run has to stop on it
mods, alone, wrong = 0, 0, []
for ci, cls in DATA["names"].items():
    if ci not in DATA["c"]:
        continue
    pool, label, _ci = bench(cls, 86)
    labels = [label(i) for i in range(pool.n)]
    found = {}

    def hits(term):
        if term not in found:
            found[term] = {pool.by_group[g] for s in m.plan_wants(f'"{term}"', pool, label)[0] for g in s}
        return found[term]
    for i in range(pool.n):
        rows = [r for r in label.rolls(i) if r[2]]
        if not rows:
            continue
        mods += 1
        term = m.PCB.pick_term(labels[i], {i}, hits)
        alone += term is not None
        term = term or m.PCB.closest_term(labels[i], {i}, hits)[0]
        _tier, name, text = rows[0]
        text = re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", lambda g: g.group(1) + g.group(0), text).replace(" / ", "\n")
        item = f'Item Class: x\n--------\n{{ Prefix Modifier "Other" (Tier: 1) }}\n+5(4-6) to Something\n{{ Prefix Modifier "{name or "x"}" (Tier: 1) }}\n{text}\n'
        if term is None or not m.terms_match(m.parse_terms(f'"{term}"', m.craft_match_text)[0], item):
            wrong.append((cls, labels[i], term))
print(f"{mods} modifiers, {alone} with a term of their own, a run wouldn't stop on {len(wrong)}")
check(mods > 800 and alone > mods * 0.9 and not wrong, f"terms on which no run would stop: {wrong[:6]}")
print("ALL PASSED")
