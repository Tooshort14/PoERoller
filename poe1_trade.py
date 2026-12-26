"""Price check for PoE1: turn a copied item into a search on the official trade site, and read prices back.

Uses only public data: the trade site's own lists of stats and item names (api/trade/data, cached for a week next to
the settings), its search and fetch calls (no login), and poe.ninja for currency rates. Nothing is bought or listed.
"""
import json
import math
import re
import time
import urllib.error
import urllib.parse
import urllib.request

TRADE_API = "https://www.pathofexile.com/api/trade"
STATS_URL = TRADE_API + "/data/stats"
ITEMS_URL = TRADE_API + "/data/items"
SEARCH_PAGE = "https://www.pathofexile.com/trade/search/{league}?q={q}"
EXCHANGE_PAGE = "https://www.pathofexile.com/trade/exchange/{league}?q={q}"
UA = "RollsOfExile1/{ver} (+https://github.com/Tooshort14/PoERoller)"
CACHE_DAYS = 7

ARMOUR_CLASSES = {"Body Armours", "Boots", "Gloves", "Helmets", "Shields"}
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
    "Jewels": "jewel.base", "Abyss Jewels": "jewel.abyss", "Flasks": "flask", "Life Flasks": "flask",
    "Mana Flasks": "flask", "Hybrid Flasks": "flask", "Utility Flasks": "flask"}
LIMBS = {"Head": "viscera.head", "Upper Limb": "viscera.arm", "Torso": "viscera.body", "Lower Limb": "viscera.leg"}
# a map's totals: the site's filter for each, or its stat. More Maps isn't asked for: buyers don't pay for it (off by
# default in Awakened PoE Trade too)
MAP_TOTALS = {"Item Quantity": "map_iiq", "Atlas Drops": "map_bonus", "Monster Pack Size": "map_packsize",
              "Item Rarity": "map_iir"}
MAP_MORE = {"More Threads": "pseudo.pseudo_map_more_scarab_drops",
            "More Currency": "pseudo.pseudo_map_more_currency_drops",
            "More Divination Cards": "pseudo.pseudo_map_more_card_drops"}
MAX_ILVL = 86                             # no modifier needs a higher item level
YES, NO = {"option": "true"}, {"option": "false"}
# numbers that say which version of an item it is (a cluster jewel's size, Voices, an abyss unique)
SAME_NUMBER = {"adds # passive skills", "adds # small passive skills which grant nothing", "has # abyssal sockets"}
# trade currency ids -> poe.ninja names
CURRENCY_NAMES = {
    "chaos": "Chaos Orb", "divine": "Divine Orb", "exalted": "Exalted Orb", "alch": "Orb of Alchemy",
    "alt": "Orb of Alteration", "fusing": "Orb of Fusing", "chrome": "Chromatic Orb", "jewellers": "Jeweller's Orb",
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
    """'+75(70-79) to maximum Life' -> '+75 to maximum Life' (advanced copy shows the tier range in brackets, or the
    one value a modifier has now: '15(20)%'; '(...)' stands for the other names a timeless jewel can have)."""
    return re.sub(r"(?<=\d)\(-?[\d.]+\)|\(-?[\d.]+--?[\d.]+\)|\(\.\.\.\)", "", line).strip()


def as_written(line):
    """Mod text without its roll ranges and '(implicit)' tag, lower case: '1 added passive skill is feed the fury'."""
    t = re.sub(r"\s*\((implicit|crafted|fractured|enchant|scourge|crucible|mutated)\)\s*$", "", strip_ranges(line), flags=re.I)
    return re.sub(r"\s+", " ", t).strip().lower()


def template(line):
    """Mod text with every number replaced by #, lower case: '+75 to maximum Life' -> '+# to maximum life'."""
    return re.sub(r"-?\d+(?:\.\d+)?", "#", as_written(line))


_ROLL = r"[+-]?(?:\d+(?:\.\d+)?|#)"


def _singular(text):
    return " ".join(re.sub(r"(?<=\w\w)s$", "", w) for w in text.split())


def shape(text):
    """The words of a mod text, whatever its numbers, signs and plural s: the game writes 'an additional Arrow' and
    'Has 1 Abyssal Socket' where the trade site lists '# additional Arrows' and 'Has # Abyssal Sockets'."""
    return _singular(re.sub(_ROLL, "#", re.sub(r"\ban additional\b", "# additional", text)))


def numbers(text):
    """The numbers of a mod text in order, None where the site writes '#'."""
    return [None if x[-1] == "#" else float(x) for x in
            re.findall(_ROLL, re.sub(r"\ban additional\b", "1 additional", text))]


def raise_rolls(line, pct):
    """A line with its rolls raised by pct%, as the game shows them (rounded towards 0): '+78(70-79) to maximum Life'
    with 20% catalyst quality is +93. Numbers without a range stay as they are ('per 15 Strength', 'Has 4 Sockets')."""
    def up(m):
        v = float(m.group(0)) * (1 + pct / 100)
        v = f"{v:.2f}".rstrip("0").rstrip(".") if "." in m.group(0) else str(int(v + (1e-6 if v > 0 else -1e-6)))
        return ("+" if m.group(0)[0] == "+" else "") + v
    return re.sub(r"[+-]?\d+(?:\.\d+)?(?=\(-?[\d.]+--?[\d.]+\))", up, line)


def line_kind(line, default="explicit"):
    low = line.lower().rstrip()
    for k in ("implicit", "crafted", "fractured", "enchant", "scourge", "crucible"):
        if low.endswith(f"({k})"):
            return k
    return default


# lines that say something about the item itself
MARK = re.compile(r"(Shaper|Elder|Crusader|Redeemer|Hunter|Warlord|Searing Exarch|Eater of Worlds|Synthesised|Fractured) "
                  r"Item$|(Twice )?Corrupted$|Mirrored$|Split$|Unidentified( \(Tier \d+\))?$|Foil Unique\b")


def site_base(base):
    """A base the way the trade site lists it: the game writes 'Superior' or 'Synthesised' in front of some and a
    map's tier behind."""
    return re.sub(r"^(?:(?:Superior|Synthesised|Vestigial) )+|\s*\(Tier \d+\)", "", base or "")


def parse_item(text):
    """{cls, rarity, name, base, type (the base for a search), ilvl, corrupted, mirrored, influences, unidentified,
    totals (of a map), mods: [(line, kind)], sections} from Ctrl+C or Ctrl+Alt+C text. None when it does not look
    like an item. Help text is left out: the game puts it in brackets ('(Only Damage from Hits can be Recouped ...)')."""
    if not text or "Item Class:" not in text or "--------" not in text:      # league body parts have no Rarity line
        return None
    text = re.sub(r"<<set:.*?>>|\u200b", "", text)            # marks for fonts and gem icons
    sections, cur, depth = [], [], 0
    for l in (x.strip() for x in text.splitlines()):
        if l == "--------":
            sections.append(cur)
            cur, depth = [], 0
        elif depth or l.startswith("("):                  # help text, until its bracket closes some lines further on
            depth = max(0, depth + l.count("(") - l.count(")"))
        elif l:
            cur.append(l)
    if cur:
        sections.append(cur)
    if len(sections) > 1 and sections[0] and sections[0][-1].startswith("You cannot use this item"):
        sections[0:2] = [sections[0][:-1] + sections[1]]      # the name comes after this line
    head = sections[0] if sections else []
    out = {"cls": "", "rarity": "", "name": "", "base": "", "type": "", "ilvl": 0, "corrupted": False,
           "mirrored": False, "unidentified": False, "influences": [], "mods": [], "sections": sections,
           "advanced": "{" in text, "quality": 0, "links": 0, "stack": 0, "map_tier": 0, "gem_level": 0,
           "area_level": 0, "map_area": "", "build": "", "strands": 0, "intangible": 0, "reward": "", "limb": "", "totals": {}, "foil": False, "words": [], "unid_tier": 0,
           "beast": "add this to your bestiary" in text}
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
        nm = site_base(out["name"])
        affs = re.findall(r'\{[^}"]*?(Prefix|Suffix) Modifier "([^"]+)"', text)
        hit = 0
        for side, aff in affs:
            if side == "Prefix" and nm.startswith(aff + " "):
                nm, hit = nm[len(aff) + 1:], hit + 1
            elif side == "Suffix" and nm.endswith(" " + aff):
                nm, hit = nm[:-len(aff) - 1], hit + 1
        if affs and hit == len(affs):                     # every affix found, so what is left is the base
            out["base"], out["magic_base"] = site_base(nm), True
    tier = re.search(r"\(Tier (\d+)\)", " ".join(names))
    out["map_tier"] = int(tier.group(1)) if tier else 0
    for sec in sections[1:]:
        if out["cls"].endswith("Gems") and len(sec) == 1 and sec[0].startswith("Vaal "):
            out["base"] = sec[0]                          # the top line is the normal gem's name
        if len(sec) == 1 and sec[0] in LIMBS and out["cls"] == "Viscera":
            out["limb"] = sec[0]
        for l in sec:
            total = re.match(r"(Item Quantity|Atlas Drops|Item Rarity|Monster Pack Size|More [A-Z][\w ]*): \+?([\d,]+)%", l)
            if total and out["cls"] == "Maps":
                out["totals"][total.group(1)] = int(total.group(2).replace(",", ""))
            elif l.startswith("Map Area: "):
                out["map_area"] = l[10:].strip()
            elif l.startswith("Build: "):                 # of a Mercenary Warrant
                out["build"] = l[7:].strip()
            elif l.startswith("Memory Strands: "):
                out["strands"] = int(re.sub(r"\D", "", l) or 0)
            elif l.startswith("Intangibility: "):
                out["intangible"] = int(re.sub(r"\D", "", l) or 0)
            elif l.startswith("Reward: Foil "):
                out["reward"] = l[13:].strip()
            elif l.startswith("Area Level: "):
                out["area_level"] = int(re.sub(r"\D", "", l) or 0)
            elif l.startswith("Item Level:"):
                out["ilvl"] = int(re.sub(r"\D", "", l) or 0)
            elif l in ("Corrupted", "Twice Corrupted"):
                out["corrupted"] = True
            elif l == "Mirrored":
                out["mirrored"] = True
            elif l.startswith("Foil Unique"):
                out["foil"] = True
            elif re.match(r"Unidentified(?: \(Tier \d+\))?$", l):
                out["unidentified"], out["unid_tier"] = True, int(re.sub(r"\D", "", l) or 0)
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
    if out["rarity"] != "Magic" or out.get("magic_base") or out["unidentified"]:
        out["type"] = site_base(out["base"])
    # modifier lines
    if out["advanced"]:
        for sec in sections[1:]:
            kind, more = None, 0.0
            for l in sec:
                if l.startswith("{"):
                    what = re.split('["\u2014]', l.lower())[0]        # before the affix name and the tags
                    kind = next((k for k in ("implicit", "enchant", "crafted", "fractured") if k in what), "explicit")
                    more = re.search(r"\u2014\s*([\d.]+)% Increased\s*\}$", l)       # catalyst quality
                    more = float(more.group(1)) if more else 0.0
                    continue
                l, fixed = re.subn(r"\s+\u2014 Unscalable Value\b", "", l.replace("()", ""))
                if (kind or line_kind(l, None)) and not MARK.match(l):
                    out["mods"].append((strip_ranges(raise_rolls(l, more) if more and not fixed else l),
                                        line_kind(l, kind)))       # enchants come without a heading
    else:
        skip = ("Requirements:", "Sockets:", "Item Level:", "Quality", "Level:", "Str:", "Dex:", "Int:", "Armour:",
                "Evasion Rating:", "Energy Shield:", "Ward:", "Physical Damage:", "Elemental Damage:",
                "Critical Strike Chance:", "Attacks per Second:", "Weapon Range:", "Chance to Block:",
                "Map Tier:", "Item Quantity:", "Item Rarity:", "Monster Pack Size:", "Stack Size:", "Atlas Drops:",
                "More Maps:", "Reward:", "Area Level:", "Map Area:", "Limited to:", "Radius:", "Memory Strands:",
                "Mercenary Level:", "Intangibility:")
        flask = re.compile(r"(Lasts|Recovers|Currently has) [\d.]+ |Consumes \d+ of \d+ Charges ")
        for sec in sections[1:]:
            sec = [l for l in sec if not MARK.match(l)]
            if not sec or any(l.startswith(skip) or flask.match(l) for l in sec) or len(sec) == 1 and sec[0].startswith("Monster Level:"):
                continue
            for l in sec:
                if l.startswith(("Note:", "Place into", "Right click", "Travel to", "Can be used")):
                    break
                # without a number or a mark it can also be help or flavour text: that can't be told here
                out["mods" if re.search(r"\d", l) or line_kind(l, None) else "words"].append((l, line_kind(l)))
    return out


def is_weapon(cls):
    return any(w in cls for w in WEAPON_WORDS) and "Flask" not in cls


def own_side(cls):
    """Whose stats an item class has to itself ("(Local)" on the trade site): 'weapon', 'armour' or ''. Attack speed
    on gloves and energy shield on a ring belong to the character."""
    return "weapon" if is_weapon(cls or "") else "armour" if cls in ARMOUR_CLASSES else ""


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


def parse_items(raw):
    """{"bases": [base types of gear and maps], "variants": {name: [base type, variant]}}: the site lists a
    transfigured gem as a variant of the normal one, and a blighted map as a variant of its area."""
    bases, variants = set(), {}
    for group in raw.get("result", []):
        for e in group.get("entries", []):
            if e.get("name"):                             # a unique
                continue
            if e.get("disc") and e.get("text"):
                variants[e["text"]] = [e["type"], e["disc"]]
            elif group.get("id") not in ("gem", "card", "currency", "monster"):
                bases.add(e["type"])
    return {"bases": sorted(bases), "variants": variants}


def _cached(url, cache_path, parse, opener=None, now=None, version="dev"):
    """One of the site's lists: kept for a week; an old copy beats none when the site can't be reached."""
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
        req = urllib.request.Request(url, headers={"User-Agent": UA.format(ver=version)})
        with (opener or urllib.request.urlopen)(req, timeout=20) as r:
            data = parse(json.loads(r.read().decode("utf-8")))
        data["fetched"] = now
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        return data
    except Exception:
        if cached:
            return cached
        raise


def load_stats(cache_path, **kw):
    """The site's modifier texts and their ids."""
    return _cached(STATS_URL, cache_path, parse_stats, **kw)


def load_items(cache_path, **kw):
    """The site's item names."""
    return _cached(ITEMS_URL, cache_path, parse_items, **kw)


class NameIndex:
    def __init__(self, data):
        self.bases = set(data.get("bases", []))
        self.variants = data.get("variants", {})

    def variant(self, name):
        """How the search asks for a gem or map the site lists as a variant; None for any other name."""
        v = self.variants.get(name)
        return {"option": v[0], "discriminator": v[1]} if v else None

    def base_in(self, name):
        """The longest base type inside a magic item's name: 'Alchemist's Quartz Flask of the Cheetah'."""
        words = name.split()
        for n in range(len(words), 0, -1):
            for i in range(len(words) - n + 1):
                if " ".join(words[i:i + n]) in self.bases:
                    return " ".join(words[i:i + n])
        return ""


class StatIndex:
    def __init__(self, data):
        self.by, self.ids, self.longest = {}, {}, 1
        for e in data.get("entries", []):
            t = as_written(e["text"])
            end = re.search(r"\s*\((local|shields|staves|maps|legacy)\)$", t)
            t = t[:end.start()] if end else t
            self.ids[e["id"]] = t
            self.longest = max(self.longest, e["text"].count("\n") + 1)       # lines of its longest text
            self.by.setdefault((e["type"], shape(t)), []).append((e["id"], bool(end) and end.group(1) == "local", t))

    def match(self, line, kind="explicit", side=""):
        """[(stat id, the roll)] for one mod line; several when the site lists more than one that it can be: any of them
        will do. The roll is the number where the site writes '#' (for 'Adds # to #' the average, as the site compares
        it), None without a '#'. A number the site writes out ('grant: 12% increased Cold Damage') has to be the same.
        side: own_side()."""
        t = as_written(line)
        nums = numbers(t)
        for k in (kind,) if kind == "imbued" else dict.fromkeys((kind, "explicit")):
            hits = [h for h in self.by.get((k, shape(t)), ())
                    if all(w is None or w == n for w, n in zip(numbers(h[2]), nums))]
            signs = _singular(template(t))
            hits = [h for h in hits if _singular(template(h[2])) == signs] or hits       # the same signs, if any has them
            if hits:
                own = "armour" if re.search("armour|evasion|energy shield", t) else "weapon"
                if not own == side == "armour":           # an armour can have both: its own, and yours (Eldritch ones)
                    hits = [h for h in hits if h[1] == (own == side)] or hits
                return list({i: self._roll(text, nums) for i, _local, text in hits}.items())
        for lower, higher in ((" reduced ", " increased "), (" less ", " more ")):      # listed as a minus roll
            if lower in t:
                got = self.match(t.replace(lower, higher, 1), kind, side)
                if got:
                    return [(i, v and -v) for i, v in got]
        return []

    @staticmethod
    def _roll(text, nums):
        got = [n for w, n in zip(numbers(text), nums) if w is None]
        return None if not got else (got[0] + got[1]) / 2 if "# to #" in text else got[0]

    def find(self, line, kind="explicit", side=""):
        return [i for i, _v in self.match(line, kind, side)]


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


def at_least(v, pct):
    """pct% of a rolled value. A whole number rounds up: 90% of '+2 to Level' is still +2, not +1."""
    x = v * pct / 100
    return math.ceil(x - 1e-9) if float(v).is_integer() else round(x, 2)


class Search:
    """One trade search being put together."""

    def __init__(self, index, pct, status):
        self.index, self.pct = index, pct
        self.q = {"status": {"option": status}}
        self.filters, self.stats, self.groups, self.unwanted = {}, [], [], []
        self.used, self.skipped = [], []

    def set(self, group, **filters):
        self.filters.setdefault(group + "_filters", {}).update(filters)

    def stat(self, stat_id, value=None):
        return dict({"id": stat_id, "disabled": False}, **({"value": value} if value else {}))

    def add(self, stat_id, shown, value=None):
        """A stat known by its id, when the site still lists it."""
        if stat_id in self.index.ids:
            self.stats.append(self.stat(stat_id, value))
            self.used.append(shown)
        else:
            self.skipped.append(shown)

    def mods(self, mods, side="", rolls=True, quiet=False):
        """Modifier lines: at pct% of their rolls, or only that they are there. The site lists some stats of several
        lines as one, so that is tried first. Two modifiers with the same stat are added up, as the site does. quiet:
        lines that may not be modifiers at all aren't reported when the site doesn't know them."""
        i, found = 0, {}
        while i < len(mods):
            for n in range(min(self.index.longest, len(mods) - i), 0, -1):
                part = mods[i:i + n]
                got = self.index.match(" ".join(as_written(l) for l, _k in part), part[0][1], side) \
                    if len({k for _l, k in part}) == 1 else []
                if got:
                    break
            i += n
            shown = " / ".join(l for l, _k in part)
            if got:
                self.used.append(shown)
                key = tuple(x for x, _v in got)
                before = found.get(key) or [0] * len(got)
                found[key] = [v and v + b for (_x, v), b in zip(got, before)]
            elif not quiet:
                self.skipped.append(shown)
        for key, vals in found.items():
            fl = [self.stat(x, self.wanted_value(x, v, rolls)) for x, v in zip(key, vals)]
            if len(fl) == 1:
                self.stats += fl
            else:
                self.groups.append({"type": "count", "value": {"min": 1}, "filters": fl})

    def wanted_value(self, stat_id, v, rolls):
        """v is the roll. Some numbers say which version an item is: those have to be the same, not higher."""
        if not v:
            return None
        text = self.index.ids[stat_id]
        if text == "adds # passive skills" and v in (4, 5):
            return {"min": 4, "max": 5}       # they cost the same points (poewiki, Cluster jewel: Optimal passive
        if text in SAME_NUMBER or "timeless_jewel" in stat_id:           # skill amounts, 2026-12-22)
            return {"min": int(v), "max": int(v)}
        if not rolls:
            return None
        return {"min": at_least(v, self.pct)} if v > 0 else {"max": -at_least(-v, self.pct)}

    def query(self):
        stats = [{"type": "and", "filters": self.stats}] if self.stats or self.groups or self.unwanted else []
        stats += self.groups + ([{"type": "not", "filters": self.unwanted}] if self.unwanted else [])
        q = dict(self.q, stats=stats)
        if self.filters:
            q["filters"] = {g: {"filters": f} for g, f in self.filters.items()}
        return {"query": q, "sort": {"price": "asc"}}


def build_query(item, index, pct=90, use_pseudo=True, status="securable", names=None):
    """(query, what was compared, lines the site doesn't know) for a copied item: gear by base and modifiers at pct% of
    their rolls, uniques by name and version, gems by level and quality, maps by tier and totals, other things by name.
    names: NameIndex, for gems and maps that the site lists as a variant of another."""
    s = Search(index, pct, status)
    cls, rarity = item.get("cls", ""), item.get("rarity", "")
    base = item.get("type") or (names.base_in(item.get("name", "")) if names else "")
    plain = False
    if cls.endswith("Gems"):
        ask_gem(s, item, names)
    elif cls == "Maps":
        ask_map(s, item, base, names)
    elif item.get("area_level"):                          # contracts, blueprints, logbooks: the mods are the monsters'
        s.q["type"] = base
        s.set("map", area_level={"min": item["area_level"]})
        s.used.append(f"area level {item['area_level']}")
    elif rarity == "Unique":
        ask_unique(s, item, base)
    elif item.get("limb") or not item.get("beast") and (rarity in ("Magic", "Rare") or rarity == "Normal" and cls in CATEGORY):
        ask_gear(s, item, base, use_pseudo)
    else:
        s.q["type"], plain = base, True
        if rarity == "Currency" and item.get("ilvl"):     # Wombgifts and incubators are worth their level
            s.set("misc", ilvl={"min": item["ilvl"]})
        for label, which in (("Map Area", item.get("map_area")), ("Build", item.get("build"))):
            if which:                                     # of a Scrying Orb, of a Mercenary Warrant
                variant = names.variant(f"{base} ({which})") if names else None
                s.q["type"] = variant or base
                (s.used if variant else s.skipped).append(f"{label}: {which}")
    if item.get("unidentified"):
        s.set("misc", identified=NO)
        if item.get("unid_tier"):
            s.set("misc", unidentified_tier={"min": item["unid_tier"]})
        if rarity == "Unique":                            # which one it is can't be known
            s.set("type", rarity={"option": "uniquefoil" if item.get("foil") else "unique"})
    if not s.q.get("type") and not s.filters.get("type_filters", {}).get("category"):
        raise TradeError("can't tell which base this is, so there is no price")
    if not plain and not item.get("limb"):
        s.set("misc", corrupted=YES if item.get("corrupted") else NO)
    if item.get("links", 0) >= 5:
        s.set("socket", links={"min": item["links"]})
    if item.get("intangible"):
        s.skipped.append(f"Intangibility {item['intangible']}%")
    return s.query(), s.used, s.skipped


def ask_gem(s, item, names):
    variant = names.variant(item.get("name", "")) if names else None
    if variant:                                           # 'Arc of Oscillating'; its Vaal version has its own base
        s.q["type"] = dict(variant, option=item["type"]) if item["type"].startswith("Vaal ") else variant
    else:
        s.q["type"] = item["type"]
        s.set("misc", gem_transfigured=NO)
    if item.get("gem_level"):
        s.set("misc", gem_level={"min": item["gem_level"]})
    if item.get("quality"):
        s.set("misc", quality={"min": item["quality"]})
    alone = [(sec[0], "imbued") for sec in item["sections"][1:] if len(sec) == 1]        # 'Supported by Level 1 ...'
    s.mods(alone, rolls=False, quiet=True)
    if s.stats:
        s.set("misc", gem_imbued=YES)
    elif item.get("corrupted"):
        s.set("misc", gem_imbued=NO)


def ask_map(s, item, base, names):
    any_map = {"option": "Map", "discriminator": "map"}
    blight = {"Blighted Map": "map_blighted", "Blight-ravaged Map": "map_uberblighted"}.get(base)
    if blight:
        s.q["type"] = names and names.variant(f"{base} ({item['map_area']})") or any_map
        s.set("map", **{blight: YES})
    elif base == "Map":
        s.q["type"] = any_map
        s.set("map", map_blighted=NO, map_uberblighted=NO)
    else:
        s.q["type"] = base
    if item.get("map_tier"):
        s.set("map", map_tier={"min": item["map_tier"], "max": item["map_tier"]})
        s.used.append(f"tier {item['map_tier']}")
    if item.get("rarity") == "Unique" and not item.get("unidentified"):
        s.q["name"] = item["name"]
        return
    if item.get("reward"):
        s.set("map", map_completion_reward={"option": item["reward"]})
        s.used.append(f"reward {item['reward']}")
        void = "Players who Die in area are sent to the Void"
        if not any(l.startswith(void) for sec in item["sections"] for l in sec):
            s.unwanted = [s.stat(i) for i in s.index.find(void)]
        return
    if blight:
        return
    totals = {label: v for label, v in item.get("totals", {}).items() if v}
    drops = any(label in totals for label in MAP_MORE)    # those are what is paid for then, not the rarity
    for label, v in totals.items():
        if label in MAP_MORE:
            s.add(MAP_MORE[label], f"{label} {v}%", {"min": at_least(v, s.pct)})
        elif label in MAP_TOTALS and not (label == "Item Rarity" and drops):
            s.set("map", **{MAP_TOTALS[label]: {"min": at_least(v, s.pct)}})
            s.used.append(f"{label} {v}%")
        else:
            s.skipped.append(f"{label} {v}%")
    affixes = sum(l.startswith(("{ Prefix", "{ Suffix")) for sec in item["sections"] for l in sec)
    if affixes >= 8:
        s.add("pseudo.pseudo_number_of_affix_mods", f"{affixes} modifiers", {"min": affixes})
    s.mods([m for m in item["mods"] if m[1] in ("implicit", "enchant")])


def ask_unique(s, item, base):
    s.q["type"] = base
    if item.get("unidentified"):
        return
    s.q["name"] = re.sub(r"^Foulborn ", "", item["name"])
    s.set("misc", mutated=YES if item["name"].startswith("Foulborn ") else NO,
          vestigial=YES if item["base"].startswith("Vestigial ") else NO)
    if item.get("foil"):
        s.set("type", rarity={"option": "uniquefoil"})
    # every timeless jewel has these two lines
    mods, words = ([m for m in item[k] if m[0] != "Historic" and not m[0].startswith("Passives in radius are Conquered by ")]
                   for k in ("mods", "words"))
    s.skipped += [l for l, k in mods if k == "enchant"]
    s.mods([m for m in mods if m[1] != "enchant"], own_side(item["cls"]), rolls=False)
    s.mods(words, own_side(item["cls"]), rolls=False, quiet=True)


def ask_gear(s, item, base, use_pseudo):
    cls, rarity = item.get("cls", ""), item.get("rarity", "")
    cluster = base.endswith("Cluster Jewel")
    if item.get("limb"):
        s.set("type", category={"option": LIMBS[item["limb"]]})
    elif base:                                            # with the base known, a category can only be a wrong one
        s.q["type"] = base
    elif CATEGORY.get(cls):
        s.set("type", category={"option": CATEGORY[cls]})
    if rarity:
        magic = rarity == "Magic" and cls in ("Jewels", "Abyss Jewels") and not cluster      # The Adorned wants these
        s.set("type", rarity={"option": "magic" if magic else "nonunique"})
        if not item.get("corrupted") and not item.get("mirrored"):
            s.set("misc", mirrored=NO)
    as_base = rarity == "Normal" or item.get("unidentified")
    if item.get("ilvl") and as_base:
        s.set("misc", ilvl={"min": min(item["ilvl"], MAX_ILVL)})
    if item.get("strands") and as_base:                   # they are used up by crafting on it
        s.set("misc", memory_level={"min": at_least(item["strands"], s.pct)})
        s.used.append(f"Memory Strands {item['strands']}")
    elif item.get("strands"):
        s.skipped.append(f"Memory Strands {item['strands']}")
    if item["base"].startswith("Synthesised ") or "Synthesised " in item["name"]:
        s.set("misc", synthesised_item=YES)
    mods = [m for m in item.get("mods", []) if m[1] != "enchant" or cluster and "Jewel Socket" not in m[0]]
    s.skipped += [] if cluster else [l for l, k in item.get("mods", []) if k == "enchant"]
    tot, in_pseudo = pseudo_totals(mods) if use_pseudo and rarity else ({}, {})
    for key, total in tot.items():
        if total > 0 and PSEUDO[key] in s.index.ids:
            s.stats.append(s.stat(PSEUDO[key], {"min": at_least(total, s.pct)}))
    # a fractured line is in the totals too, but is worth more: it is asked for by itself as well
    summed = [l for l, k in mods if k != "fractured" and l in in_pseudo and PSEUDO[in_pseudo[l]] in s.index.ids]
    s.used += summed
    s.mods([m for m in mods if m[0] not in summed], own_side(cls))
    s.mods(item.get("words", []), own_side(cls), quiet=True)
    if mods and not s.used:
        raise TradeError("none of its modifiers could be compared, so there is no price")
    for inf in item.get("influences", []):
        if inf in ("Searing", "Eater"):
            s.set("misc", **{"searing_item" if inf == "Searing" else "tangled_item": YES})
        else:
            s.add(f"pseudo.pseudo_has_{inf.lower()}_influence", f"{inf} influence")


def price_note(item):
    """What a price check leaves out for this kind of item, for the player to judge; '' when nothing."""
    if item.get("rarity") == "Unique":
        return ("Unidentified: the cheapest unidentified unique on this base, whichever it is." if item.get("unidentified")
                else "Rolls aren't compared: a good roll can be worth more." if loose_rolls(item) else "")
    if item.get("cls", "").startswith("Enshrouded"):
        return "Compared by type only, not by its original unique."
    if item.get("cls") == "Maps" and (item.get("mods") or item.get("totals")):
        by = "reward" if item.get("reward") else "tier and area" if "Blight" in item["type"] else "tier and totals"
        return f"Compared by {by}, not by its modifiers."
    if item.get("area_level"):
        return "Compared by type and area level only."
    if item.get("build"):
        return "Compared by its build only, not by its level or gems."
    return ""


def loose_rolls(item):
    """True for a unique with a roll that isn't asked for: a bad and a perfect one get the same price. Only Ctrl+Alt+C
    shows which numbers are rolls."""
    if item["base"] == "Timeless Jewel":
        return False
    if not item["advanced"]:
        return any(re.search(r"\d", l) for l, _k in item["mods"])
    return any(re.search(r"\d\(-?[\d.]+(--?[\d.]+)?\)", l) and template(l) not in SAME_NUMBER for sec in item["sections"] for l in sec)


def search_item(client, query, league, n=10):
    """client.search, and once more by name alone for a unique that nobody sells with the same modifiers:
    (total listings, the cheapest n prices, whether that was needed). It changes the query to the one that answered."""
    total, prices, _id = client.search(query, league, n)
    if total or not query["query"].get("name") or not query["query"]["stats"]:
        return total, prices, False
    query["query"]["stats"] = []
    total, prices, _id = client.search(query, league, n)
    return total, prices, total > 0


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


def no_rate_note(prices, rates):
    """'' when every listing's price can be turned into chaos, else how many can't."""
    n = sum(to_chaos(p, rates) is None for p in prices)
    if not n:
        return ""
    return (f"No price in chaos: poe.ninja gave no rate for what {'it asks' if n == 1 else 'they ask'}." if n == len(prices) else
            f"{n} of the {len(prices)} cheapest aren't counted: poe.ninja gave no rate for what {'it asks' if n == 1 else 'they ask'}.")


def price_summary(values):
    """{n, min, low (average of the 5 cheapest), median, high, bait (the one listing left out, or None)} of chaos prices, or None."""
    v = sorted(x for x in values if x is not None and x >= 0)
    if not v:
        return None
    bait = None                                           # one listing far below the rest isn't counted
    if len(v) >= 4 and v[0] < 0.4 * v[1]:
        bait, v = round(v[0], 2), v[1:]
    return {"n": len(v), "min": round(v[0], 1), "low": round(sum(v[:5]) / len(v[:5]), 1),
            "median": round(v[len(v) // 2], 1), "high": round(v[-1], 1), "bait": bait}


def seller_summary(prices, rates):
    """price_summary of search's listings with one price per seller, their lowest: {..., "sellers": how many of them it counts}, or None. One of
    three far below the other two is left out as well: what remains isn't a market then."""
    best = {}
    for n, p in enumerate(prices):
        c, who = to_chaos(p, rates), p.get("seller") or n
        if c is not None and c >= 0:
            best[who] = min(c, best.get(who, c))
    v = sorted(best.values())
    s_ = price_summary(v[1:] if len(v) == 3 and v[0] < 0.4 * v[1] else v)
    return dict(s_, sellers=s_["n"]) if s_ else None


def fmt_chaos(c, divine=None):
    if c is None:
        return "?"
    if divine and c >= divine * 0.8:
        return f"{c / divine:,.1f} div"
    return f"{c:,.0f} c" if c >= 10 else f"{c:,.1f} c" if c >= 0.05 else "under 0.1 c"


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


def wait_words(secs):
    """61 -> '61 seconds', 600 -> '10 minutes'."""
    secs = max(1, int(secs + 0.999))
    return f"{secs} second{'' if secs == 1 else 's'}" if secs <= 90 else f"{(secs + 59) // 60} minutes"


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
            raise RateLimited(f"the trade site asks to wait {wait_words(wait)}")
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
                raise RateLimited(f"too many price checks: the trade site asks to wait {wait_words(self.wait_until - self.clock())}")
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
            listing = (it or {}).get("listing") or {}
            p, who = listing.get("price"), (listing.get("account") or {}).get("name")
            if p:
                out.append(dict(p, seller=who) if who else p)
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
    whole = v and float(v).is_integer()
    return dict({"id": stat_id, "disabled": False}, **({"value": {"min": int(v) if whole else v}} if v and v > 0 else {}))


def finished_query(base, cls, wanted, need, index, status="securable", ilvl=0, enchants=None):
    """Trade query for a finished rare: the base, and `need` of the wanted stats. wanted = [[mod label, ...] per
    wanted stat]; each stat is searched at the lowest roll of the lowest matching tier. Returns
    (query, stats found, stats missing). enchants: {class: {name: text}}, for a cluster jewel: the planner calls its
    base by what the small passives grant ('Enchant: Bow Damage')."""
    side = own_side(cls)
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
                    for i, v in index.match(line, "explicit", side):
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
                ids = index.find(line, "explicit", side)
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
    if (base or "").startswith("Enchant: "):
        grants = (enchants or {}).get(cls, {}).get(base[9:], "").split(" / ")
        lines = ["Added Small Passive Skills grant: " + g for g in grants]
        ids = index.find(" ".join(lines), "enchant") or index.find(" ".join(lines[::-1]), "enchant")
        fl = [_min_filter(i, None) for i in ids]
        if len(fl) == 1 and stats and stats[0]["type"] == "and":
            stats[0]["filters"] += fl
        elif fl:
            stats.append({"type": "count", "value": {"min": 1}, "filters": fl})
        else:
            missing.append(base[9:] + " enchant")
        base = cls[:-1]                                     # 'Large Cluster Jewels'
    q = {"query": {"status": {"option": status}, "stats": stats,
                   "filters": {"type_filters": {"filters": {"rarity": {"option": "nonunique"}}},
                               "misc_filters": {"filters": {"corrupted": {"option": "false"}}}}},
         "sort": {"price": "asc"}}
    if base:
        q["query"]["type"] = base.split(" (")[0]          # 'Two-Toned Boots (Armour/Evasion)'
    cat = CATEGORY.get(cls or "")
    if cat:
        q["query"]["filters"]["type_filters"]["filters"]["category"] = {"option": cat}
    if ilvl:
        q["query"]["filters"]["misc_filters"]["filters"]["ilvl"] = {"min": int(ilvl)}
    return q, found, missing


INFLUENCES = ("Shaper", "Elder", "Crusader", "Redeemer", "Hunter", "Warlord")


def base_query(base, cls, ilvl=0, influences=(), status="securable"):
    """Trade query for a base to craft on: any item of that base except uniques (a reroll takes its modifiers off), with these influences and no
    others, and nothing on it that a craft can't change (corrupted, mirrored, fractured, synthesised)."""
    no = {"option": "false"}
    misc = {"corrupted": no, "mirrored": no, "fractured_item": no, "synthesised_item": no}
    if ilvl:
        misc["ilvl"] = {"min": int(ilvl)}
    ids = {i: {"id": f"pseudo.pseudo_has_{i.lower()}_influence", "disabled": False} for i in INFLUENCES}
    stats = [{"type": kind, "filters": f} for kind, f in (("and", [ids[i] for i in INFLUENCES if i in influences]),
                                                          ("not", [ids[i] for i in INFLUENCES if i not in influences])) if f]
    q = {"query": {"status": {"option": status}, "type": base.split(" (")[0], "stats": stats,
                   "filters": {"type_filters": {"filters": {"rarity": {"option": "nonunique"}}}, "misc_filters": {"filters": misc}}},
         "sort": {"price": "asc"}}
    if CATEGORY.get(cls or ""):
        q["query"]["filters"]["type_filters"]["filters"]["category"] = {"option": CATEGORY[cls]}
    return q


# ---------------------------------------------------------------------------------------------------------------
# flips (bulk exchange)
# ---------------------------------------------------------------------------------------------------------------
STATIC_URL = TRADE_API + "/data/static"


def load_static(cache_path, **kw):
    """{"ids": {item name: exchange id}} from the site's static list (currency, fragments, Threads...)."""
    return _cached(STATIC_URL, cache_path, lambda raw: {"ids": parse_static(raw)}, **kw)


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
