# The craft luck card: the chance behind it against pretend crafts that are counted by the matching the runs use, and its words.
# Run: python tests/test_luck.py
import os
import random

HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins for tkinter, and the pretend crafts, come from test_plan_numbers.py
exec(open(os.path.join(HERE, "test_plan_numbers.py"), encoding="utf-8").read().split("\nCASES = ")[0])
import poe1_luck as LK


def magic(rnd, pool, rolls, aug=None):
    """One magic item after an Orb of Alteration, as Ctrl+Alt+C copies it: one or two modifiers equally often. aug(text, sides): would the
    run use an Augmentation on it?"""
    mods = []

    def add():
        have = {pool.entries[i][1] for i, _t in mods}
        can = [i for i, e in enumerate(pool.entries) if e[1] not in have and pool.excl[i] not in {pool.excl[j] for j, _t in mods}]
        i = rnd.choices(can, [pool.entries[j][3] for j in can])[0]
        e = pool.entries[i]
        tier = rnd.choices([t for _l, _w, t in e[4]], [w for _l, w, _t in e[4]])[0]
        name, text = next(((n, x) for t, n, x in rolls[i] if t == tier), ("", "nothing known"))
        mods.append((i, shown(rnd, e[1], name, tier, text)))

    def text():
        return MAGIC.format("\n".join(t for _i, t in mods))
    for _ in range(rnd.choice((1, 2))):
        add()
    if len(mods) == 1 and aug and aug(text(), {pool.entries[i][1] for i, _t in mods}):
        add()
    return text()


MAGIC = "Item Class: Rings\nRarity: Magic\nHale Two-Stone Ring of the Pugilist\n--------\nItem Level: 84\n--------\n{}\n"
rnd = random.Random(5)
pool, label, ci = bench("Rings")
base = DATA["c"][ci]["v"][0][1][0]
MAGIC = MAGIC.replace("Two-Stone Ring", base)
rolls = {i: label.rolls(i) for i in range(pool.n)}
TRIES = 60000
plain = [magic(rnd, pool, rolls) for _ in range(TRIES)]


def compare(said, real, n, what):
    off = 4 * (real * (1 - real) / n) ** 0.5 + 0.02 * real + 2 / n
    print(f"{what:92} crafts {real:8.3%}  card {said or 0:8.3%}")
    check(said is not None and abs(said - real) <= off, f"{what}: {real:.3%} of {n:,} crafts match, the card goes by {said}")


for rx in ('"to maximum life"', '"[789]. to maximum life"', '"to maximum life" "to fire res"', '"to maximum life|to fire res"', '"virile"', '"to cold res" "!to maximum life"',
           '"4.% to (fire|cold|lightning) res"', '"to maximum life" "!to (fire|cold|lightning) res"'):
    terms = m.parse_terms(rx, m.craft_match_text)[0]
    real = sum(all(t.search(x) for t in terms) for x in plain) / TRIES
    compare(m.hit_chance("alt", rx, 0, MAGIC.format(""), adv=True), real, TRIES, f"Alteration {rx}")
# which side of this very item can still bring a stat: by its base and its level. The app went by a list that has only the best tiers, and said that a Chain Belt
# of item level 4 can't have life at all: it never got an Augmentation (found in the game, 25 Dec 2026)
def sides_on(rx, text, cls=None):
    ts = m.parse_terms(rx, m.craft_match_text)[0]
    got = m.item_sides(ts, text, cls)
    return ["".join(sorted(got[id(t)])) for t in ts]


BELT = "Item Class: Belts\nRarity: Magic\nChain Belt of the Brute\n--------\nItem Level: 4\n--------\n{ Suffix Modifier \"of the Brute\" (Tier: 10) }\n+12(8-12) to Strength\n"
GIZMO = BELT.replace("Belts", "Gizmos").replace("Chain Belt", "Nonsense")
SWORD = "Item Class: One Hand Swords\nRarity: Magic\n%s\n--------\nItem Level: %d\n--------\n%s Item\n"
ASTROLABE = "Item Class: Amulets\nRarity: Magic\nAstrolabe Amulet\n--------\nItem Level: 86\n--------\nShaper Item\nElder Item\nCrusader Item\nRedeemer Item\nHunter Item\nWarlord Item\n"
BOOTS = "Item Class: Boots\nRarity: Magic\nIron Greaves\n--------\nItem Level: %d\n--------\n"
for what, got, want in (
        ("a belt of level 4", sides_on('"to maximum life" "to strength" "[89]. to maximum life" "of the brute" "hale" "strength|life"', BELT), ["P", "S", "", "S", "P", "PS"]),
        ("the same at level 86", sides_on('"[89]. to maximum life" "movement speed"', BELT.replace("Item Level: 4", "Item Level: 86")), ["P", ""]),
        ("a Hunter's belt", sides_on('"movement speed"', BELT.replace("Item Level: 4", "Item Level: 86") + "--------\nHunter Item\n"), ["S"]),
        ("a Hunter's sword of level 70: the list leaves the lowest tier out", sides_on('"attacks with this weapon penetrate"', SWORD % ("Graceful Sword", 70, "Hunter")), ["P"]),
        ("an Elder's two-handed axe: the pools don't have all of those either", sides_on('"to weapon range"', SWORD.replace("One Hand Swords", "Two Hand Axes") % ("Noble Axe", 86, "Elder")), ["S"]),
        ("an amulet that always has all six", sides_on('"increased damage per frenzy charge"', ASTROLABE) + sides_on('"increased damage per frenzy charge"', ASTROLABE.split("Shaper")[0]), ["P", "P"]),
        ("a Crusader's belt", sides_on('"movement speed"', BELT.replace("Item Level: 4", "Item Level: 86") + "--------\nCrusader Item\n"), [""]),
        ("boots of level 20", sides_on('"movement speed" "3.% increased movement speed"', BOOTS % 20), ["P", ""]),
        ("boots of level 86", sides_on('"3.% increased movement speed"', BOOTS % 86), ["P"]),
        ("a base that the app doesn't know: the list of its type", sides_on('"to maximum life" "movement speed"', BELT.replace("Chain Belt", "Nonsense Belt")), ["P", "S"]),    # Hunter's
        ("a type that it doesn't know: the one that is picked", sides_on('"to maximum life" "movement speed"', GIZMO, "Boots"), ["P", "PS"]),
        ("... or every type", sides_on('"to strength" "movement speed"', GIZMO), ["S", "PS"])):
    if got != want:
        raise SystemExit(f"FAIL {what}: {got}, not {want}")
# smart Augmentations: only where the open side can still finish the item
sides_of = m.craft_side_map("Rings")
for rx, pair, alone in (('"to maximum life" "to fire res"', True, True), ('"to maximum life" "to fire res"', False, True), ('"to maximum life"', True, True),
                        ('"to maximum life"', True, False), ('"to maximum life" "!to fire res"', True, True)):
    terms = m.parse_terms(rx, m.craft_match_text)[0]
    pos = [t for t in terms if not t.neg]
    sides = {t.raw: m.craft_term_sides(t, sides_of) for t in pos}

    def aug(text, have):
        """smart_wants_augment of the run"""
        miss = [t for t in pos if not t.search(text)]
        return (all(t.search(text) for t in terms if t.neg) and len(miss) == 1 and bool(({"P", "S"} - have) & sides[miss[0].raw])
                and (pair if len(pos) >= 2 else alone))
    n = TRIES // 2
    real = sum(all(t.search(x) for t in terms) for x in (magic(rnd, pool, rolls, aug) for _ in range(n))) / n
    compare(m.hit_chance("alt", rx, 0, MAGIC.format(""), smart={"sides": sides, "pair": pair, "open": alone}, adv=True), real, n, f"smart {pair} {alone} {rx}")

# rares: Chaos Orbs, an essence, a station craft
RARE = f"Item Class: Rings\nRarity: Rare\nDoom Loop\n{base}\n--------\nItem Level: 84\n--------\n{{ Prefix Modifier \"Hale\" (Tier: 9) }}\n+12(10-14) to maximum Life\n"
caps, kd = {"P": 3, "S": 3}, m.horti_k_dist("Rings")
greed = next(k for k in label.essences if DATA["ess"][k][0] == "Deafening Essence of Greed")
fire = {i for i in pool.tagged("fire")}
for tab, name, rx, need in (("essence", "Chaos Orb", '"to maximum life" "to fire res"', 0), ("essence", "Chaos Orb", '"to maximum life" "to fire res" "to cold res"', 2),
                            ("essence", "Deafening Essence of Greed", '"to maximum life" "to fire res"', 0)):
    n = 30000
    items = [crafted(rnd, pool, lambda i: rolls[i], {4: 1.0} if "Greed" in name else kd, caps, label.essences[greed] if "Greed" in name else None) for _ in range(n)]
    terms = m.parse_terms(rx, m.craft_match_text)[0]
    compare(m.hit_chance(tab, rx, need, RARE, name), sum(m.terms_match(terms, x, need) for x in items) / n, n, f"{name} {rx} {need or ''}")
craft = next(c["text"] for c in m.HORTI_CRAFTS if c["model"] == ("reforge", "fire"))
p_ = m.hit_chance("horti", '"to fire res"', 0, RARE, craft)
check(p_ and p_ > 3 * m.hit_chance("essence", '"to fire res"', 0, RARE, "Chaos Orb"), f"a Fire reforge finds fire resistance far more often than a Chaos Orb ({p_})")

# an item without an implicit: its name, its own numbers and "Item Level" are on every copy, but a run with Ctrl+Alt+C doesn't look at them
KNOWN = m.PCB.base_index(DATA)


def rare_of(name, head, *mods):
    """A rare of this base as Ctrl+Alt+C copies it, and what a Chaos Orb does to it: (text, chance the crafts give for a regex)."""
    c_, v_ = KNOWN[name]
    pool_, label_ = m.plan_pool(c_, v_, 84, set(), name)
    rolls_, cn = {i: label_.rolls(i) for i in range(pool_.n)}, DATA["names"][str(c_)]
    caps_ = dict(zip("PS", m.horti_max_affixes(cn, name)))
    text = f"Item Class: {cn}\nRarity: Rare\nVirile Doom\n{name}\n--------\n{head}\n--------\nItem Level: 84\n--------\n" + "".join(f"{x}\n" for x in mods)

    def crafts(rx, n=20000):
        terms = m.parse_terms(rx, m.craft_match_text)[0]
        return sum(m.terms_match(terms, crafted(rnd, pool_, lambda i: rolls_[i], m.horti_k_dist(cn, name), caps_), 0) for _ in range(n)) / n
    return text, crafts


LIFE9 = "{ Prefix Modifier \"Hale\" (Tier: 9) }\n+12(10-14) to maximum Life"
for name, head, rx in (("Despot Axe", "Two Handed Axe\nPhysical Damage: 90-122\nCritical Strike Chance: 5.00%\nAttacks per Second: 1.40", '"critical strike chance" "attack speed"'),
                       ("Vaal Regalia", "Energy Shield: 205", '"energy shield" "to maximum life"'), ("Vaal Regalia", "Energy Shield: 205", '"virile" "energy shield"')):
    text_, crafts = rare_of(name, head, LIFE9)
    real = crafts(rx)
    compare(m.hit_chance("essence", rx, 0, text_, "Chaos Orb"), real, 20000, f"{name} {rx}")
    normal = text_.replace("Rarity: Rare\nVirile Doom\n", "Rarity: Normal\n").replace(LIFE9 + "\n", "")
    compare(m.hit_chance("essence", rx, 0, normal, "Chaos Orb", adv=True), real, 20000, f"  the same from a Normal one")
    check(m.hit_chance("essence", rx, 0, normal, "Chaos Orb") != m.hit_chance("essence", rx, 0, normal, "Chaos Orb", adv=True), "a plain copy shows the header, and the run looks at it")
text_, _c = rare_of("Vaal Regalia", "Energy Shield: 205", LIFE9)
one_, two_ = (m.hit_chance("alt", rx, 0, text_.replace("Rare", "Magic").replace("Virile Doom\n", "Virile ")) for rx in ('"to fire res"', '"energy shield" "to fire res"'))
check(two_ < 0.6 * one_, f"Alterations too: the armour's own energy shield isn't a modifier ({one_}, {two_})")

# what an item has for good counts: an implicit that meets a term, a fractured modifier
LIFE = "Item Class: Rings\nRarity: Rare\nDoom Loop\nCoral Ring\n--------\nItem Level: 84\n--------\n+25 to maximum Life (implicit)\n--------\n+20% to Cold Resistance\n+31 to maximum Mana\n"
both, one = m.hit_chance("essence", '"to maximum life" "to fire res"', 0, LIFE, "Chaos Orb"), m.hit_chance("essence", '"to fire res"', 0, LIFE, "Chaos Orb")
check(abs(both - one) < 0.1 * one, f"the ring's own life counts already ({both}, {one})")
check(m.hit_chance("essence", '"to maximum life"', 0, LIFE, "Chaos Orb") is None, "an item that has it anyway has no luck")
check(m.hit_chance("essence", '"to fire res" "!to maximum life"', 0, LIFE, "Chaos Orb") is None, "nor one that can never match")
fixed_ = m.fixed_item_text(LIFE, *(lambda f: (f[0], f[-1]))(m.item_base(LIFE)))
check("+25 to maximum Life" in fixed_ and "Coral Ring" in fixed_ and not any(x in fixed_ for x in ("Cold", "Mana", "Doom Loop")), fixed_)
MAG = "Item Class: Rings\nRarity: Magic\nHale Coral Ring of the Yeti\n--------\nItem Level: 84\n--------\n+25 to maximum Life (implicit)\n--------\n+12 to maximum Life\n+20% to Cold Resistance\n"
fixed_ = m.fixed_item_text(MAG, *(lambda f: (f[0], f[-1]))(m.item_base(MAG)))
check("Hale" not in fixed_ and "Yeti" not in fixed_ and "Coral Ring" in fixed_, f"a magic item's name has its modifiers in it ({fixed_})")
FRAC = RARE.replace("{ Prefix Modifier \"Hale\" (Tier: 9) }\n+12(10-14) to maximum Life", "{ Fractured Suffix Modifier \"of the Magma\" (Tier: 1) }\n+46(46-48)% to Fire Resistance")
with_, without = m.hit_chance("essence", '"to maximum life" "to fire res"', 0, FRAC, "Chaos Orb"), m.hit_chance("essence", '"to maximum life" "to fire res"', 0, RARE, "Chaos Orb")
life_ = m.hit_chance("essence", '"to maximum life"', 0, FRAC, "Chaos Orb")
check(with_ > 2 * without and abs(with_ - life_) < 0.1 * life_, f"a fractured modifier is there already ({with_}, {life_}, {without})")
# no estimate rather than a wrong one
for why, args in (("a flask", ("alt", '"of the order"', 0, "Item Class: Utility Flasks\nRarity: Magic\nQuicksilver Flask\n--------\nItem Level: 84\n")),
                  ("a fractured magic item", ("alt", '"to maximum life"', 0, FRAC)), ("a craft that depends on the item", ("horti", '"to fire res"', 0, RARE, next(c["text"] for c in m.HORTI_CRAFTS if c["model"] == ("more", None)))),
                  ("a lesser essence", ("essence", '"to fire res"', 0, RARE, "Wailing Essence of Greed")), ("an Eldritch orb", ("essence", '"to fire res"', 0, RARE, "Lesser Eldritch Ember")),
                  ("an influence whose modifiers the app doesn't have", ("alt", '"to maximum life"', 0, "Item Class: Gloves\nRarity: Magic\nTitan Gauntlets\n--------\nItem Level: 84\n--------\n" + LIFE9 + "\n--------\nRedeemer Item\n")),
                  ("two fractured modifiers", ("essence", '"to cold res"', 0, FRAC + "{ Fractured Prefix Modifier \"Hale\" (Tier: 9) }\n+12(10-14) to maximum Life\n", "Chaos Orb")),
                  ("a number on a plain copy, where equal lines are added up", ("essence", '"2. to maximum life" "to fire res"', 0, LIFE, "Chaos Orb")),
                  ("a stat this item can't have", ("alt", '"to maximum life" "movement speed"', 0, MAGIC.format(""))), ("a text without an item level", ("alt", '"to maximum life"', 0, MAGIC.format("").replace("Item Level: 84\n", "")))):
    check(m.hit_chance(*args) is None, f"no chance is shown for {why}")

# ----- the card
check(LK.shares(0.5, 1) == (0.5, 0.0) and LK.shares(0, 5) is None and LK.shares(None, 5) is None and LK.shares(0.2, 0) is None and LK.shares(1, 3) is None, "shares")
check(LK.luck_text(0.01, 10) == (True, "luckier than 90% of crafts like it"), LK.luck_text(0.01, 10))
check(LK.luck_text(0.01, 300) == (False, "unluckier than 95% of crafts like it"), LK.luck_text(0.01, 300))
check(LK.luck_text(0.999, 1) is None and LK.luck_text(0.6, 1) is not None, "it nearly always works at once: no luck in that")
check(LK.luck_text(0.01, 5000)[1].startswith("unluckier than 99%") and LK.luck_text(0.0001, 1)[1].startswith("luckier than 99%"), "never 100%")
row = {"with": "", "adv": True, "item": MAGIC.format("{ Prefix Modifier \"Hale\" (Tier: 9) }\n+12(10-14) to maximum Life"), "tries": 12, "hits": 1}
c = m.luck_card("alt", '"[789]. to maximum life"', row, "Alteration")
check(c["title"] == f"{base} \u00b7 item level 84" and c["headline"] == "Hit in 12 Orbs of Alteration" and "uckier than" in c["luck"] and "(estimate)" in c["luck"] and "(estimate)" in c["sub"], c)
more_ = m.luck_card("alt", '"[789]. to maximum life"', row, "Alteration", "", (230, 3))
check(more_["headline"] == "Hit in 242 Orbs of Alteration" and "Over 4 runs." in more_["sub"] and more_["luck"].startswith("Unluckier") != c["luck"].startswith("Unluckier"),
      f"the runs that ended without it count too ({more_})")
text = LK.discord_text(c)
check(text.startswith("**Hit in 12 Orbs of Alteration**") and LK.APP_LINE in text and "estimate" in text and len(text) < 400, text)
c = m.luck_card("essence", '"to fire res"', dict(row, **{"with": "Deafening Essence of Greed", "item": RARE, "tries": 1}), "essence")
check(c["headline"] == "Hit in 1 Deafening Essence of Greed" and c["luck"], c)
c = m.luck_card("essence", '"to fire res"|at least 1', dict(row, **{"with": "Chaos Orb", "item": RARE, "tries": 3}), "orb")
check(c["headline"] == "Hit in 3 Chaos Orbs" and c["luck"], c)
c = m.luck_card("horti", '"to fire res"', dict(row, **{"with": craft, "item": RARE, "tries": 4}), "craft")
check(c["headline"] == "Hit in 4 Horticrafting crafts" and c["luck"], c)
c = m.luck_card("alt", '"of the order"', dict(row, item="Item Class: Utility Flasks\nRarity: Magic\nQuicksilver Flask of the Order\n--------\nItem Level: 84\n"), "Alteration")
check(c["headline"] == "Hit in 12 Orbs of Alteration" and c["luck"] == "" and c["sub"] == "" and "Quicksilver Flask" in c["title"], c)
print("ALL PASSED")
