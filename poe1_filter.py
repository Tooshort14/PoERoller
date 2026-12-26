"""
Loot filter add-on (no window): a copy of the player's own item filter that shows the base he crafts on first. His filter is never
changed: the copy is "<name> + RollsOfExile1.filter", picked in the game's options under Item Filter. The full version puts it into the
game's folder; the Safe version saves it where the player says, and puts nothing into that folder by itself (owner, 2026-12-25).

Rules of the blocks: https://www.pathofexile.com/item-filter/about (read 2026-12-24). The first block that fits an item decides, so ours is on top.
"""
import ctypes
import os
import re

GAME = os.path.join("My Games", "Path of Exile")
MARK = "# ---- Rolls of Exile 1: the base you craft on (made by the program, written again each time) ----"
END = "# ---- end of Rolls of Exile 1 ----"
SUFFIX = " + RollsOfExile1"
ALONE = "RollsOfExile1"
FOLLOWED = "OnlineFilters"
INFLUENCES = ("Shaper", "Elder", "Crusader", "Redeemer", "Hunter", "Warlord")       # the planner's numbers 1 to 6


def documents():
    """Where Windows keeps this player's documents (it can be on another drive or in OneDrive), then the usual places."""
    out = []
    try:
        buf = ctypes.create_unicode_buffer(1024)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0 and isinstance(buf.value, str) and buf.value:
            out.append(buf.value)
    except Exception:
        pass
    home = os.path.expanduser("~")
    return out + [os.path.join(home, "Documents"), os.path.join(home, "OneDrive", "Documents")]


def filter_folder():
    """The game's folder for filters and settings, or None when it isn't there."""
    return next((f for f in (os.path.join(d, GAME) for d in documents()) if os.path.isdir(f)), None)


def followed(folder):
    """{as it is listed: (its name, its file)} of the filters the player follows on the website. The game keeps them in OnlineFilters, named by an ID; a line
    at the top has the name."""
    found, out = [], {}
    try:
        files = sorted(os.listdir(os.path.join(folder, FOLLOWED)))
    except (OSError, TypeError):
        return out
    for f in files:
        path = os.path.join(folder, FOLLOWED, f)
        try:
            with open(path, "rb") as h:
                named = re.search(rb"^(?:\xef\xbb\xbf)?#[ \t]*name:[ \t]*([^\r\n]*)", h.read(4096), re.M | re.I)
        except OSError:                              # a folder, or it can't be read
            continue
        found.append((named and named.group(1).decode("utf-8", "replace").strip() or f, f, path))
    for name, f, path in sorted(found, key=lambda x: (x[0].lower(), x[1])):
        label = f"{name} (followed)"
        out[label if label not in out else f"{name} (followed, {f})"] = name, path
    return out


def list_filters(folder):
    """The player's own filters (without our copies), then the ones he follows on the website."""
    try:
        own = sorted((f[:-7] for f in os.listdir(folder) if f.lower().endswith(".filter") and SUFFIX not in f and f[:-7] != ALONE), key=str.lower)
    except (OSError, TypeError):
        own = []
    return own + [x for x in followed(folder) if x not in own]


def block(base, ilvl=1, influences=()):
    """The Show block for a base: big text, a gold border, a sound and a star on the minimap. influences: numbers 1 to 6."""
    name = re.sub(r'["\r\n]', "", str(base or "")).strip()
    if not name:
        return ""
    lines = [MARK, "Show", f'    BaseType == "{name}"', f"    ItemLevel >= {max(1, min(100, int(ilvl)))}", "    Rarity Normal Magic", "    Corrupted False"]
    held = [INFLUENCES[i - 1] for i in sorted(influences) if 1 <= i <= 6]
    if held:
        lines.append("    HasInfluence " + " ".join(held))
    return "\n".join(lines + ["    SetFontSize 45", "    SetTextColor 255 255 255 255", "    SetBorderColor 200 164 92 255",
                              "    SetBackgroundColor 58 44 18 255", "    PlayAlertSound 2 300", "    PlayEffect Orange", "    MinimapIcon 1 Orange Star",
                              END, ""])


def without_ours(data):
    """A filter's bytes without an earlier block of ours (somebody picked a renamed copy of our copy)."""
    a = data.find(MARK.encode())
    if a < 0:
        return data
    b = data.find(END.encode(), a)
    return data[:a] + (data[b + len(END):].lstrip(b"\r\n") if b >= 0 else b"")


def the_folder():
    folder = filter_folder()
    if not folder:
        raise OSError("the game's folder My Games\\Path of Exile wasn't found in your documents")
    return folder


def make(base_filter, base, ilvl, influences=(), folder=None):
    """(file name, content) of the copy: "<name of base_filter> + RollsOfExile1.filter" (base_filter: one of list_filters(); "": a filter with only our
    block). The player's text goes in byte for byte, whatever letters are in it. Nothing is written."""
    mine = block(base, ilvl, influences)
    if not mine:
        raise ValueError("no base")
    original, name = b"", base_filter
    if base_filter:
        folder = folder or the_folder()
        file = next((f for f in os.listdir(folder) if f.lower() == (base_filter + ".filter").lower()), None)
        theirs = None if file else followed(folder).get(base_filter)
        name, path = theirs or (base_filter, os.path.join(folder, file or base_filter + ".filter"))
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "-", name)[:100].strip(" .") or "followed"          # a name on the website can have what Windows doesn't take
        with open(path, "rb") as f:
            original = f.read()
        if original[:2] in (b"\xff\xfe", b"\xfe\xff"):
            original = original.decode("utf-16").encode("utf-8")
        original = without_ours(original[3:] if original.startswith(b"\xef\xbb\xbf") else original)
    return (name + SUFFIX if name else ALONE) + ".filter", mine.encode("utf-8") + b"\n" + original


def save(path, data):
    """Writes the copy. Raises when there is a file already that isn't one of ours, such as the player's own filter."""
    if os.path.exists(path):
        with open(path, "rb") as f:
            if MARK.encode() not in f.read():
                raise OSError(f"there is a file {os.path.basename(path)} already that this app didn't make")
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    return path


def write(base_filter, base, ilvl, influences=(), folder=None):
    """make() and save() into the game's folder. Returns the path."""
    folder = folder or the_folder()
    name, data = make(base_filter, base, ilvl, influences, folder)
    return save(os.path.join(folder, name), data)
