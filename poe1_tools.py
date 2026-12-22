"""Stash and inventory helpers that work from the screen: cell positions, telling empty cells from items in a
screenshot, grouping the cells a big item covers, chaos / regal recipe sets, and what to do with each item.
Pure logic (no clicks); the app does the moving and copying."""
import re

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
    """Cells that look like they hold something: the middle of the cell is not flat dark background.
    img: a PIL screenshot whose top-left is `origin` on screen. Returns a set of (row, col)."""
    from PIL import ImageStat
    ox, oy = origin
    w, h = size
    out = set()
    g = img.convert("L")
    for key, (x, y) in centers.items():
        bx, by = int(x - ox), int(y - oy)
        hw, hh = max(2, int(w * 0.32)), max(2, int(h * 0.32))
        box = (max(0, bx - hw), max(0, by - hh), min(g.width, bx + hw), min(g.height, by + hh))
        if box[2] <= box[0] or box[3] <= box[1]:
            continue
        st = ImageStat.Stat(g.crop(box))
        if st.stddev[0] >= thr or st.mean[0] >= 60:
            out.add(key)
    return out


ONE_CELL = ("Stackable Currency", "Rings", "Amulets", "Jewels", "Abyss Jewels", "Maps", "Map Fragments",
            "Divination Cards", "Skill Gems", "Support Gems", "Delve Stackable Socketable Currency", "Incubators",
            "Misc Map Items", "Heist Targets", "Memories", "Sanctum Research", "Embers of the Allflame",
            "Tinctures", "Corpses", "Charms")


def one_cell(text):
    m = re.search(r"^Item Class: (.+)$", text or "", re.M)
    return bool(m and m.group(1).strip() in ONE_CELL)


def group_items(texts):
    """{(row, col): copied text} -> [{"text", "cells", "first"}]: neighbouring cells with the same text are one
    item (a two-by-four armour answers the copy on every cell it covers). Things that always fill one cell
    (currency, rings, maps...) are never joined, so two equal stacks side by side stay two."""
    seen, items = set(), []
    for key in sorted(texts):
        if key in seen or not texts[key]:
            continue
        group, todo = [], [key]
        seen.add(key)
        if one_cell(texts[key]):
            items.append({"text": texts[key], "cells": [key], "first": key})
            continue
        while todo:
            r, c = todo.pop()
            group.append((r, c))
            for n in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                if n not in seen and texts.get(n) == texts[key]:
                    seen.add(n)
                    todo.append(n)
        items.append({"text": texts[key], "cells": sorted(group), "first": min(group)})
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
    if item.get("rarity") in ("Rare", "Unique") and item.get("name"):
        return f"{item['name']} ({item['base']})"
    if item.get("rarity") == "Magic" and item.get("name"):
        return item["name"]
    st = f" x{item['stack']}" if item.get("stack") else ""
    return (item.get("base") or item.get("name") or "?") + st


def ninja_name(item):
    """The name poe.ninja lists an item under, for name-priced things (currency, fragments, scarabs...)."""
    if item.get("rarity") in ("Currency", "Divination Card") or item.get("cls", "") in (
            "Stackable Currency", "Map Fragments", "Divination Cards", "Delve Stackable Socketable Currency"):
        return item.get("base") or item.get("name")
    if re.search(r"Scarab|Essence|Fossil|Oil|Catalyst|Delirium Orb|Resonator", item.get("base", "") or ""):
        return item.get("base")
    return None
