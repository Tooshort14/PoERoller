# What Safe's live helper says, and the speech (with a stand-in). Run: python tests/test_voice.py
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins for tkinter come from test_helpers.py
exec(open(os.path.join(HERE, "test_helpers.py"), encoding="utf-8").read().split("\ncheck(m.ntfy_topic(")[0])
import poe1_voice as VO

n_ok = 0


def same(got, want, what):
    global n_ok
    check(got == want, f"{what}: {got!r}, not {want!r}")
    n_ok += 1


for line, said in (("+92(90-99) to maximum Life", "maximum Life"), ("+46(46-48)% to Fire Resistance", "Fire Resistance"), ("18(16-18)% increased Attack Speed", "Attack Speed"),
                   ("112(100-109)% increased Armour", "increased Armour"), ("+120 to Armour", "Armour"), ("Adds 12(10-14) to 22(20-25) Fire Damage", "added Fire Damage"),
                   ("0.42(0.4-0.5)% of Physical Attack Damage Leeched as Life", "Physical Attack Damage Leeched as Life"), ("+1 to Level of all Skill Gems", "Level of all Skill Gems"),
                   ("+25 to maximum Life (implicit)", "maximum Life"), ("30% increased Movement Speed", "Movement Speed"), ("8% increased Attributes", "increased Attributes")):
    same(VO.plain_stat(line), said, line)

ADV = ("Item Class: Rings\r\nRarity: Rare\r\nDoom Loop\r\nCoral Ring\r\n--------\r\nItem Level: 84\r\n--------\r\n{ Implicit Modifier \u2014 Life }\r\n+25(20-30) to maximum Life\r\n--------\r\n"
       "{ Prefix Modifier \"Virile\" (Tier: 2) \u2014 Life }\r\n+72(70-79) to maximum Life\r\n{ Suffix Modifier \"of the Magma\" (Tier: 1) \u2014 Elemental, Fire, Resistance }\r\n"
       "+46(46-48)% to Fire Resistance\r\n(this is a note\r\nover two lines)\r\n")
PLAIN = "Item Class: Rings\nRarity: Magic\nVirile Coral Ring of the Magma\n--------\nItem Level: 84\n--------\n+25 to maximum Life (implicit)\n--------\n+72 to maximum Life\n+46% to Fire Resistance\n"
mods = VO.mods_of(ADV)
same([(x["side"], x["name"], x["tier"]) for x in mods], [("Prefix", "Virile", 2), ("Suffix", "of the Magma", 1)], "modifiers with their names")
same(mods[1]["lines"][0], "+46(46-48)% to Fire Resistance", "its line")
same([x["lines"][0] for x in VO.mods_of(PLAIN)], ["+72 to maximum Life", "+46% to Fire Resistance"], "a plain copy")
same(VO.mods_of(""), [], "nothing")


def look(rx, text, need=0, prep=m.craft_match_text):
    terms, raws = m.parse_terms(rx, prep)
    got = VO.judge(terms, text, need, prep)
    return got, [t.raw for t in terms if not t.neg]


got, raws = look('"to fire res" "to cold res"', ADV)
same((got["met"], got["need"], got["done"], got["bad"]), ([0], 2, False, False), "one of two")
same(VO.item_words(got, raws, "Orb of Alteration"), "1 of 2: Fire Resistance, tier 1. Next: Orb of Alteration.", "what it says")
same(VO.item_words(got, raws, "Orb of Alteration", "Orb of Alteration"), "1 of 2: Fire Resistance, tier 1.", "the same next step isn't said twice")
same(VO.item_words(got, raws, "Orb of Alteration", "Orb of Alteration", True), "No change.", "the same item again")
got, raws = look('"to fire res" "virile"', ADV)
same(VO.item_words(got, raws, "x"), "Stop, that's it.", "done")
got, raws = look('"to fire res" "to cold res" "virile"', ADV, 2)
same((got["done"], got["need"]), (True, 2), "two of three are enough")
got, raws = look('"to fire res" "!virile"', ADV)
same((got["done"], VO.item_words(got, raws)), (False, "No, it has a stat you avoid."), "an avoided stat")
got, raws = look('"to cold res"', ADV)
same(VO.item_words(got, raws, "Chaos Orb"), "No. Next: Chaos Orb.", "nothing")
got, raws = look('"to maximum life" "to cold res"', PLAIN)
same(VO.item_words(got, raws), "1 of 2: maximum Life.", "from a plain copy, without a tier")
got, raws = look('"virile"', PLAIN)
same(got["done"], True, "a magic item's name has its affixes")
got, raws = look('"coral ring" "to cold res"', PLAIN)
same(VO.item_words(got, raws), "1 of 2: coral ring.", "a term that the base meets")
same(look("", ADV)[0]["done"], False, "no target: never done")
# copies of the owner's items (PoE1 3.30.0f, 25 Dec 2026). The helper called a map's "size: .*(29|[3-9].)%" "size 29 3 9 %", on its window and out loud: what isn't a
# modifier goes by the item's own line now
MAP = ("Item Class: Maps\r\nRarity: Rare\r\nCinder Vector\r\nMap (Tier 16)\r\n--------\r\nAtlas Drops: +93% (augmented)\r\nItem Rarity: +54% (augmented)\r\n"
       "Monster Pack Size: +35% (augmented)\r\n--------\r\nItem Level: 83\r\n--------\r\nMonster Level: 83\r\n--------\r\n{ Prefix Modifier \"Savage\" (Tier: 1) \u2014 Damage }\n"
       "24(22-25)% increased Monster Damage\r\n{ Prefix Modifier \"Ceremonial\" (Tier: 1) }\nArea contains many Totems \u2014 Unscalable Value\r\n"
       "{ Suffix Modifier \"of Drought\" (Tier: 1) }\nPlayers gain 50% reduced Flask Charges\r\n--------\r\nTravel to a Map of this tier or lower by using this in a personal Map Device.\r\n")
got, raws = look('"size: .*(29|[3-9].)%" "rarity: .*9.%" "!more monster life"', MAP, prep=m.normalize_item_text)
same(VO.item_words(got, raws, "Chaos Orb"), "1 of 2: Monster Pack Size 35%. Next: Chaos Orb.", "a map's own number")
got, raws = look('"many totems" "tier 16" "to go"', MAP, prep=m.normalize_item_text)
same(VO.item_words(got, raws), "2 of 3: Area contains many Totems and tier 16.", "a map's modifier: always tier 1, so that isn't said")
BELT = ("Item Class: Belts\r\nRarity: Rare\r\nCarrion Harness\r\nChain Belt\r\n--------\r\nItem Level: 4\r\n--------\r\n{ Implicit Modifier \u2014 Defences, Energy Shield }\n"
        "+20(9-20) to maximum Energy Shield\r\n--------\r\n{ Suffix Modifier \"of the Newt\" (Tier: 9) \u2014 Life }\nRegenerate 1.8(1-2) Life per second\r\n")
got, raws = look('"(um|se) energy shield" "life per sec" "to cold res"', BELT)
same(VO.item_words(got, raws), "2 of 3: maximum Energy Shield and Regenerate Life per second, tier 9.", "an implicit")
CLUSTER = ("Item Class: Jewels\nRarity: Rare\nBrood Glimmer\nLarge Cluster Jewel\n--------\nItem Level: 79\n--------\nAdds 8 Passive Skills (enchant)\n--------\n"
           "{ Prefix Modifier \"Notable\" (Tier: 1) \u2014 Mana, Attack, Speed }\n1 Added Passive Skill is Fuel the Fight \u2014 Unscalable Value\n"
           "{ Suffix Modifier \"of the Sky\" (Tier: 2) \u2014 Attribute }\nAdded Small Passive Skills also grant: +3 to All Attributes\n"
           "{ Suffix Modifier \"of the Newt\" (Tier: 3) \u2014 Life }\nAdded Small Passive Skills also grant: Regenerate 0.1% of Life per Second\n--------\nPlace into a socket.\n")
got, raws = look('"fuel the fi" "all attr" "to cold res"', CLUSTER)
same(VO.item_words(got, raws), "2 of 3: Fuel the Fight and All Attributes, tier 2.", "a cluster jewel's notable goes by its name, and has no tiers")
got, raws = look('"0.1% of life" "to cold res"', CLUSTER)
same(VO.item_words(got, raws), "1 of 2: Regenerate Life per Second, tier 3.", "what its small passives get")
terms, _raws = m.parse_terms('"to maximum life" "to fire res"', m.craft_match_text)
same([VO.judge(terms, ADV, 0, m.craft_match_text, f)["met"] for f in ({}, {"to maximum life": 1}, {"to maximum life": 2, "to fire res": 1})], [[0, 1], [1], [0, 1]], "tiers the player set")
same(VO.judge(terms, PLAIN, 0, m.craft_match_text, {"to maximum life": 1})["met"], [0, 1], "a plain copy has no tiers to go by")

RIGHT = ["Orb of Alteration", "Orb of Augmentation"]
same(VO.orb_words("Orb of Alteration", RIGHT, False, True), ("Right orb.", True), "the right orb")
same(VO.orb_words("Exalted Orb", RIGHT, False, True), ("Stop. You need Orb of Alteration.", False), "the wrong one")
same(VO.orb_words("Orb of Alteration", RIGHT, True, True), ("Stop. Your item is done.", False), "nothing more on a finished item")
same(VO.orb_words("Orb of Alteration", RIGHT, False, False), ("Copy your item first.", None), "no item yet")
same(VO.orb_words("Orb of Alteration", [], False, True), ("", None), "a station craft has no orb")

# the voice: newest sentence wins, trouble is told and never raised
said = []
v = VO.Voice(lambda text, volume: said.append((text, volume)))
check(v.say("one", 50) and not v.say("", 50) and not v.say("x", 0), "says something, not nothing")
v.wait()
same(said, [("one", 50)], "said")
bad = VO.Voice(lambda *a: 1 / 0)
bad.say("x")
bad.wait()
check("division" in bad.problem, bad.problem)
same(VO.speech_form("a < b", True), ("a < b", 19), "plain on an English Windows")
same(VO.speech_form("a < b", False), ('<lang langid="409">a &lt; b</lang>', 11), "asks for an English voice elsewhere")
if sys.platform != "win32":
    check(not VO.Voice().say("x") and VO.Voice().problem, "no speech here: no error")
print("ALL PASSED")
