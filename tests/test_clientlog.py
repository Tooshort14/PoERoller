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
# the log uses other names than the game for some maps (game data 3.30)
for code_, name_ in (("MapWorldsGorge", "Glacier"), ("MapWorldsDunesUnique", "Pillars of Arun"), ("MapWorldsTortureChamber", "Primordial Blocks"),
                     ("MapWorldsRacecourse_", "Racecourse"), ("MapWorldsCrimsonTownship", "Crimson Township"), ("MapWorldsNewLeagueMap", "New League Map")):
    check(L.nice_area(code_) == name_, f"{code_} is called {L.nice_area(code_)}")


def walk(steps, folder, cost=25.0, close=False):
    """A tracker fed with (second, area code, area level, seed), or (second, "dies")."""
    at = [0.0]
    tr = L.MapTracker(folder=folder, clock=lambda: at[0], strategy=lambda: ("S", cost))
    for step in steps:
        at[0] = step[0]
        tr.feed({"type": "slain", "who": "Bmo"} if step[1] == "dies" else {"type": "area", "area": step[1], "level": step[2], "seed": step[3]})
    if close:
        tr.close()
    return tr


# an area inside a map (Vaal side area, Abyssal Depths) is a part of it: a side area counted as a map of its own, and coming back as a third one
for side_, lvl_ in (("MapSideArea2_7", 84), ("AbyssLeague", 83), ("AzmeriLeagueArea", 83)):
    t = walk(((0, "MapWorldsStrand", 83, "1"), (100, side_, lvl_, "2"), (130, "dies"), (160, "MapWorldsStrand", 83, "1"),
              (200, "HideoutLofty", 60, "3"), (500, "MapWorldsStrand", 83, "1"), (520, "HideoutLofty", 60, "3")), tempfile.mkdtemp())
    check(not t.done and t.cur["name"] == "Strand" and t.cur["secs"] == 220 and t.cur["entries"] == 2 and t.cur["deaths"] == 1, f"{side_} in a map {t.done} {t.cur}")
# ... and the map's clock stands still in every hideout, town and league hub, and in what you enter from there
for safe_, lvl_ in (("GuildHideout__", 60), ("2_11_endgame_town", 69), ("KalguuranSettlersLeague", 68), ("HeistHub", 68), ("Menagerie_Hub", 70), ("SomeNewLeagueCamp", 1)):
    t = walk(((0, "MapWorldsStrand", 68, "1"), (100, safe_, lvl_, "2"), (300, "HeistBunker1", 83, "5"), (900, safe_, lvl_, "2"), (1000, "MapWorldsStrand", 68, "1")), tempfile.mkdtemp())
    check(t.current_secs() == 100 and not t.done and t.cur["entries"] == 2, f"the clock in {safe_}: {t.current_secs()} s, {t.cur}")
# the last map is written when the roller is closed (it was lost), and one you go on with after a restart is still one map with one cost
d = tempfile.mkdtemp()
walk(((0, "MapWorldsStrand", 83, "1"), (300, "MapWorldsAtoll", 83, "2"), (420, "HideoutLofty", 60, "3")), d, close=True)
check([(r["area"], r["minutes"]) for r in L.history(d)] == [("MapWorldsStrand", "5.0"), ("MapWorldsAtoll", "2.0")], f"closed with a map open {L.history(d)}")
walk(((0, "MapWorldsAtoll", 83, "2"), (30, "dies"), (60, "HideoutLofty", 60, "3")), d, close=True)
rows = L.history(d)
check([(r["area"], float(r["minutes"]), int(r["deaths"]), int(r["entries"])) for r in rows] == [("MapWorldsStrand", 5.0, 0, 1), ("MapWorldsAtoll", 3.0, 1, 2)],
      f"gone on with after a restart {rows}")
rep = L.strategy_report(rows, {"S": 100})["S"]
check(rep["maps"] == 2 and rep["cost"] == 50 and rep["profit"] == 50 and rep["deaths"] == 1, f"... it costs once {rep}")
check(len(L.history(d, 1)) == 1 and walk((), tempfile.mkdtemp(), close=True).done == [], "only the last rows; closed without a map")
# a cost that was typed in before you went on with the map is its cost
d = tempfile.mkdtemp()
walk(((0, "MapWorldsAtoll", 83, "2"),), d, cost=None, close=True)
walk(((0, "MapWorldsAtoll", 83, "2"),), d, cost=10.0, close=True)
check([r["cost"] for r in L.history(d)] == ["10.0"], f"cost typed later {L.history(d)}")
# ... but not the cost of another strategy that you picked after the restart: what the map cost isn't known then
d = tempfile.mkdtemp()
walk(((0, "MapWorldsAtoll", 83, "2"),), d, cost=None, close=True)
t = L.MapTracker(folder=d, clock=lambda: 0.0, strategy=lambda: ("B", 7.0))
t.feed({"type": "area", "area": "MapWorldsAtoll", "level": 83, "seed": "2"})
t.close()
check([(r["strategy"], r["cost"]) for r in L.history(d)] == [("S", "")], f"another strategy after the restart {L.history(d)}")
# the game is closed in a map (or Track maps is ticked off): the clock ran on until the roller was closed (numbers review 2026-12-23)
t = walk(((0, "MapWorldsStrand", 83, "1"),), tempfile.mkdtemp())
t.clock = lambda: 180.0
t.feed({"type": "gone"})
t.clock = lambda: 3780.0
check(t.current_secs() == 180 and t.close()["minutes"] == 3.0, f"the game was closed in the map {t.done}")
t = walk(((0, "MapWorldsStrand", 83, "1"), (100, "HideoutLofty", 60, "3")), tempfile.mkdtemp())
t.feed({"type": "gone"})
check(t.current_secs() == 100 and L.MapTracker().feed({"type": "gone"}) is None, "... or in the hideout")
# your map, a friend's, and yours again are two maps in this session's numbers too
at_ = [0.0]
t = L.MapTracker(clock=lambda: at_[0], strategy=lambda: ("S", 1.0))
for at_[0], area_, seed_ in ((0, "MapWorldsStrand", "1"), (60, "MapWorldsAtoll", "2"), (120, "MapWorldsStrand", "1"), (240, "MapWorldsReef", "4")):
    t.feed({"type": "area", "area": area_, "level": 83, "seed": seed_})
at_[0] = 3600.0
got_ = t.stats()
check(got_["maps"] == 3 and round(got_["per_hour"], 3) == 2 and got_["avg_min"] == 20, f"two maps by turns {got_}")
check(L.is_safe("HideoutTwilightStrand") and L.is_safe("GuildHideout__") and not L.is_map("HideoutTwilightStrand") and not L.is_safe("MapWorldsCrimsonTownship"), "safe")
print("ALL PASSED")
