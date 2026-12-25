# Fast mode: the game's own stash search says whether an orb hit. A pretend game with a screen draws what the real one draws: a gold line around the
# item while the search matches it, a box with the item's text that blinks when a new roll comes, a glow after every orb, a search box under the
# stash. The clock is a pretend one too, so a run of minutes takes a moment. Run: python tests/smoke_fast.py
import os

HERE = os.path.dirname(os.path.abspath(__file__))
# the stand-ins for tkinter, the pretend game and the started program come from smoke_app.py
exec(open(os.path.join(HERE, "smoke_app.py"), encoding="utf-8").read().replace("__file__", repr(os.path.join(HERE, "smoke_app.py")))
     .split('\nHIT = "12% increased Pack Size"\n')[0])
import random
import re
import threading as threads
import poe1_fast as FM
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
check(FM.control(["a", "!b", "c|d"], lambda p: p == "b") == ['"!a" "b" "!c|d"'], "the control: the same parts, each true for the item now")
check([len(x) for x in FM.control(["y" * 120, "z" * 120, "w" * 120], lambda p: False)] == [247, 123], "in two parts when it's long")
check([FM.speed_words(i) for i in (1, 3, 7)] == ["1 orb a second", "3 orbs a second", "No limit"] and FM.gap(7) == 0 and FM.gap(0) == 1 and abs(FM.gap(3) - 1 / 3) < 1e-9, "the slider's words")
for n_, speed_, words_ in ((500, 3, "500 orbs in about 3 minutes"), (500, 7, "500 orbs in about 80 seconds"), (1, 1, "1 orb in a few seconds"), (20, 2, "20 orbs in about 10 seconds"),
                           (300, 1, "300 orbs in about 5 minutes"), (100000, 1, "100,000 orbs in about 28 hours"), (10000, 2, "10,000 orbs in about 1.5 hours")):
    check(FM.how_long(n_, speed_) == words_, f"how long: {FM.how_long(n_, speed_)}")

# ---------------------------------------------------------------- a pretend game with a screen
SW, SH = 1500, 700                                                                # its window
ORB_, ITEM_, CELL, OTHER_ = (60, 300), (220, 330), (190, 240, 260, 380), (400, 330)      # OTHER_: another item of the player's
AREA = (269, 570, 403, 594)                                                       # its search box
MAIN = threads.current_thread()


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
    number -> seconds until its roll shows. deaf: clicks the game misses. blink: does the box vanish for a moment when a roll comes? same: orbs that give the
    roll before once more. at: click number -> what happens at that moment. inventory: nothing lights up there. closed: the stash isn't open. blind: the screen
    can't be read. short: the search doesn't see the names of a rare item's modifiers (it never shows them)."""
    def __init__(self, text=rare_text, hits=(12,), stack=400, name="Chaos Orb", lag=None, deaf=(), blink=True, same=(), at=None, inventory=False, closed=False, blind=False):
        self.make, self.hits, self.stack, self.name, self.lag, self.deaf, self.blink, self.same = text, set(hits), stack, name, lag or {}, set(deaf), blink, set(same)
        self.events, self.inventory, self.closed, self.blind = at or {}, inventory, closed, blind
        self.mouse, self.held, self.used, self.lefts, self.shown, self.wait = (900, 600), False, 0, 0, 0, []
        self.search, self.focus, self.gone_until, self.glow_until, self.lifted, self.chat, self.rolled_over = "", False, 0, 0, False, False, 0
        self.times, self.searches, self.copies, self.looks, self.others, self.steps, self.extra = [], [], 0, 0, [], 0, lambda: None
        self.spot, self.stray, self.wrong = not closed, 0, 0                                    # spot: the item is in the stash (closed from the start: it's in the inventory)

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
            self.wait.append((Clock.now + self.lag.get(self.used, .1), self.used))
        elif not self.held and "shift" not in keys_down:
            self.lifted = True

    def down(self, k):
        self.tick()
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
                clip["text"] = currency(self.name, self.stack)
            elif self.near(ITEM_) and not self.lifted:
                t = self.text()
                clip["text"] = t if "alt" in keys_down else "\n".join(ln for ln in m.without_ranges(t).splitlines() if not ln.startswith("{"))

    def up(self, k):
        if k == "shift":
            self.held = False
        keys_down.discard(k)

    def press(self, k):
        if k == "enter":
            self.chat = self.chat or not self.focus                              # without the box it opens the chat
            self.focus = False
        elif k in ("delete", "backspace") and self.focus:
            self.search = ""

    def sees(self):
        """The item's text as the game's search has it."""
        return "\n".join(ln for ln in m.without_ranges(self.text()).splitlines() if not ln.startswith(("{", "(")))

    def lit(self):
        if not self.search or self.inventory or self.closed or "(?" in self.search:
            return False
        return all(bool(re.search(p.lstrip("!"), self.sees(), re.I | re.M)) != p.startswith("!") for p in re.findall('"([^"]+)"', self.search))

    def grab(self, box):
        """The screen as the game draws it. One look takes one refresh."""
        nap(.0167)
        self.looks += 1
        l, t, r, b = box
        w = r - l
        if self.blind:
            return bytes(w * (b - t) * 4)
        rows = [bytearray(b"\x10\x20\x10\x00" * w) for _ in range(b - t)]

        def put(x, y, col):
            if l <= x < r and t <= y < b:
                rows[y - t][(x - l) * 4:(x - l) * 4 + 3] = col

        def letters(x0, y0, text, wide=330):
            for i, ln in enumerate(text.splitlines()):
                q = random.Random(ln)
                for _ in range(60):
                    x, y = x0 + q.randrange(wide), y0 + 24 * i + q.randrange(14)
                    put(x, y, b"\xff\xb0\xb0"), put(x + 1, y, b"\xff\xb0\xb0")
        if not self.closed:
            x1, y1, x2, y2 = CELL
            red = 83 + int(70 * abs((Clock.now / .65) % 2 - 1)) if self.held else 90 if Clock.now < self.glow_until else 15        # it pulses while an orb is in hand
            col = GOLD if self.lit() else bytes((red // 2, max(33, red - 8), red))
            for x in range(x1, x2 + 1):
                put(x, y1, col), put(x, y2, col)
            for y in range(y1, y2 + 1):
                put(x1, y, col), put(x2, y, col)
            if self.search:
                letters(AREA[0], AREA[1] + 4, self.search, AREA[2] - AREA[0] - 2)
        if self.near(ITEM_) and not self.lifted and Clock.now >= self.gone_until and not (self.closed and self.spot):          # the item's box
            letters(300 if self.held else 40, 20, self.sees())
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
    hit = {"map": end[0] == "match", "alt": "target hit" in said, "chaos": "Matched after" in said or "already matches" in said}[page]
    return hit, (counts or [0])[-1], game.used


PAGES_ = {"map": dict(text=map_text), "alt": dict(text=magic_text, name="Orb of Alteration"), "chaos": dict(text=rare_text)}


def game(page, **k):
    g = Screen(**dict(PAGES_[page], **k))
    g.about = k
    return g


def on():
    return any("Fast mode is on" in x for x in LOG)


def off_why():
    return next((x for x in LOG if "Fast mode is off" in x), "")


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
    check(GAME[0].searches == [rx_.replace('"', '"!', 1), FM.NOTHING, rx_], f"{page}: what it types ({GAME[0].searches})")
    for hit_ in (1, 2, 3, 26, 27, 28, 52):                                       # the first orbs, and around the look it takes every 25 orbs
        check(go(page, game(page, hits=(hit_,))) == (True, hit_, hit_), f"{page}: a hit at orb {hit_} ({go.said}, {LOG})")
    check(go(page, game(page, hits=(0,)))[0] and not GAME[0].searches and GAME[0].used == 0, f"{page}: it has it already: not even a search")
    check(go(page, game(page, hits=(22,), blink=False)) == (True, 22, 22), f"{page}: no blink, the changed text tells ({go.said})")
    for blink_ in (True, False):
        check(go(page, game(page, hits=(20,), blink=blink_, same=(7, 13))) == (True, 20, 20), f"{page}: the same roll again ({blink_}, {go.said}, {LOG})")
    for lag_ in (.4, 1.2, 1.7, 2.3):
        for orb_ in (9, 6):
            check(go(page, game(page, hits=(9,), lag={orb_: lag_})) == (True, 9, 9), f"{page}: orb {orb_} answers after {lag_} s ({go.said}, {GAME[0].used}, {LOG})")
    check(go(page, game(page, hits=(9,), deaf=(4, 7))) == (True, 9, 9), f"{page}: clicks the game misses ({go.said}, {GAME[0].used}, {LOG})")

    # ----- limits, the stack, the stop key, pause, the corner, another window
    lim_ = {"map": {"max_rolls": 17}, "alt": {"max": dict.fromkeys(m.CRAFT_COUNT_KEYS, 17)}, "chaos": {"max": 17}}[page]
    check(go(page, game(page, hits=()), **lim_) == (False, 17, 17), f"{page}: the orb limit holds ({GAME[0].used}, {go.said})")
    got = go(page, game(page, hits=(), stack=8))
    check(got[2] == 8 and not got[0] and "0 left" not in go.said, f"{page}: the stack is empty after 8 ({got}, {go.said})")
    check(not go(page, game(page, hits=(), at={9: a.stop_event.set}))[0] and GAME[0].lefts == 9 and "topp" in go.said, f"{page}: the stop key, not one click more ({GAME[0].lefts}, {go.said})")

    def corner():
        GAME[0].corner = True
        raise pg.FailSafeException("corner")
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
    check(len(GAME[0].searches) >= 5 and GAME[0].searches[-1] == rx_, f"{page}: ... and it types the search again ({GAME[0].searches})")
    got = go(page, game(page, hits=(20,), at={k: lambda: pause(False) for k in (3, 6, 9, 12, 15)}))
    check(got == (True, 20, 20) and len(GAME[0].searches) == 18 and not off_why(), f"{page}: five pauses: it looks for the item and types again after each, and stays on ({go.said}, {len(GAME[0].searches)}, {LOG})")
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
sv_copy, m.copy_spot = m.copy_spot, lambda app, pos, *x, **k: currency("Orb of Augmentation", 9) if pos == (30, 30) else sv_copy(app, pos, *x, **k)
orbs_ = dict(dict.fromkeys(m.CRAFT_COUNT_KEYS, ORB_), augment=(30, 30))
got = go("alt", g, regex='"maximum life" "cold res"', smart=True, smart_pair=True, smart_open=True, orbs=orbs_)
check(got == (True, 11, 11) and g.augs == 1 and a.craft.counts["augment"] == 1 and g.searches[-1] == '"maximum life|cold res"' and on(), f"a pair: Alteration 11 brings one, the Augmentation the other ({got}, {go.said}, {LOG}, {g.searches})")
own_ = next(x for x in SEEN if x[1:2] == ("own",))
check(own_[5] == "Fast mode" and own_[3][0]["tries"] == 11 and own_[3][0]["hits"] == 1 and own_[3][0]["smart"]["open"] is False and not own_[3][0]["mixed"], f"your own results: 11 tries, 1 hit ({own_[2:]})")
g = Augs(text=magic_text, hits=(11,), name="Orb of Alteration")
g.about = "one stat"
got = go("alt", g, smart=True, smart_pair=True, smart_open=True, orbs=orbs_)
check(got == (True, 11, 11) and not getattr(g, "augs", 0) and g.searches[-1] == '"maximum life"', f"one stat: Alterations only ({got}, {go.said}, {LOG})")
m.copy_spot = sv_copy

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
