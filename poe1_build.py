"""Path of Building import: read a PoB export code (or a pobb.in / pastebin link) and compare items with your gear.

A PoB code is the build's XML, zlib-compressed and base64 (URL-safe) encoded. Only the items and the class are
read. Nothing is sent anywhere except the one download of a pobb.in or pastebin link you paste yourself.
"""
import base64
import re
import urllib.request
import xml.etree.ElementTree as ET
import zlib

import poe1_trade as TR

SLOT_OF_CLASS = {
    "Helmets": ["Helmet"], "Body Armours": ["Body Armour"], "Gloves": ["Gloves"], "Boots": ["Boots"],
    "Belts": ["Belt"], "Amulets": ["Amulet"], "Rings": ["Ring 1", "Ring 2"], "Shields": ["Weapon 2"],
    "Quivers": ["Weapon 2"]}


def slots_for(cls):
    if cls in SLOT_OF_CLASS:
        return SLOT_OF_CLASS[cls]
    if TR.is_weapon(cls or ""):
        return ["Weapon 1"]
    return []


def fetch_code(text, opener=None):
    """The PoB code from what you pasted: the code itself, or a pobb.in / pastebin link to it."""
    t = (text or "").strip()
    m = re.match(r"^https?://(?:www\.)?pobb\.in/([\w-]+)", t)
    url = f"https://pobb.in/{m.group(1)}/raw" if m else None
    m2 = re.match(r"^https?://(?:www\.)?pastebin\.com/(?:raw/)?(\w+)", t)
    if m2:
        url = f"https://pastebin.com/raw/{m2.group(1)}"
    if not url:
        return t
    req = urllib.request.Request(url, headers={"User-Agent": "RollsOfExile1 (build import)"})
    with (opener or urllib.request.urlopen)(req, timeout=15) as r:
        return r.read().decode("utf-8").strip()


def decode(code):
    """PoB code -> XML text."""
    c = re.sub(r"\s+", "", code or "").replace("-", "+").replace("_", "/")
    c += "=" * (-len(c) % 4)
    return zlib.decompress(base64.b64decode(c)).decode("utf-8")


def encode(xml_text):
    """XML -> PoB code (used by the tests)."""
    return base64.urlsafe_b64encode(zlib.compress(xml_text.encode("utf-8"))).decode("ascii")


def pob_item_text(raw):
    """PoB's item text -> the game's Ctrl+C layout that poe1_trade.parse_item reads."""
    lines = [l.strip() for l in raw.strip().splitlines() if l.strip()]
    rarity = ""
    head, mods, imp_n, i = [], [], 0, 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("Rarity:"):
            rarity = l.split(":", 1)[1].strip().title()
        elif l.startswith("Implicits:"):
            imp_n = int(re.sub(r"\D", "", l) or 0)
            mods = lines[i + 1:]
            break
        elif not re.match(r"^[A-Z][\w ]*:", l) and len(head) < 2:
            head.append(l)
        i += 1
    clean = [re.sub(r"^(\{[^}]*\})+", "", m).strip() for m in mods]
    clean = [m for m in clean if m and m not in ("Corrupted", "Mirrored") and not m.startswith(("Shaper Item",
                                                                                                  "Elder Item"))]
    imps, expl = clean[:imp_n], clean[imp_n:]
    out = ["Item Class: ?", f"Rarity: {rarity or 'Rare'}"] + head + ["--------"]
    if imps:
        out += [f"{m} (implicit)" for m in imps] + ["--------"]
    out += expl
    return "\n".join(out) + "\n"


def load(code):
    """{class, ascendancy, level, items: {slot: parsed item}} from a PoB code."""
    root = ET.fromstring(decode(code))
    b = root.find("Build")
    info = {"class": (b.get("className") if b is not None else "") or "",
            "ascendancy": (b.get("ascendClassName") if b is not None else "") or "",
            "level": int((b.get("level") if b is not None else 0) or 0), "items": {}}
    items_el = root.find("Items")
    if items_el is None:
        return info
    by_id = {it.get("id"): (it.text or "") for it in items_el.findall("Item")}
    sets = items_el.findall("ItemSet")
    active = items_el.get("activeItemSet")
    slot_parents = [s for s in sets if s.get("id") == active] or sets[:1] or [items_el]
    for parent in slot_parents:
        for sl in parent.findall("Slot"):
            iid, name = sl.get("itemId"), sl.get("name", "")
            if iid and iid != "0" and iid in by_id and not name.startswith(("Flask", "Jewel")):
                it = TR.parse_item(pob_item_text(by_id[iid]))
                if it:
                    info["items"][name] = it
    return info


def totals(item):
    """Life, elemental and chaos resistance totals of an item (as the trade site's pseudo stats count them)."""
    t, _used = TR.pseudo_totals(item.get("mods", []))
    return t


def compare(item, build):
    """[(slot, {stat: difference})] of the checked item against what you wear in its slot(s)."""
    out = []
    mine = totals(item)
    for slot in slots_for(item.get("cls", "")):
        worn = build.get("items", {}).get(slot)
        if not worn:
            continue
        theirs = totals(worn)
        out.append((slot, {k: mine[k] - theirs.get(k, 0) for k in mine}))
    return out


def compare_text(diffs):
    names = {"life": " life", "res_ele": "% elemental res", "res_chaos": "% chaos res"}
    parts = []
    for slot, d in diffs:
        bits = [f"{'+' if v >= 0 else ''}{v:.0f}{names[k]}" for k, v in d.items() if abs(v) >= 1]
        parts.append(f"Against your {slot}: " + (", ".join(bits) if bits else "about the same life and res"))
    return "\n".join(parts)
