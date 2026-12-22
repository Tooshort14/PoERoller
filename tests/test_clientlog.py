import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import poe1_clientlog as L

def check(c, m):
    if not c:
        raise SystemExit("FAIL: " + m)

lines = [
    '2026/12/17 21:00:01 123 cff94598 [DEBUG Client 1] Generating level 83 area "MapWorldsStrand" with seed 111',
    '2026/12/17 21:00:02 123 cff94598 [INFO Client 1] : You have entered Strand.',
    '2026/12/17 21:02:00 123 cff94598 [INFO Client 1] : Bmo has been slain.',
    '2026/12/17 21:03:00 123 cff94598 [DEBUG Client 1] Generating level 68 area "HideoutTwilightStrand" with seed 1',
    '2026/12/17 21:03:30 123 cff94598 [DEBUG Client 1] Generating level 83 area "MapWorldsStrand" with seed 111',
    '2026/12/17 21:05:00 123 cff94598 [DEBUG Client 1] Generating level 83 area "MapWorldsCemetery" with seed 222',
    '2026/12/17 21:05:10 123 cff94598 [INFO Client 1] @From <GG> Buyer: Hi, I would like to buy your Kaom\'s Heart listed for 2 divine in Keepers (stash tab "~price"; position: left 3, top 4)',
]
evs = [L.parse_line(l) for l in lines]
check(evs[0]["type"] == "area" and evs[0]["area"] == "MapWorldsStrand" and evs[0]["level"] == 83, "area")
check(evs[2]["type"] == "slain", "slain")
check(evs[6]["type"] == "whisper_in" and evs[6]["buy"]["item"] == "Kaom's Heart", f"whisper {evs[6]}")
now = [0.0]
d = tempfile.mkdtemp()
t = L.MapTracker(folder=d, clock=lambda: now[0], strategy=lambda: ("Harbinger", 25.0))
for ev, at in zip(evs, (0, 1, 120, 180, 210, 300, 310)):
    now[0] = at
    if ev:
        t.feed(ev)
check(len(t.done) == 1 and t.done[0]["deaths"] == 1 and t.done[0]["entries"] == 2, f"run {t.done}")
check(abs(t.done[0]["secs"] - (180 + 90)) < 1e-6, f"secs {t.done[0]['secs']}")
check(t.cur["name"] == "Cemetery" and t.cur["strategy"] == "Harbinger", "second run")
rows = L.history(d)
check(len(rows) == 1 and rows[0]["strategy"] == "Harbinger" and rows[0]["cost"] == "25.0", f"csv {rows}")
rep = L.strategy_report(rows + [{"strategy": "Harbinger", "cost": "25", "minutes": "4.5", "deaths": "0"}], {"Harbinger": 200})
h = rep["Harbinger"]
check(h["maps"] == 2 and h["cost"] == 50 and h["profit"] == 150 and h["per_map"] == 75, f"report {h}")
# a blank cost per map or no income is unknown, never free (numbers review 2026-12-21)
rep = L.strategy_report([{"strategy": "S", "cost": "", "minutes": "5", "deaths": "0"},
                         {"strategy": "S", "cost": "10", "minutes": "5", "deaths": "0"}], {"S": 100})
check(rep["S"]["unpriced"] == 1 and rep["S"]["profit"] is None and rep["S"]["per_hour"] is None, f"blank cost {rep['S']}")
rep = L.strategy_report([{"strategy": "T", "cost": "10", "minutes": "5", "deaths": "0"}], {})
check(rep["T"]["profit"] is None and rep["T"]["cost"] == 10, f"no income {rep['T']}")
check(L.nice_area("MapWorldsStrand") == "Strand", "nice")
check(L.is_safe("HideoutTwilightStrand") and not L.is_map("HideoutTwilightStrand"), "safe")
print("ALL PASSED")
