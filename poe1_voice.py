"""
The Safe version's ears and voice (no window): what the live helper says about an item the player copied, and the speech itself.

- mods_of(), judge(): which of the wanted stats are on the item, and by which modifier.
- item_words(): what changed since the last copy, and what comes next. orb_words(): is the copied orb the one for this step?
- Voice: Windows' own speech. Nothing is downloaded.
- key_down(), clip_count(): what the window needs to hear the player's own Ctrl+C or Ctrl+Alt+C.

Nothing here presses a key, clicks or moves the mouse. The clipboard is read once per key press of the player: Grinding Gear Games allows
no more (pathofexile.com/developer/docs, "overlay rules").
"""
import ctypes
import queue
import re
import sys
import threading

# "+# to Armour" and "#% increased Armour" are two stats: only for these the word "increased" is worth saying
BOTH_WAYS = ("armour", "evasion", "energy shield", "maximum life", "maximum mana", "maximum energy shield", "physical damage", "accuracy",
             "stun", "attributes")


# ---------------------------------------------------------------------------------------------------------------
# what to say
# ---------------------------------------------------------------------------------------------------------------
def plain_stat(line):
    """'+92(90-99) to maximum Life' -> 'maximum Life', the way a person says it. A number of the item itself keeps it:
    'Monster Pack Size: +35% (augmented)' -> 'Monster Pack Size 35%'. A cluster jewel's notable goes by its name."""
    s = re.sub(r"\(-?[\d.]+--?[\d.]+\)", "", str(line or "")).strip()
    s = re.sub(r" \((?:implicit|crafted|fractured|enchant|augmented)\)", "", s)
    s = re.sub(r" \u2014 Unscalable Value$", "", s)
    own = re.fullmatch(r"([A-Z][^:]*): \+?([\d.,-]+%?)", s)
    if own:
        return " ".join(own.groups())
    s = re.sub(r"^(?:1 Added Passive Skill is |Added Small Passive Skills also grant: )", "", s)
    s = re.sub(r"^Adds [\d.]+ to [\d.]+ ", "added ", s)
    s = re.sub(r"^[+-]?[\d.]+%? (?:to|of) (?=\S)", "", s)
    s = re.sub(r"\s*[+-]?[\d.]+%?(?: of\b)?\s*", " ", s).strip()
    m = re.match(r"(?:increased|more) (.+)", s)
    if m and not m.group(1).lower().startswith(BOTH_WAYS):
        s = m.group(1)
    return s


def mods_of(text):
    """[{"side", "name", "tier", "lines"}] of the modifiers on a copied item: from the headings of Ctrl+Alt+C, or one line each from a
    plain copy (no sides, names or tiers there). tier 0: none, or one that says nothing (a map's modifiers and the notables of a
    cluster jewel are always tier 1)."""
    out, now = [], None
    lines = [ln.strip() for ln in str(text or "").replace("\r", "").split("\n")]
    a_map = "Item Class: Maps" in lines
    if any(re.match(r"\{.*Modifier", ln) for ln in lines):
        for ln in lines:
            if ln.startswith("{"):
                name, tier = re.search(r'"([^"]+)"', ln), re.search(r"\(Tier: (\d+)\)", ln)
                side = next((s for s in ("Prefix", "Suffix") if s + " Modifier" in ln), "")
                now = {"side": side, "name": name.group(1) if name else "", "tier": int(tier.group(1)) if tier and not a_map else 0, "lines": []}
                if side:
                    out.append(now)
            elif ln.startswith("--------") or not ln:
                now = None
            elif now is not None and not ln.startswith("("):
                now["lines"].append(ln)
                now["tier"] *= not ln.startswith("1 Added Passive Skill is ")
        return out
    parts = "\n".join(lines).split("--------")
    at = next((i for i, p in enumerate(parts) if re.search(r"^Item Level:", p, re.M)), None)
    for p in parts[at + 1:] if at is not None else ():
        for ln in p.strip().split("\n"):
            if ln and not re.search(r"\((?:implicit|enchant)\)$", ln) and not re.match(r"(?:Corrupted|Mirrored|Unidentified|Split|\w+ Item|Note:|Requires|Requirements)", ln):
                out.append({"side": "", "name": "", "tier": 0, "lines": [ln]})
    return out


def judge(terms, text, need, prep, floors=None):
    """What a copied item has of the wanted terms: {"met": [indices], "total", "need", "bad": an avoided one is on it, "done",
    "by": {index: its modifier, or the item's own line (an implicit, a map's pack size) in the same form, None for its name and base}}.
    terms: Term objects, prep: the text cleaned up for them. floors: {term: the lowest tier that counts}, for a copy that shows tiers."""
    wanted, mods = [t for t in terms if not t.neg], mods_of(text)
    own = prep(text).split("\n")
    own = own[next((i for i, ln in enumerate(own) if ln.startswith("--------")), -1) + 1:]
    met, by = [], {}
    for i, t in enumerate(wanted):
        if t.search(text):
            mine = [m for m in mods if t.rx.search(prep("\n".join([f'{{ Prefix Modifier "{m["name"]}" }}'] + m["lines"]) if m["side"] else m["lines"][0]))]
            worst = (floors or {}).get(t.raw)
            good = [m for m in mine if not worst or not m["tier"] or m["tier"] <= worst]
            if good or not mine:
                met.append(i)
                line = "" if good else next((ln.strip() for ln in own if ln.strip() and t.search(ln)), "")
                by[i] = good[0] if good else {"side": "", "name": "", "tier": 0, "lines": [line]} if line else None
    need = need if 0 < need < len(wanted) else len(wanted)
    bad = any(t.neg and not t.search(text) for t in terms)
    return {"met": met, "total": len(wanted), "need": need, "bad": bad, "done": bool(terms) and not bad and len(met) >= need, "by": by}


def called(mod, raw):
    """How a wanted stat is called: by the line on the item, else by its own search term. With the tier when the copy has it."""
    if not mod or not mod["lines"]:
        return re.sub(r"[^\w%' ]+", " ", str(raw)).strip()
    return plain_stat(mod["lines"][0]) + (f", tier {mod['tier']}" if mod["tier"] else "")


def item_words(got, raws, nxt="", last_next=None, same=False):
    """What to say about a copied item. got: judge(), raws: the wanted terms, nxt: the orb or craft that comes next ("" = nothing to
    say), last_next: what was next at the copy before (it isn't said twice), same: exactly the text from before."""
    if got["done"]:
        return "Stop, that's it."
    after = f"Next: {nxt}." if nxt and nxt != last_next else ""
    if same:
        return " ".join(x for x in ("No change.", after) if x)
    if got["bad"]:
        news = "No, it has a stat you avoid."
    elif got["met"]:
        names = " and ".join(called(got["by"].get(i), raws[i]) for i in got["met"][:2])
        news = f"{len(got['met'])} of {got['need']}: {names}."
    else:
        news = "No."
    return " ".join(x for x in (news, after) if x)


def orb_words(name, right, done, seen):
    """(what to say, True right / False wrong / None can't tell) about an orb the player copied before he uses it. right: the names that
    fit the next step ([] = not known), done: the item is finished, seen: an item was copied before."""
    if not seen:
        return "Copy your item first.", None
    if done:
        return "Stop. Your item is done.", False
    if not right:
        return "", None
    if (name or "").strip().lower() in [r.lower() for r in right]:
        return "Right orb.", True
    return f"Stop. You need {right[0]}.", False


# ---------------------------------------------------------------------------------------------------------------
# saying it: Windows' own speech (SAPI, part of every Windows)
# ---------------------------------------------------------------------------------------------------------------
ASYNC, CUT_OFF, PLAIN, XML = 1, 2, 16, 8                      # ISpVoice::Speak's flags (sapi.h)


def speech_form(text, english):
    """(text, flags): goes on at once and cuts off what is being said. On a Windows in another language an English voice is asked for."""
    if english:
        return text, ASYNC | CUT_OFF | PLAIN
    safe = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return f'<lang langid="409">{safe}</lang>', ASYNC | CUT_OFF | XML


class WindowsSpeech:
    """ISpVoice through its table of functions. Used from one thread only: the first sentence sets it up."""
    SPEAK, SET_RATE, SET_VOLUME = 20, 28, 30                  # places in the table (sapi.h)

    def __init__(self):
        self.voice = None

    def _call(self, place, kinds, *values):
        table = ctypes.cast(self.voice, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        result = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(table[place])(self.voice, *values)
        if result < 0:
            raise OSError(f"Windows' speech said no (0x{result & 0xFFFFFFFF:08X})")

    def _start(self):
        class GUID(ctypes.Structure):
            _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]

        def guid(text):
            a, b, c, d, e = text.split("-")
            return GUID(int(a, 16), int(b, 16), int(c, 16), (ctypes.c_ubyte * 8)(*bytes.fromhex(d + e)))
        ole, out = ctypes.WinDLL("ole32"), ctypes.c_void_p()
        ole.CoInitializeEx(None, 0)
        result = ole.CoCreateInstance(ctypes.byref(guid("96749377-3391-11D2-9EE3-00C04F797396")), None, 23,        # CLSID_SpVoice
                                      ctypes.byref(guid("6C44DF74-72B9-4992-A1EC-EF996E0422D4")), ctypes.byref(out))      # IID_ISpVoice
        if result < 0 or not out.value:
            raise OSError(f"Windows' speech isn't there (0x{result & 0xFFFFFFFF:08X})")
        self.voice = out
        self.english = ctypes.WinDLL("kernel32").GetUserDefaultUILanguage() & 0x3FF == 9
        self._call(self.SET_RATE, (ctypes.c_long,), 2)        # a bit faster than normal: the next click waits for it

    def __call__(self, text, volume):
        if self.voice is None:
            self._start()
        self._call(self.SET_VOLUME, (ctypes.c_ushort,), max(0, min(100, int(volume))))
        self._call(self.SPEAK, (ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_void_p), *speech_form(text, self.english), None)


class Voice:
    """Says short sentences beside the window. The newest one counts: it cuts off the one before. Never raises; .problem says why
    nothing was heard."""

    def __init__(self, engine=None):
        self.engine = engine or (WindowsSpeech() if sys.platform == "win32" else None)
        self.problem = "" if self.engine else "There is no speech on this system."
        self.q, self.worker = queue.Queue(), None

    def say(self, text, volume=100):
        if not self.engine or not text or int(volume) <= 0:
            return False
        if self.worker is None:
            self.worker = threading.Thread(target=self._run, daemon=True)
            self.worker.start()
        self.q.put((text, volume))
        return True

    def _run(self):
        while True:
            job, n = self.q.get(), 1
            while not self.q.empty():
                job, n = self.q.get(), n + 1
            try:
                self.engine(*job)
                self.problem = ""
            except Exception as e:
                self.problem = f"The voice didn't work: {e}"
            for _ in range(n):
                self.q.task_done()

    def wait(self):
        self.q.join()


# ---------------------------------------------------------------------------------------------------------------
# hearing the player's own copy key (Windows)
# ---------------------------------------------------------------------------------------------------------------
def key_down(vk):
    """Is this key held right now?"""
    try:
        return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
    except Exception:
        return False


def clip_count():
    """How often the clipboard has changed. This doesn't read what is in it."""
    return ctypes.windll.user32.GetClipboardSequenceNumber()
