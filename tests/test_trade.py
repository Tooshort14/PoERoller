"""Tests for poe1_trade (no network)."""
import io, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import poe1_trade as T

RING_ADV = """Item Class: Rings
Rarity: Rare
Gale Knuckle
Amethyst Ring
--------
Requirements:
Level: 66
--------
Item Level: 84
--------
{ Implicit Modifier — Chaos, Resistance }
+17(17-23)% to Chaos Resistance (implicit)
--------
{ Prefix Modifier "Fecund" (Tier: 2) — Life }
+75(70-79) to maximum Life
{ Suffix Modifier "of the Rainbow" (Tier: 3) — Elemental, Fire, Cold, Lightning, Resistance }
+12(11-12)% to all Elemental Resistances
{ Suffix Modifier "of the Volcano" (Tier: 2) — Elemental, Fire, Resistance }
+44(42-45)% to Fire Resistance
{ Prefix Modifier "Flaring" (Tier: 3) — Damage, Physical, Attack }
Adds 7(5-7) to 13(11-14) Physical Damage to Attacks
--------
Hunter Item
"""
RING_PLAIN = """Item Class: Rings
Rarity: Rare
Gale Knuckle
Amethyst Ring
--------
Requirements:
Level: 66
--------
Item Level: 84
--------
+17% to Chaos Resistance (implicit)
--------
+75 to maximum Life
+12% to all Elemental Resistances
+44% to Fire Resistance
Adds 7 to 13 Physical Damage to Attacks
--------
Corrupted
"""
UNIQUE = """Item Class: Body Armours
Rarity: Unique
Kaom's Heart
Glorious Plate
--------
Armour: 776
--------
Requirements:
Level: 68
Str: 191
--------
Sockets: R-R-R-R-R
--------
Item Level: 85
--------
Has no Sockets
+500 to maximum Life
"""
CURRENCY = """Item Class: Stackable Currency
Rarity: Currency
Divine Orb
--------
Stack Size: 3/10
--------
Randomises the numeric values of the random modifiers on an item
"""
STATS = {"result": [
    {"id": "pseudo", "label": "Pseudo", "entries": [
        {"id": "pseudo.pseudo_total_elemental_resistance", "text": "+#% total Elemental Resistance", "type": "pseudo"},
        {"id": "pseudo.pseudo_total_life", "text": "+# total maximum Life", "type": "pseudo"},
        {"id": "pseudo.pseudo_has_hunter_influence", "text": "Has Hunter Influence", "type": "pseudo"},
        {"id": "pseudo.pseudo_total_chaos_resistance", "text": "+#% total to Chaos Resistance", "type": "pseudo"}]},
    {"id": "explicit", "label": "Explicit", "entries": [
        {"id": "explicit.stat_life", "text": "+# to maximum Life", "type": "explicit"},
        {"id": "explicit.stat_phys", "text": "Adds # to # Physical Damage to Attacks", "type": "explicit"},
        {"id": "explicit.stat_fire", "text": "+#% to Fire Resistance", "type": "explicit"},
        {"id": "explicit.stat_allres", "text": "+#% to all Elemental Resistances", "type": "explicit"},
        {"id": "explicit.stat_ipd_local", "text": "#% increased Physical Damage (Local)", "type": "explicit"},
        {"id": "explicit.stat_ipd", "text": "#% increased Physical Damage", "type": "explicit"}]},
    {"id": "implicit", "label": "Implicit", "entries": [
        {"id": "implicit.stat_chaos", "text": "+#% to Chaos Resistance", "type": "implicit"}]}]}

def check(c, msg):
    if not c:
        raise SystemExit("FAIL: " + msg)

idx = T.StatIndex(T.parse_stats(STATS))
for txt in (RING_ADV, RING_PLAIN):
    it = T.parse_item(txt)
    check(it["cls"] == "Rings" and it["base"] == "Amethyst Ring" and it["ilvl"] == 84, f"head {it['cls']} {it['base']}")
    kinds = [k for _l, k in it["mods"]]
    check(kinds.count("implicit") == 1 and kinds.count("explicit") == 4, f"kinds {it['mods']}")
    q, used, skipped = T.build_query(it, idx, pct=90)
    f = {x["id"]: x for x in q["query"]["stats"][0]["filters"]}
    check(f["pseudo.pseudo_total_elemental_resistance"]["value"]["min"] == int((36 + 44) * 0.9), "ele res pseudo")
    check(f["pseudo.pseudo_total_life"]["value"]["min"] == 68, "life pseudo: 90% of 75 is 67.5, so 68 or more")
    check(f["explicit.stat_phys"]["value"]["min"] == int(10 * 0.9), "phys avg")
    check("explicit.stat_fire" not in f and "explicit.stat_life" not in f, "pseudo lines not doubled")
    check(not skipped, f"skipped {skipped}")
it = T.parse_item(RING_ADV)
check(it["influences"] == ["Hunter"], "influence")
q, _u, _s = T.build_query(it, idx)
check("pseudo.pseudo_has_hunter_influence" in [f["id"] for f in q["query"]["stats"][0]["filters"]], "hunter filter")
it = T.parse_item(RING_PLAIN)
check(it["corrupted"], "corrupted")
u = T.parse_item(UNIQUE)
check(u["rarity"] == "Unique" and u["name"] == "Kaom's Heart" and u["links"] == 5, f"unique {u['name']} {u['links']}")
q, _u, _s = T.build_query(u, idx)
check(q["query"]["name"] == "Kaom's Heart" and q["query"]["type"] == "Glorious Plate", "unique query")
check(q["query"]["filters"]["socket_filters"]["filters"]["links"]["min"] == 5, "links")
c = T.parse_item(CURRENCY)
check(c["base"] == "Divine Orb" and c["stack"] == 3, f"currency {c['base']} {c['stack']}")
q, _u, _s = T.build_query(c, idx)
check(q["query"]["type"] == "Divine Orb" and "stats" not in q["query"] or q["query"]["stats"] == [], "currency query")
# local preference
check(idx.find("120% increased Physical Damage", side="weapon") == ["explicit.stat_ipd_local"], "local")
check(idx.find("120% increased Physical Damage", side="armour") == ["explicit.stat_ipd"], "global")
# prices
rates = {"Divine Orb": 200.0}
check(T.to_chaos({"amount": 2, "currency": "divine"}, rates) == 400, "divine conv")
check(T.to_chaos({"amount": 5, "currency": "chaos"}, rates) == 5, "chaos")
s = T.price_summary([1, 50, 55, 60, 61, 70])
check(s["min"] == 50 and s["n"] == 5, f"bait drop {s}")
check(T.merchant_price(s) == round(min(s["low"], s["median"]) * 0.95), "merchant")
check(T.fmt_chaos(400, 200) == "2.0 div", "fmt")

# one price per seller: ten listings of one person aren't a market
P_ = lambda n, who, cur="chaos": {"amount": n, "currency": cur, "seller": who}
s = T.seller_summary([P_(5, "a"), P_(4, "a"), P_(6, "b"), P_(1, "c", "divine"), P_(3, "d", "nothing known")], {"Divine Orb": 200.0})
check(s["sellers"] == 3 and s["min"] == 4 and s["low"] == 70.0, f"sellers {s}")
check(T.seller_summary([], {}) is None and T.seller_summary([{"amount": 2, "currency": "chaos"}] * 2, {})["sellers"] == 2, "no names: each listing by itself")
# with three sellers one far below the others was counted: 1, 100 and 120 made 74 (numbers review 2026-12-25)
s = T.seller_summary([P_(1, "a"), P_(100, "b"), P_(120, "c")], {})
check((s["sellers"], s["low"], s["min"]) == (2, 110.0, 100), f"it's left out, and two sellers aren't a market {s}")
s = T.seller_summary([P_(50, "a"), P_(100, "b"), P_(120, "c")], {})
check((s["sellers"], s["low"]) == (3, 90.0), f"three prices that fit together {s}")
s = T.seller_summary([P_(1, "a"), P_(100, "b"), P_(110, "c"), P_(120, "d")], {})
check((s["sellers"], s["low"]) == (3, 110.0), f"the one left out isn't one of the sellers {s}")
# a base to craft on
q = T.base_query("Two-Toned Boots (Armour/Evasion)", "Boots", 84, ["Hunter"])["query"]
mf = q["filters"]["misc_filters"]["filters"]
check(q["type"] == "Two-Toned Boots" and mf["ilvl"] == {"min": 84} and all(mf[k] == {"option": "false"} for k in ("corrupted", "mirrored", "fractured_item", "synthesised_item"))
      and q["filters"]["type_filters"]["filters"] == {"rarity": {"option": "nonunique"}, "category": {"option": "armour.boots"}}, f"a base {q}")
check([(g["type"], len(g["filters"])) for g in q["stats"]] == [("and", 1), ("not", 5)] and q["stats"][0]["filters"][0]["id"] == "pseudo.pseudo_has_hunter_influence", f"its influence {q['stats']}")
check([(g["type"], len(g["filters"])) for g in T.base_query("Ruby Ring", "Rings")["query"]["stats"]] == [("not", 6)], "no influence")
site_ = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "trade_site.json"), encoding="utf-8").read()
check(all(f'"{f["id"]}"' in site_ for g in q["stats"] for f in g["filters"]), "the site knows these influences")

# trade client with a fake opener and rate-limit headers
class Resp(io.BytesIO):
    def __init__(self, data, headers):
        super().__init__(json.dumps(data).encode()); self.headers = headers
    def __enter__(self): return self
    def __exit__(self, *a): pass
calls = []
def opener(req, timeout=0):
    calls.append(req.full_url)
    if "/search/" in req.full_url:
        return Resp({"id": "Q1", "total": 33, "result": ["a", "b"]}, {"X-Rate-Limit-Ip": "8:10:60", "X-Rate-Limit-Ip-State": "7:10:0"})
    return Resp({"result": [{"listing": {"price": {"amount": 3, "currency": "chaos"}, "account": {"name": "someone"}}},
                            {"listing": {"price": {"amount": 1, "currency": "divine"}}}]}, {})
slept = []
tc = T.TradeClient("1.0", gap=1, opener=opener, sleep=slept.append, clock=lambda: 100.0)
total, prices, sid = tc.search({"query": {}}, "Keepers")
check(total == 33 and len(prices) == 2 and sid == "Q1", "client search")
check(prices[0].get("seller") == "someone" and "seller" not in prices[1], f"who sells it {prices}")
check(calls[0].endswith("/search/Keepers") and "fetch/a,b?query=Q1" in calls[1], f"urls {calls}")
check(tc.wait_until >= 110, "rate limit honoured")
# finished craft query
q, found, missing = T.finished_query("Amethyst Ring", "Rings", [["+(70-79) to maximum Life", "+(80-89) to maximum Life"],
                                                               ["+(42-45)% to Fire Resistance"], ["Nonsense stat (1-2)"]], 2, idx)
check(missing == ["Nonsense stat (1-2)"] and len(found) == 2, f"finished found {found} {missing}")
grp = q["query"]["stats"]
# plain stats go in one "and" group: one "count" group per stat was refused as a bad request (live 2026-12-21)
check(len(grp) == 1 and grp[0]["type"] == "and" and len(grp[0]["filters"]) == 2
      and grp[0]["filters"][0]["value"]["min"] == 70, f"finished groups {grp}")
import io, urllib.error
def bad_(req, timeout=0):
    raise urllib.error.HTTPError("https://x", 400, "Bad Request", {}, io.BytesIO(b'{"error":{"code":3,"message":"Query is too complex"}}'))
try:
    T.TradeClient("t", opener=bad_, sleep=lambda s_: None)._req("https://x", {})
    check(False, "a refused search raises")
except T.TradeError as e:
    check("Query is too complex" in str(e) and "400" in str(e), f"the site's own reason is shown ({e})")
check(q["query"]["type"] == "Amethyst Ring" and q["query"]["filters"]["type_filters"]["filters"]["category"]["option"] == "accessory.ring", "finished base")
q2, _f, _m = T.finished_query("Amethyst Ring", "Rings", [["+(70-79) to maximum Life"], ["+(42-45)% to Fire Resistance"]], 1, idx)
check(q2["query"]["stats"][0]["value"]["min"] == 1 and len(q2["query"]["stats"][0]["filters"]) == 2, "need 1 of 2")
q3, _f, _m = T.finished_query("X", "Rings", [["+(80-89) to maximum Life", "+(10-19) to maximum Life / +(5-9)% to Fire Resistance"]], 1, idx)
check(q3["query"]["stats"][0]["filters"][0]["value"]["min"] == 80, f"hybrid must not lower {q3['query']['stats']}")
# a scan waits out the trade site's limit with a countdown and carries on (it quit after 4 items, live 2026-12-21)
now_ = [1000.0]
class Lim:
    clock = staticmethod(lambda: now_[0])
    wait_until = 0.0
lim, calls_, ticks_ = Lim(), [], []
def look_():
    calls_.append(now_[0])
    if len(calls_) == 1:
        lim.wait_until = now_[0] + 89
        raise T.RateLimited("the trade site asks to wait 89 s")
    return "offers"
def sleep_(s_):
    now_[0] += s_
check(T.patient(lim, look_, ticks_.append, lambda: False, sleep=sleep_) == "offers" and len(calls_) == 2
      and calls_[1] >= 1089 and ticks_[0] == 89, f"patient waits and retries ({calls_}, {ticks_[:2]})")
calls_.clear()
check(T.patient(lim, look_, ticks_.append, lambda: True, sleep=sleep_) is None, "patient: Stop ends the wait")
calls_.clear()
def long_():
    lim.wait_until = now_[0] + 3000
    raise T.RateLimited("the trade site asks to wait 3000 s")
try:
    T.patient(lim, long_, ticks_.append, lambda: False, sleep=sleep_)
    check(False, "patient: a very long wait gives up")
except T.RateLimited:
    check(True, "patient: a very long wait gives up")
# the site can lock an address for 10 minutes: the app said "try again in a minute" then (found 2026-12-25)
import urllib.error
def said_429(retry_after):
    def refuse(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", {"Retry-After": retry_after}, None)
    c_, out = T.TradeClient("1", opener=refuse, sleep=lambda s: None, clock=lambda: 5000.0), []
    for _ in (1, 2):                              # the second time the app doesn't even ask
        try:
            c_._req("https://www.pathofexile.com/api/trade/search/X", {})
        except T.RateLimited as e:
            out.append(str(e))
    return out
check(said_429("600") == ["too many price checks: the trade site asks to wait 10 minutes", "the trade site asks to wait 10 minutes"], f"a long lock is called long ({said_429('600')})")
check(said_429("61")[0].endswith("to wait 61 seconds") and said_429("1")[0].endswith("to wait 1 second") and said_429("nonsense")[0].endswith("to wait 60 seconds"), f"a short one short ({said_429('61')}, {said_429('1')})")
vals_ = {"Mirror of Kalandra": 303582, "Divine Orb": 236, "Orb of Fusing": 0.5, "Exalted Orb": 12, "Chaos Orb": 1, "Odd": 9}
check(T.flip_candidates(vals_, {k: k for k in vals_ if k != "Odd"}, 2, 500, 12) == [("Divine Orb", 236), ("Exalted Orb", 12)],
      "flip candidates: between the two values, on the trade site, not Chaos itself")
check(T.flip_candidates(vals_, {k: k for k in vals_}, 2, None, 1) == [("Mirror of Kalandra", 303582)], "flip candidates: no maximum")

# flips: buying costs 10 chaos per item (2nd best), selling gets 12 (2nd best)
fq = T.flip_quote([(90, 10, 50), (100, 10, 40), (200, 10, 5)], [(10, 130, 30), (10, 120, 20), (10, 100, 5)])
check(abs(fq["buy"] - 10) < 1e-9 and abs(fq["sell"] - 12) < 1e-9 and abs(fq["margin"] - 0.2) < 1e-9, f"flip {fq}")
check(T.flip_quote([], [(1, 2, 3)]) is None, "flip empty")
# a mod wanted for both its lines needs both: armour without life is not the armour and life hybrid
ix_h = T.StatIndex({"entries": [{"id": "explicit.arm", "text": "+# to Armour (Local)", "type": "explicit"},
                                {"id": "explicit.life", "text": "+# to maximum Life", "type": "explicit"}]})
q_h = T.finished_query("Vaal Regalia", "Body Armours", [["+(20-32) to Armour / +(18-23) to maximum Life"]], 1, ix_h)[0]
check([(s["type"], len(s["filters"])) for s in q_h["query"]["stats"]] == [("and", 2)], f"both lines of a hybrid ({q_h['query']['stats']})")
m_h = T.finished_query("Vaal Regalia", "Body Armours", [["+(20-32) to Armour / 5% increased Oddness"]], 1, ix_h)[2]
check(m_h == ["5% increased Oddness"], f"a line the site can't search is named ({m_h})")
# "need 1 of 2" can't be asked when one stat has two filters: both could come from the same stat
ix_n = T.StatIndex({"entries": [{"id": "explicit." + k, "text": t, "type": "explicit"} for k, t in
                                (("a", "+# to Armour"), ("l", "+# to maximum Life"), ("c", "+#% to Cold Resistance"))]})
m_n = T.finished_query("X", "Rings", [["+(1-2) to Armour", "+(1-2) to maximum Life"], ["+(6-9)% to Cold Resistance"]], 1, ix_n)[2]
check(m_n == ["1 of 2 stats when one of them can come from several mods"], f"no price for an unclear count ({m_n})")
check(not T.finished_query("X", "Rings", [["+(1-2) to Armour"], ["+(6-9)% to Cold Resistance"]], 1, ix_n)[2], "single filters can be counted")
# a gem's level is its own, not the "Requirements: Level: 70" below it (real text from the game, live 2026-12-21:
# every 20/20 gem was searched at level 70 and had "no listings")
GEM = ("Item Class: Skill Gems\r\nRarity: Gem\r\nPurity of Elements\r\n--------\r\nAura, Spell, AoE\r\nLevel: 20 (Max)\r\n"
       "Reservation: 50% Mana\r\nQuality: +20% (augmented)\r\n--------\r\nRequirements:\r\nLevel: 70\r\nStr: 68 (unmet)\r\n"
       "Int: 98\r\n--------\r\nCasts an aura.\r\n--------\r\nPlace into an item socket to gain this skill.\r\n--------\r\nCorrupted\r\n")
g_ = T.parse_item(GEM)
check(g_["gem_level"] == 20 and g_["quality"] == 20, f"gem level {g_['gem_level']}")
check(T.build_query(g_, ix_n)[0]["query"]["filters"]["misc_filters"]["filters"]["gem_level"] == {"min": 20}, "gem level in the search")
# a gem that can still level lists the next level's needs too (real text, live 2026-12-21)
COD = ("Item Class: Support Gems\r\nRarity: Gem\r\nCast on Death Support\r\n--------\r\nSupport, Spell, Trigger\r\nLevel: 1\r\n"
       "Cost & Reservation Multiplier: 0%\r\n--------\r\nRequirements:\r\nLevel: 38\r\nDex: 39 (unmet)\r\nInt: 27\r\n--------\r\n"
       "Experience: 388,734/388,734\r\n--------\r\nNext-level requirements:\r\nLevel: 40\r\nDex: 41 (unmet)\r\nInt: 29\r\n")
check(T.parse_item(COD)["gem_level"] == 1, f"next-level requirements aren't the level ({T.parse_item(COD)['gem_level']})")
# a Vaal gem has the normal gem's name on top and its own on a line by itself (layout from memory, not seen live)
VAAL = GEM.replace("Casts an aura.\r\n--------\r\n", "Casts an aura.\r\n--------\r\nVaal Impurity of Fire\r\n--------\r\nSouls Per Use: 50\r\n--------\r\n")
v_ = T.build_query(T.parse_item(VAAL), ix_n)[0]["query"]
check(v_["type"] == "Vaal Impurity of Fire", f"a Vaal gem is searched as one ({v_['type']})")
# league body parts have no Rarity line (real text, live 2026-12-21: the stash list showed "?")
LEG = ("Item Class: Viscera\r\nGreater Infected Leg\r\n--------\r\nLower Limb\r\n--------\r\nItem Level: 83\r\n--------\r\n"
       "{ Implicit Modifier }\nDamaging Ailments inflicted by Minions deal damage 20(15-20)% Faster\r\n--------\r\nTake this to the Wickerman.\r\n")
l_ = T.parse_item(LEG)
check(l_ and l_["name"] == l_["base"] == "Greater Infected Leg" and l_["ilvl"] == 83, f"an item without a rarity ({l_})")
check(T.parse_item("Item Class: talk about items") is None, "a chat line isn't an item")
# a magic item is searched on its own base: the game names its prefix and suffix (real flask, live 2026-12-21)
FLASK = ("Item Class: Utility Flasks\r\nRarity: Magic\r\nAlchemist's Quartz Flask of the Cheetah\r\n--------\r\n"
         "Item Level: 85\r\n--------\r\n{ Prefix Modifier \"Alchemist's\" (Tier: 1) }\n25% increased effect\r\n"
         "{ Suffix Modifier \"of the Cheetah\" (Tier: 1) \u2014 Speed }\n14(12-14)% increased Movement Speed during Effect\r\n")
f_ = T.parse_item(FLASK)
check(f_["base"] == "Quartz Flask" and f_["name"] == "Alchemist's Quartz Flask of the Cheetah", f"magic base {f_['base']!r}")
import poe1_tools
check(poe1_tools.item_label(f_) == "Alchemist's Quartz Flask of the Cheetah", "the stash list shows a magic item's full name")
ix_f = T.StatIndex({"entries": [{"id": "e", "text": "#% increased effect", "type": "explicit"},
                                {"id": "m", "text": "#% increased Movement Speed during Effect", "type": "explicit"}]})
check(T.build_query(f_, ix_f)[0]["query"].get("type") == "Quartz Flask", "a magic item is searched on its base")
half_ = T.parse_item(FLASK.replace('"of the Cheetah"', '"of the Owl"'))
check("type" not in T.build_query(half_, ix_f)[0]["query"], "an affix that isn't in the name: no guess at the base")
f2_ = T.parse_item(FLASK.replace('{ Prefix Modifier "Alchemist\'s" (Tier: 1) }\n', "").replace(" \u2014 Speed }", "}").replace("{ Suffix", "( Suffix").replace("1)}", "1))"))
check("type" not in T.build_query(f2_, ix_f)[0]["query"], "without the names the base stays out of the search")
# a joke listing is not a price: one offer of 1 chaos for 100 Divines showed "sell at 0.01, -100%" (live 2026-12-21)
check(T.flip_quote([(200, 1, 4)], [(100, 1, 9)], fair=232) is None, "flip: an offer far from the poe.ninja value is ignored")
fq2 = T.flip_quote([(200, 1, 4), (1, 1, 1), (210, 1, 2)], [(100, 1, 9), (1, 220, 9), (1, 215, 9)], fair=232)
check(fq2["buy"] == 210 and fq2["sell"] == 215 and fq2["stock"] == 6, f"flip: only fair offers count ({fq2})")
# the lowest tier of some mods says "an additional Arrow"; the site lists "# additional Arrows"
ix_a = T.StatIndex({"entries": [{"id": "explicit.arrows", "text": "Bow Attacks fire # additional Arrows", "type": "explicit"}]})
q_a, f_a, m_a = T.finished_query("Spine Bow", "Bows", [["Bow Attacks fire an additional Arrow"]], 1, ix_a)
check(not m_a and q_a["query"]["stats"][0]["filters"][0].get("value") == {"min": 1}, f"an additional = 1 additional ({q_a['query']['stats']}, {m_a})")
check(T.parse_static({"result": [{"id": "Currency", "entries": [{"id": "divine", "text": "Divine Orb"}]}]}) == {"Divine Orb": "divine"}, "static")
# one listing far below the others isn't counted, but it is said: it may be bait or a bargain (live 2026-12-22: "cheapest
# 99 c" with one at 35 c)
sm = T.price_summary([35, 99, 150, 150, 226])
check(sm["min"] == 99 and sm["bait"] == 35 and T.price_summary([90, 99, 150, 150])["bait"] is None, f"the left-out listing ({sm})")
check(T.price_summary([0.04, 5, 5, 5, 6])["bait"] == 0.04, "a listing for next to nothing is named too")
check(T.fmt_chaos(0.04) == T.fmt_chaos(0.0) == "under 0.1 c" and T.fmt_chaos(0.06) == "0.1 c", f"it never looks free ({T.fmt_chaos(0.04)})")
# the site calls a Jeweller's Orb "jewellers" (its price filter and api/trade/data/static): those listings weren't counted
check(T.to_chaos({"amount": 10, "currency": "jewellers"}, {"Jeweller's Orb": 0.1}) == 1.0, "a price in Jeweller's Orbs")
print("ALL PASSED")
