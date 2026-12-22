"""Price check for PoE1: turn a copied item into a search on the official trade site, and read prices back.

Uses only public data: the trade site's stat list (api/trade/data/stats, cached for a week next to the
settings), its search and fetch calls (no login), and poe.ninja for currency rates. Nothing is bought or listed.
"""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request

TRADE_API = "https://www.pathofexile.com/api/trade"
STATS_URL = TRADE_API + "/data/stats"
SEARCH_PAGE = "https://www.pathofexile.com/trade/search/{league}?q={q}"
EXCHANGE_PAGE = "https://www.pathofexile.com/trade/exchange/{league}?q={q}"
UA = "PoERoller/{ver} (+https://github.com/Tooshort14/PoERoller)"
CACHE_DAYS = 7

# Item classes whose own stats are "(Local)" on the trade site (weapons are added by name test below).
ARMOUR_CLASSES = {"Body Armours", "Boots", "Gloves", "Helmets", "Shields", "Quivers"}
WEAPON_WORDS = ("Axe", "Mace", "Sword", "Bow", "Claw", "Dagger", "Sceptre", "Staves", "Staff", "Wand", "Warstaves",
                "Fishing Rod")
CATEGORY = {
    "Amulets": "accessory.amulet", "Belts": "accessory.belt", "Rings": "accessory.ring",
    "Body Armours": "armour.chest", "Boots": "armour.boots", "Gloves": "armour.gloves",
    "Helmets": "armour.helmet", "Quivers": "armour.quiver", "Shields": "armour.shield",
    "Bows": "weapon.bow", "Claws": "weapon.claw", "Daggers": "weapon.dagger", "Rune Daggers": "weapon.runedagger",
    "One Hand Axes": "weapon.oneaxe", "One Hand Maces": "weapon.onemace", "One Hand Swords": "weapon.onesword",
    "Thrusting One Hand Swords": "weapon.onesword", "Sceptres": "weapon.sceptre", "Staves": "weapon.staff",
    "Warstaves": "weapon.warstaff", "Two Hand Axes": "weapon.twoaxe", "Two Hand Maces": "weapon.twomace",
    "Two Hand Swords": "weapon.twosword", "Wands": "weapon.wand", "Fishing Rods": "weapon.rod",
    "Jewels": "jewel.base", "Abyss Jewels": "jewel.abyss", "Maps": "map", "Flasks": "flask",
    "Life Flasks": "flask", "Mana Flasks": "flask", "Hybrid Flasks": "flask", "Utility Flasks": "flask"}
# trade currency ids -> poe.ninja names
CURRENCY_NAMES = {
    "chaos": "Chaos Orb", "divine": "Divine Orb", "exalted": "Exalted Orb", "alch": "Orb of Alchemy",
    "alt": "Orb of Alteration", "fusing": "Orb of Fusing", "chrome": "Chromatic Orb", "jew": "Jeweller's Orb",
    "chance": "Orb of Chance", "chisel": "Cartographer's Chisel", "scour": "Orb of Scouring",
    "regal": "Regal Orb", "vaal": "Vaal Orb", "regret": "Orb of Regret", "blessed": "Blessed Orb",
    "gcp": "Gemcutter's Prism", "annul": "Orb of Annulment", "mirror": "Mirror of Kalandra",
    "aug": "Orb of Augmentation", "transmute": "Orb of Transmutation"}
# lines that add up into the trade site's pseudo stats
PSEUDO = {
    "res_ele": "pseudo.pseudo_total_elemental_resistance",
    "res_chaos": "pseudo.pseudo_total_chaos_resistance",
    "life": "pseudo.pseudo_total_life",
}
RES_RX = re.compile(r"^\+?(-?\d+)% to (Fire|Cold|Lightning|Chaos|all Elemental)"
                    r"(?: and (Fire|Cold|Lightning|Chaos))? Resistances?$", re.I)


# ---------------------------------------------------------------------------------------------------------------
# reading the copied item
# ---------------------------------------------------------------------------------------------------------------
def strip_ranges(line):
    """'+75(70-79) to maximum Life' -> '+75 to maximum Life' (advanced copy shows the tier range in brackets)."""
    return re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", "", line).strip()


def template(line):
    """Mod text with every number replaced by #, lower case: '+75 to maximum Life' -> '+# to maximum life'."""
    t = strip_ranges(line)
    t = re.sub(r"\s*\((implicit|crafted|fractured|enchant|scourge|crucible)\)\s*$", "", t, flags=re.I)
    t = re.sub(r"-?\d+(?:\.\d+)?", "#", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def line_kind(line, default="explicit"):
    low = line.lower().rstrip()
    for k in ("implicit", "crafted", "fractured", "enchant", "scourge", "crucible"):
        if low.endswith(f"({k})"):
            return k
    return default


def line_value(line):
    """Rolled number of a line; for 'Adds 10 to 20' the average (as the trade site compares). None if none."""
    t = strip_ranges(line)
    nums = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", t)]
    if not nums:
        return None
    if len(nums) >= 2 and re.search(r"\d to \d", t):
        return (nums[0] + nums[1]) / 2
    return nums[0]


def parse_item(text):
    """{cls, rarity, name, base, ilvl, corrupted, mirrored, influences, unidentified, mods: [(line, kind)],
    sections} from Ctrl+C or Ctrl+Alt+C text. None when it does not look like an item."""
    if not text or "Item Class:" not in text or "--------" not in text:      # league body parts have no Rarity line
        return None
    lines = [l.rstrip() for l in text.replace("\r\n", "\n").split("\n")]
    sections, cur = [], []
    for l in lines:
        if l.strip() == "--------":
            sections.append(cur)
            cur = []
        elif l.strip():
            cur.append(l.strip())
    if cur:
        sections.append(cur)
    head = sections[0] if sections else []
    out = {"cls": "", "rarity": "", "name": "", "base": "", "ilvl": 0, "corrupted": False, "mirrored": False,
           "unidentified": False, "influences": [], "mods": [], "sections": sections, "advanced": "{" in text,
           "quality": 0, "links": 0, "stack": 0, "map_tier": 0, "gem_level": 0}
    names = []
    for l in head:
        if l.startswith("Item Class:"):
            out["cls"] = l.split(":", 1)[1].strip()
        elif l.startswith("Rarity:"):
            out["rarity"] = l.split(":", 1)[1].strip()
        else:
            names.append(l)
    if out["rarity"] in ("Rare", "Unique") and len(names) >= 2:
        out["name"], out["base"] = names[0], names[1]
    elif names:
        out["base"] = names[-1]
        out["name"] = names[0]
    if out["rarity"] == "Magic" and out["advanced"]:      # the text names the affixes around the base
        nm = re.sub(r"^(?:Superior |Synthesised )+", "", out["name"])
        affs = re.findall(r'\{[^}"]*?(Prefix|Suffix) Modifier "([^"]+)"', text)
        hit = 0
        for side, aff in affs:
            if side == "Prefix" and nm.startswith(aff + " "):
                nm, hit = nm[len(aff) + 1:], hit + 1
            elif side == "Suffix" and nm.endswith(" " + aff):
                nm, hit = nm[:-len(aff) - 1], hit + 1
        if affs and hit == len(affs):                     # every affix found, so what is left is the base
            out["base"], out["magic_base"] = re.sub(r"^(?:Superior |Synthesised )+", "", nm), True
    for sec in sections[1:]:
        if out["cls"].endswith("Gems") and len(sec) == 1 and sec[0].startswith("Vaal "):
            out["base"] = sec[0]                          # the top line is the normal gem's name
        for l in sec:
            if l.startswith("Item Level:"):
                out["ilvl"] = int(re.sub(r"\D", "", l) or 0)
            elif l == "Corrupted":
                out["corrupted"] = True
            elif l == "Mirrored":
                out["mirrored"] = True
            elif l == "Unidentified":
                out["unidentified"] = True
            elif l.endswith(" Item") and l.split()[0] in ("Shaper", "Elder", "Crusader", "Redeemer", "Hunter",
                                                           "Warlord", "Searing", "Eater"):
                out["influences"].append(l.split()[0])
            elif l.startswith("Quality:"):
                m = re.search(r"\+?(\d+)%", l)
                out["quality"] = int(m.group(1)) if m else 0
            elif l.startswith("Sockets:"):
                groups = l.split(":", 1)[1].split()
                out["links"] = max((g.count("-") + 1 for g in groups), default=0)
            elif l.startswith("Stack Size:"):
                m = re.search(r"([\d,]+)/", l)
                out["stack"] = int(m.group(1).replace(",", "")) if m else 0
            elif l.startswith("Map Tier:"):
                out["map_tier"] = int(re.sub(r"\D", "", l) or 0)
            elif l.startswith("Level:") and out["cls"].endswith("Gems") and not out["gem_level"]:
                # the first one: "Requirements:" and "Next-level requirements:" have a Level too
                out["gem_level"] = int(re.sub(r"\D", "", l.split("(")[0]) or 0)
    # modifier lines
    if out["advanced"]:
        kind = None
        for sec in sections[1:]:
            for l in sec:
                if l.startswith("{"):
                    low = l.lower()
                    kind = ("implicit" if "implicit" in low else "enchant" if "enchant" in low
                            else "crafted" if "master crafted" in low or "crafted" in low.split("—")[0]
                            else "explicit")
                    continue
                if kind and not (l.startswith("(") and l.endswith(")")):
                    out["mods"].append((strip_ranges(l), line_kind(l, kind)))
            kind = None
    else:
        skip = ("Requirements:", "Sockets:", "Item Level:", "Quality", "Level:", "Str:", "Dex:", "Int:", "Armour:",
                "Evasion Rating:", "Energy Shield:", "Ward:", "Physical Damage:", "Elemental Damage:",
                "Critical Strike Chance:", "Attacks per Second:", "Weapon Range:", "Chance to Block:",
                "Map Tier:", "Item Quantity:", "Item Rarity:", "Monster Pack Size:", "Stack Size:")
        for sec in sections[1:]:
            if not sec or any(l.startswith(skip) for l in sec):
                continue
            if all(not re.search(r"\d", l) for l in sec):
                continue
            for l in sec:
                if l.startswith(("Note:", "Place into", "Right click", "Travel to", "Can be used")):
                    break
                if re.search(r"\d", l) or l.endswith(("(implicit)", "(enchant)", "(crafted)")):
                    out["mods"].append((l, line_kind(l)))
    return out


def is_weapon(cls):
    return any(w in cls for w in WEAPON_WORDS) and "Flask" not in cls


# ---------------------------------------------------------------------------------------------------------------
# the trade site's stat list
# ---------------------------------------------------------------------------------------------------------------
def parse_stats(raw):
    out = []
    for group in raw.get("result", []):
        gid = str(group.get("id") or group.get("label") or "").lower()
        for e in group.get("entries", []):
            if e.get("id") and e.get("text"):
                out.append({"id": e["id"], "text": e["text"], "type": e.get("type") or gid})
    return {"entries": out}


def load_stats(cache_path, opener=None, now=None, version="dev"):
    """The trade stat list: cached for a week; old cache beats none when the site can't be reached."""
    now = now or time.time()
    cached = None
    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            cached = json.load(f)
        if now - cached.get("fetched", 0) < CACHE_DAYS * 86400:
            return cached
    except Exception:
        pass
    try:
        req = urllib.request.Request(STATS_URL, headers={"User-Agent": UA.format(ver=version)})
        with (opener or urllib.request.urlopen)(req, timeout=20) as r:
            data = parse_stats(json.loads(r.read().decode("utf-8")))
        data["fetched"] = now
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return data
    except Exception:
        if cached:
            return cached
        raise


class StatIndex:
    def __init__(self, data):
        self.by = {}
        self.ids = set()
        for e in data.get("entries", []):
            t = template(e["text"])
            local = t.endswith("(local)")
            if local:
                t = t[:-len("(local)")].strip()
            self.by.setdefault((e["type"], t), []).append((e["id"], local))
            self.by.setdefault((e["type"], t.lstrip("+")), []).append((e["id"], local))
            self.ids.add(e["id"])

    def find(self, line, kind="explicit", local=False):
        """Filter ids that stand for one mod line (several when the site lists the same text twice)."""
        t = template(line)
        for k in (kind, "explicit") if kind != "explicit" else ("explicit",):
            cands = self.by.get((k, t)) or self.by.get((k, t.lstrip("+")))
            if cands:
                loc = [i for i, l in cands if l]
                glob = [i for i, l in cands if not l]
                pick = (loc or glob) if local else (glob or loc)
                return list(dict.fromkeys(pick))
        one = plural_one(line)
        return self.find(one, kind, local) if one != line else []


def plural_one(line):
    """'fire an additional Arrow' as '1 additional Arrows', the way the trade site lists it."""
    return re.sub(r"\ban additional (\w+)", r"1 additional \1s", line)


# ---------------------------------------------------------------------------------------------------------------
# building the search
# ---------------------------------------------------------------------------------------------------------------
def pseudo_totals(mods):
    """Totals the trade site keeps as pseudo stats, and which lines went into them."""
    tot = {"res_ele": 0.0, "res_chaos": 0.0, "life": 0.0}
    used = {}
    for line, kind in mods:
        if kind == "enchant":
            continue
        s = strip_ranges(re.sub(r"\s*\(\w+\)\s*$", "", line))
        m = RES_RX.match(s)
        if m:
            v = float(m.group(1))
            names = [m.group(2).lower()] + ([m.group(3).lower()] if m.group(3) else [])
            for n in names:
                if n == "all elemental":
                    tot["res_ele"] += 3 * v
                elif n == "chaos":
                    tot["res_chaos"] += v
                else:
                    tot["res_ele"] += v
            used[line] = "res_chaos" if names == ["chaos"] else "res_ele"
            continue
        m = re.match(r"^\+?(\d+) to maximum Life$", s)
        if m:
            tot["life"] += float(m.group(1))
            used[line] = "life"
            continue
        m = re.match(r"^\+?(\d+) to (Strength|all Attributes)(?: and \w+)?$", s)
        if m:
            tot["life"] += float(m.group(1)) / 2          # the site counts 2 Strength as 1 life
    return tot, used


def build_query(item, index, pct=90, use_pseudo=True, status="securable", ilvl_min=False):
    """(query, used lines, skipped lines). Rares and magic items: their mods at pct% of the rolled value.
    Uniques: by name (and corruption). Everything else: by base type / name."""
    rarity = item.get("rarity", "")
    q = {"query": {"status": {"option": status}, "stats": [{"type": "and", "filters": []}], "filters": {}},
         "sort": {"price": "asc"}}
    used, skipped = [], []
    tf = q["query"]["filters"]
    misc = {}
    if rarity == "Unique":
        q["query"]["name"] = item["name"]
        q["query"]["type"] = item["base"]
    elif rarity in ("Rare", "Magic"):
        cat = CATEGORY.get(item.get("cls", ""))
        if cat:
            tf["type_filters"] = {"filters": {"category": {"option": cat}, "rarity": {"option": "nonunique"}}}
        if item.get("base") and (rarity == "Rare" or item.get("magic_base")):
            q["query"]["type"] = item["base"]
        local = item.get("cls") in ARMOUR_CLASSES or is_weapon(item.get("cls", ""))
        mods = [m for m in item.get("mods", []) if m[1] != "enchant"]
        tot, in_pseudo = pseudo_totals(mods) if use_pseudo else ({}, {})
        filters = q["query"]["stats"][0]["filters"]
        groups = []
        for key, total in tot.items():
            if total > 0 and PSEUDO[key] in index.ids:
                filters.append({"id": PSEUDO[key], "value": {"min": int(total * pct / 100)}, "disabled": False})
        for line, kind in mods:
            if line in in_pseudo and PSEUDO[in_pseudo[line]] in index.ids:
                used.append(line)
                continue
            ids = index.find(line, kind, local)
            if not ids:
                skipped.append(line)
                continue
            v = line_value(line)
            val = {"min": int(v * pct / 100) if v >= 1 else round(v * pct / 100, 2)} if v and v > 0 else None
            fl = [dict({"id": i, "disabled": False}, **({"value": dict(val)} if val else {})) for i in ids]
            if len(fl) == 1:
                filters.append(fl[0])
            else:
                groups.append({"type": "count", "value": {"min": 1}, "filters": fl})
            used.append(line)
        q["query"]["stats"] += groups
        if item.get("influences"):
            for inf in item["influences"]:
                key = {"Searing": "searing_item", "Eater": "tangled_item"}.get(inf, inf.lower() + "_item")
                misc[key] = {"option": "true"}
        if ilvl_min and item.get("ilvl"):
            misc["ilvl"] = {"min": item["ilvl"]}
    else:
        nm = item.get("base") or item.get("name")
        if item.get("cls", "").endswith("Gems"):
            q["query"]["type"] = nm
            if item.get("gem_level"):
                misc["gem_level"] = {"min": item["gem_level"]}
            if item.get("quality"):
                misc["quality"] = {"min": item["quality"]}
        elif item.get("cls") == "Maps" or item.get("map_tier"):
            q["query"]["type"] = nm
        else:
            q["query"]["type"] = nm
    if item.get("corrupted"):
        misc["corrupted"] = {"option": "true"}
    elif rarity in ("Rare", "Magic", "Unique"):
        misc["corrupted"] = {"option": "false"}
    if item.get("links", 0) >= 5:
        tf["socket_filters"] = {"filters": {"links": {"min": item["links"]}}}
    if misc:
        tf["misc_filters"] = {"filters": misc}
    if not q["query"]["stats"][0]["filters"] and len(q["query"]["stats"]) == 1:
        q["query"]["stats"] = []
    if not tf:
        del q["query"]["filters"]
    return q, used, skipped


def search_page(query, league):
    return SEARCH_PAGE.format(league=urllib.parse.quote(league or "Standard", safe=""),
                              q=urllib.parse.quote(json.dumps(query, separators=(",", ":"))))


# ---------------------------------------------------------------------------------------------------------------
# prices
# ---------------------------------------------------------------------------------------------------------------
def to_chaos(price, rates):
    """A listing's price in Chaos Orbs. rates: {poe.ninja name: chaos each}."""
    try:
        amount, cur = float(price["amount"]), str(price["currency"]).lower()
    except (KeyError, TypeError, ValueError):
        return None
    if cur == "chaos":
        return amount
    name = CURRENCY_NAMES.get(cur)
    r = rates.get(name) if name else None
    return amount * float(r) if r else None


def price_summary(values):
    """{n, min, low (average of the 5 cheapest), median, high} of chaos prices, or None."""
    v = sorted(x for x in values if x is not None and x >= 0)
    if not v:
        return None
    # drop a single bait listing far below the rest
    if len(v) >= 4 and v[0] < 0.4 * v[1]:
        v = v[1:]
    return {"n": len(v), "min": round(v[0], 1), "low": round(sum(v[:5]) / len(v[:5]), 1),
            "median": round(v[len(v) // 2], 1), "high": round(v[-1], 1)}


def fmt_chaos(c, divine=None):
    if c is None:
        return "?"
    if divine and c >= divine * 0.8:
        return f"{c / divine:,.1f} div"
    return f"{c:,.0f} c" if c >= 10 else f"{c:,.1f} c"


def merchant_price(summary):
    """A Merchant's Tab price that should sell: a little under the cheapest real listings."""
    if not summary:
        return None
    p = min(summary["low"], summary["median"]) * 0.95
    return max(1.0, round(p)) if p >= 1 else round(p, 1)


class TradeError(Exception):
    """The trade site refused a request, with its own reason."""


class RateLimited(Exception):
    pass


class TradeClient:
    """The trade site's API, gently: one request at a time, at least `gap` seconds apart, following its
    X-Rate-Limit headers. A long wait or HTTP 429 raises RateLimited."""

    def __init__(self, version, gap=1.2, opener=None, sleep=None, clock=None):
        self.ua = UA.format(ver=version)
        self.gap = gap
        self.opener = opener or urllib.request.urlopen
        self.sleep = sleep or time.sleep
        self.clock = clock or time.time
        self.last = 0.0
        self.wait_until = 0.0

    def _limits(self, headers):
        for rule_h, state_h in (("X-Rate-Limit-Ip", "X-Rate-Limit-Ip-State"),
                                ("X-Rate-Limit-Account", "X-Rate-Limit-Account-State")):
            rules, states = headers.get(rule_h), headers.get(state_h)
            if not rules or not states:
                continue
            for rule, state in zip(rules.split(","), states.split(",")):
                try:
                    hits_max, period, _ = (int(x) for x in rule.split(":"))
                    hits, _, banned = (int(x) for x in state.split(":"))
                except ValueError:
                    continue
                if banned:
                    self.wait_until = max(self.wait_until, self.clock() + banned)
                elif hits >= hits_max - 1:
                    self.wait_until = max(self.wait_until, self.clock() + period)

    def _req(self, url, body=None, max_wait=60):
        wait = max(self.last + self.gap, self.wait_until) - self.clock()
        if wait > max_wait:
            raise RateLimited(f"the trade site asks to wait {int(wait)} s")
        if wait > 0:
            self.sleep(wait)
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, method="POST" if body is not None else "GET",
                                     headers={"User-Agent": self.ua, "Content-Type": "application/json",
                                              "Accept": "application/json"})
        self.last = self.clock()
        try:
            with self.opener(req, timeout=20) as r:
                self._limits(r.headers)
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            self._limits(e.headers or {})
            if e.code == 429:
                try:
                    self.wait_until = self.clock() + int((e.headers or {}).get("Retry-After", 60))
                except ValueError:
                    self.wait_until = self.clock() + 60
                raise RateLimited("too many price checks: try again in a minute")
            try:
                why = (json.loads(e.read().decode("utf-8")).get("error") or {}).get("message") or ""
            except Exception:
                why = ""
            raise TradeError(f"the trade site refused it (error {e.code}{': ' + why if why else ''})") from e

    def search(self, query, league, n=10):
        """(total listings, [listing price dicts of the cheapest n], search id)."""
        lg = urllib.parse.quote(league, safe="")
        res = self._req(f"{TRADE_API}/search/{lg}", query)
        ids = (res.get("result") or [])[:n]
        if not ids:
            return res.get("total", 0), [], res.get("id", "")
        got = self._req(f"{TRADE_API}/fetch/{','.join(ids)}?query={res.get('id', '')}")
        out = []
        for it in got.get("result") or []:
            p = ((it or {}).get("listing") or {}).get("price")
            if p:
                out.append(p)
        return res.get("total", len(ids)), out, res.get("id", "")

    def exchange(self, have, want, league, n=10):
        """Bulk exchange offers: [(pay amount of `have`, get amount of `want`, stock)] cheapest first."""
        lg = urllib.parse.quote(league, safe="")
        body = {"query": {"status": {"option": "online"}, "have": [have], "want": [want]},
                "sort": {"have": "asc"}, "engine": "new"}
        res = self._req(f"{TRADE_API}/exchange/{lg}", body)
        out = []
        for v in list((res.get("result") or {}).values())[:n]:
            for off in ((v or {}).get("listing") or {}).get("offers") or []:
                try:
                    out.append((float(off["exchange"]["amount"]), float(off["item"]["amount"]),
                                int(off["item"].get("stock") or 0)))
                except (KeyError, TypeError, ValueError):
                    continue
        return out


def patient(client, look, tick, stopped, sleep=None, max_wait=600, tries=4):
    """look() with the trade site's limits waited out: tick(seconds left) each second, None when stopped() says so.
    RateLimited again when the site asks for more than max_wait seconds or keeps refusing."""
    sleep = sleep or time.sleep
    for k in range(tries):
        if stopped():
            return None
        try:
            return look()
        except RateLimited:
            left = client.wait_until - client.clock()
            if k == tries - 1 or left > max_wait:
                raise
            while left > 0:
                if stopped():
                    return None
                tick(int(left + 0.999))
                sleep(min(1.0, left))
                left = client.wait_until - client.clock()


# ---------------------------------------------------------------------------------------------------------------
# finished-craft value (Craft planner / Profit finder)
# ---------------------------------------------------------------------------------------------------------------
def label_lines(label):
    """A mod label from the craft data ('+(70-79) to maximum Life', hybrids split by ' / ' or new lines) as
    lines at their lowest roll: ['+70 to maximum Life']."""
    out = []
    for part in re.split(r"\n| / ", str(label)):
        part = part.strip()
        if part:
            out.append(re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", r"\1", part))
    return out


def _min_filter(stat_id, v):
    """One stat of a trade search, at least v (no minimum when the line has no number)."""
    return dict({"id": stat_id, "disabled": False}, **({"value": {"min": int(v) if v >= 1 else v}} if v and v > 0 else {}))


def finished_query(base, cls, wanted, need, index, status="securable", ilvl=0):
    """Trade query for a finished rare: the base, and `need` of the wanted stats. wanted = [[mod label, ...] per
    wanted stat]; each stat is searched at the lowest roll of the lowest matching tier. Returns
    (query, stats found, stats missing)."""
    local = cls in ARMOUR_CLASSES or is_weapon(cls or "")
    groups, found, missing = [], [], []
    every = int(need or len(wanted)) >= len(wanted)
    for labels in wanted:
        best = {}
        plain = [l for l in labels if " / " not in l and "\n" not in l]
        hybrid = [l for l in labels if l not in plain]
        for group_labels, only_new in ((plain, False), (hybrid, True)):
            seen_now = set(best)
            for lab in group_labels:
                for line in label_lines(lab):
                    ids = index.find(line, "explicit", local)
                    v = line_value(line)
                    if v is None:
                        v = line_value(plural_one(line))
                    for i in ids:
                        if only_new and i in seen_now:
                            continue          # a hybrid's smaller roll must not lower a plain mod's minimum
                        if i not in best or (v is not None and (best[i] is None or v < best[i])):
                            best[i] = v
        if not best:
            missing.append(labels[0] if labels else "?")
            continue
        found.append(labels[0])
        if hybrid and len(labels) == 1 and every:          # one mod wanted for all its lines: each is needed
            for line in label_lines(labels[0]):
                ids = index.find(line, "explicit", local)
                if ids:
                    groups.append([_min_filter(i, best[i]) for i in ids])
                else:
                    missing.append(line)
            continue
        groups.append([_min_filter(i, v) for i, v in best.items()])
    stats = []
    need = len(groups) if every else max(1, min(int(need), len(groups))) if groups else 0
    if groups and need >= len(groups):
        plain = [g[0] for g in groups if len(g) == 1]       # one "and" group: a group per stat is refused (400)
        stats = ([{"type": "and", "filters": plain}] if plain else []) + \
            [{"type": "count", "value": {"min": 1}, "filters": g} for g in groups if len(g) > 1]
    elif groups:
        if any(len(g) > 1 for g in groups):                 # one stat could count twice
            missing.append(f"{need} of {len(wanted)} stats when one of them can come from several mods")
        stats = [{"type": "count", "value": {"min": need}, "filters": [f for g in groups for f in g]}]
    q = {"query": {"status": {"option": status}, "stats": stats,
                   "filters": {"type_filters": {"filters": {"rarity": {"option": "nonunique"}}},
                               "misc_filters": {"filters": {"corrupted": {"option": "false"}}}}},
         "sort": {"price": "asc"}}
    if base:
        q["query"]["type"] = base
    cat = CATEGORY.get(cls or "")
    if cat:
        q["query"]["filters"]["type_filters"]["filters"]["category"] = {"option": cat}
    if ilvl:
        q["query"]["filters"]["misc_filters"]["filters"]["ilvl"] = {"min": int(ilvl)}
    return q, found, missing


# ---------------------------------------------------------------------------------------------------------------
# flips (bulk exchange)
# ---------------------------------------------------------------------------------------------------------------
STATIC_URL = TRADE_API + "/data/static"


def load_static(cache_path, opener=None, now=None, version="dev"):
    """{item name: exchange id} from the trade site's static list (currency, fragments, scarabs...). Cached a week."""
    now = now or time.time()
    cached = None
    try:
        with open(cache_path, "r", encoding="utf-8") as f:
            cached = json.load(f)
        if now - cached.get("fetched", 0) < CACHE_DAYS * 86400:
            return cached
    except Exception:
        pass
    try:
        req = urllib.request.Request(STATIC_URL, headers={"User-Agent": UA.format(ver=version)})
        with (opener or urllib.request.urlopen)(req, timeout=20) as r:
            raw = json.loads(r.read().decode("utf-8"))
        data = {"ids": parse_static(raw), "fetched": now}
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return data
    except Exception:
        if cached:
            return cached
        raise


def parse_static(raw):
    out = {}
    for group in raw.get("result", []):
        for e in group.get("entries", []):
            if e.get("id") and e.get("text"):
                out.setdefault(e["text"], e["id"])
    return out


def flip_candidates(values, ids, low, high, n):
    """[(name, chaos value)] to check for flips, dearest first: values from poe.ninja between low and high (None = no
    maximum), known to the trade site. Very dear items (Mirrors) are listed for Divines, not Chaos Orbs."""
    got = [(nm, v) for nm, v in values.items() if v >= low and (high is None or v <= high) and nm in ids
           and nm != "Chaos Orb"]
    return sorted(got, key=lambda x: -x[1])[:n]


def flip_quote(buy_offers, sell_offers, min_stock=1, fair=None):
    """From bulk offers, the flip for one item against Chaos Orbs.
    buy_offers: (chaos paid, items got, stock) from 'have chaos, want item'; sell_offers: (items paid, chaos got,
    stock) from 'have item, want chaos'. Returns {buy, sell, margin, stock} per item in chaos, or None.
    The 2nd cheapest offer on each side is used, so one odd listing does not make a fake flip. fair: the item's
    poe.ninja value; offers under a third or over three times it are joke listings and are left out."""
    if fair:
        near = lambda each: fair / 3 <= each <= fair * 3
        buy_offers = [o for o in buy_offers if o[0] > 0 and o[1] > 0 and near(o[0] / o[1])]
        sell_offers = [o for o in sell_offers if o[0] > 0 and o[1] > 0 and near(o[1] / o[0])]
    buys = sorted(c / n for c, n, st in buy_offers if n > 0 and c > 0 and st >= min_stock)
    sells = sorted((c / n for n, c, st in sell_offers if n > 0 and c > 0 and st >= min_stock), reverse=True)
    if not buys or not sells:
        return None
    buy = buys[1] if len(buys) > 1 else buys[0]
    sell = sells[1] if len(sells) > 1 else sells[0]
    stock = min(sum(st for *_x, st in buy_offers), sum(st for *_x, st in sell_offers))
    return {"buy": buy, "sell": sell, "margin": (sell - buy) / buy if buy else 0, "stock": stock}
