# Fast mode: the game's own stash search says whether an orb hit. A pretend game with a screen draws what the real one draws (looked up in PoE1 3.30.0f,
# 25 Dec 2026): a gold line around the item while the search matches it, right beside those of its neighbours, a box with the item's text, a glow after every
# orb, a search box under the stash with a blinking cursor. The clock is a pretend one too, so a run of minutes takes a moment. Run: python tests/smoke_fast.py
import os

HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins for tkinter, the pretend game and the started program come from smoke_app.py
exec(open(os.path.join(HERE, "smoke_app.py"), encoding="utf-8").read().replace("__file__", repr(os.path.join(HERE, "smoke_app.py")))
     .split('\nHIT = "12% increased Pack Size"\n')[0])
import itertools
import random
import re
import threading as threads
import poe1_fast as FM
m.Slot.AGAIN = SHIPPED                       # the clock is a pretend one: the waits that players get
ok = 0
GOLD = bytes((115, 175, 224))


# ---------------------------------------------------------------- the picture part: finding the line, reading it
def paint(w, h, frames=(), dots=()):
    b = bytearray(b"\x10\x20\x10\x00" * (w * h))
    for x1, y1, x2, y2, col in frames:
        for x in range(x1, x2 + 1):
            for y in (y1, y2):
                b[(y * w + x) * 4:(y * w + x) * 4 + 3] = col
        for y in range(y1, y2 + 1):
            for x in (x1, x2):
                b[(y * w + x) * 4:(y * w + x) * 4 + 3] = col
    for x, y in dots:
        b[(y * w + x) * 4:(y * w + x) * 4 + 3] = b"\xff\xff\xff"
    return bytes(b)


W_, H_ = 400, 420
near_ = [(5 + 60 * i, 5 + 60 * j, 55 + 60 * i, 55 + 60 * j, GOLD) for i in range(6) for j in range(6)
         if not (55 + 60 * i > 110 and 5 + 60 * i < 235 and 55 + 60 * j > 80 and 5 + 60 * j < 315)]             # the cells beside it
staff_ = [(150, y) for y in range(100, 280)]                                     # bright art that greys out, too: a straight staff
mine_ = (120, 90, 227, 305, GOLD)
check(FM.frame_around(paint(W_, H_, near_ + [mine_], staff_), paint(W_, H_), W_, H_, 170, 250) == (120, 90, 227, 305), "the line around a big item")
check(FM.frame_around(paint(W_, H_, near_), paint(W_, H_), W_, H_, 30, 30) == (5, 5, 55, 55), "a small cell between others")
check(FM.frame_around(paint(W_, H_, near_), paint(W_, H_), W_, H_, 390, 410) is None and FM.frame_around(paint(W_, H_), paint(W_, H_), W_, H_, 100, 100) is None, "no line: an item in the inventory")
holes = bytearray(paint(W_, H_, [mine_]))
for y in range(200, 215):
    holes[(y * W_ + 227) * 4:(y * W_ + 227) * 4 + 4] = b"\x10\x20\x10\x00"
check(FM.frame_around(bytes(holes), paint(W_, H_), W_, H_, 170, 250) == (120, 90, 227, 305), "something lies over a bit of it")
for size_, apart, thick in itertools.product((30, 52), (0, 1, 2, 4), (1, 2)):       # a full tab where everything is lit: only the item's own line counts
    step_ = size_ + apart + 1
    cells_ = {(i, j): (6 + i * step_, 6 + j * step_, 6 + i * step_ + size_, 6 + j * step_ + size_) for i in range(6) for j in range(6)}
    tab_ = paint(W_, H_, [(x1 + t, y1 + t, x2 - t, y2 - t, GOLD) for x1, y1, x2, y2 in cells_.values() for t in range(thick)])
    for i, j in ((0, 0), (2, 3), (5, 5), (0, 3)):
        x1, y1, x2, y2 = cells_[i, j]
        got_ = FM.frame_around(tab_, paint(W_, H_), W_, H_, (x1 + x2) // 2 + 3, (y1 + y2) // 2 - 4)
        check(got_ and all(abs(p - q) < thick for p, q in zip(got_, cells_[i, j])), f"a full tab, cells of {size_}, {apart} apart, line {thick} thick: {got_} for {cells_[i, j]}")
close_ = [(120, 30, 227, 88, GOLD), (229, 90, 336, 305, GOLD), (11, 90, 118, 305, GOLD), (120, 307, 227, 365, GOLD)]          # lit cells right beside it, 2 points away
for more_ in ([], close_):
    whole_ = paint(W_, H_, [mine_] + more_)
    check(FM.frame_around(whole_, paint(W_, H_), W_, H_, 170, 250) == (120, 90, 227, 305), f"the line around it, {len(more_)} lit cells beside it")
    for cx_, cy_ in ((120, 90), (227, 90), (120, 305), (227, 305)):                 # a letter or a sparkle lies over a corner
        for size_ in (1, 2, 3):
            b_ = bytearray(whole_)
            for x in range(cx_ - size_ + 1, cx_ + size_):
                for y in range(cy_ - size_ + 1, cy_ + size_):
                    b_[(y * W_ + x) * 4:(y * W_ + x) * 4 + 4] = b"\x10\x20\x10\x00"
            got_ = FM.frame_around(bytes(b_), paint(W_, H_), W_, H_, 170, 250)
            check(got_ == (120, 90, 227, 305), f"something of {size_} points lies over the corner {cx_}, {cy_}, {len(more_)} lit cells beside it ({got_})")
# the first column of a tab: the game draws no line on the left there (3.30.0f, 25 Dec 2026). Every side, as if it were the missing one
def open_(box, side, others=(), dots=(), hidden=()):
    x1, y1, x2, y2 = box
    b_ = bytearray(paint(W_, H_, [(*box, GOLD), *others], dots))
    gone_ = {"left": [(x1, y) for y in range(y1 + 1, y2)], "right": [(x2, y) for y in range(y1 + 1, y2)], "top": [(x, y1) for x in range(x1 + 1, x2)], "bottom": [(x, y2) for x in range(x1 + 1, x2)]}
    for x, y in [*(gone_[side] if side else ()), *hidden]:
        b_[(y * W_ + x) * 4:(y * W_ + x) * 4 + 4] = b"\x10\x20\x10\x00"
    return FM.frame_around(bytes(b_), paint(W_, H_), W_, H_, 170, 250)


x1, y1, x2, y2 = mine_[:4]
for side_ in ("left", "right", "top", "bottom"):
    check(open_(mine_[:4], side_) == mine_[:4], f"no line on the {side_} side: {open_(mine_[:4], side_)}")
    along_ = [(x, y_) for x in range(x1, x2) for y_ in (y1, y2)] if side_ in ("left", "right") else [(x_, y) for y in range(y1, y2) for x_ in (x1, x2)]
    q_ = random.Random(side_)
    for n_ in range(40):                                                          # letters lie over a part of the two lines beside the gap
        some_ = q_.sample(along_, len(along_) // 5)
        got_ = open_(mine_[:4], side_, hidden=some_)
        check(got_ and all(abs(p - q) <= 4 for p, q in zip(got_, mine_[:4])), f"no line on the {side_} side, and letters over the others: {got_}")
lit_, grey_ = GOLD + b"\0", bytes((15, 20, 15, 0))
line_ = FM.Line([4 * i for i in range(200)], lit_ * 200, grey_ * 200)
check(line_.read(lit_ * 200) == "lit" and line_.read(grey_ * 200) == "grey" and line_.read(lit_ * 100 + grey_ * 100) == "", "lit, grey, not sure")
for red in (83, 110, 138, 153):
    check(line_.read(bytes((red - 10, red - 8, red, 0)) * 200) == "grey", f"the pulse with an orb in hand isn't the light ({red})")
check(line_.read(bytes((110, 170, 204, 0)) * 200) == "lit", "a light that is a little darker")

# ---------------------------------------------------------------- what is typed
want = FM.wanted
check(want(["a", "b"]) == ('"a" "b"', True) and want(["a", "!b"]) == ('"a" "!b"', True) and want(["(?m)^a$"]) == ('"^a$"', True), "the regex as it is")
check(want(["a", "b", "c"], need=2) == ('"a|b" "a|c" "b|c"', True), f"two of three ({want(['a', 'b', 'c'], need=2)})")
check(want(["a", "b", "c", "!d"], need=1) == ('"a|b|c" "!d"', True) and want(["a", "b"], need=5) == ('"a" "b"', True), "one of three; as many as there are")
check(want(["a", "b", "!c"], one=True) == ('"a|b" "!c"', False) and want(["a"], one=True) == ('"a"', True), "one of them is enough to look at the item")
check(want(["x" * 250]) == ("", False) and want(["x" * 248])[1], "too long for the box")
long_ = [c * 30 for c in "abcdef"]
check(want(long_, need=3) == ('"' + "|".join(long_) + '"', False) and want([c * 60 for c in "abcdef"], need=3) == ("", False), "it doesn't fit: any of them, or nothing at all")
for n_ in range(1, 6):                       # n of m, checked by trying every item
    for need_ in range(1, n_ + 1):
        words_ = "abcde"[:n_]
        text_, exact_ = want(list(words_), need=need_)
        for k in range(2 ** n_):
            it_ = "".join(w for i, w in enumerate(words_) if k >> i & 1)
            check(exact_ and all(re.search(p, it_) for p in re.findall('"([^"]+)"', text_)) == (len(it_) >= need_), f"{need_} of {n_}: {text_} on {it_!r}")
# an item with one modifier, with room on the wanted side: its name says so
check(FM.room("Ruby Ring", "P") == ["^ruby ring of"] and FM.room("Ruby Ring", "S") == [". ruby ring$"] and FM.room("Ruby Ring", "PS") == ["^ruby ring of", ". ruby ring$"], "what the name of such an item looks like")
check(FM.room("Ruby Ring", "") == [] == FM.room("", "PS") and FM.room("Maelstr\u00f6m Staff (Old)", "P") == ["^maelstr.m staff .old. of"], "no side, no name; letters that could mean something else")
check(want(["a", "!c"], also=["^r of"]) == ('"a|^r of" "!c"', False) and want(["a", "!c"], also=[]) == ('"a" "!c"', True), "the search with it, and without")
check(want(["x" * 240], also=["^ruby ring of"]) == ('"' + "x" * 240 + '"', True), "no room in the search box: the regex alone")
seen_ = 0
for base_ in sorted({b_ for c_ in m.horti_data()["c"].values() for v_ in c_["v"] for b_ in v_[1] if not b_.startswith("Enchant:")}):
    for name_, room_ in ((f"Virile {base_}", "S"), (f"Beetle's {base_}", "S"), (f"{base_} of the Yeti", "P"), (f"{base_} of Skill", "P"), (f"Virile {base_} of the Yeti", ""), (base_, "")):
        for side_ in "PS":
            on_ = any(re.search(p_, f"Item Class: {base_.split()[-1]}s\nRarity: Magic\n{name_}\n--------\nItem Level: 84\n", re.I | re.M) for p_ in FM.room(base_, side_))
            seen_ += 1
            if on_ != (side_ == room_):
                check(False, f"{name_!r}, room for {side_}: {on_}")
check(seen_ > 9000, f"right for every base in the game ({seen_} names)")
check(FM.by_name(["Doom Loop", "Ruby Ring"]) == ['"Doom Loop"', '"Doom"'] and FM.by_name(["Maelstr\u00f6m's Staff (Old)"]) == ['"Maelstr\u00f6m\'s Staff .Old."', '"Maelstr\u00f6m"'], "the item's own name, and its longest word")
check(FM.by_name(["<<set:MS>><<set:M>>\u041e\u0433\u043d\u0435\u043d\u043d\u043e\u0435 \u043a\u043e\u043b\u044c\u0446\u043e"]) == ['"\u041e\u0433\u043d\u0435\u043d\u043d\u043e\u0435 \u043a\u043e\u043b\u044c\u0446\u043e"', '"\u041e\u0433\u043d\u0435\u043d\u043d\u043e\u0435"']
      and FM.by_name(["\u7ea2\u7389\u6212\u6307"]) == ['"\u7ea2\u7389\u6212\u6307"'] and FM.by_name([]) == [] and len(FM.by_name(["x y" * 100])[0]) <= FM.BOX, "Russian with its marks, Chinese, no name, a very long one")
check(FM.control(["a", "!b", "c|d"], lambda p: p == "b") == ['"!a" "b" "!c|d"'], "the control: the same parts, each true for the item now")
check([len(x) for x in FM.control(["y" * 120, "z" * 120, "w" * 120], lambda p: False)] == [247, 123], "in two parts when it's long")
check([FM.speed_words(i) for i in (1, 3, 7)] == ["1 orb a second", "3 orbs a second", "No limit"] and FM.gap(7) == 0 and FM.gap(0) == 1 and abs(FM.gap(3) - 1 / 3) < 1e-9, "the slider's words")
for n_, speed_, words_ in ((500, 3, "500 orbs in about 3 minutes"), (500, 7, "500 orbs in about 90 seconds"), (1, 1, "1 orb in a few seconds"), (20, 2, "20 orbs in about 10 seconds"),
                           (300, 1, "300 orbs in about 5 minutes"), (100000, 1, "100,000 orbs in about 28 hours"), (10000, 2, "10,000 orbs in about 1.5 hours")):
    check(FM.how_long(n_, speed_) == words_, f"how long: {FM.how_long(n_, speed_)}")
check([FM.how_long(500, 3, x_) for x_ in (0, 50, 125, 250)] == [f"500 orbs in about {n_} minutes" for n_ in (3, 4, 6, 9)], f"longer when it stops for other orbs ({[FM.how_long(500, 3, x_) for x_ in (0, 50, 125, 250)]})")

# ---------------------------------------------------------------- a pretend game with a screen
SW, SH = 1500, 700                                                                # its window
ORB_, ITEM_, CELL, OTHER_ = (60, 300), (220, 330), (190, 240, 260, 380), (400, 330)      # OTHER_: another item of the player's
AREA = (269, 570, 403, 594)                                                       # its search box
MAIN = threads.current_thread()


DOTS = {}


class Clock:
    now = 1000.0


def nap(s):
    if threads.current_thread() is not MAIN:                                      # the program's own watchers sleep for real
        return time.sleep(min(s, .05))
    Clock.now += max(s, 0.0005)
    GAME[0].tick()


MAP_ = "Item Class: Maps\nRarity: Rare\nDread Instigation\nCrypt Map\n--------\nMap Tier: 16\n--------\nItem Level: 83\n--------\n{}\n"
MAGIC_ = "Item Class: Rings\nRarity: Magic\n{1} Ruby Ring\n--------\nItem Level: 84\n--------\n{{ Implicit Modifier \u2014 Fire }}\n+24(20-30)% to Fire Resistance (implicit)\n--------\n{0}\n"
RARE_ = "Item Class: Rings\nRarity: Rare\nDoom Loop\nRuby Ring\n--------\nItem Level: 84\n--------\n{{ Implicit Modifier \u2014 Fire }}\n+24(20-30)% to Fire Resistance (implicit)\n--------\n{0}\n"


def mod(side, name, tier, line):
    return f'{{ {side} Modifier "{name}" (Tier: {tier}) }}\n{line}'


LIFE_ = mod("Prefix", "Virile", 1, "+75(70-79) to maximum Life")
COLD_ = mod("Suffix", "of the Yeti", 4, "+30(30-35)% to Cold Resistance")


def map_text(k, hit):
    return MAP_.format("\n".join([f"{80 + k * 7 % 9}% increased Monster Life", f"Monsters deal {90 + k % 13}% extra Damage as Fire"] + ["Area has patches of Burning Ground"] * (k % 2) +
                                 ["+20% increased Pack Size"] * hit))


def magic_text(k, hit):
    if hit:
        return MAGIC_.format(LIFE_, "Virile")
    return MAGIC_.format(mod("Suffix", "of the Fox", 6, f"+{23 + k % 5}(23-27) to Dexterity") if k % 2 else mod("Prefix", "Flame", 5, f"Adds {2 + k % 7}(2-8) to 13(12-15) Fire Damage to Attacks"), "Flame")


def rare_text(k, hit):
    return RARE_.format("\n".join([mod("Prefix", "Azure", 7, f"+{40 + k * 3 % 9}(40-49) to maximum Mana"), mod("Suffix", "of Skill", 3, f"{5 + k % 3}(5-7)% increased Attack Speed")] + [LIFE_] * hit))


class Screen:
    """An orb stack and an item in the stash, and the screen. text(k, hit): the item after k orbs. hits: at which orbs the wanted mod is there. lag: orb
    number -> seconds until its roll shows. deaf: clicks the game misses. blink: does the box vanish for a moment when a roll comes? (Not in 3.30.0f.) same: orbs
    that give the roll before once more. at: click number -> what happens at that moment. inventory: nothing lights up there. closed: the stash isn't open.
    blind: the screen can't be read. beside: (column, row) -> the text of the item that far from it in a full tab of small items: their lines are right
    beside its own, and light up by their own text. together: the number on the stack changes with the item (3.30.0f), not at the click. first: the item is in
    the first column of the tab, where the game draws no line on the left."""
    def __init__(self, text=rare_text, hits=(12,), stack=400, name="Chaos Orb", lag=None, deaf=(), blink=False, same=(), at=None, inventory=False, closed=False, blind=False, beside=None, together=True,
                 first=False):
        self.make, self.hits, self.stack, self.name, self.lag, self.deaf, self.blink, self.same = text, set(hits), stack, name, lag or {}, set(deaf), blink, set(same)
        self.events, self.inventory, self.closed, self.blind, self.beside = at or {}, inventory, closed, blind, beside
        self.cell, self.drawn, self.together = (205, 315, 235, 345) if beside else CELL, {}, together
        self.mouse, self.held, self.used, self.lefts, self.shown, self.wait = (900, 600), False, 0, 0, 0, []
        self.search, self.focus, self.gone_until, self.glow_until, self.lifted, self.chat, self.rolled_over = "", False, 0, 0, False, False, 0
        self.times, self.searches, self.copies, self.looks, self.others, self.steps, self.extra = [], [], 0, 0, [], 0, lambda: None
        self.spot, self.stray, self.wrong = not closed, 0, 0                                    # spot: the item is in the stash (closed from the start: it's in the inventory)
        self.first, self.caret_until, self.alt_until, self.nudged, self.corner, self.late, self.drag = first, 0, 0, False, False, [], 0
        self.nameless = self.swallowed = False                                                   # Ctrl+C leaves out the names of the modifiers; another program has Ctrl+Alt+C

    def near(self, p):
        return abs(self.mouse[0] - p[0]) <= 4 and abs(self.mouse[1] - p[1]) <= 4

    def text(self, k=None):
        k = self.shown if k is None else k
        while k in self.same:
            k -= 1
        return self.make(k, k in self.hits)

    def tick(self):
        self.steps += 1
        self.extra()
        for t, k in list(self.wait):
            if Clock.now >= t:
                self.wait.remove((t, k))
                self.shown = max(self.shown, k)
                self.gone_until, self.glow_until = Clock.now + .016 if self.blink else 0, Clock.now + .42

    def click(self, *args, button="left", **k):
        self.tick()
        events.append((button, frozenset(keys_down)))
        if button == "right":
            self.held = self.near(ORB_) and self.stack > 0 and "shift" not in keys_down
            return
        self.lefts += 1
        self.events.get(self.lefts, lambda: None)()
        if self.near(OTHER_):
            self.wrong += self.held
        if not self.near(ITEM_):
            return
        if self.closed and self.spot:
            self.stray += 1                                                      # the stash was closed: the click lands in the game world
            return
        self.focus = False                                                       # a click outside of the search box leaves it
        if self.held and self.lefts not in self.deaf:
            self.times.append(Clock.now)
            if self.shown in self.hits or any(k_ in self.hits for _t, k_ in self.wait):
                self.rolled_over += 1
            self.stack, self.used = self.stack - 1, self.used + 1
            self.held = "shift" in keys_down and self.stack > 0
            self.wait.append((Clock.now + self.lag.get(self.used, .15), self.used))                # .114 to .217 s
        elif not self.held and "shift" not in keys_down:
            self.lifted = True

    def over(self, k):
        """Nothing is typed after the stop key or the corner. (The last roll may still be copied.)"""
        if (a.stop_event.is_set() or self.corner) and k not in ("ctrl", "shift", "alt", "c"):
            self.late.append(k)

    def down(self, k):
        self.tick()
        self.over(k)
        keys_down.add(k)
        ctrl = "ctrl" in keys_down
        if ctrl and k == "f" and not self.closed:
            self.focus = True
        elif ctrl and k == "v" and self.focus:
            self.search = clip["text"]
            self.searches.append(self.search)
        elif ctrl and k == "c":
            self.copies += 1
            if self.focus:
                clip["text"] = self.search                                       # the box keeps the keys to itself
            elif self.closed and self.spot:
                pass
            elif self.near(ORB_) and self.stack > 0:
                clip["text"] = currency(self.name, self.stack + len(self.wait) * self.together)
            elif self.near(ITEM_) and not self.lifted:
                self.nudged = not self.nudged                                    # the box is drawn anew: a line of it can end up one point beside its old place
                t = self.text()
                if self.nameless == "always" or "alt" not in keys_down and self.nameless:
                    t = "\n".join(ln for ln in m.without_ranges(t).splitlines() if not ln.startswith("{"))
                if "alt" not in keys_down or not self.swallowed:
                    clip["text"] = t                                             # Ctrl+C gives the same text as Ctrl+Alt+C (3.30.0f)

    def up(self, k):
        if k == "shift":
            self.held = False
        if k == "alt" and k in keys_down:
            self.alt_until = Clock.now + .07 + self.drag                         # still in the first picture after a copy (12% of the copies)
        keys_down.discard(k)

    def press(self, k):
        self.over(k)
        if k == "enter":
            self.chat = self.chat or not self.focus                              # without the box it opens the chat
            self.caret_until = Clock.now + .083 if self.focus else 0             # the cursor doesn't go away at once
            self.focus = False
        elif k in ("delete", "backspace") and self.focus:
            self.search = ""

    def sees(self):
        """The item's text as the game's search has it."""
        return "\n".join(ln for ln in m.without_ranges(self.text()).splitlines() if not ln.startswith(("{", "(")))

    def searched(self):
        """The text that the search goes through."""
        return self.sees()

    def lit(self, text=None):
        if not self.search or self.inventory or self.closed or "(?" in self.search:
            return False
        text = self.searched() if text is None else text
        return all(bool(re.search(p.lstrip("!"), text, re.I | re.M)) != p.startswith("!") for p in re.findall('"([^"]+)"', self.search))

    def grab(self, box):
        """The screen as the game draws it. One look takes one refresh."""
        nap(.0167)
        self.looks += 1
        l, t, r, b = box
        w = r - l
        if self.blind:
            return bytes(w * (b - t) * 4) if self.blind != "gone" else None
        rows = [bytearray(x) for x in self.drawn.get((box, self.search), [b"\x10\x20\x10\x00" * w] * (b - t))]

        def put(x, y, col):
            if l <= x < r and t <= y < b:
                rows[y - t][(x - l) * 4:(x - l) * 4 + 3] = col

        def letters(x0, y0, text, wide=330, nudged=False):
            for i, ln in enumerate(text.splitlines()):
                if (ln, wide) not in DOTS:
                    q = random.Random(ln)
                    DOTS[ln, wide] = [(q.randrange(wide), q.randrange(14)) for _ in range(200)]
                top = y0 + 24 * i + (nudged and i == 2) - t
                for x, y in DOTS[ln, wide]:
                    if 0 <= y + top < b - t and l <= x + x0 < r - 1:
                        rows[y + top][(x + x0 - l) * 4:(x + x0 - l) * 4 + 8] = b"\xff\xb0\xb0\0\xff\xb0\xb0\0"
        if self.beside and not self.closed and (box, self.search) not in self.drawn:
            for dx, dy in itertools.product(range(-4, 5), range(-5, 6)):
                if (dx or dy) and not (self.first and dx < 0):
                    u1, v1, u2, v2 = (p + 31 * q for p, q in zip(self.cell, (dx, dy, dx, dy)))
                    col = GOLD if self.lit(self.beside(dx, dy)) else bytes((7, 33, 15))
                    for x in range(u1, u2 + 1):
                        put(x, v1, col), put(x, v2, col), put(u1, v1 + x - u1, b"\x10\x20\x10" if self.first and not dx else col), put(u2, v1 + x - u1, col)
            self.drawn[box, self.search] = [bytes(x) for x in rows]
        if not self.closed:
            x1, y1, x2, y2 = self.cell
            red = 83 + int(70 * abs((Clock.now / .65) % 2 - 1)) if self.held else 90 if Clock.now < self.glow_until else 15        # it pulses while an orb is in hand
            col = GOLD if self.lit() else bytes((red // 2, max(33, red - 8), red))
            for x in range(x1, x2 + 1):
                put(x, y1, col), put(x, y2, col)
            for y in range(y1, y2 + 1):
                put(x2, y, col)
                if not self.first or y in (y1, y2):
                    put(x1, y, col)
            if self.search:
                letters(AREA[0], AREA[1] + 4, self.search, AREA[2] - AREA[0] - 9)
            if self.focus and int(Clock.now / .5) % 2 or Clock.now < self.caret_until:       # the cursor behind the words
                for y in range(AREA[1] + 3, AREA[1] + 20):
                    put(AREA[2] - 5, y, b"\xff\xb0\xb0"), put(AREA[2] - 4, y, b"\xff\xb0\xb0")
        if self.near(ITEM_) and not self.lifted and Clock.now >= self.gone_until and not (self.closed and self.spot):          # the item's box, with Alt the long one
            letters(300 if self.held else 40, 20, self.text() if "alt" in keys_down or Clock.now < self.alt_until else self.sees(), nudged=self.nudged)
        if self.near(OTHER_):                                                    # its box covers more or less the same part of the screen
            letters(300, 20, self.make(77, False) + "\nSomething else\nand more of it")
        q = random.Random(int(Clock.now * 60))                                   # a torch in the game world
        for _ in range(12):
            put(1200 + q.randrange(60), 200 + q.randrange(60), b"\x40\xc0\xff")
        for x, y in self.others:
            put(x, y, b"\xff\xff\xff")
        return b"".join(bytes(x) for x in rows)


pg.keyDown, pg.press = lambda k: GAME[0].down(k), lambda k, *x, **y: GAME[0].press(k)


def key_up_(k):
    GAME[0].up(k)


pg.keyUp = key_up_
pg.moveTo = lambda x=None, y=None, *x_, **k: setattr(GAME[0], "mouse", (x, y))
pg.position = lambda: GAME[0].mouse
m.shift_down = lambda: "shift" in keys_down
m.FM.screen = lambda: (lambda box: GAME[0].grab(box))
m._game_rect = lambda: (0, 0, SW, SH)
m.own_windows = lambda: []
m.time.time = m.time.perf_counter = lambda: Clock.now
m.time.sleep = nap
m._tracked = None
a.vars["overlay_hud"].set(False)
LOG, SEEN = [], []


def go(page, game, fast=True, speed=7, regex=None, **more):
    """A run of one page on a pretend game. (did it hit?, orbs it says, orbs the game used)"""
    GAME[0], m._real_click = game, game.click
    a.stop_event.clear(), a.pause_event.clear(), events.clear(), keys_down.clear()
    while not a.q.empty():
        a.q.get_nowait()
    go.left = []                                                                  # what is in the search box when the app hears that the run is over
    a.q.put = lambda x, *y, **z: (go.left.append(game.search) if x[0] in ("match", "done") or x[1:2] == ("done",) else None, type(a.q).put(a.q, x, *y, **z))
    base = {"hold": True, "stall": 3, "dmin": 0.0, "dmax": 0.0, "countdown": 0, "fast": fast, "gap": FM.gap(speed), "focus": True}
    if page == "map":
        rx = regex or '"pack size"'
        cfg = dict(base, chaos=ORB_, map=ITEM_, max_rolls=60, mode="single", inv1=(0, 0), inv2=(110, 40), cols=12, rows=5, per_map=20, slots=set(), debug=False, pre="Any", suf="Any",
                   wp="Off", ws="Off", wmode="Either", wpieces=[])
        a._run(m.parse_terms(rx)[0], dict(cfg, **more))
    elif page == "alt":
        rx = regex or '"maximum life"'
        a.craft.counts = dict.fromkeys(m.CRAFT_COUNT_KEYS, 0)
        cfg = dict(base, hold_alt=True, slots=[("Item", ITEM_, None)], max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 60), action="stop", prep=False, regex=rx, final_regex="", settle=0, settle_p=0,
                   settle_s=0, sides="", have={}, budget=None, adv=True, smart=False, target_class="Rings", orb_check=False, orbs=dict.fromkeys(m.CRAFT_COUNT_KEYS, ORB_))
        a.craft._run(m.parse_terms(rx, m.craft_match_text)[0], [], dict(cfg, **more))
    else:
        rx = regex or '"maximum life"'
        cfg = dict(base, ess=ORB_, scour=(30, 30), item=ITEM_, max=60, adv=True, regex=rx, settle=0, mode="direct", chaos=True, fx_on=False, budget=None)
        a.essence._run(m.parse_terms(rx, m.craft_match_text)[0], dict(cfg, **more))
    SEEN[:] = []
    while not a.q.empty():
        SEEN.append(a.q.get_nowait())
    LOG[:] = [str(x[1] if x[0] == "log" else x[2]) for x in SEEN if x[0] == "log" or x[1:2] == ("log",)]
    flat = [" ".join(str(y) for y in x) for x in SEEN]
    end = next((x for x in reversed(SEEN) if x[0] in ("match", "done") or x[1:2] == ("done",)), ("none",))
    said = " ".join(str(x) for x in end)
    counts = {"map": [x[1] for x in SEEN if x[0] == "rolls"], "alt": [a.craft.counts["alt"]], "chaos": [x[2] for x in SEEN if x[1:2] == ("counts",)]}[page]
    go.said, go.flat = said, flat
    what = f"{page} {game.about} fast={fast} speed={speed} {regex or ''} {more or ''}"
    check(not keys_down and not game.lifted and not game.held, f"{what}: no key down, nothing on the mouse, the item in its place ({keys_down}, {game.lifted}, {said})")
    check(not game.rolled_over, f"{what}: never an orb on an item that hit ({said}, {game.used} used, {LOG})")
    check(not game.chat, f"{page}: the chat never opens")
    check(not game.late, f"{what}: nothing is typed after the stop key or the corner ({game.late}, {go.said})")
    hit = {"map": end[0] == "match", "alt": "target hit" in said, "chaos": "Matched after" in said or "already matches" in said}[page]
    return hit, (counts or [0])[-1], game.used


PAGES_ = {"map": dict(text=map_text), "alt": dict(text=magic_text, name="Orb of Alteration"), "chaos": dict(text=rare_text)}


def corner():
    GAME[0].corner = True
    raise pg.FailSafeException("corner")


def game(page, **k):
    g = Screen(**dict(PAGES_[page], **k))
    g.about = k
    return g


def on():
    return any("Fast mode is on" in x for x in LOG)


def off_why():
    return next((x for x in LOG if "Fast mode is off" in x), "")


# ----- a full tab: the items beside it light up as well, by their own text. The app took several of them for one item and didn't see a hit (found 2026-12-25)
for page in PAGES_:
    other_ = lambda k, hit: "\n".join(ln for ln in m.without_ranges(PAGES_[page]["text"](k, hit)).splitlines() if not ln.startswith(("{", "(")))
    for what_, has_ in (("nothing you want", lambda dx, dy: False), ("all of it", lambda dx, dy: True), ("some have it", lambda dx, dy: (dx + dy) % 2), ("one column has it", lambda dx, dy: dx == 0)):
        got = go(page, game(page, hits=(9,), beside=lambda dx, dy: other_(20 + 7 * dx + dy, has_(dx, dy))))
        check(got == (True, 9, 9) and on() and not off_why(), f"{page}: a full tab, beside it {what_} ({got}, {go.said}, {LOG})")
    got = go(page, game(page, hits=(9,), beside=lambda dx, dy: other_(0, False)))         # and with the very same name
    check(got == (True, 9, 9) and on() and not off_why(), f"{page}: a full tab of items with the same name ({got}, {go.said}, {LOG})")

# ----- seen in the real game on 25 Dec 2026 (3.30.0f)
NAME_ = [(310 + x, 22 + y) for x in range(12) for y in range(6)]
for page in PAGES_:
    other_ = lambda k, hit: "\n".join(ln for ln in m.without_ranges(PAGES_[page]["text"](k, hit)).splitlines() if not ln.startswith(("{", "(")))
    for beside_ in (None, lambda dx, dy: other_(20 + 7 * dx + dy, False), lambda dx, dy: other_(20 + 7 * dx + dy, (dx + dy) % 2)):
        got = go(page, game(page, hits=(9,), first=True, beside=beside_))
        check(got == (True, 9, 9) and on() and not off_why(), f"{page}: the first column of a tab has no line on the left ({got}, {go.said}, {LOG})")
    for wait_ in (0, .04, .08, .16, .3):                                          # the next orb landed on the hit: the app took a name in Discord's voice overlay for its roll
        def speaks():
            g_, t0 = GAME[0], Clock.now + wait_
            g_.extra = lambda: g_.others.__setitem__(slice(None), NAME_ * (Clock.now >= t0))
        got = go(page, game(page, hits=(9,), at={9: speaks}, lag={9: .4}))
        check(got == (True, 9, 9) and on(), f"{page}: a name lights up over the item's box {wait_} s after the click, before the roll that hits ({got}, {go.said}, {LOG})")
    for drag_ in (.03, .06, .075):                                                # a game that draws slowly: right after a copy it still shows what Alt shows, and that's no new roll
        for hit_ in (2, 26, 27):
            g = game(page, hits=(hit_,))
            g.drag = drag_
            got = go(page, g)
            check(got == (True, hit_, hit_) and on() and not off_why(), f"{page}: the item's box is drawn {drag_} s late after a copy, a hit at {hit_} ({got}, {go.said}, {LOG})")
    secs_ = []
    for same_ in ((), (7, 13)):
        t0 = Clock.now
        go(page, game(page, hits=(20,), same=same_))
        secs_.append(Clock.now - t0)
    check((secs_[1] - secs_[0]) / 2 < 3, f"{page}: the same roll once more takes {(secs_[1] - secs_[0]) / 2:.1f} s longer")
    got = go(page, game(page, hits=(50,), same=(7, 13, 20, 28, 34, 41)))
    check(got == (True, 50, 50) and not off_why(), f"{page}: six of them in one run are no reason to go the normal way ({got}, {LOG})")
    for lag_ in (1.2, 1.6, 2):                                                    # never seen, but the hit would be lost: the number on the stack changes long before the item does
        got = go(page, game(page, hits=(9,), lag={9: lag_}, together=False))
        check(got == (True, 9, 9), f"{page}: the stack's number changes at the click, and the item {lag_} s later ({got}, {go.said})")
    for wait_ in (.03, .08, .12, .2, .3, .45):                                    # the stop key in the middle of the typing: nothing of it follows any more (go() looks at that)
        g = game(page, hits=(9,))
        g.extra = lambda g_=g, t0=[None]: (t0.__setitem__(0, t0[0] or g_.focus and Clock.now + wait_), t0[0] and Clock.now >= t0[0] and a.stop_event.set())
        go(page, g)
        check(g.used == 0 and "topp" in go.said, f"{page}: the stop key {wait_} s after it went to the search box ({g.used}, {go.said})")
    # the end: the search box is empty, or the whole stash would stay grey. Not after the stop key or the corner: then no key is pressed any more
    lim_ = {"map": {"max_rolls": 9}, "alt": {"max": dict.fromkeys(m.CRAFT_COUNT_KEYS, 9)}, "chaos": {"max": 9}}[page]
    rx_ = {"map": '"pack size"'}.get(page, '"maximum life"')
    for what_, k_, more_ in (("a hit", dict(hits=(9,)), {}), ("the limit", dict(hits=()), lim_), ("an empty stack", dict(hits=(), stack=8), {}), ("a hit in the first column", dict(hits=(9,), first=True), {})):
        go(page, game(page, **k_), **more_)
        check(on() and GAME[0].search == "" and not GAME[0].focus and go.left == [""], f"{page}: {what_}: the search is gone, before the app says that the run is over ({GAME[0].search!r}, {go.left}, {go.said})")
    go(page, game(page, hits=(), at={9: a.stop_event.set}))
    check(GAME[0].search == rx_ and not GAME[0].focus, f"{page}: the stop key: the search stays ({GAME[0].search!r})")
    go(page, game(page, hits=(), at={9: corner}))
    check(GAME[0].search == rx_ and not GAME[0].focus, f"{page}: the corner: so it does ({GAME[0].search!r})")
    go(page, game(page, hits=(), at={9: lambda: setattr(GAME[0], "search", '"zzz"')}), **lim_)
    check(GAME[0].search == '"zzz"', f"{page}: words that the player typed stay ({GAME[0].search!r})")
    go(page, game(page, hits=(6,), closed=True))
    check(not GAME[0].chat and go.left == [""], f"{page}: no stash: nothing to empty ({go.said})")
for page in PAGES_:
    slow = go(page, game(page, hits=(30,)), fast=False)
    slow_copies, t0 = GAME[0].copies, Clock.now
    check(slow == (True, 30, 30) and not GAME[0].searches, f"{page}: the normal way ({slow}, {go.said})")
    t0 = Clock.now
    got = go(page, game(page, hits=(30,)))
    took = Clock.now - t0
    check(got == (True, 30, 30) and on(), f"{page}: Fast mode ends on the same orb ({got}, {go.said}, {LOG})")
    check(GAME[0].copies < slow_copies / 2, f"{page}: it hardly copies ({GAME[0].copies} times, not {slow_copies})")
    rx_ = {"map": '"pack size"'}.get(page, '"maximum life"')
    own_name = {"map": '"Dread Instigation"', "alt": '"Flame Ruby Ring"', "chaos": '"Doom Loop"'}[page]
    check(GAME[0].searches == [own_name, rx_.replace('"', '"!', 1), FM.NOTHING, rx_], f"{page}: what it types ({GAME[0].searches})")
    for hit_ in (1, 2, 3, 26, 27, 28, 52):                                       # the first orbs, and around the look it takes every 25 orbs
        check(go(page, game(page, hits=(hit_,))) == (True, hit_, hit_), f"{page}: a hit at orb {hit_} ({go.said}, {LOG})")
    check(go(page, game(page, hits=(0,)))[0] and not GAME[0].searches and GAME[0].used == 0, f"{page}: it has it already: not even a search")
    check(go(page, game(page, hits=(22,), blink=False)) == (True, 22, 22), f"{page}: no blink, the changed text tells ({go.said})")
    for blink_ in (True, False):
        check(go(page, game(page, hits=(20,), blink=blink_, same=(7, 13))) == (True, 20, 20), f"{page}: the same roll again ({blink_}, {go.said}, {LOG})")
    for lag_ in (.4, 1.2, 1.7, 2.3):
        for orb_ in (9, 6):
            for fast_ in (True, False):                                          # the normal way took a late answer for a missed click: the next orb hit the new roll (found 2026-12-25)
                check(go(page, game(page, hits=(9,), lag={orb_: lag_}), fast=fast_) == (True, 9, 9), f"{page}: orb {orb_} answers after {lag_} s, fast {fast_} ({go.said}, {GAME[0].used}, {LOG})")
    for fast_ in (True, False):
        for k_ in (dict(hits=(9,), lag={9: 5.2}), dict(hits=(9,), lag={8: 5.2}), dict(hits=(1,), lag={1: 2.5}), dict(hits=(9,), lag={9: 5.2, 5: 2}, deaf=(3,), together=True)):
            check(go(page, game(page, **k_), fast=fast_) == (True, k_["hits"][0], k_["hits"][0]), f"{page}, fast {fast_}: a very slow answer, {k_} ({go.said}, {GAME[0].used}, {LOG})")
    for fast_ in (True, False):
        check(go(page, game(page, hits=(9,), deaf=(4, 7)), fast=fast_) == (True, 9, 9), f"{page}: clicks the game misses, fast {fast_} ({go.said}, {GAME[0].used}, {LOG})")

    # ----- limits, the stack, the stop key, pause, the corner, another window
    lim_ = {"map": {"max_rolls": 17}, "alt": {"max": dict.fromkeys(m.CRAFT_COUNT_KEYS, 17)}, "chaos": {"max": 17}}[page]
    check(go(page, game(page, hits=()), **lim_) == (False, 17, 17), f"{page}: the orb limit holds ({GAME[0].used}, {go.said})")
    got = go(page, game(page, hits=(), stack=8))
    check(got[2] == 8 and not got[0] and "0 left" not in go.said, f"{page}: the stack is empty after 8 ({got}, {go.said})")
    check(not go(page, game(page, hits=(), at={9: a.stop_event.set}))[0] and GAME[0].lefts == 9 and "topp" in go.said, f"{page}: the stop key, not one click more ({GAME[0].lefts}, {go.said})")

    got = go(page, game(page, hits=(), at={9: corner}))
    check(not got[0] and GAME[0].lefts == 9 and "abort" in go.said.lower(), f"{page}: the mouse in the corner ends it ({GAME[0].lefts}, {go.said})")

    def pause(typing=True):
        a.pause_event.set()
        g_ = GAME[0]
        g_.paused_at, g_.until = g_.lefts, Clock.now + 3

        def wait_():
            if a.pause_event.is_set() and Clock.now > g_.until:
                check(g_.lefts == g_.paused_at and "shift" not in keys_down, f"paused: no click and no key ({g_.lefts}, {keys_down})")
                if typing:
                    g_.search = '"something else"'                              # the player used the search box meanwhile
                a.pause_event.clear()
        g_.extra = wait_
    check(go(page, game(page, hits=(15,), at={6: pause})) == (True, 15, 15) and GAME[0].paused_at == 6, f"{page}: paused after 6 ({go.said}, {GAME[0].used}, {LOG})")
    check(len(GAME[0].searches) == 8 and GAME[0].searches[-1] == rx_, f"{page}: ... and it types the search again ({GAME[0].searches})")
    got = go(page, game(page, hits=(20,), at={k: lambda: pause(False) for k in (3, 6, 9, 12, 15)}))
    check(got == (True, 20, 20) and len(GAME[0].searches) == 24 and not off_why(), f"{page}: five pauses: it looks for the item and types again after each, and stays on ({go.said}, {len(GAME[0].searches)}, {LOG})")
    front_ = [True]

    def away():
        front_[0], g_ = False, GAME[0]
        g_.away_at, g_.until = g_.lefts, Clock.now + 3

        def wait_():
            if not front_[0] and Clock.now > g_.until:
                check(g_.lefts == g_.away_at and "shift" not in keys_down, f"another window: no click and no key ({g_.lefts}, {keys_down})")
                front_[0] = True
        g_.extra = wait_
    focus_, m.game_in_focus = m.game_in_focus, lambda: front_[0]
    a.vars["focus_guard"].set(True)
    check(go(page, game(page, hits=(15,), at={6: away})) == (True, 15, 15) and GAME[0].away_at == 6, f"{page}: another window came to the front ({go.said}, {GAME[0].used}, {LOG})")
    m.game_in_focus = focus_

    # ----- somebody moves the mouse: no click anywhere else
    for to_ in ((900, 500), OTHER_):
        for speed_ in (7, 2):
            def shove():
                g_ = GAME[0]

                def once():
                    if g_.lefts == 6 and g_.shown == 6 and not getattr(g_, "moved", False):
                        g_.moved, g_.mouse = True, to_
                g_.extra = once
            g = game(page, hits=(15,), at={5: shove})
            check(go(page, g, speed=speed_) == (True, 15, 15) and g.moved and g.lefts <= 16 and not g.wrong, f"{page}: a hand on the mouse, {to_}, speed {speed_} ({go.said}, {g.lefts}, {g.wrong})")

    # ----- where it can't work the run goes on as before, and says why
    check(go(page, game(page, hits=(6,), inventory=True)) == (True, 6, 6) and "has to be in your stash" in off_why(), f"{page}: an item in the inventory ({go.said}, {LOG})")
    check(GAME[0].search == "" and not GAME[0].focus, f"{page}: the search box is empty again ({GAME[0].search})")
    check(go(page, game(page, hits=(6,), closed=True)) == (True, 6, 6) and off_why(), f"{page}: the stash isn't open ({go.said}, {LOG})")
    check(go(page, game(page, hits=(6,), blind=True)) == (True, 6, 6) and off_why(), f"{page}: the screen can't be read ({go.said}, {LOG})")
    check(go(page, game(page, hits=(6,)), hold=False) == (True, 6, 6) and not GAME[0].searches, f"{page}: without the orb in hand there is no Fast mode")
    got = go(page, game(page, hits=(6,)), regex=rx_[:-1] + '|(?=zz)zz"')
    check(got == (True, 6, 6) and "regex" in off_why(), f"{page}: a regex that the game's search doesn't know ({go.said}, {LOG})")
    got = go(page, game(page, hits=(6,)), regex=rx_[:-1] + "|" + "z" * 240 + '"')
    check(got == (True, 6, 6) and "250" in off_why() and not GAME[0].searches, f"{page}: a regex that doesn't fit in the box ({go.said}, {LOG})")

    # ----- the player types something else in the search box during the run: seen at the next look
    g = game(page, hits=(45,), at={9: lambda: setattr(GAME[0], "search", '"zzz"')})
    check(go(page, g) == (True, 45, 45) and g.searches[-1] == rx_ and len(g.searches) > 3, f"{page}: somebody changed the search ({go.said}, {g.searches}, {LOG})")

    # ----- a dry run clicks nothing and types nothing
    m.DRY["on"], m.DRY["clicks"], m.DRY["limit"], m.DRY["stop"] = True, 0, 6, a.stop_event.set
    go(page, game(page, hits=(3,)))
    check(GAME[0].used == GAME[0].lefts == 0 and not GAME[0].searches, f"{page}: a dry run ({GAME[0].lefts}, {GAME[0].searches})")
    m.DRY["on"] = False

    # ----- the speed: never two orbs closer together than the slider says, and hardly slower than that
    def gaps():
        return [y - x for x, y in zip(GAME[0].times, GAME[0].times[1:])]
    for speed_ in (1, 2, 3, 6):
        gap_ = FM.gap(speed_)
        check(go(page, game(page, hits=(33,)), speed=speed_) == (True, 33, 33) and min(gaps()) >= gap_ - 1e-6, f"{page}: {speed_} orbs a second at most, yet {min(gaps()):.3f} s ({go.said})")
        check(sorted(gaps())[len(gaps()) // 2] < gap_ + .025, f"{page}: speed {speed_} isn't much slower either ({sorted(gaps())[len(gaps()) // 2]:.3f} s)")
        for more_ in (dict(lag={6: 1.2}), dict(deaf=(4, 7)), dict(same=(3, 5)), dict(blink=False), dict(inventory=True)):
            check(go(page, game(page, hits=(9,), **more_), speed=speed_) == (True, 9, 9) and min(gaps()) >= gap_ - 1e-6, f"{page}: speed {speed_}, {more_} ({go.said}, {min(gaps()):.3f} s)")
    go(page, game(page, hits=(33,)))
    check(sorted(gaps())[len(gaps()) // 2] < .17, f"{page}: no limit ({sorted(gaps())[len(gaps()) // 2]:.3f} s an orb)")

    def during(n, what):
        """what happens .3 s after the n-th click, in the middle of the wait"""
        g_ = game(page, hits=())

        def later():
            t_ = Clock.now + .3

            def once():
                if t_ and Clock.now >= t_:
                    g_.extra = lambda: None
                    what()
            g_.extra = once
        g_.events = {n: later}
        return g_
    check(not go(page, during(6, a.stop_event.set), speed=1)[0] and GAME[0].lefts == 6, f"{page}: stopped while it waits ({GAME[0].lefts})")
    for speed_ in (1, 7):
        got = go(page, during(6, lambda: setattr(GAME[0], "closed", True)) if speed_ == 1 else game(page, hits=(), at={6: lambda: setattr(GAME[0], "closed", True)}), speed=speed_)
        check(not got[0] and GAME[0].stray <= (speed_ == 7) and go.said != "none", f"{page}: the stash was closed: no click into the game ({speed_}, {GAME[0].stray}, {go.said})")

# ---------------------------------------------------------------- what the game's search doesn't see: the names of a rare item's modifiers
def misses(rx, text):
    return m.search_misses(m.parse_terms(rx, m.craft_match_text)[0], text)


mag_, rar_ = magic_text(1, False), rare_text(1, False)
for rx_, on_magic, on_rare in (('"maximum life"', False, False), ('"virile"', False, True), ('"7. to maximum life"', False, False), ('"^virile"', False, True), ('"^of the yeti"', True, True),
                               ('"yeti$"', False, True), ('"^virile$"', True, True), ('"virile|to maximum life"', False, False), ('"!virile"', False, False), ('"!^virile$" "cold res"', False, False),
                               ('"!of the yeti" "maximum life"', False, False), ('"^.7. to maximum life$"', False, False)):
    check((misses(rx_, mag_), misses(rx_, rar_)) == (on_magic, on_rare), f"{rx_}: could a hit stay dark? magic {misses(rx_, mag_)}, rare {misses(rx_, rar_)}")
check(misses('"x"', "Item Class: Maps\nRarity: Rare\nX\nCrypt Map\n") is None, "an item whose modifiers aren't known")
CLUSTER_ = ("Item Class: Jewels\nRarity: {}\nCarrion Heart\nLarge Cluster Jewel\n--------\nItem Level: 84\n--------\nAdds 8 Passive Skills (enchant)\nAdded Small Passive Skills grant: "
            "Minions deal 10% increased Damage (enchant)\n--------\n1 Added Passive Skill is Feasting Fiends\n")
check([misses(rx_, CLUSTER_.format("Rare")) for rx_ in ('"feasting fiends"', '"sanguine"', '"maximum life"', '"^notable"')] == [False, True, False, True], "a cluster jewel: from the editor's list")
check(misses('"sanguine"', CLUSTER_.format("Magic").replace("Carrion Heart\nLarge", "Sanguine Large")) is False, "a magic one shows the name")
check(go("chaos", game("chaos", hits=(6,), text=lambda k, hit: rare_text(k, hit).replace("Ruby Ring", "Nonsense Ring").replace("Rings", "Gizmos"))) == (True, 6, 6) and "doesn't know what this item can roll" in off_why()
      and not GAME[0].searches, f"Chaos on an unknown base: the normal way ({go.said}, {LOG})")
check(go("chaos", game("chaos", hits=(6,)), regex='"virile"') == (True, 6, 6) and "name of a modifier" in off_why() and not GAME[0].searches, f"Chaos with a name: the normal way ({go.said}, {LOG})")
check(go("alt", game("alt", hits=(6,)), regex='"virile"') == (True, 6, 6) and on(), f"Alterations with a name: it's in the item's own name ({go.said}, {LOG})")

# ----- another program has Ctrl+Alt+C, whether Windows knows it or not: the run copies with Ctrl+C. When that leaves out the names it stops before the first orb and says
# why: it would roll past a hit that it knows by its name (numbers review 2026-12-25)
sv_taken = m.keys_taken
for page, fast_, known_, nameless_ in itertools.product(("alt", "chaos"), (False, True), (True, False), (False, True)):
    m.keys_taken = lambda shift: known_
    m.COPY_WAY.update(plain=False, ok=0.0)
    g = game(page, hits=(6,))
    g.swallowed, g.nameless = True, nameless_
    got = go(page, g, fast=fast_, regex='"virile"')
    check(got == ((False, 0, 0) if nameless_ else (True, 6, 6)), f"{page}, fast {fast_}: Ctrl+Alt+C is taken (Windows knows: {known_}), Ctrl+C without the names: {nameless_} ({got}, {go.said})")
    check(not nameless_ or ("Another program" if known_ else "names of the modifiers") in go.said + m.COPY_HINT[0], f"{page}: it says why ({go.said}, {m.COPY_HINT})")
m.keys_taken = sv_taken
m.COPY_WAY.update(plain=False, ok=0.0)
for page, fast_ in itertools.product(("alt", "chaos"), (False, True)):            # a game that never names them: a run by the stats' own text works, and the log says once what doesn't
    g = game(page, hits=(6,))
    g.nameless = "always"
    got = go(page, g, fast=fast_)
    check(got == (True, 6, 6) and sum("affix names cannot be matched" in x for x in LOG) == 1, f"{page}, fast {fast_}: no names in any copy ({got}, {LOG})")

# ----- two of three stats, and an avoided one
MODS_ = (LIFE_, COLD_, mod("Suffix", "of Skill", 3, "6(5-7)% increased Attack Speed"))


def some(k, hit):
    """Orb k brings one of the stats, a hit two."""
    return RARE_.format("\n".join([mod("Prefix", "Azure", 7, f"+{40 + k * 3 % 9}(40-49) to maximum Mana"), MODS_[k % 3]] + ([MODS_[(k + 1) % 3]] if hit else [])))


three_ = '"maximum life" "cold res" "attack speed"'
Screen.about = "its own item"
check(go("chaos", Screen(text=some, hits=(14,)), regex=three_, settle=2) == (True, 14, 14) and GAME[0].copies < 12 and GAME[0].searches[-1].count("|") == 3,
      f"two of three stats: only a real hit lights up ({go.said}, {GAME[0].copies}, {GAME[0].searches}, {LOG})")

# ----- the Annul / Exalt fix-up looks at every roll; several items; a budget; what the player has
check(go("chaos", game("chaos", hits=(6,)), fx_on=True, fx_keep=9, fx_pre=0, fx_suf=0, fx_ann=0, fx_exa=0, fx_miss=0, fx_annx=False, fx_ann_pos=[], fx_exa_pos=[])[0] and "fix-up" in off_why(), f"with the fix-up ({go.said}, {LOG})")
a.vars["c_price_alt"].set("2")                                                    # two for a Chaos Orb
got = go("alt", game("alt", hits=()), budget=6.0)
check(got[2] == 12 and "Budget reached" in go.said, f"a budget of 6 chaos at 0.5 each ({got}, {go.said})")
a.vars["c_price_alt"].set("")
check(go("alt", game("alt", hits=()), have={"alt": 9})[2] == 9, f"In stash says 9 ({go.said})")


# ----- two wanted stats and smart Augmentations: an item with one of them is looked at, the Augmentation brings the other
class Augs(Screen):
    """Alt + click with an Alteration in hand uses an Augmentation: on an item with one modifier it adds the other wanted one."""
    done = None

    def text(self, k=None):
        t = super().text(k)
        return t.replace(LIFE_, LIFE_ + "\n" + COLD_).replace("Virile Ruby Ring", "Virile Ruby Ring of the Yeti") if self.done == self.shown else t

    def click(self, *args, button="left", **k):
        if button == "left" and "alt" in keys_down and self.near(ITEM_) and self.held:
            self.tick(), events.append((button, frozenset(keys_down)))
            self.augs = getattr(self, "augs", 0) + 1
            if COLD_ not in self.text():
                self.done, self.gone_until = self.shown, Clock.now + .016
            return
        super().click(*args, button=button, **k)


g = Augs(text=magic_text, hits=(11,), name="Orb of Alteration")
g.about, roll_ = "pair", g.rolled_over
def copy_spot_(app, pos, *x, **k):
    n_, name_ = getattr(GAME[0], "aug_stack", 9), {(30, 30): "Orb of Augmentation", (30, 60): "Orb of Scouring", (30, 90): "Orb of Transmutation"}.get(pos)
    return sv_copy(app, pos, *x, **k) if not name_ else setattr(GAME[0], "mouse", pos) or (currency(name_, n_) if n_ > 0 else "")


sv_copy, m.copy_spot = m.copy_spot, copy_spot_
orbs_ = dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, ORB_), augment=(30, 30))
got = go("alt", g, regex='"maximum life" "cold res"', smart=True, smart_pair=True, smart_open=True, orbs=orbs_)
check(got == (True, 11, 11) and g.augs == 1 and a.craft.counts["augment"] == 1 and g.searches[-1] == '"maximum life|cold res"' and on(), f"a pair: Alteration 11 brings one, the Augmentation the other ({got}, {go.said}, {LOG}, {g.searches})")
own_ = next(x for x in SEEN if x[1:2] == ("own",))
check(own_[5] == "smart Augmentations" and own_[3][0]["tries"] == 11 and own_[3][0]["hits"] == 1 and own_[3][0]["smart"]["pair"] and len(own_[3]) == 1, f"your own results: 11 tries, 1 hit ({own_[2:]})")


# ----- one wanted stat and smart Augmentations: an item with one modifier lights up too when the wanted one still has room (owner, 2026-12-25)
FOX_, FLAME_ = mod("Suffix", "of the Fox", 6, "+25(23-27) to Dexterity"), mod("Prefix", "Flame", 5, "Adds 4(2-8) to 13(12-15) Fire Damage to Attacks")


def ring(pre="", suf="", base="Ruby Ring"):
    """A magic ring with these modifiers, its name as the game makes it."""
    names = [re.search('"([^"]+)"', x)[1] if x else "" for x in (pre, suf)]
    return MAGIC_.replace("{1} Ruby Ring", "{1}").format("\n".join(x for x in (pre, suf) if x), " ".join(x for x in (names[0], base, names[1]) if x))


class OneStat(Screen):
    """Rolls as they come: of four, one has a suffix only, one a prefix only and two have both. An Augmentation, by Alt + click or from its own stack at
    (30, 30), fills the free side, with life at the rolls in `brings`. blind_name: the search doesn't see where a name starts and ends. type_line: it also has a line "Type: Ruby Ring".
    aug_stack: how many there are. deaf_aug: clicks with one that the game misses. other_key: Alt + click uses the Alteration in hand. elsewhere: Alt +
    click takes them from another stack."""
    def __init__(self, brings=(), blind_name=False, type_line=False, aug_stack=99, deaf_aug=(), other_key=False, elsewhere=False, **k):
        super().__init__(**dict(dict(text=None, name="Orb of Alteration"), **k))
        self.brings, self.filled, self.augs, self.wasted, self.blind_name, self.type_line, self.aug = set(brings), set(), 0, 0, blind_name, type_line, False
        self.aug_stack, self.deaf_aug, self.other_key, self.elsewhere, self.aug_clicks = aug_stack, set(deaf_aug), other_key, elsewhere, 0

    def text(self, k=None):
        k = self.shown if k is None else k
        while k in self.same:
            k -= 1
        n = k * 7 % 23                                                            # every roll another number
        fox, flame = FOX_.replace("+25", f"+{n + 10}"), FLAME_.replace("Adds 4", f"Adds {n + 2}")
        pre, suf = [("", fox), (flame, ""), (flame, fox), (flame, fox)][k % 4]
        if k in self.hits:
            pre = LIFE_
        if k in self.filled:
            pre, suf = pre or (LIFE_ if k in self.brings else flame), suf or fox
        return ring(pre, suf)

    def click(self, *args, button="left", **k):
        if button == "right" and self.near((30, 30)):
            self.tick(), events.append((button, frozenset(keys_down)))
            self.held, self.aug = False, "shift" not in keys_down and self.aug_stack > 0
            return
        if button == "right":
            self.aug = False                                                       # another orb is on the cursor now
        if button == "left" and self.near(ITEM_) and (self.aug or "alt" in keys_down and self.held and not self.other_key):
            self.tick(), events.append((button, frozenset(keys_down)))
            self.aug_clicks += 1
            if self.aug_clicks in self.deaf_aug:
                return
            self.aug_stack -= self.aug or not self.elsewhere
            self.aug, self.augs = False, self.augs + 1
            self.wasted += self.aug_stack < 0
            self.wasted += len(m.craft_item_sides(self.text())) != 1 or self.text().count("Suffix") != 1
            self.filled.add(self.shown)
            if self.shown in self.brings:
                self.hits.add(self.shown)
            self.gone_until = Clock.now + .016
            return
        super().click(*args, button=button, **k)

    def searched(self):
        t = self.sees()
        return ("Type: Ruby Ring\n" if self.type_line else "") + (t.replace("\n", " ") if self.blind_name else t)


smart_ = dict(regex='"to maximum life"', smart=True, smart_pair=True, smart_open=True, orbs=orbs_)
for brings_, hits_ in (((8,), ()), ((), (11,)), ((40,), ()), ((), (30,)), ((4, 8), ()), ((), (1,)), ((), (4,)), ((28,), (31,)), ((), (50,))):
    ends = []
    for fast_ in (False, True):
        g = OneStat(brings=brings_, hits=hits_)
        g.about = f"one stat, brings {brings_}, hits {hits_}"
        ends.append((go("alt", g, fast=fast_, **smart_), g.augs, a.craft.counts["augment"], a.craft.counts["alt"], next(x for x in SEEN if x[1:2] == ("own",))[3:]))
        check(not g.wasted and not g.aug and g.augs == a.craft.counts["augment"], f"{g.about}: an Augmentation only on an item with a suffix and no prefix, and each is counted ({g.augs}, {a.craft.counts})")
    n_ = min(brings_ + hits_)
    check(ends[0] == ends[1] and ends[1][0] == (True, n_, n_) and (on() or n_ == 1), f"{g.about}: the same orbs as the normal way ({ends}, {go.said}, {LOG})")
    check(g.augs == sum(1 for k_ in range(n_ + (n_ in brings_)) if k_ % 4 == 0), f"{g.about}: one for every item with a suffix only ({g.augs})")
# an item that is lit and not done (one of the two is on it, and no room for the other) gets its next orb the fast way as well
def pairs(k, hit):
    fox_ = mod("Suffix", "of the Fox", 6, f"+{23 + k % 5}(23-27) to Dexterity")
    return ring(LIFE_, COLD_ if hit else fox_) if hit or k % 2 else ring(mod("Prefix", "Flame", 5, f"Adds {2 + k % 7}(2-8) to 13(12-15) Fire Damage to Attacks"), fox_)


g = Screen(text=pairs, hits=(24,), name="Orb of Alteration")
g.about = "lit and not done"
got = go("alt", g, regex='"maximum life" "cold res"', smart=True, smart_pair=True, smart_open=True, orbs=orbs_)
check(got == (True, 24, 24) and on() and not off_why() and g.copies < 20, f"every second roll has one of two stats: each is read once, and the run goes on ({got}, {g.copies} copies, {go.said}, {LOG})")


class Low(OneStat):
    """A ring of item level 4: life goes up to +9 on it."""
    def text(self, k=None):
        return super().text(k).replace("Item Level: 84", "Item Level: 4").replace(LIFE_, mod("Prefix", "Hale", 10, "+9(3-9) to maximum Life")).replace("Virile", "Hale")


for fast_ in (False, True):
    g = Low(brings=(8,), hits=())                                                 # the list that the app went by has only the best tiers: no Augmentation was used at all (found in the game, 25 Dec 2026)
    g.about = "an item of a low level"
    got = go("alt", g, fast=fast_, **smart_)
    check(got == (True, 8, 8) and g.augs == a.craft.counts["augment"] == 3 and not g.wasted, f"{g.about}, fast {fast_}: it gets its Augmentations, too ({got}, {g.augs}, {go.said}, {LOG})")
    g = Low(brings=(), hits=())
    g.about = "a tier that an item of a low level can't have"
    got = go("alt", g, fast=fast_, **dict(smart_, regex='"9. to maximum life"', max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 9)))
    check(got == (False, 9, 9) and not g.augs, f"{g.about}, fast {fast_}: no Augmentation for that ({got}, {g.augs}, {go.said})")
rings_ = ("Ruby Ring of the Fox\n+25 to Dexterity", "Virile Ruby Ring\n+75 to maximum Life", "Flame Ruby Ring of the Fox\n+25 to Dexterity\nAdds 4 to 13 Fire Damage")
for what_, name_ in (("have room, too", lambda dx, dy: 0), ("have it", lambda dx, dy: 1), ("have two others", lambda dx, dy: 2), ("have this and that", lambda dx, dy: (dx + 2 * dy) % 3)):
    g = OneStat(brings=(8,), hits=(), beside=lambda dx, dy: rings_[name_(dx, dy)])
    g.about = f"a full tab of rings that {what_}"
    got = go("alt", g, **smart_)
    check(got == (True, 8, 8) and g.augs == a.craft.counts["augment"] == 3 and on() and not off_why(), f"{g.about}: only this one counts ({got}, {g.augs}, {go.said}, {LOG})")
g = OneStat(brings=(40,), hits=())
g.about = "what it types"
go("alt", g, **smart_)
check(g.searches == ['"Flame Ruby Ring of the Fox"', '"!to maximum life"', '"!^ruby ring of" "^flame"', FM.NOTHING, '"to maximum life|^ruby ring of"'], f"it proves that the game reads the name as well ({g.searches})")
copies_ = g.copies
go("alt", OneStat(brings=(40,), hits=()), fast=False, **smart_)
check(copies_ < .8 * GAME[0].copies, f"it reads the item less often ({copies_}, normal way {GAME[0].copies})")
g = OneStat(hits=(30,))
g.about = "a suffix"
go("alt", g, max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 9), **dict(smart_, regex='"cold res"'))
check(g.searches[-1] == '"cold res|. ruby ring$"', f"a suffix is wanted: items with a prefix only ({g.searches})")
g = OneStat(hits=(11,))
g.about = "not ticked"
got = go("alt", g, **dict(smart_, smart_open=False))
check(got == (True, 11, 11) and not g.augs and g.searches[-1] == '"to maximum life"', f"that tick is off: Alterations only ({got}, {g.searches})")
for more_, rx_, why_ in ((dict(blind_name=True), None, "doesn't show"), (dict(type_line=True), '"cold res"', "doesn't show"), ({}, '"to maximum life|' + "x" * 225 + '"', "no room")):
    g = OneStat(hits=() if rx_ == '"cold res"' else (11,), **more_)
    g.about = f"can't show it: {more_}"
    got = go("alt", g, max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 14), **dict(smart_, regex=rx_ or smart_["regex"]))
    first_ = rx_ != '"cold res"'                                                  # the very first item is read and judged the normal way
    check(g.used == (11 if first_ else 14) and g.augs == first_ and on() and not off_why() and any("Alterations only" in x and why_ in x for x in LOG),
          f"{g.about}: Fast mode goes on with Alterations only, and says why ({got}, {g.searches}, {LOG})")
    own_ = next(x for x in SEEN if x[1:2] == ("own",))
    check(own_[5] == "" == own_[3][0]["how"] and own_[3][0]["smart"]["open"] is False and len(own_[3]) == 1, f"{g.about}: your own results go by that ({own_[2:]})")
g = OneStat(brings=(8,), hits=(), at={6: lambda: a.pause_event.set() or setattr(GAME[0], "extra", lambda t=Clock.now + 3: Clock.now > t and a.pause_event.clear())})
g.about = "paused"
got = go("alt", g, **smart_)
check(got == (True, 8, 8) and g.augs == 3 and g.searches.count('"to maximum life|^ruby ring of"') == 2, f"after a pause it types all of it again ({got}, {go.said}, {g.searches}, {LOG})")
# ----- found by the numbers review of 2026-12-25
own_rows = lambda: [(r["tries"], r["hits"], r["smart"]["open"], r["how"]) for r in next(x for x in SEEN if x[1:2] == ("own",))[3]]
ONLY_ = "From here on the run uses Alterations only: ", "From here on this item gets Alterations only: "
for fast_ in (True, False):
    for swap_ in (True, False):                                                   # a click with an Augmentation that the game misses isn't counted either
        g = OneStat(hits=(23,), deaf_aug=(2, 5))
        g.about = f"missed Augmentations, Alt + click {swap_}"
        got = go("alt", g, fast=fast_, **dict(smart_, hold_alt=swap_))
        check(got == (True, 23, 23) and a.craft.counts["augment"] == g.augs == 6 and not any(x[1:2] == ("no_alt",) for x in SEEN),
              f"{g.about}, fast {fast_}: only the used ones count, the item still gets its Augmentation, and one miss doesn't switch Alt + click off ({got}, {a.craft.counts['augment']}, {g.augs}, {g.aug_clicks})")
    g = OneStat(hits=(23,), deaf_aug=(2, 5, 7), elsewhere=True)
    g.about = "Alt + click takes them from another stack"
    got = go("alt", g, fast=fast_, **smart_)
    check(got == (True, 23, 23) and a.craft.counts["augment"] == g.augs == 6, f"{g.about}, fast {fast_}: missed clicks don't count there either ({got}, {a.craft.counts}, {g.augs})")
    g = OneStat(hits=(23,), deaf_aug=(2, 6), elsewhere=True)                      # ... nor with a pause right after such a click
    g.about = "Alt + click takes them from another stack, and a pause"
    old_ = g.click

    def click_(*x, **k):
        n_ = g.aug_clicks
        old_(*x, **k)
        if g.aug_clicks == 6 > n_:
            a.pause_event.set()
            t0_ = Clock.now
            g.extra = lambda: Clock.now > t0_ + 1 and a.pause_event.clear()
    g.click = click_
    got = go("alt", g, fast=fast_, **smart_)
    check(got == (True, 23, 23) and a.craft.counts["augment"] == g.augs == 6, f"{g.about}, fast {fast_} ({got}, {a.craft.counts}, {g.augs})")
    g = OneStat(hits=(23,), deaf_aug=(2, 4))
    g.about = "the first two Alt + clicks do nothing"
    got = go("alt", g, fast=fast_, **smart_)
    check(got == (True, 23, 23) and a.craft.counts["augment"] == g.augs == 6 and any(x[1:2] == ("no_alt",) for x in SEEN), f"{g.about}, fast {fast_}: from the stack then ({got}, {a.craft.counts}, {g.augs})")
    g = OneStat(hits=(23,), deaf_aug=(2, 3, 4, 5, 6))
    g.about = "the Augmentations never land"
    got = go("alt", g, fast=fast_, **smart_)
    check(not got[0] and got[1:] == (4, 4) and a.craft.counts["augment"] == g.augs == 1 and "not changing" in go.said and "Augmentation" in go.said, f"{g.about}, fast {fast_}: it stops and says so ({got}, {a.craft.counts}, {go.said})")
    g = OneStat(hits=(23,), other_key=True, deaf=(9, 14))                         # Alt + click has another key in this game: it rerolls the item
    g.about = "another key"
    got = go("alt", g, fast=fast_, **smart_)
    check(got == (True, 23, 23) and a.craft.counts["augment"] == g.augs and any(x[1:2] == ("no_alt",) for x in SEEN), f"{g.about}, fast {fast_}: every orb is counted as what it was ({got}, {a.craft.counts}, {g.augs})")
# with Fast mode a run for one stat can do without Augmentations: when they run out it goes on with Alterations only, and your own results keep the two apart
for more_, game_, augs_, why_ in ((dict(max=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, 60), augment=3)), {}, 3, "that was the last of the 3 Augmentations that Max per item allows."),
                                  (dict(have={"augment": 1}), {}, 1, "that was the last of the 1 Augmentation under In stash."), (dict(have={"augment": 0}), {}, 0, "In stash says 0 Augmentations."),
                                  ({}, dict(aug_stack=4), 4, "there is no Orb of Augmentation left.")):
    for moved_ in (False, True):                                                  # moved_: Fast mode goes off later. Then it's the normal way, still without them
        g = OneStat(hits=(38,), at={26: lambda: setattr(GAME[0], "blind", True)} if moved_ else {}, **game_)
        g.about = f"Augmentations run out, Fast mode {'goes off later' if moved_ else 'stays on'}: {why_}"
        got = go("alt", g, **dict(smart_, **more_))
        check(got == (True, 38, 38) and g.augs == augs_ and not g.wasted and bool(off_why()) == moved_ and g.searches[-1] == '"to maximum life"' and LOG.count(ONLY_["Max per item" in why_] + why_) == 1, f"{g.about} ({got}, {g.augs}, {go.said}, {LOG})")
        check(own_rows() == [(4 * augs_ - 1, 0, True, "smart Augmentations"), (38 - 4 * augs_ + bool(augs_), 1, False, "")][not augs_:], f"{g.about}: two rows in your own results, and every orb is in one of them ({own_rows()})")
g = OneStat(hits=(38,))
g.about = "the normal way"
got = go("alt", g, fast=False, **dict(smart_, max=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, 60), augment=3)))
check(got == (False, 12, 12) and "reached the max of 3 Augmentation orbs" in go.said, f"the normal way ends there, as before ({got}, {go.said})")


class Over(OneStat):
    """It can be scoured and transmuted: those orbs are at (30, 60) and (30, 90). A Transmutation is one more roll."""
    normal, other, scours, transes = False, "", 0, 0

    def text(self, k=None):
        return "\n".join(ring().replace("Rarity: Magic", "Rarity: Normal").splitlines()) if self.normal else super().text(k)

    def click(self, *args, button="left", **k):
        if button == "right":
            self.other = "scour" if self.near((30, 60)) else "trans" if self.near((30, 90)) else ""
        elif self.near(ITEM_) and self.other:
            self.tick(), events.append((button, frozenset(keys_down)))
            self.normal = self.other == "scour"
            self.scours, self.transes, self.used = self.scours + self.normal, self.transes + (not self.normal), self.used + (not self.normal)
            self.shown, self.other, self.gone_until = self.used, "", Clock.now + .016
            return
        super().click(*args, button=button, **k)


for fast_, more_, augs_, says_ in ((True, dict(max=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, 60), augment=1, scour=1)), 2, 2), (True, dict(max=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, 60), scour=1), have={"augment": 1}), 1, 1),
                                   (True, dict(max=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, 60), scour=1)), 8, 0), (False, dict(max=dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, 60), scour=1)), 8, 0)):
    g = Over(hits=(10, 30))
    g.about = "two hits with a Scouring in between: Max per item counts from the start again"
    got = go("alt", g, fast=fast_, **dict(smart_, action="scour", orbs=dict(orbs_, scour=(30, 60), trans=(30, 90)), **more_))
    c_ = a.craft.counts
    check(got[1:] == (29, 30) and "2 hit(s) found" in go.said and (g.scours, g.transes, c_["scour"], c_["trans"]) == (1, 1, 1, 1) and g.augs == c_["augment"] == augs_ and sum(x.startswith(ONLY_) for x in LOG) == says_ and not g.wasted and not off_why(),
          f"{g.about} ({fast_}, {more_}: {got}, {c_}, {g.augs}, {go.said}, {LOG})")
# the pause key works at once, also while the run waits for a late answer; and an orb that was used stays counted then
for page, fast_ in itertools.product(PAGES_, (False, True)):
    for sec_ in (.1, .5, 1.3):
        for what_, k_ in (("missed", dict(deaf=(6,))), ("late", dict(lag={6: 2.2}))):
            seen_ = {}

            def pressed():
                g_, t0 = GAME[0], Clock.now

                def watch_():
                    if "key" not in seen_ and Clock.now >= t0 + sec_:
                        seen_["key"] = Clock.now
                        a.pause_event.set()
                    elif "key" in seen_ and "on" not in seen_ and any("PAUSED" in str(x[1:3]) or x[0] == "paused" for x in list(a.q.queue)):
                        seen_["on"], seen_["end"] = Clock.now - seen_["key"], Clock.now + 2
                    elif "end" in seen_ and Clock.now >= seen_["end"]:
                        a.pause_event.clear()
                g_.extra = watch_
            got = go(page, game(page, hits=(15,), at={6: pressed}, **k_), fast=fast_)
            check(got == (True, 15, 15) and seen_.get("on", 9) < 1.2, f"{page}, fast {fast_}: the pause key {sec_} s after a {what_} orb: paused after {seen_.get('on', 9):.1f} s, and the count is right ({got}, {go.said})")
# the app's own Pause button takes the game from the front as well. An orb whose answer comes meanwhile stays counted, a missed click doesn't
front_ = [True]
sv_front_, m.game_in_focus = m.game_in_focus, lambda: front_[0]
# the orb that hits answers late, and a short pause or another window comes in between: the run took the item for known then, and the next orb landed on the
# hit (numbers review 2026-12-25). (Each page takes every third case.)
for k_, page in enumerate(PAGES_):
    for lag_, (sec_, long_), kind_, fast_ in list(itertools.product((1.2, 2.4, 4.5), ((.1, .1), (.3, .8), (.5, .4), (1.1, .1), (1.1, .8)), ("the pause key", "the Pause button", "another window"), (False, True)))[k_::3]:
        def cut_in():
            g_, t0 = GAME[0], Clock.now + sec_

            def watch_():
                on_ = 0 <= Clock.now - t0 < long_
                front_[0] = not on_ or kind_ == "the pause key"
                (a.pause_event.set if on_ and kind_ != "another window" else a.pause_event.clear)()
            g_.extra = watch_
        for both_ in (True, False)[:1 if fast_ else 2]:                           # Fast mode goes by it: the number on the stack changes together with the item (17 of 17 orbs, 25 Dec 2026)
            got = go(page, game(page, hits=(6,), lag={6: lag_}, at={6: cut_in}, together=both_), fast=fast_)
            check(got == (True, 6, 6), f"{page}, fast {fast_}: the hit comes {lag_} s late (stack {both_}), and {kind_} {sec_} s after the click for {long_} s: it stays ({got}, {go.said}, {LOG})")
for page in PAGES_:
    for fast_ in (False, True):
        for what_, k_ in (("1.4 s late", dict(lag={6: 1.4})), ("2.5 s late", dict(lag={6: 2.5})), ("missed", dict(deaf=(6,)))):
            for sec_ in (.4, 1.3):
                def button():
                    g_, t0, step_ = GAME[0], Clock.now + sec_, [0]

                    def watch_():
                        t_ = Clock.now - t0
                        if step_[0] == 0 and t_ >= 0:
                            step_[0], front_[0] = 1, False
                            a.pause_event.set()
                        elif step_[0] == 1 and t_ >= 3:
                            step_[0], front_[0] = 2, True
                        elif step_[0] == 2 and t_ >= 3.5:
                            step_[0] = 3
                            a.pause_event.clear()
                    g_.extra = watch_
                got = go(page, game(page, hits=(15,), at={6: button}, **k_), fast=fast_)
                check(got == (True, 15, 15), f"{page}, fast {fast_}: the Pause button {sec_} s after an orb ({what_}): the count is right ({got}, {go.said})")
# a long pause while the run waits for a late answer, which comes meanwhile: the stack is read once more after it, or that orb isn't counted (numbers review 2026-12-25)
for page in PAGES_:
    for fast_ in (False, True):
        for lag_, sec_, button_ in ((2.5, 1.2, False), (4.4, 3, True), (4.4, 3, False), (5.5, 1.5, True)):
            def long_one():
                g_, t0 = GAME[0], Clock.now + sec_

                def watch_():
                    on_ = 0 <= Clock.now - t0 < 6
                    front_[0] = not (on_ and button_)
                    (a.pause_event.set if on_ else a.pause_event.clear)()
                g_.extra = watch_
            got = go(page, game(page, hits=(15,), at={6: long_one}, lag={6: lag_}), fast=fast_)
            check(got == (True, 15, 15), f"{page}, fast {fast_}: the answer comes after {lag_} s, in a pause of 6 s that began {sec_} s after the click ({'the button' if button_ else 'the key'}): it is counted ({got}, {go.said})")
# another orb is put on the position in a pause while the run waits for an orb's answer: the look at the stack that tells a missed click from a late answer didn't ask
# which orb is there, and the next check took its number for the old orb's. Seven of seven Divine Orbs went on the item (found 2026-12-25)
class Swapped_(Screen):
    def click(self, *args, button="left", **k):
        was = self.used
        super().click(*args, button=button, **k)
        if self.used > was:
            self.names[self.name] = self.names.get(self.name, 0) + 1


for page in ("map", "alt", "essence"):
    for fast_ in (False, True)[:1 if page == "essence" else 2]:
        for sec_, deaf_ in ((.6, (5,)), (.05, ()), (.6, ()), (1.5, (5,))):
            def other_orb():
                g_, t0, step_ = GAME[0], Clock.now + sec_, [0]

                def watch_():
                    t_ = Clock.now - t0
                    if step_[0] == 0 and t_ >= 0:
                        step_[0] = 1
                        a.pause_event.set()
                    elif step_[0] == 1 and t_ >= 1.5:
                        step_[0], g_.name, g_.stack = 2, "Divine Orb", 7
                    elif step_[0] == 2 and t_ >= 3:
                        step_[0] = 3
                        a.pause_event.clear()
                g_.extra = watch_
            essence_ = page == "essence"
            g = Swapped_(**dict(PAGES_["chaos" if essence_ else page], **({"name": "Deafening Essence of Greed"} if essence_ else {}), hits=(), deaf=deaf_, at={5: other_orb}))
            g.about, g.names = f"another orb after a pause {sec_} s after a click (missed: {bool(deaf_)})", {}
            go("chaos" if essence_ else page, g, fast=fast_, speed=3, **({"chaos": False, "mode": "direct"} if essence_ else {}))
            check("Divine Orb" not in g.names and g.names and "Divine Orb" in go.said, f"{page}, fast {fast_}: {g.about}: it isn't used ({g.names}, {go.said})")
# ... pressed while the searches are typed: the game's search box still has the keys then, and nothing could be copied: the run took that for an empty stack.
# (Each page takes every third moment: it's the same code for all of them.)
for k_, page in enumerate(PAGES_):
    for sec_ in [.1 * i for i in range(1, 36)][k_::3]:
        for button_ in (True, False):
            g = game(page, hits=(6,))
            g.about, step_, t0 = "a pause while it types", [0], Clock.now + sec_

            def typing_():
                t_ = Clock.now - t0
                if step_[0] == 0 and t_ >= 0:
                    step_[0], front_[0] = 1, not button_
                    a.pause_event.set()
                elif step_[0] == 1 and t_ >= 1:
                    step_[0], front_[0] = 2, True
                elif step_[0] == 2 and t_ >= 1.3:
                    step_[0] = 3
                    a.pause_event.clear()
            g.extra = typing_
            got = go(page, g)
            check(got == (True, 6, 6) and not off_why() and not g.chat, f"{page}: {g.about}, {sec_:.1f} s after the start ({'the button' if button_ else 'the key'}): it goes on ({got}, {go.said}, {off_why()}, {g.chat})")
for k_, page in enumerate(PAGES_):
    for sec_ in [.25 * i for i in range(1, 14)][k_::3]:                           # two short ones, the second while it leaves the box after the first
        for long_, gap_ in ((.05, .4), (.05, 1.2), (.5, .3), (.5, .9), (.5, 1.5)):
            g = game(page, hits=(6,))
            g.about, t0 = "two short pauses while it types", Clock.now + sec_
            g.extra = lambda: (a.pause_event.set if any(0 <= Clock.now - t0 - b_ < long_ for b_ in (0, long_ + gap_)) else a.pause_event.clear)()
            got = go(page, g)
            check(got == (True, 6, 6) and not off_why() and not g.chat, f"{page}: {g.about}, {sec_:.2f} s after the start, {long_} s long, {gap_} s apart: it goes on ({got}, {go.said}, {off_why()}, {g.chat})")
    for sec_ in [.1 * i for i in range(1, 16)][k_::3]:                            # right after the first orb, while it looks for the item's box on the screen
        for long_, button_ in ((.05, True), (1, True), (.05, False), (1, False)):
            def once_():
                t0 = Clock.now + sec_

                def watch_():
                    on_ = 0 <= Clock.now - t0 < long_
                    (a.pause_event.set if on_ else a.pause_event.clear)()
                    front_[0] = not (on_ and button_)
                GAME[0].extra = watch_
            g = game(page, hits=(12,), at={1: once_})
            g.about = "a pause while it looks for the item's box"
            got = go(page, g)
            check(got == (True, 12, 12) and not off_why() and not g.chat, f"{page}: {g.about}, {sec_:.1f} s after the first orb, {long_} s ({'the button' if button_ else 'the key'}): it goes on and stays on ({got}, {go.said}, {off_why()})")
    for long_ in [.1 * i for i in range(1, 16)][k_::3]:                           # and one each time it wants to leave the box: that never looks like an empty stack or slot
        for button_ in (True, False):
            g = game(page, hits=(6,))
            g.about, fs_, down_ = "a pause each time it goes to the search box", [], g.down

            def key_(k):
                down_(k)
                if k == "f" and "ctrl" in keys_down and len(fs_) < 5:
                    fs_.append(Clock.now)
                    a.pause_event.set()
                    front_[0] = not button_

            def over_():
                if a.pause_event.is_set() and Clock.now > fs_[-1] + long_:
                    front_[0] = True
                    a.pause_event.clear()
            g.down, g.extra = key_, over_
            got = go(page, g)
            check(got == (True, 6, 6) and fs_ and not g.chat, f"{page}: {g.about}, {long_:.1f} s ({'the button' if button_ else 'the key'}): it goes on ({got}, {go.said}, {off_why()}, {g.chat})")
    def blink_():                                                                 # another window comes to the front for a moment, ten times: that's no reason to give up
        t0 = Clock.now + .3
        GAME[0].extra = lambda: front_.__setitem__(0, not 0 <= Clock.now - t0 < .05)
    g = game(page, hits=(55,), at={k: blink_ for k in range(4, 54, 5)})
    g.about = "another window for a moment, ten times"
    got = go(page, g)
    check(got == (True, 55, 55) and not off_why() and not g.chat, f"{page}: {g.about}: it stays on ({got}, {go.said}, {off_why()})")
m.game_in_focus = sv_front_
# in a pause the player puts another item in: it's a new one, with its own row in your own results and its own Max per item (numbers review 2026-12-25)
class Exchange(Screen):
    """In a pause right after click number 8 the ring is taken out and an amulet put in."""
    amulet = 0                                                                   # orbs on the ring until then

    def text(self, k=None):
        t = super().text(k)
        return t.replace("Item Class: Rings", "Item Class: Amulets").replace("Ruby Ring", "Onyx Amulet") if self.amulet else t


for page, fast_, speed_ in itertools.product(("alt", "chaos"), (False, True), (3, 7)):
    for wait_, k_ in itertools.product((.02, .12, .3), (dict(), dict(deaf=(8,)), dict(lag={8: 1.5}))):
        def exchange():
            g_, t0 = GAME[0], Clock.now + wait_

            def watch_():
                t_ = Clock.now - t0
                (a.pause_event.set if 0 <= t_ < 3 else a.pause_event.clear)()
                if t_ >= 2 and not g_.amulet:
                    g_.amulet = g_.used
            g_.extra = watch_
        g = Exchange(**dict(PAGES_[page], hits=(), at={8: exchange}, **k_))
        g.about = f"another item in a pause {wait_} s after a click, {k_}"
        most_ = {"alt": dict(max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 20)), "chaos": dict(max=30)}[page]
        got = go(page, g, fast=fast_, speed=speed_, **most_)
        rows_ = [(m.results_item(r["item"]).split(",")[0], r["tries"]) for r in next(x for x in SEEN if x[1:2] == ("own",))[3]]
        first_, then_ = g.amulet, g.used - g.amulet
        check(got[1] == got[2] == (g.amulet + 20 if page == "alt" else 30), f"{page}, fast {fast_}: {g.about}: every orb is counted, and Max per item starts again ({got}, {g.amulet} on the first, {go.said})")
        check(rows_ and rows_[-1] == ("Onyx Amulet", then_) and sum(n for i, n in rows_ if i == "Ruby Ring") in (first_, first_ - 1), f"{page}, fast {fast_}: {g.about}: each has its own row ({rows_}, {first_} and {then_})")
# the screen can't be read any more right after a click: that orb counts, and the item is read before anything else happens to it
for page in PAGES_:
    for k_, blind_ in itertools.product((dict(), dict(lag={6: 2}), dict(lag={6: 5.2}), dict(deaf=(6,)), dict(lag={6: 5.2}, together=True)), ("gone", True)):
        got = go(page, game(page, hits=(6,), at={6: lambda: setattr(GAME[0], "blind", blind_)}, **k_))
        check(got == (True, 6, 6), f"{page}: no picture of the screen after a click ({blind_}, {k_}): {got}, {go.said}, {LOG}")
# the stop key in the middle of an orb: it was used, so it counts
for page in PAGES_:
    for wait_ in (0, .02, .05, .08, .11):
        for fast_ in (False, True):
            def stopped_():
                g_, t0 = GAME[0], Clock.now + wait_
                g_.extra = lambda: Clock.now >= t0 and a.stop_event.set()
            got = go(page, game(page, hits=(), at={9: stopped_}), fast=fast_)
            check(not got[0] and got[1] == got[2] and got[2] in (9, 10), f"{page}, fast {fast_}: stopped {wait_} s after a click: {got[1]} counted, {got[2]} used ({go.said})")
# what one map may get counts only the orbs that were used
got = go("map", game("map", hits=(), deaf=(4, 7)), fast=False, max_rolls=17)
check(got == (False, 17, 17), f"map: two missed clicks don't count for the limit ({got}, {go.said})")
got = go("map", game("map", hits=(20,), deaf=(3, 4, 6, 7)), fast=False)
check(got == (True, 20, 20), f"map: four missed clicks out of six aren't two maps trading places ({got}, {go.said})")
# a budget: a click that misses doesn't spend it, the last one neither
a.vars["c_price_alt"].set("2")                                                    # two for a Chaos Orb
for fast_ in (True, False):
    got = go("alt", game("alt", hits=(), deaf=(5, 13)), fast=fast_, budget=6.0)
    said_ = [x for x in LOG if "Budget reached" in x]
    check(got[1:] == (12, 12) and len(said_) == 1 and "6.0 of 6.0" in said_[0], f"a budget of 6 chaos at 0.5 each, two clicks missed, fast {fast_} ({got}, {said_}, {go.said})")
a.vars["c_price_alt"].set("")
check(m.magic_name(ring(LIFE_, COLD_)) == ("Virile Ruby Ring of the Yeti", "Ruby Ring") and m.magic_name(ring(LIFE_)) == ("Virile Ruby Ring", "Ruby Ring") and m.magic_name(ring("", COLD_)) == ("Ruby Ring of the Yeti", "Ruby Ring"),
      "the item's name with and without its modifiers")
check(m.magic_name(ring(LIFE_, COLD_, "Synthesised Ruby Ring"))[1] == "Synthesised Ruby Ring" and m.magic_name(m.without_ranges(ring()).replace("{", "")) == ("", "") == m.magic_name(rare_text(1, True)) == m.magic_name(""),
      "a synthesised one; a plain copy doesn't say, nor does a rare item")
m.copy_spot = sv_copy
# ----- the time that the page shows counts those stops, as many as there can be Augmentations
sv_ = {k_: a.vars[k_].get() for k_ in ("c_adv", "c_smart", "c_smart_open", "c_regex", "c_target_class", "c_max_aug", "c_have_aug")}
for rx_, more_, n_ in (('"to maximum life"', {}, 100), ('"maximum life"', {}, 200), ('"to maximum life" "!cold"', {}, 100), ('"to maximum life" "cold res"', {}, 0), ("", {}, 0), ('"to max(imum"', {}, 0),
                       ('"to maximum life"', {"c_smart": False}, 0), ('"to maximum life"', {"c_smart_open": False}, 0), ('"to maximum life"', {"c_adv": False}, 0),
                       ('"to maximum life"', {"c_max_aug": 50}, 50), ('"to maximum life"', {"c_have_aug": "30"}, 30), ('"to maximum life"', {"c_have_aug": "x"}, 100)):
    for k_, v_ in dict(c_adv=True, c_smart=True, c_smart_open=True, c_target_class="Rings", c_regex=rx_, c_max_aug=9999, c_have_aug="").items():
        a.vars[k_].set(more_.get(k_, v_))
    check(a.craft._fast_stops(400) == n_, f"{rx_} {more_}: 400 Alterations, it stops for {a.craft._fast_stops(400)} Augmentations")
for k_, v_ in sv_.items():
    a.vars[k_].set(v_)

# ----- your own results and the map samples
go("chaos", game("chaos", hits=(30,)))
own_ = next(x for x in SEEN if x[1:2] == ("own",))
check([(r["with"], r["tries"], r["hits"], r["won"]) for r in own_[3]] == [("Chaos Orb", 30, 1, True)], f"30 tries, 1 hit ({own_})")
go("alt", game("alt", hits=()), max=dict.fromkeys(m.CRAFT_COUNT_KEYS, 40))
own_ = next(x for x in SEEN if x[1:2] == ("own",))
check([(r["tries"], r["hits"], r["won"]) for r in own_[3]] == [(40, 0, False)], f"40 tries, no hit ({own_})")
kept_, m.sample_add = [], lambda text: kept_.append(text)
go("map", game("map", hits=(30,)))
check(len(kept_) == 1, f"a map that was only read because it lit up is no sample: the odds would come out too good ({len(kept_)})")

# ----- the app's own windows over the item's box: the numbers in them change with every orb
off_, box_ = paint(800, 400), (300, 40, 620, 200)
letters_ = [(x, y) for y in range(44, 196, 6) for x in range(304, 616, 5)]
near_look = paint(800, 400, dots=letters_)
win_, mask_ = FM.quiet_window(off_, [near_look] * 3, 800, 400, (200, 180, 260, 320), 420, 420)
free_ = FM.quiet_window(off_, [near_look] * 3, 800, 400, (200, 180, 260, 320), 420, 420, keep_out=[(500, 0, 800, 120)])
check(win_[2] > 600 and free_ is not None, "the item's box is found")
panel_ = paint(800, 400, dots=letters_ + [(x, y) for y in range(60, 100) for x in range(520, 560)])
diff = lambda w_, k_: FM._bits((FM.ink(near_look, (0, 0, 800, 400), w_) ^ FM.ink(panel_, (0, 0, 800, 400), w_)) & k_)
check(diff(win_, mask_) > 100 and diff(*free_) == 0, "a number in the app's own window there isn't a new roll")

# ---------------------------------------------------------------- the settings
check(not any(m.DEFAULTS[k] for k in ("fast_map", "fast_alt", "fast_chaos")) and m.DEFAULTS["fast_speed"] == 3, "off until a player turns it on, and 3 orbs a second then")
told_ = []
say_ = lambda text, color: told_.append(text)
for k_, v_ in (("hold_orb", False), ("focus_guard", True), ("dry_run", False), ("fast_map", False), ("fast_alt", True)):
    a.vars[k_].set(v_)
check(a.fast_on("fast_map", say_) == {"hold": False, "fast": False, "gap": 0} and not told_, "not ticked")
check(a.fast_on("fast_alt", say_) == {"hold": True, "fast": True, "gap": 1 / 3} and not told_, "ticked: it holds the orb, also without that tick")
check(a.fast_on("fast_alt", say_, one=False) == {"hold": False, "fast": False, "gap": 0} and "one item in your stash" in told_.pop(), "not for the whole inventory")
for speed_, gap_ in ((1, 1), (6, 1 / 6), (7, 0), (0, 1), (50, 0), ("x", 1 / 3)):
    a.vars["fast_speed"].set(speed_)
    check(a.fast_on("fast_alt", say_)["gap"] == gap_, f"speed {speed_}")
a.vars["fast_speed"].set(3)
a.vars["dry_run"].set(True)
check(a.fast_on("fast_alt", say_) == {"hold": False, "fast": False, "gap": 0}, "not in a dry run")
a.vars["dry_run"].set(False)
a.vars["focus_guard"].set(False)
check(not a.fast_on("fast_alt", say_)["fast"] and "Fast mode is off" in told_.pop(), "not without the check that the game is in front")
a.vars["focus_guard"].set(True)
print(f"ALL PASSED ({ok} checks)")
