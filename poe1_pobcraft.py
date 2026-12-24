"""
Build crafter (no GUI): a Path of Building build's item sets ("Leveling", "Early maps"...) and the rares in each,
with every mod matched to the Craft planner's pool (which modifier, which tier), so the planner can plan an item
like it. The build code is what the player pastes; a pobb.in or pastebin link is read on the player's click
(poe1_build.fetch_code, the request the build import already makes). Nothing else is sent anywhere.

Tiers count from the best: T1 is the best tier this base can roll, the planner's own numbering. Every roll range
comes from the game data (RePoE, poe1_tiertext.VERSION), so every number here is an estimate.
"""
import itertools
import math
import re
import xml.etree.ElementTree as ET

from poe1_build import decode
from poe1_tiertext import tier_text, VERSION as DATA_VERSION

# equipment slots in the order players read them; flasks aren't planned
SLOT_ORDER = ("Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2",
              "Belt", "Weapon 1 Swap", "Weapon 2 Swap")
SLOT_LABEL = {"Weapon 1": "Weapon", "Weapon 2": "Off hand", "Weapon 1 Swap": "Weapon swap",
              "Weapon 2 Swap": "Off hand swap", "Body Armour": "Body armour", "Ring 1": "Ring", "Ring 2": "Ring"}
INFLUENCES = ("", "Shaper", "Elder", "Crusader", "Redeemer", "Hunter", "Warlord")      # the planner's order
_INFL_LINE = {f"{n.lower()} item": i for i, n in enumerate(INFLUENCES) if n}
FLAG_TAGS = ("crafted", "fractured", "custom", "eater", "exarch", "synthesis", "mutated", "enchant", "implicit",
             "scourge", "crucible", "veiled")
_TAG = re.compile(r"\{([a-z_]+)(?::([^}]*))?\}", re.I)
_TRAIL = re.compile(r"\s*\((fractured|crafted|implicit|enchant|veiled|scourge|crucible)\)\s*$", re.I)
_RANGE = re.compile(r"\(([+-]?\d+(?:\.\d+)?)-([+-]?\d+(?:\.\d+)?)\)")
_NUM = re.compile(r"\d+(?:\.\d+)?")
_TOKEN = re.compile(r"\(([+-]?\d+(?:\.\d+)?)-([+-]?\d+(?:\.\d+)?)\)|(\d+(?:\.\d+)?)")
_LOADOUT = re.compile(r"\s*\{[^}]*\}\s*")       # "Early maps {2}": PoB's loadout tag
# which modifiers a catalyst raises, by their tags (Path of Building, Item.lua catalystTags, 3.30), and how the game
# names its quality: "Quality (Attribute Modifiers): +20%"
CATALYSTS = {"Abrasive": ("attack",), "Accelerating": ("speed",), "Dextral": ("suffix",),
             "Fertile": ("life", "mana", "resource"), "Imbued": ("caster",), "Intrinsic": ("attribute",),
             "Noxious": ("physical_damage", "chaos_damage"), "Prismatic": ("resistance",), "Sinistral": ("prefix",),
             "Tempering": ("defences", "armour", "evasion", "energy_shield"), "Turbulent": ("elemental_damage",),
             "Unstable": ("critical",)}
_CATALYST_QUALITY = {"attack": "Abrasive", "speed": "Accelerating", "suffix": "Dextral", "life": "Fertile",
                     "caster": "Imbued", "attribute": "Intrinsic", "physical": "Noxious", "resistance": "Prismatic",
                     "prefix": "Sinistral", "defence": "Tempering", "elemental": "Turbulent", "critical": "Unstable"}
_MAGNITUDE = re.compile(r"(\d+)% increased (Explicit|Prefix|Suffix) Modifier magnitudes", re.I)


# ------------------------------------------------------------------------------------------------- text helpers
def template(text):
    """A stat line with every roll range and number made '#': '+(100-114) to maximum Life' and '+87 to maximum
    Life' both give '# to maximum life'."""
    t = _RANGE.sub("#", str(text or ""))
    t = re.sub(r"\d+(?:\.\d+)?", "#", t)
    t = re.sub(r"[+]#", "#", t)
    return re.sub(r"\s+", " ", t).strip().lower()


def slots(text):
    """[(lowest, highest)] for every number in a mod text, in order ('Adds (6-9) to (13-15)' -> [(6, 9), (13, 15)])."""
    out = []
    for m in _TOKEN.finditer(str(text or "")):
        if m.group(3) is not None:
            v = float(m.group(3))
            out.append((v, v))
        else:
            a, b = float(m.group(1)), float(m.group(2))
            out.append((min(a, b), max(a, b)))
    return out


def mod_line(raw, variant=None):
    """(text with numbers, set of flags) of one PoB mod line, or (None, flags) for a line of another variant.
    PoB's tags go first ('{tags:life}{range:0.5}', '{crafted}'); a line made in PoB keeps its '(min-max)' ranges
    and the roll ({range:0-1}, 0.5 when missing)."""
    flags, rng, variants = set(), None, None
    s = raw.strip()
    while True:
        m = _TAG.match(s)
        if not m:
            break
        k, v = m.group(1).lower(), m.group(2)
        if k == "range":
            try:
                rng = float(v)
            except (TypeError, ValueError):
                rng = None
        elif k == "variant":
            variants = {x.strip() for x in (v or "").split(",") if x.strip()}
        elif k in FLAG_TAGS:
            flags.add(k)
        s = s[m.end():]
    if variants is not None and variant is not None and str(variant) not in variants:
        return None, flags
    t = _TRAIL.search(s)
    if t:
        flags.add(t.group(1).lower())
        s = s[:t.start()]
    if _RANGE.search(s):
        r = 0.5 if rng is None else max(0.0, min(1.0, rng))

        def pick(mm):
            a, b = float(mm.group(1)), float(mm.group(2))
            v = a + (b - a) * r
            return f"{v:.0f}" if "." not in mm.group(0) else f"{v:.1f}"
        s = _RANGE.sub(pick, s)
    return s.strip(), flags


# ------------------------------------------------------------------------------------------------- items
_DEFENCE = ("armour:", "evasion:", "evasion rating:", "energy shield:")


class PobItem:
    def __init__(self, slot, text):
        self.slot, self.raw = slot, text or ""
        self.rarity = self.name = self.base = ""
        self.ilvl, self.quality = None, 0
        self.implicits, self.mods, self.mod_ids = [], [], []      # mods: [(text, flags)]; ids: [(side, id)]
        self.influences = set()                                     # planner influence numbers (1 Shaper ... 6 Warlord)
        self.eldritch = self.synthesised = self.corrupted = self.mirrored = self.split = False
        self.catalyst, self.catalyst_q = "", 0
        self.defences = set()              # which of Armour, Evasion and Energy Shield it has
        self.plain = set()                 # lines made in PoB: plain rolls. An imported line's have the catalyst in them
        self.blocks = None                 # Ctrl+Alt+C copies: [(side, flags, lines with their ranges)], one per heading
        lines = [ln.strip() for ln in self.raw.replace("\r", "").split("\n") if ln.strip()]
        if lines and lines[0].lower().startswith("rarity:"):
            self.rarity = lines[0].split(":", 1)[1].strip().lower()
            lines = lines[1:]
        named = self.rarity in ("rare", "unique", "relic")
        if named and len(lines) > 1:
            self.name, self.base = lines[0], lines[1]
            rest = lines[2:]
        else:
            self.name = self.base = lines[0] if lines else ""
            rest = lines[1:]
        variant = next((ln.split(":", 1)[1].strip() for ln in rest if ln.lower().startswith("selected variant:")), None)
        n_impl, body = None, []
        for ln in rest:
            low = ln.lower()
            if n_impl is None:
                if low.startswith("implicits:"):
                    try:
                        n_impl = int(ln.split(":", 1)[1])
                    except ValueError:
                        n_impl = 0
                elif low.startswith("item level:"):
                    self.ilvl = _int(ln)
                elif low.startswith("quality:"):
                    self.quality = _int(ln) or 0
                elif low.startswith("catalystquality:"):
                    self.catalyst_q = _int(ln) or 0
                elif low.startswith("catalyst:"):
                    self.catalyst = ln.split(":", 1)[1].strip()
                elif low.startswith(_DEFENCE):
                    self.defences.add(ln.split(":")[0].replace(" Rating", ""))
                elif low in _INFL_LINE:
                    self.influences.add(_INFL_LINE[low])
                elif low in ("searing exarch item", "eater of worlds item"):
                    self.eldritch = True
                elif low == "synthesised item":
                    self.synthesised = True
                elif low.startswith(("prefix:", "suffix:")):
                    side, v = ln.split(":", 1)
                    v = _TAG.sub("", v).strip()
                    if v and v.lower() != "none":
                        self.mod_ids.append((side.strip().lower(), v))
                continue
            if low in ("corrupted", "mirrored", "split", "unidentified", "fractured item") or \
                    low.startswith(("requires", "--")):
                self.corrupted |= low == "corrupted"
                self.mirrored |= low == "mirrored"
                self.split |= low == "split"
                continue
            body.append(ln)
        n_impl = n_impl or 0
        for i, ln in enumerate(body):
            text, flags = mod_line(ln, variant)
            if not text:
                continue
            if re.match(r"(\{[^}]*\})*\{(tags|range):", ln):
                self.plain.add(text)
            if i < n_impl or "implicit" in flags or "enchant" in flags:
                self.implicits.append((text, flags))
            else:
                self.mods.append((text, flags))
        if self.base.lower().startswith("synthesised "):
            self.base, self.synthesised = self.base[12:], True
        if not self.base:
            self.base = self.name

    @property
    def label(self):
        return SLOT_LABEL.get(self.slot, self.slot)

    def raises(self, tags):
        """How many percent this item raises the numbers of a modifier with these tags (its side is one of them):
        catalyst quality on the modifiers it is for, plus the base's "100% increased Explicit Modifier magnitudes"
        (the two add up)."""
        up = self.catalyst_q if set(CATALYSTS.get(self.catalyst, ())) & set(tags) else 0
        for impl, _f in self.implicits:
            m = _MAGNITUDE.match(impl)
            if m and (m.group(2).lower() == "explicit" or m.group(2).lower() in tags):
                up += float(m.group(1))
        return float(up)

    @property
    def crafted(self):
        """Bench-crafted lines: [(text, flags)]. They aren't rolled, so the planner leaves them out."""
        return [(t, f) for t, f in self.mods if "crafted" in f]


_GAME_RANGE = re.compile(r"(\d)\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\)")
_GAME_ROLL = re.compile(r"(\d+(?:\.\d+)?)(?:\((-?\d+(?:\.\d+)?)-(-?\d+(?:\.\d+)?)\))?")
_GAME_PROP = re.compile(r"^[A-Za-z][A-Za-z '\-]*:(\s|$)")
_GAME_QUALITY = re.compile(r"^Quality \(([a-z]+)[^)]*Modifiers\): \+?(\d+)%", re.I)
_GAME_HEADING = re.compile(r"^\{\s*(.*?)\b(Prefix|Suffix|Implicit|Unique) Modifier\b", re.I)
_GAME_FIXED = re.compile(r"\s*\u2014 Unscalable Value$", re.I)
_GAME_HEAD = ("searing exarch item", "eater of worlds item", "synthesised item") + tuple(_INFL_LINE)


def game_item(text, slot=""):
    """A PobItem from an item copied in the game, read the same way as a build's item so its mods get the same tiers.
    Ctrl+C has the tooltip's numbers and marks lines "(fractured)", "(crafted)", "(implicit)". Ctrl+Alt+C has a
    { heading } above each modifier, which alone says what the modifier is, and under it the plain roll with its range:
    "{ Fractured Suffix Modifier ... \u2014 20% Increased }" and "+53(51-55) to Dexterity" where the tooltip says +63
    (seen in the game 2026-12-22, 3.30.0f)."""
    lines = [ln.strip() for ln in str(text or "").replace("\r", "").split("\n")]
    lines = [ln for ln in lines if ln and not ln.lower().startswith("item class:")]
    rarity = ""
    if lines and lines[0].lower().startswith("rarity:"):
        rarity = lines.pop(0).split(":", 1)[1].strip()
    names = []
    while lines and not lines[0].startswith("--"):
        names.append(lines.pop(0))
    head, body = [], []
    blocks = [] if any(_GAME_HEADING.match(ln) for ln in lines) else None
    tags = None                                     # under a heading: the PoB tags of its lines
    depth = 0                                       # in the game's own explanation of a mod: "(...)", over some lines
    for ln in lines:
        low = ln.lower()
        if ln.startswith("--"):
            tags, depth = None, 0
            continue
        if depth or ln.startswith("("):
            depth = max(0, depth + ln.count("(") - ln.count(")"))
            continue
        if ln.startswith("{") and ln.endswith("}"):
            h = _GAME_HEADING.match(ln)
            if h:
                kind, side = h.group(1).lower(), h.group(2).lower()
                flags = {f for f in ("crafted", "fractured") if f in kind} | ({side} & {"implicit"})
                tags = "".join("{%s}" % f for f in sorted(flags))
                blocks.append((side, flags, []))
            continue
        ln = _GAME_FIXED.sub("", ln)
        cat = _GAME_QUALITY.match(ln)
        if cat:
            if blocks is None:
                head += ["Catalyst: " + _CATALYST_QUALITY.get(cat.group(1).lower(), ""), "CatalystQuality: " + cat.group(2)]
        elif low.startswith(("item level:", "quality:") + _DEFENCE):
            head.append(ln.replace("(augmented)", "").strip())
        elif low in _GAME_HEAD:
            head.append(ln)
        elif low in ("corrupted", "mirrored", "split", "unidentified"):
            body.append(ln)
        elif tags is not None:
            body.append(tags + _GAME_RANGE.sub(r"\1", ln))
            blocks[-1][2].append(ln)
        elif not _GAME_PROP.match(ln) and (blocks is None or _TRAIL.search(ln)):
            body.append(ln)
    it = PobItem(slot, "\n".join([f"Rarity: {rarity.upper()}"] + names[:2] + head + ["Implicits: 0"] + body))
    it.blocks = blocks
    return it


def _int(line):
    m = _NUM.search(line)
    return int(float(m.group(0))) if m else None


class Stage:
    def __init__(self, title, items):
        self.title, self.items = title, items


class PobBuild:
    """The build's class, level and stages (one per item set), each with its equipped items in slot order and its
    jewels (abyss sockets of those items, then the passive tree's sockets)."""

    def __init__(self, code):
        root = ET.fromstring(decode(code))
        b = root.find("Build")
        self.level = int(float((b.get("level") if b is not None else 0) or 0))
        self.cls = ""
        if b is not None:
            asc = b.get("ascendClassName") or ""
            self.cls = asc if asc and asc not in ("None", "nil") else (b.get("className") or "")
        items = root.find("Items")
        texts = {}
        self.stages, self.active = [], 0
        if items is None:
            return
        for it in items.findall("Item"):
            texts[it.get("id")] = it.text or ""
        jewels = self._jewels(root, texts)
        sets = items.findall("ItemSet") or [items]
        active = items.get("activeItemSet")
        for n, s in enumerate(sets, 1):
            title = _LOADOUT.sub(" ", s.get("title") or "").strip()
            title = title or ("Default" if len(sets) == 1 else f"Set {s.get('id') or n}")
            slots_ = {sl.get("name"): sl.get("itemId") for sl in s.findall("Slot")}
            got = []
            for name in SLOT_ORDER:
                iid = slots_.get(name)
                if iid and iid != "0" and iid in texts:
                    got.append(PobItem(name, texts[iid]))
            for name, iid in slots_.items():                     # abyss jewels in the gear's abyssal sockets
                if "Abyssal Socket" in (name or "") and iid and iid != "0" and iid in texts:
                    got.append(PobItem(name, texts[iid]))
            got += [PobItem("Jewel", t) for t in (jewels[title] if title in jewels else jewels.get("", []))]
            if got:
                if s.get("id") == active:
                    self.active = len(self.stages)
                self.stages.append(Stage(title, got))

    @staticmethod
    def _jewels(root, texts):
        """{tree title: [jewel item texts]}: jewels sit in the passive tree, so a stage gets the jewels of the tree
        with the same title (none if that tree has none), else those of the active tree ('')."""
        out = {}
        tree = root.find("Tree")
        if tree is None:
            return out
        act = tree.get("activeSpec")
        for i, sp in enumerate(tree.findall("Spec"), 1):
            js = [texts[so.get("itemId")] for so in sp.iter("Socket")
                  if so.get("itemId") and so.get("itemId") != "0" and so.get("itemId") in texts]
            title = _LOADOUT.sub(" ", sp.get("title") or "").strip()
            if title:
                out.setdefault(title, js)
            if str(i) == str(act or 1):
                out[""] = js
        return out

    def add(self, other, title=""):
        """Add another build's stages after these (some guides export one stage per code). A one-stage build takes
        the title; several keep theirs after it ("Bossing \u00b7 Set 2"). A title already used gets a number.
        Returns the added titles."""
        names = {st.title for st in self.stages}
        added = []
        for st in other.stages:
            t = (title if len(other.stages) == 1 else f"{title} \u00b7 {st.title}" if title else st.title).strip()
            t = t or f"Stage {len(self.stages) + 1}"
            base, n = t, 2
            while t in names:
                t, n = f"{base} ({n})", n + 1
            names.add(t)
            self.stages.append(Stage(t, st.items))
            added.append(t)
        return added

    def stage(self, title):
        return next((s for s in self.stages if s.title == title), self.stages[self.active] if self.stages else None)


# ------------------------------------------------------------------------------------------------- bases
def base_index(pools):
    """{base name: (class index, base type index)} from the planner's pools (horti_data())."""
    out = {}
    for ci, e in pools["c"].items():
        for vi, v in enumerate(e["v"]):
            for b in v[1]:
                out.setdefault(b, (int(ci), vi))
    return out


def find_base(item, index):
    """(class index, base type index, base name) of a build item, or None (a unique, a flask or an unknown base).
    A magic item's name holds its base between the affixes ('Virile Coral Ring of the Whelpling')."""
    names = {}
    for b in index:
        names.setdefault(b.split(" (")[0], []).append(b)
    base = next((c for c in (item.base, item.name) if c in index or c in names), None) or \
        max((b for b in names if f" {b} " in f" {item.name} "), key=len, default=None)
    if base and base not in index:         # 'Two-Toned Boots (Armour/Evasion)': three bases with one name in the game
        base = max(names[base], key=lambda b: (len(item.defences & set(b.split(" (")[1][:-1].split("/"))), "Armour/Energy" in b))
    return index[base] + (base,) if base else None


# ------------------------------------------------------------------------------------------------- mods -> tiers
class Fam:
    """One modifier of the pool on one base type: its tiers best first, each (mod id, item level, weight,
    [(template, [(lowest, highest) of each number])]). Tiers this base can't roll are left out, so T1 is this
    base's best tier, as in the planner. A tier with no text in the data keeps its place (no parts)."""

    def __init__(self, entry, texts, vi):
        g, side, infl, _tg, tiers, _nm, _names, *x = entry
        self.group, self.side, self.infl = g, ("prefix" if side == "P" else "suffix"), infl
        self.key = f"{g}|{side}|{infl}"
        self.excl = x[0] if x and x[0] else g                 # mods of one group exclude each other
        texts = list(texts or ())
        texts += [["", ""]] * (len(tiers) - len(texts))
        self._texts = [tuple(t) for t in texts]
        self.tiers = []
        for (lvl, ws), (mid, text) in zip(tiers, texts):
            w = ws[vi] if vi < len(ws) else 0
            if w <= 0:
                continue
            parts = [(template(p), tuple(slots(p))) for p in (text or "").split(" / ") if p.strip()]
            self.tiers.append((mid, lvl, w, parts))
        known = [t[3] for t in self.tiers if t[3]]
        self.temps = frozenset(tp for tp, _sl in known[0]) if known else frozenset()

    def ranges(self, temp, tier):
        """[(lowest, highest)] of each number of one of its lines at a tier (T1 = 1); [] when the data has no text."""
        if not 0 < tier <= len(self.tiers):
            return []
        return list(next((sl for t, sl in self.tiers[tier - 1][3] if t == temp), ()))

    def span(self, temp):
        """[(lowest, highest)] of each number of one of its lines over every tier."""
        return _span([self.ranges(temp, i) for i in range(1, len(self.tiers) + 1)])

    def tier_of(self, temp, vals):
        """(tier number, above the best tier's highest roll) for the numbers of one of its lines: see _tier_of."""
        return _tier_of([self.ranges(temp, i) for i in range(1, len(self.tiers) + 1)],
                        list(vals) if isinstance(vals, (list, tuple)) else [vals])

    def level(self, tier):
        return self.tiers[tier - 1][1] if 0 < tier <= len(self.tiers) else 0

    def text(self, tier):
        """The game text of a tier, ranges included ('' when the data has none)."""
        if not 0 < tier <= len(self.tiers):
            return ""
        mid = self.tiers[tier - 1][0]
        return next((t for i, t in self._texts if i == mid and mid), "")


def _span(rows):
    """[(lowest, highest)] of each number over the tiers' ranges."""
    rs = [r for r in rows if r]
    if not rs:
        return []
    return [(min(r[j][0] for r in rs), max(r[j][1] for r in rs)) for j in range(min(len(r) for r in rs))]


def _tier_of(rows, vals):
    """(tier number, above the best tier's highest roll) for a line's numbers and its ranges tier by tier. Each number
    gives the best tier whose lowest roll it reaches, and the line takes the worst of them: 'Adds 4 to 40' is the tier
    that starts at 40 or less, though 4 would fit the best tier."""
    tier = 1
    for j, v in enumerate(vals):
        tier = max(tier, next((i for i, rs in enumerate(rows, 1) if j < len(rs) and v >= rs[j][0] - 1e-6), len(rows)))
    top = rows[0] if rows else []
    return tier, tier == 1 and any(j < len(top) and v > top[j][1] + 1e-6 for j, v in enumerate(vals))


class Match:
    def __init__(self, fam, tier, lines, above=False, flags=(), shared=(), below=False, guess=False):
        self.fam, self.tier, self.lines, self.above = fam, tier, lines, above
        self.below = below                 # a number under this mod's lowest roll: maybe another mod (essence...)
        self.guess = guess                 # a summed line that another split of tiers fits about as well
        self.flags = set(flags)
        self.shared = set(shared)          # lines that add this mod and another one together (the game sums them)

    @property
    def side(self):
        return self.fam.side

    @property
    def key(self):
        return self.fam.key


def raised_roll(v, up, places=0, down=True):
    """A roll as the tooltip shows it on an item that raises its modifier by up percent: rounded down to the steps the
    modifier rolls in (53 raised by 20% shows 63, seen in the game 2026-12-22). down=False: rounded to the nearest."""
    if not up:
        return v
    v = v * (1 + up / 100)
    return math.floor(v * 10 ** places + 1e-6) / 10 ** places if down else round(v, places)


def _places(num):
    """How many decimals a number is written with: '57.7' -> 1."""
    return len(str(num).partition(".")[2])


class _Shown:
    """What an item's lines can show: each modifier's roll ranges, raised by what the item raises that modifier by. It
    is worked out per modifier because one line can add up a raised and a plain one (a catalyst for suffixes)."""

    def __init__(self, item):
        self.item, self._up, self._by_tier = item, {}, {}

    def up(self, fam, text):
        if text in self.item.plain:
            return 0.0
        if fam not in self._up:
            self._up[fam] = self.item.raises(fam.tags)
        return self._up[fam]

    def by_tier(self, fam, temp, text):
        """[[(lowest, highest) of each number] of each tier] of this modifier on the line `text`. A number that is
        the modifier's wording and no roll stays as it is ("per 15 Dexterity", "Defend with 200% of Armour")."""
        k = (fam, temp, text)
        if k not in self._by_tier:
            plain = [fam.ranges(temp, i) for i in range(1, len(fam.tiers) + 1)]
            up = self.up(fam, text)
            if up:
                nums = _NUM.findall(text)
                rows = [[] for _t in plain]
                for j in range(max(map(len, plain), default=0)):
                    x = float(nums[j]) if j < len(nums) else 0.0
                    # decimals: a roll shown finer than its range counts in those steps (leech, 0.01%); life per second
                    # is stored per minute and shown rounded
                    seen = _places(nums[j]) if j < len(nums) else 0
                    own = max((_places(f"{v:g}") for rs in plain if j < len(rs) for v in rs[j]), default=0)
                    more = [tuple(raised_roll(v, up, max(seen, own), not own or seen > own) for v in rs[j])
                            if j < len(rs) else None for rs in plain]
                    if not any(r and r[0] <= x <= r[1] for r in more) and any(j < len(rs) and rs[j] == (x, x) for rs in plain):
                        more = [rs[j] if j < len(rs) else None for rs in plain]
                    for row, r in zip(rows, more):
                        if r:
                            row.append(r)
                plain = rows
            self._by_tier[k] = plain
        return self._by_tier[k]

    def ranges(self, fam, temp, tier, text):
        rows = self.by_tier(fam, temp, text)
        return rows[tier - 1] if 0 < tier <= len(rows) else []

    def span(self, fam, temp, text):
        """[(lowest, highest)] of each number over every tier."""
        return _span(self.by_tier(fam, temp, text))


def families(pools, ci, vi, influences=()):
    """[Fam] of one base type's pool: normal mods and the mods of the item's influences."""
    texts = tier_text().get(str(ci), {})
    out = []
    for entry in pools["c"][str(ci)]["m"]:
        if entry[2] and entry[2] not in influences:
            continue
        key = f"{entry[0]}|{entry[1]}|{entry[2]}"
        f = Fam(entry, texts.get(key), vi)
        f.tags = {pools["tags"][i] for i in entry[3]} | {f.side}
        if f.tiers and f.temps:
            out.append(f)
    return out


def match_item(item, fams, caps=(3, 3), crafted=False):
    """(matches, leftover lines) for one item's rolled mods, or for its bench crafts (crafted=True). caps: how many
    prefixes and suffixes its base takes. Mod ids PoB saved for an item made in its crafting window win; else the
    smallest set of modifiers that explains every line with values they can roll (so '120% increased Armour' + '+60
    to maximum Life' can be one hybrid and one single mod, or two single mods, whichever the numbers allow)."""
    if item.blocks is not None:
        return _match_headings(item, fams, crafted)
    shown = _Shown(item)
    lines = [(template(text), tuple(float(x) for x in _NUM.findall(text)), text, flags)
             for text, flags in item.mods if ("crafted" in flags) == crafted]
    if item.mod_ids and not crafted:
        by_id = {}
        for f in fams:
            for i, t in enumerate(f.tiers):
                by_id[t[0]] = (f, i + 1)
        got = [by_id[mid] for _s, mid in item.mod_ids if mid in by_id]
        if got and len(got) == len(item.mod_ids):
            out, used = [], set()
            for f, tier in got:
                ls = [ln for ln in lines if ln[0] in f.temps]
                used |= {ln[2] for ln in ls}
                out.append(Match(f, tier, [ln[2] for ln in ls], False,
                                 set().union(*[ln[3] for ln in ls]) if ls else ()))
            return out, [ln[2] for ln in lines if ln[2] not in used]
    temps = {}
    for t, v, text, flags in lines:
        temps.setdefault(t, []).append((v, text, flags))
    cands = sorted((f for f in fams if f.temps <= set(temps)), key=lambda f: f.key)
    best, limit, n = None, min(len(cands), sum(caps)), 0
    while n < limit:
        n += 1
        for combo in itertools.combinations(cands, n):
            got = _assign(combo, temps, caps, shown)
            if got is None:
                continue
            score = (got[0], got[3], n, got[2])      # explain every line, within the rolls, with the fewest mods
            if best is None or score < best[0]:
                best = (score, combo, got[1])
        if best and best[0][0] == 0:
            if best[0][1] == 0:
                break
            # every line explained but some over the top: a set with one more mod per such line may fit them
            limit = min(limit, best[0][2] + best[0][1])
    out, used = [], set()
    if best:
        combo, assign = best[1], best[2]
        tiers = _tiers(combo, assign, shown)
        for f in combo:
            mine = assign[f]                       # template -> (numbers, text, flags, shared with)
            order = sorted(f.temps, key=lambda t: (item_index(item, mine[t][1]), t))
            ls = [mine[t][1] for t in order]
            used |= set(ls)
            fl = set().union(*[mine[t][2] for t in order])
            tier, above, below, guess = tiers[f]
            out.append(Match(f, tier, ls, above, fl, {mine[t][1] for t in order if mine[t][3]}, below, guess))
    out.sort(key=lambda mt: (mt.side != "prefix", min(item_index(item, ln) for ln in mt.lines) if mt.lines else 99))
    return out, [ln[2] for ln in lines if ln[2] not in used]


def _match_headings(item, fams, crafted):
    """match_item for a Ctrl+Alt+C copy: each heading is one modifier with its side, its own lines and plain rolls, and
    the range behind a roll names its tier. Nothing is added up or raised there."""
    out, left = [], []
    for side, flags, raw in item.blocks:
        if side not in ("prefix", "suffix") or ("crafted" in flags) != crafted:
            continue
        mine, printed = {}, {}
        for ln in raw:
            text = _GAME_RANGE.sub(r"\1", ln)
            t = template(text)
            mine[t] = (tuple(float(x) for x in _NUM.findall(text)), text, flags, [])
            printed[t] = [tuple(sorted((float(m.group(2) or m.group(1)), float(m.group(3) or m.group(1)))))
                          for m in _GAME_ROLL.finditer(ln)]
        best = None
        for f in sorted((f for f in fams if f.side == side and f.temps == set(mine)), key=lambda f: f.key):
            tier, above, below, _guess = _tiers((f,), {f: mine})[f]
            same = next((i for i in range(1, len(f.tiers) + 1) if all(f.ranges(t, i) == printed[t] for t in mine)), 0)
            score = (not same, above or below)
            if best is None or score < best[0]:
                best = (score, Match(f, same or tier, [mine[t][1] for t in mine], above and not same, flags,
                                     below=below and not same))
        if best:
            out.append(best[1])
        else:
            left += [_GAME_RANGE.sub(r"\1", ln) for ln in raw]
    out.sort(key=lambda mt: (mt.side != "prefix", min(item_index(item, ln) for ln in mt.lines) if mt.lines else 99))
    return out, left


def _ways(rs, x):
    """How many ways whole-number rolls in the ranges rs add up to x."""
    if len(rs) == 1:
        return 1 if rs[0][0] <= x <= rs[0][1] else 0
    if len(rs) == 2:
        (a1, b1), (a2, b2) = rs
        return max(0, min(b1, x - a2) - max(a1, x - b2) + 1)
    a, b = rs[0]
    return sum(_ways(rs[1:], x - v) for v in range(a, b + 1))


def _line_odds(rs, x, ups=()):
    """The chance that mods rolling one number each in the ranges rs add up to exactly x: the ways their rolls add up
    to x over all their rolls (decimal ranges count in steps of 0.01). 0 outside the summed range. ups: how many
    percent the item raises each mod by."""
    if any(ups):
        if all(float(v).is_integer() for r in rs for v in r):
            sums, total = {0.0: 1}, 1
            for (a, b), up in zip(rs, ups):
                rolls = [raised_roll(v, up) for v in range(int(a), int(b) + 1)]
                total *= len(rolls)
                nxt = {}
                for s_, n in sums.items():
                    for v in rolls:
                        nxt[s_ + v] = nxt.get(s_ + v, 0) + n
                sums = nxt
            return sums.get(x, 0) / total
        rs = [tuple(raised_roll(v, up, 2) for v in r) for r, up in zip(rs, ups)]
    if not rs or x < sum(r[0] for r in rs) - 1e-6 or x > sum(r[1] for r in rs) + 1e-6:
        return 0.0
    whole = all(float(v).is_integer() for r in rs for v in r) and float(x).is_integer()
    k = 1 if whole else 100
    R = [(round(a * k), round(b * k)) for a, b in rs]
    total = 1
    for a, b in R:
        total *= b - a + 1
    return _ways(R, round(x * k)) / total


def _tiers(combo, assign, shown=None):
    """{fam: (tier, above its best tier's top, under its lowest roll, a guess)}. A mod whose lines are its own takes
    the worst tier any of its numbers points at. Mods that add into one line (the game shows them summed) are worked
    out together: every mix of their tiers is tried, and the one whose ranges add up to each line's numbers, with its
    own lines too, and is the most likely by spawn weight and roll wins; when no mix fits, the closest one. When the
    winner has less than 60% of the chance of every mix that fits, the tiers are a guess. shown: what the item's
    lines can show (_Shown); None: the plain rolls."""
    shown = shown or _Shown(PobItem("", ""))
    group = {f: {f} for f in combo}
    for f in combo:
        for _v, _x, _fl, others in assign[f].values():
            for g in others:
                joined = group[f] | group[g]
                for h in joined:
                    group[h] = joined
    out = {}
    for f in combo:
        if f in out:
            continue
        fams = sorted(group[f], key=lambda x: x.key)
        if len(fams) == 1:
            got = [_tier_of(shown.by_tier(f, t, x), v) for t, (v, x, _fl, _o) in sorted(assign[f].items())]
            tier = max((t for t, _a in got), default=len(f.tiers))
            low = any(any(j < len(sp) and x < sp[j][0] - 1e-6 for j, x in enumerate(v))
                      for t, (v, text, _fl, _o) in assign[f].items() for sp in [shown.span(f, t, text)])
            out[f] = (tier, tier == 1 and any(a for _t, a in got), low, False)
            continue
        lines = {}
        for g in fams:
            for t, (v, text, _fl, _o) in assign[g].items():
                lines.setdefault(t, (v, text, []))[2].append(g)
        best, fits = None, 0.0
        for pick in itertools.product(*[range(1, len(g.tiers) + 1) for g in fams]):
            tier = dict(zip(fams, pick))
            off, odds = 0.0, 1.0
            for g in fams:
                odds *= g.tiers[tier[g] - 1][2]          # spawn weight of each mod's tier
            for t, (v, text, on) in lines.items():
                rs = [shown.ranges(g, t, tier[g], text) for g in on]
                own, ups = [g.ranges(t, tier[g]) for g in on], [shown.up(g, text) for g in on]
                for j, x in enumerate(v):
                    rj = [r[j] for r in rs if j < len(r)]
                    lo, hi = sum(a for a, _b in rj), sum(b for _a, b in rj)
                    off += max(lo - x, x - hi, 0.0) / max(1.0, abs(x))
                    odds *= _line_odds([r[j] for r in own if j < len(r)], x,
                                       [u for r, u in zip(own, ups) if j < len(r)]) if rj else 0.0
            score = (round(off, 9), -odds)
            if not score[0]:
                fits += odds
            if best is None or score < best[0]:
                best = (score, tier)
        tier = best[1]
        guess = not best[0][0] and fits > 0 and -best[0][1] / fits < 0.6
        for g in fams:
            over = under = False
            for t, (v, text, on) in lines.items():
                if g not in on:
                    continue
                rs = [shown.ranges(h, t, tier[h], text) for h in on]
                sp = [shown.span(h, t, text) for h in on]
                for j, x in enumerate(v):
                    over |= x > sum(r[j][1] for r in rs if j < len(r)) + 1e-6
                    under |= x < sum(r[j][0] for r in sp if j < len(r)) - 1e-6
            out[g] = (tier[g], tier[g] == 1 and over, under, guess)
    return out


def _assign(combo, temps, caps, shown):
    """None if these modifiers can't all be on one item (each group once, no more prefixes and suffixes than caps,
    every number within what they can show), else (lines left unexplained, {fam: {template: (numbers, text, flags,
    [other fams adding to the same line])}}, lines under the lowest roll, lines over the highest roll). Several
    lines with one pattern go one modifier each, biggest numbers to the one that rolls highest; one line with
    several modifiers is their sum. A little over the top is allowed (a corruption, older numbers) but a set that
    needs none of it wins; a number under the lowest tier counts as that modifier's lowest tier."""
    if any(sum(1 for f in combo if f.side == side) > cap for side, cap in zip(("prefix", "suffix"), caps)):
        return None
    if len({f.excl for f in combo}) < len(combo):
        return None
    miss, below, above, out = 0, 0, 0, {f: {} for f in combo}
    for t, vals in temps.items():
        on = [f for f in combo if t in f.temps]
        if not on:
            miss += len(vals)
            continue
        if len(vals) == 1:
            v, text, fl = vals[0]
            sps = [shown.span(f, t, text) for f in on]
            lo = [sum(sp[j][0] for sp in sps if j < len(sp)) for j in range(len(v))]
            hi = [sum(sp[j][1] for sp in sps if j < len(sp)) for j in range(len(v))]
            if any(x > h * 1.25 + 1e-6 for x, h in zip(v, hi)):
                return None
            below += any(x < a - 1e-6 for x, a in zip(v, lo))
            above += any(x > h + 1e-6 for x, h in zip(v, hi))
            for f in on:
                out[f][t] = (v, text, fl, [g for g in on if g is not f])
            continue
        if len(on) > len(vals):
            return None
        fs = sorted(on, key=lambda f: (-sum(h for _a, h in shown.span(f, t, vals[0][1])), f.key))
        vs = sorted(vals, key=lambda x: -sum(x[0]))
        for f, (v, text, fl) in zip(fs, vs):
            sp = shown.span(f, t, text)
            if any(x > h * 1.25 + 1e-6 for x, (_a, h) in zip(v, sp)):
                return None
            below += any(x < a - 1e-6 for x, (a, _h) in zip(v, sp))
            above += any(x > h + 1e-6 for x, (_a, h) in zip(v, sp))
            out[f][t] = (v, text, fl, [])
        miss += len(vals) - len(on)
    return miss, out, below, above


def _finds(rx, text):
    """A planner term found in a line, as the planner tries it: the text, or its ranges as their low or high value."""
    if rx.search(text):
        return True
    return any(rx.search(_RANGE.sub(lambda m, k=k: m.group(k), text)) for k in (1, 2))


def value_floor(fams, k, rx):
    """{name: accepted tier numbers} for a floor of Tk on a term that finds several mods ({name: Fam}). Tk means the
    lowest roll of tier k of the mod that rolls highest on the line the term finds (body armour "maximum life" T1 =
    flat life's 175), and a tier of another mod meets it when its own line starts at least that high (the
    armour/life hybrid's 34-38 never does). A mod the term finds on another kind of line (another unit) keeps the
    tier numbers T1 to Tk."""
    out = {name: set(range(1, k + 1)) for name in fams}
    lines = {}
    for name, f in fams.items():
        t1 = next((parts for _m, _l, _w, parts in f.tiers if parts), None)
        text = next((f.text(i) for i in range(1, len(f.tiers) + 1) if f.text(i)), "")
        j = next((j for j, part in enumerate(text.split(" / ")) if _finds(rx, part)), None)
        if t1 and j is not None and j < len(t1):
            lines[name] = t1[j][0]
    if not lines:
        return out

    def low(f, temp, tier):
        rs = f.ranges(temp, tier)
        return sum(a for a, _b in rs) if rs else None

    ref = max(lines, key=lambda n: sum(b for _a, b in fams[n].span(lines[n])))
    temp, fr = lines[ref], fams[ref]
    floor = low(fr, temp, max(1, min(k, len(fr.tiers))))
    if floor is None:
        return out
    for name, f in fams.items():
        if lines.get(name) == temp:
            out[name] = {i for i in range(1, len(f.tiers) + 1)
                         if low(f, temp, i) is not None and low(f, temp, i) >= floor - 1e-6}
    return out


def item_index(item, text):
    return next((i for i, (t, _f) in enumerate(item.mods) if t == text), 99)


def auto_ilvl(matches, floors, base_level=1):
    """(item level, the match that needs it): the lowest item level that can roll every floor tier, never below the
    level the base drops at. why None = the base decides. floors: {fam key: tier floor}; missing = the build's tier."""
    best, why = max(1, base_level or 1), None
    for mt in matches:
        lvl = mt.fam.level(floors.get(mt.key, mt.tier))
        if lvl > best:
            best, why = lvl, mt
    return best, why


def tier_label(mt):
    """'T4', 'T4?' for a best guess (a summed line another split fits about as well), 'T1 (above)' when a number is
    over the best tier's top, 'T13 (under)' when under every tier."""
    return f"T{mt.tier}" + ("?" if getattr(mt, "guess", False) else "") + \
        (" (above)" if mt.above else " (under)" if mt.below else "")


def floor_label(k):
    return "T1 only" if k == 1 else f"T{k} or better"


def short_name(fam):
    """A mod's name without numbers, from its best tier: '+(175-189) to maximum Life' -> 'maximum Life'."""
    t = _RANGE.sub(" ", fam.text(1) or fam.group)
    t = re.sub(r"\+|-?\d[\d.]*%?|%", " ", t).strip()
    t = re.sub(r"^(?:(?:to|increased|reduced|adds)\s+)+", "", t, flags=re.I)
    return re.sub(r"\s+", " ", t).strip(" :,./") or fam.group


# ------------------------------------------------------------------------- the item box (what the game would show)
VIEWS = (("low", "Lowest rolls"), ("best", "Best rolls"), ("range", "Ranges"), ("build", "The build's item"))
_DEF = {"AR": "Armour", "EV": "Evasion Rating", "ES": "Energy Shield", "Ward": "Ward"}
_FLAT_DEF = {"AR": re.compile(r"^\+?(\d+(?:\.\d+)?) to Armour$", re.I),
             "EV": re.compile(r"^\+?(\d+(?:\.\d+)?) to Evasion Rating$", re.I),
             "ES": re.compile(r"^\+?(\d+(?:\.\d+)?) to maximum Energy Shield$", re.I),
             "Ward": re.compile(r"^\+?(\d+(?:\.\d+)?) to Ward$", re.I)}
_INC_DEF = re.compile(r"^(\d+(?:\.\d+)?)% increased (.+)$", re.I)
_DEF_WORD = {"armour": "AR", "evasion": "EV", "evasion rating": "EV", "energy shield": "ES", "ward": "Ward"}


def _g(v):
    return f"{v:g}"


def _fill(text, pick):
    """Mod text with each '(lo-hi)' replaced by pick(index, lo, hi)."""
    n = itertools.count()
    return _RANGE.sub(lambda m: pick(next(n), float(m.group(1)), float(m.group(2))), text)


def text_lines(wt, bt, view):
    """Game lines from a worst and a best tier text with '(lo-hi)' ranges: 'low' = the worst tier's lowest roll,
    'best' = the best tier's highest roll, 'range' = from one to the other."""
    if view == "best":
        text = _fill(bt, lambda i, lo, hi: _g(hi))
    elif view == "range":
        his = [float(m.group(2)) for m in _RANGE.finditer(bt)]
        text = _fill(wt, lambda i, lo, hi: f"({_g(lo)}-{_g(his[i] if i < len(his) else hi)})"
                     if (his[i] if i < len(his) else hi) != lo else _g(lo))
    else:
        text = _fill(wt, lambda i, lo, hi: _g(lo))
    return [p.strip() for p in text.split(" / ") if p.strip()]


def tier_lines(fam, floor, ilvl, view):
    """One mod's lines for a floor ('T<floor> or better'; None = any tier) on an item of this level."""
    k = len(fam.tiers) if not floor else max(1, min(int(floor), len(fam.tiers)))
    ok = [i for i in range(k) if fam.tiers[i][1] <= ilvl and fam.tiers[i][3]]
    worst, best = (ok[-1], ok[0]) if ok else (k - 1, k - 1)
    wt, bt = fam.text(worst + 1), fam.text(best + 1)
    return text_lines(wt, bt or wt, view) if wt else []


def base_defences(short):
    """{"AR"/"EV"/"ES"/"Ward": (lowest, highest)} from a base's short stats ('EV 353-388 \u00b7 ES 103-113')."""
    out = {}
    for m in re.finditer(r"\b(AR|EV|ES|Ward) (\d+)(?:-(\d+))?", short or ""):
        lo = float(m.group(2))
        out[m.group(1)] = (lo, float(m.group(3)) if m.group(3) else lo)
    return out


def defences(base_def, lines, quality=20):
    """{"AR"/"EV"/"ES"/"Ward": (lowest, highest, changed by a mod)}: (base + flat) x (1 + (increased + quality)%),
    rounded, for the defences the base has (they're local to the item)."""
    flat = {k: 0.0 for k in base_def}
    inc = {k: 0.0 for k in base_def}
    for line in lines:
        line = line.strip()
        for k, rx in _FLAT_DEF.items():
            m = rx.match(line)
            if m and k in flat:
                flat[k] += float(m.group(1))
        m = _INC_DEF.match(line)
        if m:
            words = [w.strip().lower() for w in re.split(r", | and ", m.group(2))]
            keys = [_DEF_WORD.get(w) for w in words]
            if words and all(keys):
                for k in keys:
                    if k in inc:
                        inc[k] += float(m.group(1))
    out = {}
    for k, (lo, hi) in base_def.items():
        mult = 1 + (inc[k] + (quality or 0)) / 100
        out[k] = (int((lo + flat[k]) * mult + 0.5), int((hi + flat[k]) * mult + 0.5), bool(flat[k] or inc[k]))
    return out


def defence_lines(base_def, mod_lines, quality=20):
    """['Armour: 1200-1350'] for the box: every number is an estimate at this quality."""
    out = []
    for k, (lo, hi, _ch) in defences(base_def, mod_lines, quality).items():
        out.append(f"{_DEF[k]}: {lo}" + (f"-{hi}" if hi != lo else ""))
    return out


# ------------------------------------------------------------------------------------------------- warnings
def warnings(item, matches, leftovers, base_implicits=None, caps=(3, 3)):
    """Plain warnings for one build item: what crafting can't promise, and mod sets no rare can hold. caps: how many
    prefixes and suffixes its base takes."""
    out = []
    if item.corrupted:
        own = {template(t) for t in base_implicits or []}
        odd = [t for t, f in item.implicits if "enchant" not in f and own and template(t) not in own]
        out.append("It's corrupted" + (": its implicit comes from the corruption and can't be planned." if odd
                                       else ". Crafting stops at corruption: plan the item before it."))
    if item.mirrored:
        out.append("It's a mirrored copy: it can't be changed in the game.")
    if item.synthesised:
        out.append("Its implicits come from Synthesis: the planner leaves them out.")
    if item.eldritch:
        out.append("Its Searing Exarch / Eater of Worlds implicits come from Eldritch currency: not planned here.")
    high = [mt for mt in matches if mt.above]
    if high:
        out.append(f"{len(high)} mod{'s' if len(high) != 1 else ''} rolled above the best tier (a corruption or a "
                   "newer patch's numbers): the plan aims for T1.")
    if item.catalyst_q and CATALYSTS.get(item.catalyst):
        out.append(f"Its {item.catalyst} catalyst ({item.catalyst_q}%) raises some numbers: the tiers here are for the "
                   "rolls without it.")
    if any(_MAGNITUDE.match(t) for t, _f in item.implicits):
        out.append("Its base raises its modifiers' numbers: the tiers here are for the rolls without that.")
    unsure = [mt for mt in matches if getattr(mt, "guess", False)]
    if unsure:
        out.append("Lines that add up several mods can be split more than one way: the tiers marked ? are the likeliest "
                   "split, not the only one.")
    low = [mt for mt in matches if mt.below]
    if low:
        out.append(f"{len(low)} mod{'s' if len(low) != 1 else ''} rolled under the lowest tier ("
                   + ", ".join(short_name(mt.fam) for mt in low[:3]) + "): maybe an essence, veiled or older mod with "
                   "its own numbers. The plan uses the lowest tier.")
    crafted = item.crafted
    for side, cap in zip(("prefix", "suffix"), caps):
        n = sum(1 for mt in matches if mt.side == side)
        if n > cap:
            out.append(f"{n} {side}es: {'a rare' if caps == (3, 3) else 'this base'} holds {cap}. These can't all be on "
                       "one item: untick one.")
    if crafted and len(matches) + len(crafted) > sum(caps):
        out.append(f"With the bench crafts that's more than {sum(caps)} mods: one of them has to go.")
    groups = {}
    for mt in matches:
        groups.setdefault(mt.fam.excl, []).append(mt)
    if any(len(ms) > 1 for ms in groups.values()):
        out.append("Two of these mods share a mod group, so only one can roll: untick one.")
    if leftovers:
        out.append(f"{len(leftovers)} line{'s' if len(leftovers) != 1 else ''} didn't match this base's pool "
                   "(a fossil, essence, veiled or other special mod, a missing influence, or numbers from an older "
                   "patch): " + "; ".join(leftovers[:3]) + ("..." if len(leftovers) > 3 else ""))
    return out


def later_stage_note(build, stage_title, item):
    """'Late maps wants the same base and mods' when a later stage wants this item again (one craft covers both)."""
    titles = [s.title for s in build.stages]
    if stage_title not in titles:
        return ""
    mods = {template(t) for t, f in item.mods if "crafted" not in f}
    for st in build.stages[titles.index(stage_title) + 1:]:
        for other in st.items:
            if other.base == item.base and other.rarity == item.rarity == "rare" and mods and \
                    {template(t) for t, f in other.mods if "crafted" not in f} == mods:
                return f"{st.title} wants the same base and mods: one craft can cover both."
    return ""


# ------------------------------------------------------------------------------------------------- planner terms
def _words(label):
    """The words of a pool label, numbers and signs taken out ('+(100-114) to maximum Life' -> ['to', 'maximum',
    'life'])."""
    t = _RANGE.sub(" ", str(label or ""))
    t = re.sub(r"[#+\d.%()\-/,:]+", " ", t)
    return [w for w in t.lower().split() if w]


def _term_candidates(label):
    """Planner terms for a pool label, best first: runs of its words, shortest first ('lightning resistance' reads
    better than 'to lightning'), the last run also tied to the end of the line ('increased armour$'), then the whole
    modifier (whole_mod_term)."""
    words = _words(label)
    stop = {"to", "of", "the", "and", "a", "an", "with", "on", "for", "per", "while", "by", "you", "your"}
    seen = set()
    for size in range(1, len(words) + 1):
        runs = []
        for start in range(0, len(words) - size + 1):
            run = words[start:start + size]
            edge = (run[0] in stop) + (run[-1] in stop)
            runs.append((edge, start, " ".join(run), start + size == len(words)))
        for _edge, _start, run, at_end in sorted(runs):
            for term in (run, run + "$") if at_end else (run,):
                if term not in seen and len(term) >= 3:
                    seen.add(term)
                    yield term
    if words:
        yield whole_mod_term(label)


def whole_mod_term(label):
    """A regex for this modifier and no other that has its words among more lines: "+(175-189) to maximum Life" is found as a line of
    its own, not in "+(97-144) to Armour / +(34-38) to maximum Life". It looks at what a run searches: the affix name, which has no
    number, then the modifier's lines with any numbers. Up to 1.5.0 this was the label itself, which no item has on it."""
    lines = [r"[\d.]+".join(re.escape(x).replace("\\ ", " ") for x in re.split(r"\(-?[\d.]+--?[\d.]+\)|\d+(?:\.\d+)?", part.strip()))
             + r"(?: \(\w+\))?" for part in str(label or "").split(" / ")]
    return r"^[^\d\n]+\n" + r"\n".join(lines) + r"$(?!\n[^\n]*\d)"


def pick_term(label, want, hits):
    """The first planner term (see _term_candidates) that finds exactly the pool entries `want` (a set of entry
    indices) and no other: hits(term) -> set of entry indices the planner's own matching gives. None when none does."""
    for term in _term_candidates(label):
        try:
            if hits(term) == want:
                return term
        except re.error:
            continue
    return None


def closest_term(label, want, hits):
    """(term, what it finds) for the term that finds every entry of `want` and the fewest others, when no term finds
    them alone (two mods whose planner labels are the same); (None, set()) when no term finds them at all."""
    best = (None, set())
    for term in _term_candidates(label):
        try:
            got = hits(term)
        except re.error:
            continue
        if want <= got and (best[0] is None or len(got) < len(best[1])):
            best = (term, got)
    return best
