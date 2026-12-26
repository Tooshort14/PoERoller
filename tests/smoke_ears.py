# Safe's live helper and Stash sweep: they hear the player's own copy key, read the clipboard once for it, say what the item has and what
# comes next, and never press anything. Stubbed window, game, speech and internet. Run: python tests/smoke_ears.py
import os

os.environ["POEROLLER_EDITION"] = "safe"
HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins, and the started Safe version, come from smoke_safe.py
exec(open(os.path.join(HERE, "smoke_safe.py"), encoding="utf-8").read().replace("__file__", repr(os.path.join(HERE, "smoke_safe.py"))).split("\n# ----- the pages\n")[0])
ok = 0
m.threading.Thread = real_thread
SAID, SHOWN, TAGS, BOARD = [], [], [], [""]
a.voice = type("Mouth", (), {"problem": "", "say": lambda s, text, volume: SAID.append((text, volume))})()
a.overlay.tag = lambda text, color=None, secs=0: TAGS.append(text)
W.config = lambda self, **k: SHOWN.append(k.get("text")) if "text" in k else None
W.clipboard_clear = lambda self: BOARD.__setitem__(0, "")
W.clipboard_append = lambda self, text: BOARD.__setitem__(0, BOARD[0] + text)

# ----- hearing the key: a stand-in for Windows' keys and clipboard counter
KEYS, COUNT, FRONT = set(), [0], [True]
m.VO.key_down = lambda vk: vk in KEYS
m.VO.clip_count = lambda: COUNT[0]
m.game_in_focus = lambda: FRONT[0]


def press(text=None, flags=0, ctrl=True, late=0.0):
    """The player presses C (with Ctrl). text: what the game copies for it, None = nothing under the mouse. Returns what the window got."""
    KEYS.clear()
    if ctrl:
        KEYS.add(0x11)
    data = type("Data", (), {"vkCode": 0x43, "flags": flags})()
    before = len(READS)
    a._key_filter(0x104, data)
    a._key_filter(0x104, data)                               # held down: Windows repeats it
    if text is not None:
        m.time.sleep(late)
        CLIP[0], COUNT[0] = text, COUNT[0] + 2
    a._key_filter(0x105, data)
    end = m.time.time() + 3
    while getattr(a, "_copy_busy", False) and m.time.time() < end:
        m.time.sleep(0.005)
    out = []
    while not a.q.empty():
        out.append(a.q.get())
    return out, len(READS) - before


MAG = "Item Class: Rings\r\nRarity: Magic\r\n{} Opal Ring{}\r\n--------\r\nItem Level: 84\r\n--------\r\n{}\r\n"
LIFE = "{ Prefix Modifier \"Virile\" (Tier: 2) \u2014 Life }\r\n+72(70-79) to maximum Life"
FIRE = "{ Suffix Modifier \"of the Magma\" (Tier: 1) \u2014 Elemental, Fire, Resistance }\r\n+46(46-48)% to Fire Resistance"
MANA = "{ Prefix Modifier \"Azure\" (Tier: 9) \u2014 Mana }\r\n+30(30-34) to maximum Mana"
COLD = "{ Suffix Modifier \"of the Yeti\" (Tier: 6) \u2014 Elemental, Cold, Resistance }\r\n+20(18-23)% to Cold Resistance"


def magic(*mods):
    return MAG.format("Some", " of Something", "\r\n".join(mods))


def orb(name, n=20):
    return f"Item Class: Stackable Currency\r\nRarity: Currency\r\n{name}\r\n--------\r\nStack Size: {n}/20\r\n--------\r\nText\r\n"


check(press(magic(LIFE)) == ([], 0), "with no helper open, a copy is none of its business")
a.vars["c_regex"].set('"to maximum life" "to fire res"')
# another program can have Ctrl+Alt+C for all of Windows (Claude's app has it on the owner's PC), and the game never gets it: then it asks for Ctrl+C
m.keys_taken = lambda shift: True
a.open_helper("alt")
check(any("press Ctrl+C on your item" in str(t) for t in SHOWN) and not any("press Ctrl+Alt+C on your item" in str(t) for t in SHOWN), f"the keys that work are named {SHOWN}")
# ... and so does everything else that asks him to copy an item (his Map regex page still said Ctrl+Alt+C, 25 Dec 2026)
check(m.with_copy_keys("press Ctrl+Alt+C on it") == "press Ctrl+C on it" and m.with_copy_keys("(hover it and press Ctrl+Alt+C, not plain Ctrl+C)") == "(hover it and press Ctrl+C)", "the keys in a text")
CLIP[0] = ""
check("press Ctrl+C, then" in m.check_copied('"x"')[0], f"no item: {m.check_copied(chr(34) + 'x' + chr(34))[0]}")
CLIP[0] = "Item Class: Rings\r\nRarity: Rare\r\nDoom Loop\r\nOpal Ring\r\n--------\r\n+72 to maximum Life\r\n"
check(m.check_copied('"x"', names=True)[0] == m.COPY_NAMELESS, "a copy without the names of the modifiers: what is in the way")
steps_ = m.plan_next_steps({"cat": "Essences", "title": "Use Chaos Orbs", "p": .5, "exp": 2.0})
check(any("(Ctrl+C)" in x for x in steps_) and not any("Ctrl+Alt+C" in x for x in steps_), f"the planner's steps ({steps_})")
m.keys_taken = lambda shift: False
check(m.with_copy_keys("press Ctrl+Alt+C") == "press Ctrl+Alt+C" and "press Ctrl+Alt+C instead" in m.check_copied('"x"', names=True)[0], "as always when nobody has them")
CLIP[0] = ""
a.open_helper("alt")
check(any("press Ctrl+Alt+C on your item" in str(t) for t in SHOWN), "as always when nobody has them")
h = a.helper
check(a._ears and h.kind == "alt", "the helper is open")
got, reads = press(magic(LIFE))
check(reads == 1 and [g[0] for g in got] == ["copied"] and "Virile" in got[0][1], f"one copy of the player, one look at the clipboard ({reads}, {got})")
for what, args in (("nothing under the mouse", {}), ("a press that a program sent", {"text": magic(LIFE), "flags": 0x10}), ("C without Ctrl", {"text": magic(LIFE), "ctrl": False})):
    got, reads = press(**args)
    check(got == [] and reads == 0, f"{what}: nothing is read ({got}, {reads})")
FRONT[0] = False
check(press(magic(LIFE)) == ([], 0), "a copy in another program: nothing is read")
FRONT[0] = True
got, reads = press(magic(FIRE), late=0.2)
check(reads == 1 and "Magma" in got[0][1], "a game that needs a moment")
# with the helper and a sweep on, nothing looks at the clipboard by itself: not in a job for later either. Something new is there (a password, from another program), and
# no key was pressed (the promise of "Is it safe?"; a timer would have passed every other test, 2026-12-25)
W.clipboard_get = lambda self, *x, **k: READS.append(1) or CLIP[0]
CLIP[0], COUNT[0], was_reads_ = "a password", COUNT[0] + 1, len(READS)
KEYS.clear()
for round_ in range(3):
    jobs_, AFTER[:] = list(AFTER), []
    for ms_, call_, x_ in jobs_:
        if call_ and getattr(call_, "__name__", "") not in ("_poll", "_close"):
            call_(*x_)
check(len(READS) == was_reads_ and "password" not in str(SAID), f"no look at the clipboard without a key ({len(READS) - was_reads_})")
a._key_filter(0x100, None)                                                                  # a broken message never stops the keyboard
check(m.pyautogui.tried == [], f"nothing was pressed ({m.pyautogui.tried})")


def copied(text):
    """What it says about a copy."""
    SAID.clear()
    a._copied(text)
    return SAID[-1][0] if SAID else None


# ----- Alterations by hand
h.start("alt")
check(copied(orb("Orb of Alteration")) == "Copy your item first.", f"an orb before any item ({SAID})")
check(copied(magic(MANA, COLD)) == "No. Next: Orb of Alteration.", f"{SAID}")
check(copied(magic(MANA)) == "No.", f"the next step isn't said again ({SAID})")
check(copied(orb("Orb of Alteration")) == "Right orb." and copied(orb("Exalted Orb")) == "Stop. You need Orb of Alteration.", f"the orb check ({SAID})")
check(copied(magic(LIFE)) == "1 of 2: maximum Life, tier 2. Next: Orb of Augmentation.", f"one modifier, and the open side fits: Augmentation ({SAID})")
check(copied(orb("Orb of Augmentation")) == "Right orb." and copied(orb("Orb of Alteration")) == "Right orb.", "both are fine then")
cards = []
m.luck_after = lambda app, tab, key, rows, unit, how="", note="": cards.append((tab, key, rows, rows[0]["smart"], note))
check(copied(magic(LIFE, FIRE)) == "Stop, that's it." and h.finished, f"done ({SAID})")
check(cards and cards[0][2][0]["tries"] == 2 and cards[0][3] and "copies" in cards[0][4], f"the luck card counts the rerolls, not the Augmentation ({cards})")
check(copied(orb("Orb of Alteration")) == "Stop. Your item is done.", f"{SAID}")
check(copied(magic(LIFE, FIRE)) == "Stop, that's it." and len(cards) == 1, "once")
h.start("alt")
low_ = magic(FIRE.replace("+46(46-48)", "+8(6-11)").replace('"of the Magma" (Tier: 1)', '"of the Whelpling" (Tier: 8)')).replace("Item Level: 84", "Item Level: 4")
check(copied(low_) == "1 of 2: Fire Resistance, tier 8. Next: Orb of Augmentation.", f"an item of a low level can still get life: +3 to 9 ({SAID})")
h.start("alt")
check(copied("Item Class: Rings\r\nRarity: Normal\r\nOpal Ring\r\n--------\r\nItem Level: 84\r\n") == "No. Next: Orb of Transmutation.", f"a white item ({SAID})")
check(copied(magic(LIFE) + "--------\r\nCorrupted\r\n").endswith("Next: another item, this one is corrupted."), f"{SAID}")
a.vars["voice_on"].set(False)
check(copied(magic(MANA)) is None and h.seen, "without the voice it still reads and shows")
a.vars["voice_on"].set(True), a.vars["voice_volume"].set(30)
copied(magic(COLD))
check(SAID[-1][1] == 30, "the volume of the settings")

# ----- Chaos Orbs or essences: the first orb he copies is the one it watches for
RARE = "Item Class: Rings\r\nRarity: Rare\r\nDoom Loop\r\nOpal Ring\r\n--------\r\nItem Level: 84\r\n--------\r\n{}\r\n"
a.vars["e_regex"].set('"to maximum life" "to fire res" "to cold res"'), a.vars["e_settle"].set(2)
a.open_helper("essence")
check(a.helper is h and h.kind == "essence", "one window for all pages")
check(copied(RARE.format(MANA)) == "No.", f"no orb is known yet, so none is named ({SAID})")
check(copied(orb("Chaos Orb")) == "Chaos Orb. I'll watch for it." and copied(orb("Chaos Orb")) == "Right orb.", f"{SAID}")
check(copied(orb("Exalted Orb")) == "Stop. You need Chaos Orb.", f"{SAID}")
h._switch()
check(copied(orb("Exalted Orb")) == "Right orb.", "he can change his mind")
check(copied(RARE.format("\r\n".join((LIFE, COLD)))) == "Stop, that's it.", f"two of three are enough ({SAID})")

# ----- a station craft, maps, the planner's best way
a.vars["h_regex"].set('"to maximum life"')
h.start("horti")
check(copied(RARE.format(FIRE)) == "No." and copied(RARE.format(LIFE)) == "Stop, that's it.", f"{SAID}")
a.regex_text.typed = '"pack size" "!reflect"'
h.start("map")
MAP = "Item Class: Maps\r\nRarity: {}\r\nDread Fate\r\nCrypt Map\r\n--------\r\nMap Tier: 16\r\n--------\r\nItem Level: 84\r\n--------\r\n{}\r\n"
check(copied(MAP.format("Rare", "Monsters reflect 18% of Elemental Damage\r\n+12% Monster pack size")) == "No, it has a stat you avoid.", f"{SAID}")
check(copied(MAP.format("Normal", "")) == "No. Next: Orb of Alchemy." and copied(orb("Orb of Alchemy")) == "Right orb.", f"{SAID}")
check(copied(MAP.format("Rare", "+12% Monster pack size")) == "Stop, that's it.", f"{SAID}")
a.vars["pl_regex"].set('"to maximum life" "to fire res"'), a.vars["pl_floors"].set('{"to maximum life": 1}'), a.vars["pl_need"].set(0)
h.start("plan")
check(copied(RARE.format("\r\n".join((LIFE, FIRE)))) == "1 of 2: Fire Resistance, tier 1.", f"tier 2 life isn't what the plan wants ({SAID})")
a.planner._best_use = (a.planner._plan_sig(), {"cat": "Essence", "title": "x", "essence": "Deafening Essence of Greed", "exp": 5})
check(copied(RARE.format(MANA)) == "No. Next: Deafening Essence of Greed." and copied(orb("Chaos Orb")) == "Stop. You need Deafening Essence of Greed.", f"{SAID}")
a.planner._best_use = (a.planner._plan_sig(), {"cat": "Fossil", "title": "x", "extra": ["Pristine Fossil: more life", "Dense Fossil: x"], "exp": 5})
check(copied(RARE.format(COLD)) == "No. Next: your fossils." and copied(orb("Potent Chaotic Resonator")) == "Right orb." and copied(orb("Pristine Fossil")) == "Right orb.", f"{SAID}")
a.vars["pl_regex"].set('"other"')
check(a.planner.next_use() == ([], ""), "a plan for other stats has no say")
a.vars["pl_floors"].set("{}")
h.start("plan")
a.vars["pl_regex"].set("")
check("no target" in copied(RARE.format(MANA)), f"no regex: it says so ({SAID})")

# ----- the target as a stash search
for rx, need, want in (('"to maximum life" "!to fire res"', 0, '"to maximum life" "!to fire res"'), ('"a.b" "c" "d"', 2, '"a.b|c|d"'), ('"(?m)^x$"', 0, '"^x$"'), ("", 0, "")):
    check(m.search_text(m.parse_terms(rx, m.craft_match_text)[0] if rx else [], need)[0] == want, f"{rx} as a search: {m.search_text(m.parse_terms(rx, m.craft_match_text)[0] if rx else [], need)}")
a.vars["c_regex"].set('"to maximum life"')
h.start("alt")
BOARD[0] = ""
SAID.clear()
h.light()
check(BOARD[0] == '"to maximum life"' and not SAID, "copied for the search box, without saying it")
a.vars["c_regex"].set('"' + "x" * 260 + '"')
h.light()
check(BOARD[0] == '"to maximum life"' and any("260" in str(t) or "262" in str(t) for t in SHOWN), "one that is too long isn't copied")
h.close()
check(a.helper is None and not a._ears and press(magic(LIFE)) == ([], 0), "closed: it doesn't listen any more")

# ----- the Stash sweep
sw = a.sweep
NINJA = {"Divine Orb": 200.0, "Orb of Alteration": 0.2}
m._ninja_exchange = lambda league, kind, get=None: dict(NINJA) if kind == "Currency" else {}


def answer(kind):
    """The message of a thread, when it comes."""
    end = m.time.time() + 5
    while m.time.time() < end:
        for g in [a.q.get() for _ in range(a.q.qsize())]:
            if g[0] == kind:
                return g[1:]
        m.time.sleep(0.01)
    raise SystemExit(f"FAIL no answer: {kind}")


a._league = lambda: 1 / 0
sw.toggle()
sw.got_prices(*answer("sweep_prices"))
check(sw.prices is None and any("no prices" in str(t) for t in SHOWN), "poe.ninja doesn't answer: it says so, and asks again the next time")
sw.toggle()
a._league = lambda: "Standard"
SHOWN.clear()
m.keys_taken = lambda shift: True
sw.toggle()
check("Listening. Copy the items with Ctrl+C." in SHOWN, f"another program has Ctrl+Alt+C: the sweep names the other keys {SHOWN}")
m.keys_taken = lambda shift: False
sw.got_prices(*answer("sweep_prices"))
check(sw.on and a._ears and sw.prices["Divine Orb"] == 200.0 and sw.prices["Chaos Orb"] == 1.0, f"started, with prices ({sw.prices})")
a.vars["sw_min_chaos"].set("5"), a.vars["sw_min_top"].set(2), a.vars["sw_tier2"].set(False), a.vars["sw_regex"].set("")
heard, reads = press(orb("Divine Orb", 3))
check(reads == 1, "the sweep hears the same key")
SAID.clear(), TAGS.clear()
for g in heard:
    a._copied(g[1])
check(TAGS[-1].startswith("Keeper: worth about 600 chaos") and SAID[-1][0] == "Keeper.", f"{TAGS} {SAID}")
a._copied(orb("Orb of Alteration", 20))
check(TAGS[-1].startswith("No") and len(sw.rows) == 2, f"{TAGS}")
two, one = RARE.format("\r\n".join((FIRE, FIRE.replace("Magma", "Ice").replace("Fire", "Cold")))), RARE.replace("Doom Loop", "Gale Grip").format(FIRE)
a._copied(two), a._copied(one)
check([r["keep"] for r in sw.rows] == [True, False, True, False] and "2 x tier 1" in sw.rows[2]["why"], f"{[(r['label'], r['why']) for r in sw.rows]}")
a._copied(two)
check(TAGS[-1] == "Already read" and len(sw.rows) == 4, "the same item twice")
# "Tier: 1" is on every modifier of a map and on nearly every one of a jewel, because they have no other: any rare one was a keeper (the owner's items,
# 25 Dec 2026). Modifiers that also come worse count: an abyss jewel's, a ring's
SOUL = ("Item Class: Jewels\nRarity: Rare\nSoul Star\nCrimson Jewel\n--------\nItem Level: 73\n--------\n{ Prefix Modifier \"Judging\" (Tier: 1) \u2014 Damage, Attack }\n"
        "15(14-16)% increased Damage with Staves\n(Warstaves are considered Staves)\n{ Prefix Modifier \"Armoured\" (Tier: 1) \u2014 Defences, Armour }\n18(14-18)% increased Armour\n"
        "{ Suffix Modifier \"of Strength\" (Tier: 1) \u2014 Attribute }\n+16(12-16) to Strength\n{ Suffix Modifier \"of Zealousness\" (Tier: 1) \u2014 Damage, Elemental, Fire }\n"
        "+6(6-8)% to Fire Damage over Time Multiplier\n--------\nPlace into an allocated Jewel Socket on the Passive Skill Tree.\n--------\nCorrupted\n")
CINDER = ("Item Class: Maps\nRarity: Rare\nCinder Vector\nMap (Tier 16)\n--------\nMonster Pack Size: +35% (augmented)\n--------\nItem Level: 83\n--------\n"
          "{ Prefix Modifier \"Savage\" (Tier: 1) \u2014 Damage }\n24(22-25)% increased Monster Damage\n{ Rare-only Suffix Modifier \"of the Woods\" (Tier: 1) }\n"
          "Area contains the Viridian Wildwood\n{ Suffix Modifier \"of Drought\" (Tier: 1) }\nPlayers gain 50% reduced Flask Charges\n")
BROOD = ("Item Class: Jewels\nRarity: Rare\nBrood Glimmer\nLarge Cluster Jewel\n--------\nItem Level: 79\n--------\nAdds 8 Passive Skills (enchant)\n--------\n"
         "{ Prefix Modifier \"Potent\" (Tier: 2) }\nAdded Small Passive Skills have 25% increased Effect\n{ Prefix Modifier \"Notable\" (Tier: 1) \u2014 Mana, Attack, Speed }\n"
         "1 Added Passive Skill is Fuel the Fight \u2014 Unscalable Value\n{ Suffix Modifier \"of the Sky\" (Tier: 2) \u2014 Attribute }\nAdded Small Passive Skills also grant: +3 to All Attributes\n")
MORBID = ("Item Class: Abyss Jewels\nRarity: Rare\nMorbid Sphere\nHypnotic Eye Jewel\n--------\nAbyss\n--------\nItem Level: 83\n--------\n{ Prefix Modifier \"Stalwart\" (Tier: 1) \u2014 Life }\n"
          "+38(36-40) to maximum Life\n{ Suffix Modifier \"of Order\" (Tier: 1) \u2014 Chaos, Resistance }\n+10(7-13)% to Chaos Resistance\n")
check([m.modifier_rungs(x) for x in (SOUL, CINDER, BROOD, MORBID, two, "")] == [[1, 1, 1, 1], [0, 0, 0], [2, 1, 3], [4, 1], [8, 8], []],
      f"how many tiers each modifier has: {[m.modifier_rungs(x) for x in (SOUL, CINDER, BROOD, MORBID, two, '')]}")
check(m.modifier_rungs(two.replace("of the Magma", "of Nothing Known")) == [None, 8], "a modifier that isn't in the list")
for text_ in (SOUL, CINDER, BROOD, MORBID):
    a._copied(text_)
    check(TAGS[-1].startswith("No") and not sw.rows[-1]["keep"], f"{sw.rows[-1]['label']}: no keeper ({sw.rows[-1]['why']})")
a.vars["sw_min_top"].set(1), sw.judge_again()
check([r["keep"] for r in sw.rows[4:]] == [False, False, False, True] and sw.rows[-1]["why"] == "1 x tier 1", f"an abyss jewel with the best life ({[(r['label'], r['why']) for r in sw.rows[4:]]})")
a.vars["sw_min_top"].set(2), a.vars["sw_tier2"].set(True), sw.judge_again()
check([r["keep"] for r in sw.rows[4:]] == [False] * 4, f"tier 2 of 2 is the worst: it doesn't count ({[(r['label'], r['why']) for r in sw.rows[4:]]})")
a.vars["sw_tier2"].set(False)
del sw.rows[4:]
a.vars["sw_min_top"].set(1)
sw.judge_again()
check([r["keep"] for r in sw.rows] == [True, False, True, True], "another rule judges what was read already")
a.vars["sw_min_top"].set(0), a.vars["sw_regex"].set('"to cold res"')
sw.judge_again()
check([r["keep"] for r in sw.rows] == [True, False, True, False] and sw.rows[2]["why"] == "matches your search", "the player's own search")
a.vars["sw_regex"].set('"(("'), sw.judge_again()
check([r["keep"] for r in sw.rows] == [True, False, False, False], "a broken search finds nothing, and nothing breaks")
a.vars["sw_regex"].set('"to cold res"'), sw.judge_again()
BOARD[0] = ""
sw.toggle()
check(not sw.on and not a._ears and BOARD[0] == '"divine orb|doom loop"', f"done: the search is copied ({BOARD})")
m.trade_price = lambda app, item, league, rates, say: (None, False) if item["name"] == "Doom Loop" else (77.0, False)
a._currency_rates = lambda league: {}
sw.price_rest()
sw.priced(*answer("sweep_priced"))
check(sw.rows[3]["price"] == 77.0 and sw.rows[3]["keep"] and sw.rows[2]["price"] is None, f"rares priced on the trade site ({[(r['label'], r['price']) for r in sw.rows]})")


def busy(*x):
    raise m.TR.RateLimited("the trade site asks to wait 10 minutes")


m.trade_price = busy
check("2 items have no price: the trade site asks to wait 10 minutes." in m.trade_prices(a, [{"item": {}}, {"item": {}}], "x", None), "the trade site asks for too long a pause: it says so, and how long")
sw.clear()
check(sw.rows == [] and not sw.on, "New tab forgets everything")
check(m.pyautogui.tried == [] and USED == [], f"nothing was clicked, typed or looked at ({m.pyautogui.tried}, {USED})")
print(ok, "checks passed")
