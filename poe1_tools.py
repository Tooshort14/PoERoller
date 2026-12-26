"""Stash and inventory helpers that work from the screen: cell positions, telling empty cells from items in a
screenshot, grouping the cells a big item covers, chaos / regal recipe sets, and what to do with each item.
Also the share codes. Pure logic (no clicks); the app does the moving and copying."""
import base64
import json
import math
import re
import zlib

import poe1_trade as TR

GRIDS = {"Normal stash tab (12 x 12)": (12, 12), "Quad stash tab (24 x 24)": (24, 24),
         "Inventory (12 x 5)": (12, 5)}
RECIPE_SLOTS = ("Helmets", "Body Armours", "Gloves", "Boots", "Belts", "Amulets", "Rings", "Weapon")


def grid_centers(first, last, cols, rows):
    """{(row, col): (x, y)} cell centres from the first (top-left) and last (bottom-right) cell centres."""
    (x1, y1), (x2, y2) = first, last
    dx = (x2 - x1) / max(cols - 1, 1)
    dy = (y2 - y1) / max(rows - 1, 1)
    return {(r, c): (round(x1 + c * dx), round(y1 + r * dy)) for r in range(rows) for c in range(cols)}


def cell_size(first, last, cols, rows):
    (x1, y1), (x2, y2) = first, last
    return max(4, (x2 - x1) / max(cols - 1, 1)), max(4, (y2 - y1) / max(rows - 1, 1))


def filled_cells(img, centers, origin, size, thr=9.0):
    """Cells that look like they hold something: the middle of the cell isn't flat dark background, or it is tinted
    (the game's blue behind an item, red when you can't wear it; an empty cell is grey: live 2026-12-22).
    img: a PIL screenshot whose top-left is `origin` on screen. Returns a set of (row, col)."""
    from PIL import ImageStat
    ox, oy = origin
    w, h = size
    out = set()
    img = img.convert("RGB")
    g = img.convert("L")
    for key, (x, y) in centers.items():
        bx, by = int(x - ox), int(y - oy)
        hw, hh = max(2, int(w * 0.32)), max(2, int(h * 0.32))
        box = (max(0, bx - hw), max(0, by - hh), min(g.width, bx + hw), min(g.height, by + hh))
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        st = ImageStat.Stat(g.crop(box))
        rgb = ImageStat.Stat(img.crop(box)).mean
        if st.stddev[0] >= thr or st.mean[0] >= 60 or max(rgb) - min(rgb) >= 6:
            out.add(key)
    return out


# Cells wide and high, from the game's own data (RePoE base_items.json, 3.30, read 2026-12-22). Where a class has bases of
# several sizes and the name doesn't tell which, it is the widest and highest of them.
ONE_CELL = ("Stackable Currency", "Rings", "Amulets", "Jewels", "Abyss Jewels", "Maps", "Map Fragments", "Misc Map Items", "Chart",
            "Divination Cards", "Skill Gems", "Support Gems", "Incubators", "Memories", "Sanctum Research", "Embers of the Allflame",
            "Charms", "Trinkets", "Contracts", "Blueprints", "Expedition Logbooks", "Heist Brooches", "Wombgifts", "Breachstones",
            "Vault Keys", "Cursed Ducat", "Incursion Items", "Labyrinth Items", "Labyrinth Trinkets", "Labyrinth Map Items",
            "Leaguestones", "Atlas Upgrade Items", "Metamorph Samples", "Archnemesis Mods", "Gold", "Currency")
SIZES = {"Body Armours": (2, 3), "Quivers": (2, 3), "Helmets": (2, 2), "Gloves": (2, 2), "Boots": (2, 2), "Claws": (2, 2),
         "Belts": (2, 1), "Daggers": (1, 3), "Rune Daggers": (1, 3), "Wands": (1, 3), "Thrusting One Hand Swords": (1, 4),
         "Fishing Rods": (1, 4), "Life Flasks": (1, 2), "Mana Flasks": (1, 2), "Hybrid Flasks": (1, 2), "Utility Flasks": (1, 2),
         "Tinctures": (1, 2), "Heist Cloaks": (2, 2), "Heist Gear": (2, 2), "Heist Tools": (2, 2), "Viscera": (2, 2),
         "Sentinels": (2, 2), "Sanctified Relics": (1, 2), "Corpses": (3, 2), "Relics": (4, 4), "Idols": (3, 3), "Pieces": (3, 2),
         "Enshrouded Items": (2, 2), "One Hand Axes": (2, 3), "One Hand Maces": (2, 3), "One Hand Swords": (2, 3), "Sceptres": (2, 3)}
SIZES.update(dict.fromkeys(ONE_CELL, (1, 1)))
NAMED = ((".*/Enshrouded (Body Armour|Quiver)", (2, 3)), (".*/Primitive .* Resonator", (1, 1)), (".*/Potent .* Resonator", (1, 2)),
         (".*/(Powerful|Prime) .* Resonator", (2, 2)), (".*/Grand .* Artifact|Map Fragments/Divine Vessel", (1, 2)),
         (".*/(Exceptional .* Artifact|Message in a Bottle)", (2, 2)), ("Shields/.*(Buckler|Spiked Shield).*", (2, 2)),
         ("Shields/.*(Kite|Round|Spirit) Shield.*", (2, 3)))                   # class/name


def item_size(text):
    """(cells wide, cells high) of a copied item; (2, 4), the largest equipment there is, for a class not listed here."""
    head = [l.strip() for l in (text or "").splitlines()[:4]] or [""]
    cls = head[0].replace("Item Class: ", "")
    for name, size in NAMED:
        if any(re.fullmatch(name, f"{cls}/{l}") for l in head):
            return size
    return SIZES.get(cls, (2, 4))


def split_cells(cells, size, blank):
    """The fewest items of this size that cover these cells, as lists of their cells. The topmost, leftmost cell is an
    item's corner, unless one left of it gave no answer (blank(cell)): then that one can be."""
    (w, h), best, tries = size, [], [3000]

    def cover(rest, done):
        tries[0] -= 1
        if best and (tries[0] < 0 or len(done) + math.ceil(len(rest) / (w * h)) >= len(best)):
            return
        if not rest:
            best[:] = done
            return
        r, c = min(rest)
        for left in range(c, c - w, -1):
            box = {(r + i, left + j) for i in range(h) for j in range(w)}
            if left == c or all(x in rest or blank(x) for x in box):
                cover(rest - box, done + [sorted(rest & box)])
    cover(frozenset(cells), [])
    return best


def group_items(texts):
    """{(row, col): copied text} -> [{"text", "cells", "first"}]: neighbouring cells with the same text are one
    item (a two-by-four armour answers the copy on every cell it covers), or several identical ones when they are more
    than its size. Things that always fill one cell (currency, rings, maps...) are never joined."""
    seen, items = set(), []
    for key in sorted(texts):
        if key in seen or not texts[key]:
            continue
        group, todo = [], [key]
        seen.add(key)
        size = item_size(texts[key])
        while todo:
            r, c = todo.pop()
            group.append((r, c))
            for dr, dc, long in ((1, 0, size[1] > 2), (-1, 0, size[1] > 2), (0, 1, size[0] > 2), (0, -1, size[0] > 2)) if size != (1, 1) else ():
                n = r + dr, c + dc
                if long and not texts.get(n):             # a cell in the middle of an item that gave no answer
                    n = r + 2 * dr, c + 2 * dc
                if n not in seen and texts.get(n) == texts[key]:
                    seen.add(n)
                    todo.append(n)
        items += [{"text": texts[key], "cells": part, "first": part[0]}
                  for part in split_cells(group, size, lambda x: min(x) >= 0 and not texts.get(x))]
    return items


def recipe_slot(item):
    cls = item.get("cls", "")
    if cls in RECIPE_SLOTS:
        return cls
    if TR.is_weapon(cls) or cls == "Shields":
        return "Weapon"
    return None


def recipe_sets(items):
    """Chaos and regal recipe sets from parsed rare items (with "idx" keys). A set is a helmet, body armour,
    gloves, boots, belt, amulet, two rings and a weapon (a two-hander, or two one-handers / one-hander + shield).
    Chaos: every item level 60+, at least one 60-74. Regal: every item 75+. Unidentified first (they pay double).
    Returns {"chaos": [[idx...]...], "regal": [...], "have": {slot: count}}."""
    pool = {}
    for it in items:
        if it.get("rarity") != "Rare" or it.get("ilvl", 0) < 60:
            continue
        slot = recipe_slot(it)
        if slot:
            pool.setdefault(slot, []).append(it)
    for lst in pool.values():
        lst.sort(key=lambda i: (not i.get("unidentified"), i.get("ilvl", 0)))
    have = {s: len(pool.get(s, [])) for s in RECIPE_SLOTS}

    def two_handed(it):
        return it.get("cls", "").startswith(("Two Hand", "Bows", "Staves", "Warstaves", "Fishing"))

    def take(kind):
        sets = []
        while True:
            chosen = []
            for slot in RECIPE_SLOTS:
                need = 2 if slot == "Rings" else 1
                cands = [i for i in pool.get(slot, []) if (i.get("ilvl", 0) >= 75) == (kind == "regal")
                         or (kind == "chaos" and i.get("ilvl", 0) >= 60)]
                if slot == "Weapon":
                    two = [i for i in cands if two_handed(i)]
                    one = [i for i in cands if not two_handed(i)]
                    pick = two[:1] if two else (one[:2] if len(one) >= 2 else [])
                else:
                    pick = cands[:need] if len(cands) >= need else []
                if not pick:
                    return sets
                chosen += pick
            if kind == "chaos":
                low = [i for i in chosen if i.get("ilvl", 0) <= 74]
                if not low:
                    return sets
            for i in chosen:
                for slot in pool:
                    if i in pool[slot]:
                        pool[slot].remove(i)
            sets.append([i["idx"] for i in chosen])
    regal = take("regal")
    chaos = take("chaos")
    return {"chaos": chaos, "regal": regal, "have": have}


def advice(chaos, vendor_below=2.0, keep_above=None):
    """What to do with an item worth `chaos`: 'sell', 'vendor', 'keep' or '?' (no price)."""
    if chaos is None:
        return "?"
    if keep_above is not None and chaos >= keep_above:
        return "keep"
    return "vendor" if chaos < vendor_below else "sell"


def item_label(item):
    if not item:
        return "?"
    if item.get("rarity") in ("Rare", "Unique") and item.get("name", "") not in ("", item.get("base")):
        return f"{item['name']} ({item['base']})"
    if item.get("rarity") == "Magic" and item.get("name"):
        return item["name"]
    st = f" x{item['stack']}" if item.get("stack") else ""
    return (item.get("base") or item.get("name") or "?") + st


def ninja_name(item):
    """The name poe.ninja lists an item under, for name-priced things (currency, fragments, Threads...)."""
    if item.get("rarity") in ("Currency", "Divination Card") or item.get("cls", "") in (
            "Stackable Currency", "Map Fragments", "Vault Keys", "Divination Cards", "Delve Stackable Socketable Currency"):
        return item.get("base") or item.get("name")
    if re.search(r"Essence|Fossil|Oil|Catalyst|Delirium Orb|Resonator", item.get("base", "") or ""):
        return item.get("base")
    return None


# ----- the stash sweep (Safe): items the player copied one by one, and one search that lights up the keepers
BOX = 250                     # characters the game's search box takes


def search_name(text):
    """The name a copied item is found by in the stash search: a rare's or unique's own name, else its base (with a magic item's affixes)."""
    lines = [ln.strip() for ln in str(text or "").replace("\r", "").split("\n")]
    at = next((i for i, ln in enumerate(lines) if ln.startswith("Rarity:")), None)
    if at is None or at + 1 >= len(lines) or lines[at + 1].startswith("--------"):
        return ""
    return lines[at + 1]


def keeper_searches(rows, limit=BOX):
    """[(stash search text, how many keepers it lights up)]: the dearest keepers first, each text as long as the box takes. rows:
    [{"keep", "name", "price"}]."""
    names = {}
    for r in sorted((r for r in rows if r.get("keep") and r.get("name")), key=lambda r: -(r.get("price") or 0)):
        n = re.sub(r"([.*+?()\[\]{}|^$\\])", r"\\\1", r["name"].lower())
        names[n] = names.get(n, 0) + 1
    out, now = [], []
    for n in [n for n in names if len(n) + 2 <= limit] + [None]:
        if now and (n is None or len("|".join(now + [n])) + 2 > limit):
            out.append(('"' + "|".join(now) + '"', sum(names[x] for x in now)))
            now = []
        now.append(n)
    return out


def top_tiers(text, worst=1, rungs=()):
    """How many modifiers of a Ctrl+Alt+C copy are tier 1 (worst=2: tier 1 or 2). 0 for a plain copy: it doesn't say. rungs: how many tiers
    each modifier has on this kind of item, in the item's order (None = not known). The last of its tiers doesn't count: the game writes
    "Tier: 1" on every modifier of a map and on nearly every one of a jewel, because they have no other."""
    tiers = [int(t or 0) for t in re.findall(r"^\{[^}\n]*(?:Prefix|Suffix) Modifier(?:[^}\n]*\(Tier: (\d+)\))?", str(text or ""), re.M)]
    last = list(rungs) + [None] * len(tiers)
    return sum(1 for t, n in zip(tiers, last) if 0 < t <= worst and (n is None or t < n))


def sweep_row(text, price, min_chaos=0.0, min_top=0, worst=1, matches=None, rungs=()):
    """One copied item of a sweep: {"text", "item", "name", "label", "price", "keep", "why"}. price: chaos for the whole stack, None when
    it isn't known. A keeper is worth min_chaos, or a rare with min_top top modifiers (rungs: see top_tiers), or matches the player's own search."""
    item = TR.parse_item(text)
    why = []
    if price is not None and min_chaos > 0 and price >= min_chaos:
        why.append(f"worth about {price:,.{0 if price >= 10 else 1}f} chaos")
    top = top_tiers(text, worst, rungs) if item and item.get("rarity") == "Rare" else 0
    if min_top > 0 and top >= min_top:
        why.append(f"{top} x tier 1" + (" or 2" if worst > 1 else ""))
    if matches and matches(text):
        why.append("matches your search")
    return {"text": text, "item": item, "name": search_name(text), "label": item_label(item), "price": price, "keep": bool(why), "why": ", ".join(why)}


# ----- share codes: a map search, a plan or a craft as one line of text to paste on Discord or Reddit
SHARE_PREFIX = "P1R1"                 # the PoE2 app's codes start with P2R1
SHARE_KINDS = {"map": ("M", "Map chaos"), "plan": ("P", "Craft planner"), "craft": ("C", "Alteration crafting")}
SHARE_MAX = 100_000                   # characters of the content: a code from a stranger can't fill the memory


def make_code(kind, payload):
    """'P1R1-P-<letters>~': the content as packed JSON. The ~ marks the end, so text pasted after it is ignored."""
    raw = zlib.compress(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8"), 9)
    return f"{SHARE_PREFIX}-{SHARE_KINDS[kind][0]}-" + base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=") + "~"


def read_code(text, kind):
    """The content of a share code for this page (text around it and line breaks don't matter). Raises ValueError with a sentence for
    the player. What is in it comes from a stranger: the page checks every value before it uses it."""
    text = str(text or "")[:4 * SHARE_MAX]
    m = re.search(SHARE_PREFIX + r"-([A-Z])-([A-Za-z0-9_\-\s]+)(~?)", text)
    if not m:
        if re.search(r"P2R1-[A-Z]-", text):
            raise ValueError("That code is from Rolls of Exile for PoE2: it doesn't fit PoE1.")
        raise ValueError(f"There is no share code on the clipboard (they start with {SHARE_PREFIX}-).")
    of = next((k for k, (letter, _p) in SHARE_KINDS.items() if letter == m.group(1)), None)
    if of is None:
        raise ValueError("That code is from a newer version: update Rolls of Exile 1.")
    if of != kind:
        raise ValueError(f"That code belongs on the {SHARE_KINDS[of][1]} page.")
    body = re.sub(r"\s+", "", m.group(2))
    try:
        if not m.group(3):
            raise ValueError
        unpack = zlib.decompressobj()
        raw = unpack.decompress(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)), SHARE_MAX)
        payload = json.loads(raw) if unpack.eof else None
    except Exception:
        raise ValueError("The code is cut off or damaged: copy all of it, up to the ~.") from None
    if not isinstance(payload, dict):
        raise ValueError("The code is cut off or damaged: copy all of it, up to the ~.")
    return payload
