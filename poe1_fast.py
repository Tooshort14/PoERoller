"""
Fast mode (no window, no clicks): the game's own stash search says whether an orb hit.

With a search in the stash's "Highlight Items" box, an item that matches has a thin gold line around its cell and its own colours; one that
doesn't has neither (seen in PoE1 3.30.0f, 24 Dec 2026; in the inventory nothing lights up). So the app types the player's regex there once, uses orb
after orb on the item and only looks at the screen. It copies the item when the line lights up, and once every EVERY orbs. The way comes from the
PoE2 app, where it was measured in the game the same night.

- wanted(), control(): what is typed. The control has the same patterns, each turned around where the item doesn't have it, so the item has to light
  up with it: then the game understands every part of the regex, and the line shows itself.
- Line: the points of that line, lit or grey. Watch: what one run knows, the line and the item's box, and next_roll(), which waits for a new roll.
- screen(): fast pictures of small parts of the screen (Windows).

Pictures are bytes, 4 a point: blue, green, red, nothing. Whatever isn't sure is "", and the run reads the item the slow way then.
"""
import itertools
import math

BOX = 250                     # letters the game's search box takes
NOTHING = '"zzqzz"'           # a search that no item matches
EVERY = 25                    # after so many orbs the item is read once, to see that the light still tells the truth
GAP = 4                       # points: something small can lie over the line
_BRIGHT = bytes(1 if i > 110 else 0 for i in range(256))
_HIGH, _LOW = bytes(1 if i >= 150 else 0 for i in range(256)), bytes(1 if i <= 100 else 0 for i in range(256))


# ---------------------------------------------------------------- the speed the player picked
NO_LIMIT = 7                  # the slider's last place. Before it: that many orbs a second at most
ORB, READ = .13, .6           # seconds: an orb as fast as the game answers (measured in PoE2), reading the item (about)


def gap(speed):
    """Seconds from one orb to the next, at least."""
    return 0 if speed >= NO_LIMIT else 1 / max(1, speed)


def speed_words(speed):
    return "No limit" if speed >= NO_LIMIT else "1 orb a second" if speed <= 1 else f"{speed} orbs a second"


def how_long(orbs, speed):
    """What that many orbs take: an estimate, for a game that answers quickly."""
    t = orbs * max(gap(speed), ORB) + orbs // EVERY * READ
    half = round(t / 1800) / 2
    return f"{orbs:,} orb{'' if orbs == 1 else 's'} in " + (
        "a few seconds" if t < 8 else f"about {round(t / 10) * 10} seconds" if t < 90 else f"about {t / 60:.0f} minutes" if t < 3600 else
        f"about {half:g} hour{'' if half == 1 else 's'}" if half < 10 else f"about {t / 3600:.0f} hours")


# ---------------------------------------------------------------- the search
def _quoted(parts):
    return " ".join(f'"{p}"' for p in parts)


def at_least(words, need):
    """The parts of a search that is true when at least `need` of these patterns are there: one of every group of len - need + 1 has to be."""
    return ["|".join(g) for g in itertools.combinations(words, len(words) - need + 1)]


def wanted(raws, need=0, one=False):
    """(search, exact) for a run's terms, or ("", False) when they don't fit in the box. raws: the regex's quoted parts, "!..." for what must not be
    there. need: that many of the wanted ones are enough (0: all). one: the run looks closer at an item with any one of them.
    The search is true for every item that is done. exact: only for those; otherwise some light up that aren't, and those are read and go on."""
    raws = [r.replace("(?m)", "") for r in raws]
    yes, no = [r for r in raws if not r.startswith("!")], [r for r in raws if r.startswith("!")]
    need = len(yes) if need <= 0 else min(need, len(yes))
    if one and len(yes) > 1:
        tries = [(["|".join(yes)] + no, False), (["|".join(yes)], False)]
    elif need < len(yes):
        tries = [(at_least(yes, need) + no, True)] if math.comb(len(yes), need - 1) <= 20 else []
        tries += [(["|".join(yes)] + no, False), (["|".join(yes)], False)]
    else:
        tries = [(yes + no, True)]
    for parts, exact in tries:
        text = _quoted(parts)
        if parts and len(text) <= BOX:
            return text, exact
    return "", False


def control(raws, has):
    """The searches that the item matches now, made of the same patterns: one, or more when they don't fit in the box together. has(pattern): is it on
    the item?"""
    out = []
    for r in raws:
        p = r.replace("(?m)", "").lstrip("!")
        part = f'"{p}"' if has(p) else f'"!{p}"'
        if out and len(out[-1]) + 1 + len(part) <= BOX:
            out[-1] += " " + part
        else:
            out.append(part)
    return out


# ---------------------------------------------------------------- the line
def _marks(lit, grey):
    """1 for each point that is bright with the light on and dark without."""
    both = int.from_bytes(lit[2::4].translate(_HIGH), "little") & int.from_bytes(grey[2::4].translate(_LOW), "little")
    return both.to_bytes(len(lit) // 4, "little")


def _run(line, at):
    """(first, last) of the marked stretch of this row or column that holds `at`; gaps under GAP points don't end it."""
    none = b"\0" * GAP
    a, b = line.rfind(none, 0, at + 1), line.find(none, at)
    first, last = (a + GAP if a >= 0 else 0), (b - 1 if b >= 0 else len(line) - 1)
    while first < last and not line[first]:
        first += 1
    while last > first and not line[last]:
        last -= 1
    return first, last


def frame_around(lit, grey, w, h, cx, cy, least=20):
    """[left, top, right, bottom] of the smallest closed line around a spot that is there in one picture and not in the other, or None."""
    d = _marks(lit, grey)
    col, row = (lambda x: d[x::w]), (lambda y: d[y * w:(y + 1) * w])
    for x1 in range(cx - 1, -1, -1):
        c = col(x1)
        if not any(c[max(0, cy - GAP):cy + GAP]):
            continue
        y1, y2 = _run(c, cy)
        if y2 - y1 < least or not y1 <= cy <= y2:
            continue
        top = row(y1)
        if not top[x1]:
            continue
        x2 = _run(top, x1)[1]
        if x2 <= cx or x2 - x1 < least:
            continue
        all_ = top[x1:x2 + 1] + row(y2)[x1:x2 + 1] + c[y1:y2 + 1] + col(x2)[y1:y2 + 1]
        if sum(all_) >= .85 * len(all_):
            return x1, y1, x2, y2
    return None


def edge(box, w, step=3):
    """Where the points of a frame are in a picture w wide."""
    x1, y1, x2, y2 = box
    return [(y * w + x) * 4 for x in range(x1, x2 + 1, step) for y in (y1, y2)] + [(y * w + x) * 4 for y in range(y1, y2 + 1, step) for x in (x1, x2)]


class Line:
    """The points of the line and how red each is with the light. In PoE2 the light is at 200 to 224 of 255; without it a point is at 15, after an orb
    up to 100 (a glow lies over the item for 0.4 s), and while an orb is in hand it goes up and down between 83 and 153. So the limit is close to
    the light, not in the middle."""

    def __init__(self, spots, lit, grey):
        self.spots = [(s + 2, .86 * lit[s + 2], .78 * lit[s + 2]) for s in spots if lit[s + 2] - grey[s + 2] >= 50]

    def read(self, raw):
        """"lit", "grey", or "" when it isn't clear."""
        n = len(self.spots)
        if n < 24:
            return ""
        on = sum(1 for s, up, _low in self.spots if raw[s] >= up)
        off = sum(1 for s, _up, low in self.spots if raw[s] < low)
        return "lit" if on >= .85 * n and off <= .1 * n else "grey" if off >= .85 * n and on <= .1 * n else ""


# ---------------------------------------------------------------- the item's box
ROWS = 2                      # every second row of the box is enough to see a changed letter, and takes half the time


def ink(raw, box, part):
    """The bright points (the letters) in a part of a picture, as one big number. box, part: see cut."""
    w, l, t, n = (box[2] - box[0]) * 4, (part[0] - box[0]) * 4 + 1, part[1] - box[1], (part[2] - part[0]) * 4
    return int.from_bytes(b"".join(raw[(t + y) * w + l:(t + y) * w + l + n - 1:4] for y in range(0, part[3] - part[1], ROWS)).translate(_BRIGHT), "little")


_bits = getattr(int, "bit_count", None) or (lambda n: bin(n).count("1"))


def quiet_window(off, looks, w, h, cell, wide, high, tile=(32, 16), keep_out=()):
    """(window, mask) or None. off: a picture without the item's box; looks: some with it. The window is the part, at most wide x high, right of, over,
    left of or under the item's cell where most of the box is; its mask leaves out what moves by itself (torches, the character) and the parts in
    keep_out (the app's own panel, which counts the orbs)."""
    def flat(raw):
        return raw[1::4].translate(_BRIGHT)

    def xor(a, b):
        return int.from_bytes(a, "little") ^ int.from_bytes(b, "little")
    first, base = flat(looks[0]), flat(off)
    n = len(first)
    box, moves = xor(first, base).to_bytes(n, "little"), 0
    for r in looks[1:]:
        moves |= xor(first, flat(r))
    moves, (tw, th) = moves.to_bytes(n, "little"), tile

    def taken(x, y):
        """Does this tile touch the item's own cell or a part to keep out of?"""
        return any(x < b[2] + 2 and x + tw > b[0] - 2 and y < b[3] + 2 and y + th > b[1] - 2 for b in (cell, *keep_out))
    good = []
    for ty in range(h // th):
        rows = [(ty * th + i) * w for i in range(th)]
        if not any(box[rows[0]:rows[-1] + w]):
            continue
        for tx in range(w // tw):
            at = [r + tx * tw for r in rows]
            if sum(box[a:a + tw].count(1) for a in at) >= 6 and not any(moves[a:a + tw].count(1) for a in at) and not taken(tx * tw, ty * th):
                good.append((tx * tw, ty * th))
    x1, y1, x2, y2 = cell
    cx = (x1 + x2) // 2
    best = None
    for l, t in ((x2 + 1, 0), (cx - wide // 2, y1 - high), (x1 - wide, 0), (cx - wide // 2, y2 + 1)):
        win = (max(0, l), max(0, t), min(w, l + wide), min(h, t + high))
        inside = [(x, y) for x, y in good if win[0] <= x and x + tw <= win[2] and win[1] <= y and y + th <= win[3]]
        if len(inside) >= 12 and (best is None or len(inside) > len(best)):
            best = inside
    if not best:
        return None
    win = (min(x for x, _y in best), min(y for _x, y in best), max(x for x, _y in best) + tw, max(y for _x, y in best) + th)
    # a new roll can bring longer lines: everything quiet inside the window counts, not only where letters are now
    ww, wh = win[2] - win[0], win[3] - win[1]
    mask = bytearray(b"\1" * (ww * wh))
    for ty in range(0, wh, th):
        for tx in range(0, ww, tw):
            x, y = win[0] + tx, win[1] + ty
            if taken(x, y) or any(moves[(y + i) * w + x:(y + i) * w + x + tw].count(1) for i in range(th)):
                for i in range(th):
                    mask[(ty + i) * ww + tx:(ty + i) * ww + tx + tw] = b"\0" * tw
    return win, int.from_bytes(b"".join(mask[y * ww:(y + 1) * ww] for y in range(0, wh, ROWS)), "little")


def cut(raw, box, part):
    """A part of a picture. box: where the picture is on the screen, part: the same for the part."""
    w, l, t, n = (box[2] - box[0]) * 4, (part[0] - box[0]) * 4, part[1] - box[1], (part[2] - part[0]) * 4
    return b"".join(raw[(t + y) * w + l:(t + y) * w + l + n] for y in range(part[3] - part[1]))


def blank(raw):
    """Nothing but one colour: some games in full screen can't be photographed."""
    return max(raw[1::4]) - min(raw[1::4]) < 12


# ---------------------------------------------------------------- one run
class Watch:
    """What one run knows. grab([left, top, right, bottom]) -> picture of that part of the screen, or None. rect: the game's window."""

    def __init__(self, grab, rect):
        self.grab, self.rect = grab, rect
        self.line = self.cell = self.window = None

    def picture(self, box):
        raw = self.grab(box)
        if not raw or len(raw) != (box[2] - box[0]) * (box[3] - box[1]) * 4:
            raise LookupError("the screen can't be read")
        return raw

    def around(self, x, y):
        """The part of the screen in which the cell of an item at x, y can be: a cell is at most 4 squares high."""
        rect = self.rect
        r = max(120, int(.34 * (rect[3] - rect[1])))
        return (max(rect[0], x - r), max(rect[1], y - r), min(rect[2], x + r), min(rect[3], y + r))

    def learn_line(self, box, lit, grey, x, y):
        """False when no line lit up around the item."""
        w, h = box[2] - box[0], box[3] - box[1]
        got = frame_around(lit, grey, w, h, x - box[0], y - box[1])
        if not got:
            return False
        self.cell = (got[0] + box[0], got[1] + box[1], got[2] + box[0], got[3] + box[1])
        c = self.cell_box = (self.cell[0], self.cell[1], self.cell[2] + 1, self.cell[3] + 1)
        a, b = cut(lit, box, c), cut(grey, box, c)
        self.line = Line(edge((0, 0, c[2] - c[0] - 1, c[3] - c[1] - 1), c[2] - c[0]), a, b)
        return self.line.read(a) == "lit" and self.line.read(b) == "grey"

    def light(self):
        return self.line.read(self.picture(self.cell_box))

    def wide(self):
        """The part of the game's window in which the item's box can be."""
        rect = self.rect
        H = rect[3] - rect[1]
        return (max(rect[0], int(self.cell[0] - .9 * H)), rect[1], min(rect[2], int(self.cell[2] + .9 * H)), rect[3])

    def learn_box(self, box, off, looks, keep_out=()):
        """False when the item's box can't be told from the rest. keep_out: parts of the screen that change by themselves."""
        H = box[3] - box[1]

        def here(b):
            return b[0] - box[0], b[1] - box[1], b[2] - box[0], b[3] - box[1]
        got = quiet_window(off, looks, box[2] - box[0], H, here(self.cell), int(.76 * H), int(.76 * H), keep_out=[here(b) for b in keep_out])
        if not got:
            return False
        win, self.mask = got
        self.window = (win[0] + box[0], win[1] + box[1], win[2] + box[0], win[3] + box[1])
        c, v = self.cell_box, self.window
        self.both = (min(c[0], v[0]), min(c[1], v[1]), max(c[2], v[2]), max(c[3], v[3]))
        self.bare = ink(off, box, self.window) & self.mask
        self.full = max(1, _bits(self.bare ^ (ink(looks[0], box, self.window) & self.mask)))
        return True

    def look(self):
        """(the item's text as a picture, the light). One look takes one refresh of the screen, 16.7 ms."""
        raw = self.picture(self.both)
        return ink(raw, self.both, self.window) & self.mask, self.line.read(cut(raw, self.both, self.cell_box))

    def there(self, text):
        """Is the item's box on the screen?"""
        return _bits(self.bare ^ text) > .3 * self.full

    def next_roll(self, before, clock, limit, alive):
        """Waits for the roll after a click. (text, light), or None when nothing new came in `limit` seconds: the game missed the click, the server
        is slow, or the same roll came again. A new roll counts when the box vanished for a moment or its text is another one, and then two looks in
        a row are the same and the light is clear."""
        end, last, gone = clock() + limit, None, False
        while True:
            alive()
            text, light = self.look()
            here = self.there(text)
            gone = gone or not here
            if here and light and last is not None and _bits(last ^ text) <= 8 and (gone or _bits(before ^ text) > 16):
                return text, light
            if clock() > end:
                return None
            last = text if here else None


# ---------------------------------------------------------------- the screen (Windows)
def screen():
    """grab(box) for Watch, or None where the screen can't be read. It keeps its picture of each size: a look costs a refresh, not more."""
    try:
        import ctypes
        P, N, U = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
        u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
        for f, res, args in ((u.GetDC, P, [P]), (g.CreateCompatibleDC, P, [P]), (g.SelectObject, P, [P, P]), (g.GdiFlush, N, []),
                             (g.CreateDIBSection, P, [P, P, U, P, P, U]), (g.DeleteObject, N, [P]), (g.DeleteDC, N, [P]), (u.ReleaseDC, N, [P, P]),
                             (g.BitBlt, N, [P, N, N, N, N, P, N, N, U])):
            f.restype, f.argtypes = res, args
    except Exception:
        return None
    kept = {}

    def grab(box):
        w, h = box[2] - box[0], box[3] - box[1]
        if (w, h) not in kept:
            if len(kept) >= 4:
                close()
            dc = u.GetDC(None)
            mem, at = g.CreateCompatibleDC(dc), P()
            head = (ctypes.c_uint32 * 10)(40, w, (-h) & 0xFFFFFFFF, 1 | 32 << 16, 0, 0, 0, 0, 0, 0)
            bmp = g.CreateDIBSection(mem, head, 0, ctypes.byref(at), None, 0)
            if not bmp:
                return None
            kept[(w, h)] = dc, mem, bmp, at, g.SelectObject(mem, bmp)
        dc, mem, _bmp, at, _old = kept[(w, h)]
        if not g.BitBlt(mem, 0, 0, w, h, dc, box[0], box[1], 0x00CC0020):
            return None
        g.GdiFlush()
        return ctypes.string_at(at, w * h * 4)

    def close():
        for dc, mem, bmp, _at, old in kept.values():
            g.SelectObject(mem, old)
            g.DeleteObject(bmp)
            g.DeleteDC(mem)
            u.ReleaseDC(None, dc)
        kept.clear()
    grab.close = close
    return grab
