"""
Reads Path of Exile's log file (logs/Client.txt) as the game writes it: area changes, map runs, deaths,
level-ups, whispers (buy requests), trades. Reading the log is read-only and never touches the game.

Line formats (the same in PoE1 and PoE2; PoE1 map areas are named MapWorlds<Name>):
  ... [DEBUG Client 2448] Generating level 79 area "MapEpitaph" with seed 2612942605
  ... [INFO Client 2448] [SCENE] Set Source [Twisted Hideout]
  ... [INFO Client 2448] : Name has been slain.
  ... [INFO Client 2448] : Name (Ritualist) is now level 94
  ... [INFO Client 2448] @From <GUILD> Name: Hi, I would like to buy your X, Base listed for 1 divine in ...
  ... [INFO Client 2448] : Trade accepted.   /  : Trade cancelled.  /  : AFK mode is now ON. ...
"""
import csv
import os
import re
import time

LOG_PATHS = (r"C:\Program Files (x86)\Steam\steamapps\common\Path of Exile\logs\Client.txt",
             r"C:\Program Files (x86)\Grinding Gear Games\Path of Exile\logs\Client.txt",
             r"C:\Program Files\Steam\steamapps\common\Path of Exile\logs\Client.txt",
             r"C:\Program Files\Grinding Gear Games\Path of Exile\logs\Client.txt",
             r"D:\SteamLibrary\steamapps\common\Path of Exile\logs\Client.txt",
             r"E:\SteamLibrary\steamapps\common\Path of Exile\logs\Client.txt",
             os.path.expanduser("~/Library/Application Support/Path of Exile/logs/Client.txt"))

_STAMP = re.compile(r"^(\d{4}/\d\d/\d\d \d\d:\d\d:\d\d)\s+\d+\s+\S+\s+\[\w+ Client \d+\]\s?(.*)$")
_AREA = re.compile(r'^Generating level (\d+) area "([^"]+)" with seed (\d+)')
_SCENE = re.compile(r"^\[SCENE\] Set Source \[(.+)\]$")
_SLAIN = re.compile(r"^: (\S+) has been slain\.$")
_LEVEL = re.compile(r"^: (\S+) \(([^)]+)\) is now level (\d+)$")
_WHISPER = re.compile(r"^@(From|To) (?:<([^>]*)> )?([^:]+): (.*)$")
_JOINED = re.compile(r"^: (\S+) has (joined|left) the area\.$")
_BUY = re.compile(r"(?:Hi, )?I would like to buy your (.+?)(?: listed for ([\d.,]+) (.+?))? in ([^(.]+)"
                  r"(?:\(stash tab \"(.*?)\"; position: left (\d+), top (\d+)\))?", re.I)
_BULK = re.compile(r"(?:Hi, )?I'd like to buy your ([\d.,]+) (.+?) for my ([\d.,]+) (.+?) in (.+?)\.?$", re.I)


def find_log(custom=""):
    for p in ((custom,) if custom else ()) + LOG_PATHS:
        if p and os.path.isfile(p):
            return p
    return ""


def parse_line(line):
    """One log line -> an event dict, or None for lines we don't use."""
    m = _STAMP.match(line.rstrip("\r\n"))
    if not m:
        return None
    when, rest = m.group(1), m.group(2)
    ev = None
    a = _AREA.match(rest)
    if a:
        ev = {"type": "area", "level": int(a.group(1)), "area": a.group(2), "seed": a.group(3)}
    elif _SCENE.match(rest):
        name = _SCENE.match(rest).group(1)
        if name != "(null)":
            ev = {"type": "scene", "name": name}
    elif _SLAIN.match(rest):
        ev = {"type": "slain", "who": _SLAIN.match(rest).group(1)}
    elif _LEVEL.match(rest):
        g = _LEVEL.match(rest)
        ev = {"type": "level", "who": g.group(1), "cls": g.group(2), "level": int(g.group(3))}
    elif _WHISPER.match(rest):
        g = _WHISPER.match(rest)
        ev = {"type": "whisper_in" if g.group(1) == "From" else "whisper_out", "guild": g.group(2) or "",
              "who": g.group(3).strip(), "msg": g.group(4)}
        buy = parse_buy(g.group(4))
        if buy:
            ev["buy"] = buy
    elif _JOINED.match(rest):
        g = _JOINED.match(rest)
        ev = {"type": g.group(2), "who": g.group(1)}
    elif rest.startswith(": Trade accepted"):
        ev = {"type": "trade_accepted"}
    elif rest.startswith(": Trade cancelled"):
        ev = {"type": "trade_cancelled"}
    elif rest.startswith(": AFK mode is now"):
        ev = {"type": "afk", "on": "ON" in rest[:24]}
    if ev:
        ev["time"] = when
    return ev


def parse_buy(msg):
    """A trade-site buy message -> {item, amount, currency, league, tab, left, top, bulk} or None."""
    b = _BULK.search(msg or "")
    if b:
        return {"item": f"{b.group(1)} {b.group(2)}", "amount": b.group(3), "currency": b.group(4),
                "league": b.group(5), "tab": "", "left": None, "top": None, "bulk": True}
    m = _BUY.search(msg or "")
    if not m:
        return None
    return {"item": m.group(1), "amount": m.group(2) or "", "currency": m.group(3) or "", "league": m.group(4).strip(),
            "tab": m.group(5) or "", "left": int(m.group(6)) if m.group(6) else None,
            "top": int(m.group(7)) if m.group(7) else None, "bulk": False}


def is_map(area):
    """A map of its own. A Vaal side area (MapSideArea2_7) is a part of the map it was found in."""
    a = area or ""
    return a.startswith("Map") and not a.startswith(("MapDevice", "MapAtlas", "MapSideArea"))


def is_safe(area):
    """Hideouts, towns and league hubs: the clock of a map stands still there."""
    a = (area or "").lower()
    return any(x in a for x in ("hideout", "town", "hub", "kalguuran")) and not is_map(area)


class LogTail:
    """Follows the log from its current end: poll() returns the new complete lines. Survives the file being
    replaced or truncated."""

    def __init__(self, path, from_start=False):
        self.path, self.pos, self.buf = path, 0, ""
        try:
            self.pos = 0 if from_start else os.path.getsize(path)
        except OSError:
            self.pos = 0

    def poll(self, max_bytes=2_000_000):
        try:
            size = os.path.getsize(self.path)
        except OSError:
            return []
        if size < self.pos:
            self.pos, self.buf = 0, ""
        if size == self.pos:
            return []
        with open(self.path, "rb") as f:
            f.seek(self.pos)
            data = f.read(min(max_bytes, size - self.pos))
        self.pos += len(data)
        text = self.buf + data.decode("utf-8", errors="replace")
        lines = text.split("\n")
        self.buf = lines.pop()
        return [l.rstrip("\r") for l in lines]     # Windows ends lines with \r\n


# maps that the game calls something else than their code says (RePoE world_areas.json, 3.30.0.6, read 2026-12-23)
AREA_NAMES = {
    "Springs": "Fungal Hollow", "StrandUnique": "Whakawairua Tuahu", "ChateauUnique": "Perandus Manor",
    "Gorge": "Glacier", "MazeUnique": "Doryani's Machinarium", "AtollUnique": "Maelström of Chaos",
    "CemeteryUnique": "Hallowed Ground", "Tribunal": "Crater", "DunesUnique": "Pillars of Arun",
    "BoneCryptUnique": "Olmec's Sanctum", "UndergroundRiverUnique": "Caer Blaidd, Wolfpack's Den",
    "VaalPyramidUnique": "Vaults of Atziri", "CourtyardUnique": "The Vinktar Square", "ShoreUnique": "Mao Kun",
    "TropicalIslandUnique": "Untainted Paradise", "MoonTempleUnique": "The Twilight Temple",
    "TempleUnique": "Poorjoy's Asylum", "MuseumUnique": "The Putrid Cloister",
    "CursedCryptUnique": "The Coward's Trial", "PromenadeUnique": "The Hall of Grandmasters",
    "PitUnique": "Darbel's Promise", "OvergrownShrineUnique": "Acton's Nightmare",
    "TortureChamber": "Primordial Blocks", "TortureChamberUnique": "Oba's Cursed Trove",
    "NecropolisUnique": "Death and Taxes", "AcidLakes": "Acid Caverns", "Chimera": "Pit of the Chimera",
    "Hydra": "Lair of the Hydra", "Phoenix": "Forge of the Phoenix", "Minotaur": "Maze of the Minotaur",
    "ShapersRealm": "The Shaper's Realm", "Harbinger": "Harbinger's Isle", "HarbingerLow": "The Beachhead",
    "HarbingerMid": "The Beachhead", "HarbingerHigh": "The Beachhead", "HarbingerUber": "Infused Beachhead",
    "CourtyardOfWasting": "Courtyard of Wasting", "ChambersOfImpurity": "Chambers of Impurity",
    "TheatreOfLies": "Theatre of Lies", "Elder_Desert": "Desert of Dementia", "Elder_Volcano": "River of Hysteria",
    "Elder_Sulphur": "Wastes of Lunacy", "Elder_Reliquary": "Pits of Sorrow", "Elder_Temple": "Vaults of Insanity",
    "Elder_Elegant": "Halls of Delirium", "Elder_Sceptre": "Manor of Madness", "Elder_Tower": "Spires of Delusion",
    "Elder_Refinery": "Repository of Derision", "Elder_Reef": "Sea of Isolation",
    "Elder_River": "Islands of Devastation", "Elder_Garden": "Ruins of Despair",
    "ElderArena": "Absence of Value and Meaning", "ElderArenaUber": "The Shaper's Realm",
    "PrimordialBoss1": "Seething Chyme", "PrimordialBoss2": "Polaric Void",
    "PrimordialBoss3": "Absence of Patience and Wisdom", "PrimordialBoss4": "Absence of Symmetry and Harmony",
    "MemoryBoss1": "Moment of Trauma", "MemoryBoss1_Uber": "Moment of Trauma",
    "MemoryBoss2": "Moment of Loneliness", "MemoryBoss2_Uber": "Moment of Loneliness",
    "MemoryBoss3": "Moment of Reverence", "MemoryBoss3_Uber": "Moment of Reverence",
    "MemoryVault1": "Machinist's Vault", "MemoryVault2": "Zealot's Vault", "MemoryVault3": "Arkhon's Vault",
    "MemoryVault4": "Scholar's Vault", "UltimatumBossArena": "The Tower of Ordeals"}


def nice_area(code):
    """'MapWorldsStrand' -> 'Strand', 'MapWorldsGorge' -> 'Glacier', 'MapCrypt_NoBoss' -> 'Crypt No Boss'."""
    s = re.sub(r"^Map(Worlds)?", "", code or "")
    if s in AREA_NAMES:
        return AREA_NAMES[s]
    s = s.replace("_", " ")
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s).strip() or code


MAP_FIELDS = ("start", "area", "level", "seed", "minutes", "deaths", "entries", "strategy", "cost")


class MapTracker:
    """Map runs from area events. A run starts on entering a map area with a new seed, time counts while in
    it (portals back in continue it) and in areas entered from it (Vaal side areas, Abyssal Depths), and it ends when
    a different map starts or the roller is closed. Deaths while in the map count."""

    def __init__(self, folder=None, clock=None, strategy=None):
        self.folder = folder
        self.strategy = strategy or (lambda: ("", 0.0))     # () -> (name, chaos cost per map)
        self.clock = clock or time.time
        self.cur = None             # the run in progress
        self.inside = False
        self.entered = 0.0
        self.done = []
        self.session_start = self.clock()

    def close(self):
        """Ends the run in progress and writes it: a different map started, or the roller is being closed."""
        if not self.cur:
            return None
        if self.inside:
            self.cur["secs"] += self.clock() - self.entered
            self.inside = False
        run, self.cur = self.cur, None
        run["minutes"] = round(run["secs"] / 60, 2)
        self.done.append(run)
        self._save(run)
        return run

    def feed(self, ev):
        """Returns ("start"|"end"|"death", run) or None."""
        t = ev.get("type")
        if t == "gone":                                       # the game was closed, or the tracker is turned off
            if self.cur and self.inside:
                self.cur["secs"] += self.clock() - self.entered
                self.inside = False
            return None
        if t == "area":
            area, seed = ev["area"], ev["seed"]
            if is_map(area):
                if self.cur and self.cur["seed"] == seed:
                    if not self.inside:
                        self.inside, self.entered = True, self.clock()
                        self.cur["entries"] += 1
                    return None
                self.close()
                strat, cost = self.strategy()
                self.cur = {"start": ev.get("time") or time.strftime("%Y/%m/%d %H:%M:%S"), "area": area,
                            "name": nice_area(area), "level": ev["level"], "seed": seed, "secs": 0.0,
                            "deaths": 0, "entries": 1, "strategy": strat, "cost": cost}
                self.inside, self.entered = True, self.clock()
                return ("start", self.cur)
            part = area.startswith("MapSideArea") or not is_safe(area) and self.cur and ev["level"] >= self.cur["level"]
            if self.cur and self.inside and not part:         # an area inside a map has at least the level of the map
                self.cur["secs"] += self.clock() - self.entered
                self.inside = False
            return None
        if t == "slain" and self.cur and self.inside:
            self.cur["deaths"] += 1
            return ("death", self.cur)
        return None

    def current_secs(self):
        if not self.cur:
            return 0.0
        return self.cur["secs"] + ((self.clock() - self.entered) if self.inside else 0.0)

    def stats(self):
        runs = self.done + ([dict(self.cur, secs=self.current_secs())] if self.cur else [])
        if not runs:
            return {"maps": 0, "avg_min": 0, "deaths": 0, "per_hour": 0}
        hours = max((self.clock() - self.session_start) / 3600, 1e-6)

        def maps(rs):                     # yours, a friend's and yours again are two maps
            return len({(r["area"], r["seed"]) for r in rs})
        return {"maps": maps(runs), "avg_min": sum(r["secs"] for r in runs) / 60 / maps(runs),
                "deaths": sum(r["deaths"] for r in runs), "per_hour": maps(self.done) / hours}

    def _save(self, run):
        if not self.folder:
            return
        path = os.path.join(self.folder, "map_runs.csv")
        new = not os.path.exists(path)
        try:
            with open(path, "a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=MAP_FIELDS)
                if new:
                    w.writeheader()
                w.writerow({k: run.get(k, "") for k in MAP_FIELDS})
        except OSError:
            pass


def history(folder, limit=500):
    """The last map runs. A map that you went on with after a restart of the roller has two lines with the same seed: they
    are one map, with one cost."""
    path = os.path.join(folder, "map_runs.csv")
    if not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    out, by = [], {}
    for r in rows:
        first = by.setdefault((r.get("area"), r.get("seed")), r) if r.get("seed") else r
        if first is r:
            out.append(r)
            continue
        for k, num in (("minutes", float), ("deaths", int), ("entries", int)):
            try:
                first[k] = str(round(num(first.get(k) or 0) + num(r.get(k) or 0), 2))
            except ValueError:
                pass
        if (first.get("strategy") or "") in ("", r.get("strategy")):      # the cost of another strategy isn't this map's cost
            for k in ("strategy", "cost"):
                first[k] = first.get(k) or r.get(k)
    return out[-limit:]


def strategy_report(rows, incomes):
    """Per strategy: maps, chaos spent on them (unpriced = maps run without a cost per map), income you entered,
    profit per map and per hour. A blank cost or no income is unknown, never 0: profit is then None.
    rows: map history dicts; incomes: {strategy: chaos earned or None}."""
    out = {}
    for r in rows:
        name = r.get("strategy") or "(none)"
        d = out.setdefault(name, {"maps": 0, "cost": 0.0, "unpriced": 0, "minutes": 0.0, "deaths": 0})
        d["maps"] += 1
        c = r.get("cost")
        try:
            if c is None or str(c).strip() == "":
                d["unpriced"] += 1
            else:
                d["cost"] += float(c)
        except ValueError:
            d["unpriced"] += 1
        try:
            d["minutes"] += float(r.get("minutes") or 0)
            d["deaths"] += int(float(r.get("deaths") or 0))
        except ValueError:
            pass
    for name, d in out.items():
        inc = incomes.get(name)
        try:
            inc = None if inc is None or str(inc).strip() == "" else float(inc)
        except ValueError:
            inc = None
        d["income"] = inc
        known = inc is not None and not d["unpriced"]
        d["profit"] = inc - d["cost"] if known else None
        d["per_map"] = d["profit"] / d["maps"] if known and d["maps"] else None
        d["per_hour"] = d["profit"] / (d["minutes"] / 60) if known and d["minutes"] > 0 else None
    return out
