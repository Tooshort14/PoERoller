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
    check(f["pseudo.pseudo_total_life"]["value"]["min"] == int(75 * 0.9), "life pseudo")
    check(f["explicit.stat_phys"]["value"]["min"] == int(10 * 0.9), "phys avg")
    check("explicit.stat_fire" not in f and "explicit.stat_life" not in f, "pseudo lines not doubled")
    check(not skipped, f"skipped {skipped}")
it = T.parse_item(RING_ADV)
check(it["influences"] == ["Hunter"], "influence")
q, _u, _s = T.build_query(it, idx)
check(q["query"]["filters"]["misc_filters"]["filters"]["hunter_item"] == {"option": "true"}, "hunter filter")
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
check(idx.find("120% increased Physical Damage", local=True) == ["explicit.stat_ipd_local"], "local")
check(idx.find("120% increased Physical Damage", local=False) == ["explicit.stat_ipd"], "global")
# prices
rates = {"Divine Orb": 200.0}
check(T.to_chaos({"amount": 2, "currency": "divine"}, rates) == 400, "divine conv")
check(T.to_chaos({"amount": 5, "currency": "chaos"}, rates) == 5, "chaos")
s = T.price_summary([1, 50, 55, 60, 61, 70])
check(s["min"] == 50 and s["n"] == 5, f"bait drop {s}")
check(T.merchant_price(s) == round(min(s["low"], s["median"]) * 0.95), "merchant")
check(T.fmt_chaos(400, 200) == "2.0 div", "fmt")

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
    return Resp({"result": [{"listing": {"price": {"amount": 3, "currency": "chaos"}}},
                            {"listing": {"price": {"amount": 1, "currency": "divine"}}}]}, {})
slept = []
tc = T.TradeClient("1.0", gap=1, opener=opener, sleep=slept.append, clock=lambda: 100.0)
total, prices, sid = tc.search({"query": {}}, "Keepers")
check(total == 33 and len(prices) == 2 and sid == "Q1", "client search")
check(calls[0].endswith("/search/Keepers") and "fetch/a,b?query=Q1" in calls[1], f"urls {calls}")
check(tc.wait_until >= 110, "rate limit honoured")
# finished craft query
q, found, missing = T.finished_query("Amethyst Ring", "Rings", [["+(70-79) to maximum Life", "+(80-89) to maximum Life"],
                                                               ["+(42-45)% to Fire Resistance"], ["Nonsense stat (1-2)"]], 2, idx)
check(missing == ["Nonsense stat (1-2)"] and len(found) == 2, f"finished found {found} {missing}")
grp = q["query"]["stats"]
check(len(grp) == 2 and grp[0]["filters"][0]["value"]["min"] == 70, f"finished groups {grp}")
check(q["query"]["type"] == "Amethyst Ring" and q["query"]["filters"]["type_filters"]["filters"]["category"]["option"] == "accessory.ring", "finished base")
q2, _f, _m = T.finished_query("Amethyst Ring", "Rings", [["+(70-79) to maximum Life"], ["+(42-45)% to Fire Resistance"]], 1, idx)
check(q2["query"]["stats"][0]["value"]["min"] == 1 and len(q2["query"]["stats"][0]["filters"]) == 2, "need 1 of 2")
q3, _f, _m = T.finished_query("X", "Rings", [["+(80-89) to maximum Life", "+(10-19) to maximum Life / +(5-9)% to Fire Resistance"]], 1, idx)
check(q3["query"]["stats"][0]["filters"][0]["value"]["min"] == 80, f"hybrid must not lower {q3['query']['stats']}")
# flips: buying costs 10 chaos per item (2nd best), selling gets 12 (2nd best)
fq = T.flip_quote([(90, 10, 50), (100, 10, 40), (200, 10, 5)], [(10, 130, 30), (10, 120, 20), (10, 100, 5)])
check(abs(fq["buy"] - 10) < 1e-9 and abs(fq["sell"] - 12) < 1e-9 and abs(fq["margin"] - 0.2) < 1e-9, f"flip {fq}")
check(T.flip_quote([], [(1, 2, 3)]) is None, "flip empty")
check(T.parse_static({"result": [{"id": "Currency", "entries": [{"id": "divine", "text": "Divine Orb"}]}]}) == {"Divine Orb": "divine"}, "static")
print("ALL PASSED")
