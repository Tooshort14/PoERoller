"""What the program needs from the computer when that isn't Windows: Linux (X11, or the X part of a Wayland desktop) and macOS.

Windows never loads this file, and it isn't in the downloads for Windows: chaos_map_ui.py calls install() right before its window opens,
only on the other systems, and install() swaps the few functions that ask Windows for something. So a change here can't change anything
for players on Windows. The tests of the program run without it, as on Windows; tests/test_system.py is for this file.

Two rules for the full version here (owner, 2026-12-23: it is a test version until a player says it works in the game):
  - no click and no key unless the game is known to be the window in front. "Can't tell" counts as no.
  - no run without the Stop key: where the system doesn't let the program hear keys, Start says what to allow.

Learnt from Awakened PoE Trade (github.com/SnosMe/awakened-poe-trade, read 2026-12-23): where the game keeps its log on Linux and macOS;
KDE fills an emptied clipboard with the old text again, and newer Proton versions only hand over a copied item when another program
owned the clipboard before (issues 1790 and 1846). So "empty" is a marker text here, never nothing."""
import glob
import itertools
import os
import re
import select
import subprocess
import sys
import tarfile
import threading
import time

LINUX = sys.platform.startswith("linux")
MAC = sys.platform == "darwin"
SYSTEM = "Mac" if MAC else "Linux"
HERE = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
FOLDER = "RollsOfExile1"
MARK = "__ROLLS_OF_EXILE_EMPTY_"          # in the clipboard while the program waits for the game's text
_count = itertools.count(1)
OWN = {"id": 0, "win": None}              # the main window, and its X id: all windows of the program have ids of the same range


def is_game(*names):
    """The game's own window, by its title or its program. Not Path of Exile 2, not a browser tab about it."""
    return any(re.fullmatch(r"path ?of ?exile(?:client)?(?:_?x64)?(?:steam)?(?:\.exe|\.app)?", str(n or "").strip().lower()) for n in names)


def runs_games(name):
    """Is this program Wine, Proton, CrossOver or the game itself? A folder window can be called "Path of Exile" as well."""
    return bool(re.search(r"\.exe$|^steam_|wine|proton|gamescope|crossover|sikarugir|path ?of ?exile", str(name or "").lower()))


def data_dir():
    """The folder for settings and logs of a downloaded copy."""
    base = os.path.expanduser("~/Library/Application Support") if MAC else os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    path = os.path.join(base, FOLDER)
    os.makedirs(path, exist_ok=True)
    return path


CERTIFICATES = ("/etc/ssl/certs/ca-certificates.crt", "/etc/pki/tls/certs/ca-bundle.crt", "/etc/ssl/ca-bundle.pem", "/etc/ssl/cert.pem")


def certificates(env):
    """Where to find the certificates of the internet. The OpenSSL inside a packed program looks where the computer that built it had them."""
    if not env.get("SSL_CERT_FILE"):
        for path in CERTIFICATES:
            if os.path.isfile(path):
                env["SSL_CERT_FILE"] = path
                return
        import certifi
        env["SSL_CERT_FILE"] = certifi.where()


def for_others(env):
    """The settings for a program that this one opens (the browser, its own new version): not the libraries packed into this one."""
    for k in [k for k in env if k.startswith(("_PYI", "_MEI")) or k == "LD_LIBRARY_PATH"]:
        del env[k]
    if "LD_LIBRARY_PATH_ORIG" in env:
        env["LD_LIBRARY_PATH"] = env.pop("LD_LIBRARY_PATH_ORIG")
    return env


def steam_folders():
    """Steam's folders with games, those on other drives and SD cards included (Linux)."""
    out = []
    for root in ("~/.local/share/Steam", "~/.steam/steam", "~/.steam/root", "~/.var/app/com.valvesoftware.Steam/.local/share/Steam", "~/snap/steam/common/.local/share/Steam"):
        root = os.path.realpath(os.path.expanduser(root))
        if root in out or not os.path.isdir(root):
            continue
        out.append(root)
        try:
            with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as f:
                out += [p for p in re.findall(r'"path"\s+"([^"]+)"', f.read()) if p not in out]
        except OSError:
            pass
    return out


def log_paths():
    """Where the game writes Client.txt."""
    if MAC:
        out = [os.path.expanduser("~/Library/Caches/com.GGG.PathOfExile/Logs/Client.txt"),
               os.path.expanduser("~/Library/Application Support/Path of Exile/logs/Client.txt")]
        out += glob.glob(os.path.expanduser("~/Applications/*/*.app/Contents/SharedSupport/prefix/drive_c/Program Files (x86)/Grinding Gear Games/Path of Exile/logs/Client.txt"))
        return tuple(out)
    out = [os.path.join(s, "steamapps", "common", "Path of Exile", "logs", "Client.txt") for s in steam_folders()]
    return tuple(out + [os.path.expanduser("~/.wine/drive_c/Program Files (x86)/Grinding Gear Games/Path of Exile/logs/Client.txt")])


# =====================================================================
#  LINUX
# =====================================================================
class X11:
    """Asks the X server. One connection per thread: a connection isn't made for two threads."""

    def __init__(self):
        self._own = threading.local()

    @property
    def d(self):
        got = getattr(self._own, "d", None)
        if got is None:
            from Xlib import display
            got = self._own.d = display.Display()
            got.set_error_handler(lambda *a: None)      # a window can close while it is being asked
        return got

    def _prop(self, win, name):
        try:
            p = win.get_full_property(self.d.intern_atom(name), 0)      # 0: any type
            return None if p is None else p.value
        except Exception:
            return None

    def names(self, win):
        """A window's title, new way and old."""
        out = []
        for prop in ("_NET_WM_NAME", "WM_NAME"):
            v = self._prop(win, prop)
            if v:
                out.append(v.decode("utf-8", "replace") if isinstance(v, bytes) else str(v))
        return out

    def _is_game(self, win):
        """The title is the game's, and the window comes from Wine or Proton: they set WM_CLASS to steam_app_238960 or the .exe's name."""
        cls = self._prop(win, "WM_CLASS")
        cls = cls.decode("utf-8", "replace") if isinstance(cls, bytes) else str(cls or "")
        return is_game(*self.names(win)) and any(map(runs_games, cls.split("\0")))

    def tells_front(self):
        """Does this desktop say which window is in front?"""
        have = self._prop(self.d.screen().root, "_NET_SUPPORTED")
        return have is not None and self.d.intern_atom("_NET_ACTIVE_WINDOW") in list(have)

    def in_front(self):
        """Is the game the window in front? None when the desktop doesn't tell."""
        try:
            if not self.tells_front():
                return None
            v = self._prop(self.d.screen().root, "_NET_ACTIVE_WINDOW")
            if v is None or not len(v) or not v[0]:
                return False
            return self._is_game(self.d.create_resource_object("window", v[0]))
        except Exception:
            return None

    def game(self):
        """The game's window, or None."""
        try:
            for i in self._prop(self.d.screen().root, "_NET_CLIENT_LIST") or ():
                w = self.d.create_resource_object("window", i)
                if self._is_game(w):
                    return w
        except Exception:
            pass
        return None

    def is_open(self):
        try:
            return self.game() is not None if self._prop(self.d.screen().root, "_NET_CLIENT_LIST") is not None else True
        except Exception:
            return True

    def rect(self):
        w = self.game()
        try:
            g, at = w.get_geometry(), w.translate_coords(self.d.screen().root, 0, 0)
            return -at.x, -at.y, g.width, g.height
        except Exception:
            return None

    def ours(self, win):
        """Is this one of the program's own windows?"""
        mask = self.d.display.info.resource_id_mask
        return bool(win and OWN["id"] and win.id & ~mask == OWN["id"] & ~mask)

    def owns_clipboard(self):
        try:
            return self.ours(self.d.get_selection_owner(self.d.intern_atom("CLIPBOARD")))
        except Exception:
            return False

    def own_at_mouse(self):
        """Is the mouse over a window of this program?"""
        try:
            w = self.d.screen().root
            for _ in range(12):
                w = w.query_pointer().child
                if not w:
                    return False
                if self.ours(w):
                    return True
        except Exception:
            pass
        return False

    def shift(self):
        from Xlib import XK
        keys = self.d.query_keymap()
        codes = [self.d.keysym_to_keycode(k) for k in (XK.XK_Shift_L, XK.XK_Shift_R)]
        return any(c and keys[c // 8] & 1 << c % 8 for c in codes)

    def mouse(self):
        p = self.d.screen().root.query_pointer()
        return p.root_x, p.root_y

    def size(self):
        s = self.d.screen()
        return s.width_in_pixels, s.height_in_pixels

    def key_char(self, key):
        """The character on a key without Shift."""
        sym = getattr(key, "vk", None) or (ord(key.char) if isinstance(getattr(key, "char", None), str) and len(key.char) == 1 else 0)
        if not sym:
            return ""
        code = self.d.keysym_to_keycode(sym)
        plain = self.d.keycode_to_keysym(code, 0) if code else 0
        return chr(plain).lower() if 0x20 < plain < 0x100 else ""

    def click_through(self, win):
        """Clicks go through this window (a status panel) to the game."""
        self._shape(win, "Input", [])

    def _shape(self, win, kind, parts):
        from Xlib.ext import shape
        w, root = self.d.create_resource_object("window", win.winfo_id()), self.d.screen().root
        while w and w.id != root.id:                   # Tk puts a second window around each of its windows
            w.shape_rectangles(shape.SO.Set, getattr(shape.SK, kind), 0, 0, 0, parts)
            w = w.query_tree().parent
        self.d.sync()

    def only_lines(self, win, boxes):
        """Cuts the window with the boxes over the stash down to their lines and their name: X has no see-through color."""
        cv, parts = win.winfo_children()[0], []
        for i in cv.find_all():
            if cv.type(i) == "text":
                x1, y1, x2, y2 = cv.bbox(i)
                parts.append((x1, y1, x2 - x1, y2 - y1))
        for x1, y1, x2, y2 in boxes:
            w, h = x2 - x1, y2 - y1
            parts += [(x1 - 2, y1 - 2, w + 4, 4), (x1 - 2, y2 - 2, w + 4, 4), (x1 - 2, y1 - 2, 4, h + 4), (x2 - 2, y1 - 2, 4, h + 4)]
        self._shape(win, "Bounding", parts)
        win.attributes("-alpha", 1.0)

    def why_not(self):
        try:
            if not self.d.has_extension("XTEST"):
                return "This desktop doesn't let programs click (the XTEST part of the X server is missing)."
            if not self.d.has_extension("RECORD"):
                return "This desktop doesn't let programs hear keys (the RECORD part of the X server is missing), so your Stop key wouldn't work."
            if self.in_front() is None:
                return ("This desktop doesn't tell programs which window is in front, so a run could click into the wrong one. "
                        "It works on desktops such as KDE Plasma, GNOME, Cinnamon or XFCE.")
        except Exception as e:
            return f"The program can't reach the screen: {e}"
        return ""


class XClipboard:
    """The clipboard, straight from the X server: no xclip or wl-clipboard to install. A thread owns it while the text is ours and hands
    the text to whoever asks."""

    def __init__(self):
        self._own, self._todo, self._lock = threading.local(), [], threading.Lock()
        self._pipe, self._text = None, None

    # ---------- writing
    def copy(self, text):
        text = str(text) if text else f"{MARK}{next(_count)}_"
        data = text.encode("utf-8")
        if len(data) > 200_000:
            raise ValueError("That is too much text for the clipboard.")
        done = threading.Event()
        with self._lock:
            if self._pipe is None:
                self._pipe = os.pipe()
                threading.Thread(target=self._serve, daemon=True).start()
            self._todo.append((data, done))
        os.write(self._pipe[1], b"x")
        if not done.wait(3):
            raise RuntimeError("The clipboard didn't answer.")

    def _serve(self):
        from Xlib import X, Xatom, display
        from Xlib.protocol import event
        d = display.Display()
        d.set_error_handler(lambda *a: None)
        win = d.screen().root.create_window(0, 0, 1, 1, 0, X.CopyFromParent)
        A = d.intern_atom
        clip, targets, utf8, plain, hint = A("CLIPBOARD"), A("TARGETS"), A("UTF8_STRING"), A("text/plain;charset=utf-8"), A("x-kde-passwordManagerHint")
        kinds = (utf8, plain, Xatom.STRING, A("TEXT"))
        while True:
            if not d.pending_events():
                select.select([d.fileno(), self._pipe[0]], [], [])
            with self._lock:
                todo, self._todo = self._todo, []
            if todo:
                os.read(self._pipe[0], 4096)
                self._text = todo[-1][0]
                win.set_selection_owner(clip, X.CurrentTime)
                d.sync()
                for _data, done in todo:
                    done.set()
            while d.pending_events():
                e = d.next_event()
                if e.type == X.SelectionClear:
                    self._text = None
                elif e.type == X.SelectionRequest:
                    prop, text = e.property or e.target, self._text or b""
                    marker = text.startswith(MARK.encode())
                    if e.target == targets:
                        e.requestor.change_property(prop, Xatom.ATOM, 32, [targets, *kinds] + ([hint] if marker else []))
                    elif e.target in kinds:
                        e.requestor.change_property(prop, utf8 if e.target != Xatom.STRING else Xatom.STRING, 8, text)
                    elif e.target == hint and marker:          # keeps the marker out of KDE's list of copied things
                        e.requestor.change_property(prop, utf8, 8, b"secret")
                    else:
                        prop = 0
                    e.requestor.send_event(event.SelectionNotify(time=e.time, requestor=e.requestor, selection=e.selection, target=e.target, property=prop))
                    d.flush()

    # ---------- reading
    def paste(self, wait=0.6):
        from Xlib import X, Xatom, display
        me = self._own
        if getattr(me, "d", None) is None:
            me.d = display.Display()
            me.d.set_error_handler(lambda *a: None)
            me.win = me.d.screen().root.create_window(0, 0, 1, 1, 0, X.CopyFromParent, event_mask=X.PropertyChangeMask)
            me.n = 0
        d, win = me.d, me.win
        A = d.intern_atom
        for kind in (A("UTF8_STRING"), Xatom.STRING):
            me.n += 1
            prop = A(f"ROLLS_OF_EXILE_{me.n % 8}")
            win.delete_property(prop)
            win.convert_selection(A("CLIPBOARD"), kind, prop, X.CurrentTime)
            d.flush()
            e = self._next(d, time.time() + wait, lambda e: e.type == X.SelectionNotify and e.target == kind)
            if e is None:
                return ""                                      # whoever owns it doesn't answer: not a text we know
            if not e.property:
                continue
            got = win.get_full_property(prop, X.AnyPropertyType)
            win.delete_property(prop)
            if got is None:
                continue
            data = got.value
            if got.property_type == A("INCR"):                 # a long text comes in pieces
                data, end = b"", time.time() + 5
                while True:
                    d.flush()
                    e = self._next(d, end, lambda e: e.type == X.PropertyNotify and e.atom == prop and e.state == X.PropertyNewValue)
                    part = win.get_full_property(prop, X.AnyPropertyType) if e else None
                    win.delete_property(prop)
                    if part is None or not len(part.value):
                        break
                    data += bytes(part.value)
            text = bytes(data).decode("utf-8" if kind != Xatom.STRING else "latin-1", "replace").replace("\0", "")
            return "" if text.startswith(MARK) else text
        return ""

    @staticmethod
    def _next(d, end, want):
        while True:
            while d.pending_events():
                e = d.next_event()
                if want(e):
                    return e
            left = end - time.time()
            if left <= 0:
                return None
            select.select([d.fileno()], [], [], left)


# =====================================================================
#  MACOS
# =====================================================================
class Mac:
    """Asks macOS (pyobjc; pynput and pyautogui need it as well)."""
    DIGITS = {18: "1", 19: "2", 20: "3", 21: "4", 23: "5", 22: "6", 26: "7", 28: "8", 25: "9", 29: "0"}      # key codes of the number row

    def __init__(self):
        self.through = set()                           # our own windows that let clicks through

    def _windows(self):
        """The windows on the screen, front to back."""
        import Quartz as Q
        return Q.CGWindowListCopyWindowInfo(Q.kCGWindowListOptionOnScreenOnly | Q.kCGWindowListExcludeDesktopElements, Q.kCGNullWindowID) or ()

    @staticmethod
    def _is_game(w):
        """Its program is the game, or one that runs Windows games and the window has the game's title (macOS only tells titles to
        programs that may record the screen)."""
        owner = w.get("kCGWindowOwnerName")
        return is_game(owner) or runs_games(owner) and is_game(w.get("kCGWindowName"))

    def in_front(self):
        """Is the game the program in front? Two answers have to agree: the program that gets the keys, which macOS sometimes tells late, and
        the uppermost window apart from our own, which is always up to date."""
        import objc
        try:
            with objc.autorelease_pool():
                from AppKit import NSWorkspace
                app = NSWorkspace.sharedWorkspace().frontmostApplication()
                if app is None:
                    return None
                pid, mine = app.processIdentifier(), os.getpid()
                for w in self._windows():
                    if w.get("kCGWindowOwnerPID") == mine or w["kCGWindowBounds"]["Height"] < 50 or not w.get("kCGWindowAlpha", 1):
                        continue
                    if self._is_game(w):
                        return w.get("kCGWindowOwnerPID") == pid
                    if not w.get("kCGWindowLayer"):    # 0: a normal window; the menu bar and the Dock have higher ones
                        return False
                return False
        except Exception:
            return None

    def _game(self):
        big = [w for w in self._windows() if self._is_game(w) and w["kCGWindowBounds"]["Width"] > 300]
        return big[0] if big else None

    def is_open(self):
        try:
            return self._game() is not None
        except Exception:
            return True

    def rect(self):
        try:
            b = self._game()["kCGWindowBounds"]
            return int(b["X"]), int(b["Y"]), int(b["Width"]), int(b["Height"])
        except Exception:
            return None

    def own_at_mouse(self):
        try:
            x, y = self.mouse()
            for w in self._windows():
                b = w["kCGWindowBounds"]
                if w.get("kCGWindowNumber") not in self.through and w.get("kCGWindowAlpha", 1) and b["X"] <= x < b["X"] + b["Width"] and b["Y"] <= y < b["Y"] + b["Height"]:
                    if w.get("kCGWindowOwnerPID") == os.getpid():
                        return True
                    if not w.get("kCGWindowLayer"):
                        return False
        except Exception:
            pass
        return False

    def shift(self):
        import Quartz as Q
        return bool(Q.CGEventSourceFlagsState(Q.kCGEventSourceStateCombinedSessionState) & Q.kCGEventFlagMaskShift)

    def mouse(self):
        import Quartz as Q
        p = Q.CGEventGetLocation(Q.CGEventCreate(None))
        return int(p.x), int(p.y)

    def size(self):
        import Quartz as Q
        b = Q.CGDisplayBounds(Q.CGMainDisplayID())
        return int(b.size.width), int(b.size.height)

    def key_char(self, key):
        return self.DIGITS.get(getattr(key, "vk", None), "")

    def click_through(self, win):
        from AppKit import NSApp
        name = win.title()
        win.title("click-through")
        win.update_idletasks()
        for w in NSApp().windows():
            if w.title() == "click-through":
                w.setIgnoresMouseEvents_(True)
                self.through.add(w.windowNumber())
        win.title(name)

    def only_lines(self, win, boxes):
        """The window with the boxes over the stash shows only their lines."""
        win.attributes("-alpha", 1.0)
        win.attributes("-transparent", True)
        for w in (win, *win.winfo_children()):
            w.configure(bg="systemTransparent")

    def why_not(self):
        """Without these two macOS swallows every click without a word, or the Stop key does nothing."""
        try:
            import Quartz as Q
            from ApplicationServices import AXIsProcessTrustedWithOptions, kAXTrustedCheckOptionPrompt
            need = []
            if not AXIsProcessTrustedWithOptions({kAXTrustedCheckOptionPrompt: True}):
                need.append("Accessibility (so it can click)")
            if not Q.CGPreflightListenEventAccess():
                Q.CGRequestListenEventAccess()
                need.append("Input Monitoring (so your Stop key works)")
        except Exception as e:
            return f"The program can't ask macOS what it may do: {e}"
        return ("macOS doesn't allow this yet. Open System Settings > Privacy & Security and switch this program on under: "
                + " and ".join(need) + ". Then close the program and open it again.") if need else ""


# =====================================================================
#  UPDATES: Linux and Mac have a page of their own, so that nothing of it shows up for Windows
# =====================================================================
def asset_name(safe):
    import platform
    chip = ("-AppleChip" if platform.machine() == "arm64" else "-Intel") if MAC else ""
    return f"RollsOfExile1{'-Safe' if safe else ''}-{SYSTEM}{chip}" + (".zip" if MAC else ".tar.gz")


def pick_release(releases, name):
    """The newest release that has our file: {version, exe_url, sha_url, notes, page}, or None."""
    best = None
    for r in releases:
        files = {a["name"]: a["browser_download_url"] for a in r.get("assets", [])}
        m = re.search(r"\d+(?:\.\d+)+", str(r.get("tag_name", "")))
        if name in files and m and not r.get("draft"):
            v = tuple(int(x) for x in m.group().split("."))
            if best is None or v > best[0]:
                best = v, {"version": m.group(), "exe_url": files[name], "sha_url": files.get(name + ".sha256"), "notes": r.get("body") or "", "page": r.get("html_url") or ""}
    return best and best[1]


def swap_and_restart(new, old):
    """Linux: takes the program out of the downloaded .tar.gz, puts it in the place of the running one and starts it once this one ended."""
    fresh = old + ".new"
    with tarfile.open(new) as t:
        inside = [m for m in t.getmembers() if m.isfile() and os.path.basename(m.name).startswith("RollsOfExile1") and "." not in os.path.basename(m.name)]
        if len(inside) != 1:
            raise RuntimeError("The download doesn't hold the program.")
        with t.extractfile(inside[0]) as src, open(fresh, "wb") as dst:
            while chunk := src.read(1 << 20):
                dst.write(chunk)
    os.chmod(fresh, 0o755)
    os.replace(fresh, old)
    os.remove(new)
    subprocess.Popen(["/bin/sh", "-c", 'while kill -0 "$1" 2>/dev/null; do sleep 0.2; done; exec "$2"', "sh", str(os.getpid()), old],
                     env=for_others(dict(os.environ)), start_new_session=True, close_fds=True)


# =====================================================================
#  FONTS: Selawik (Microsoft, free license) is as wide as the Segoe UI the pages are laid out for. DejaVu and our own Rolls Symbols
#  (tools/make_symbols.py) have the icons, which not every Linux can draw
# =====================================================================
def load_fonts():
    """Makes the font files that come with the program known to this process. True when it worked."""
    files = sorted(glob.glob(os.path.join(HERE, "fonts", "*.ttf")))
    try:
        if MAC:
            import CoreText
            from Foundation import NSURL
            return bool(files) and all([CoreText.CTFontManagerRegisterFontsForURL(NSURL.fileURLWithPath_(f), CoreText.kCTFontManagerScopeProcess, None) for f in files])
        import ctypes
        fc = ctypes.CDLL("libfontconfig.so.1")
        fc.FcConfigAppFontAddFile.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
        return bool(files) and all([fc.FcConfigAppFontAddFile(None, f.encode()) for f in files])
    except Exception:
        return False


NEWS_SAFE = [
    (f"Rolls of Exile 1 Safe for {SYSTEM}", [
        "Planners, odds, prices and regex tools without any automation. It never clicks, types or moves the mouse, and it takes no pictures "
        "of the screen.",
        "It looks at the clipboard only when you press its price check key or one of its buttons, once per press. A price check sends the "
        "item's modifiers to the trade site to search for it.",
        "It is the lowest-risk way to use the program, not a promise: Grinding Gear Games approves no tool.",
    ]),
    ("Good to know", [
        f"This is the first version for {SYSTEM}. If something looks wrong or doesn't work, please tell us.",
        "Reading a map from a picture only works on Windows. Copy the map in the game with Ctrl+C instead.",
    ] + (["macOS may ask for Input Monitoring. Without it everything works but the price check key."] if MAC else [])),
]
NEWS_FULL = [
    (f"Test version for {SYSTEM}", [
        "Nobody has tried its clicking in the real game yet. Dry run is on at first: it moves the mouse and reads items, but doesn't click. "
        "Try that first, with an item you don't need.",
        "It only clicks and types while Path of Exile is the window in front. When it can't tell, it doesn't start.",
        "Automation goes against Grinding Gear Games' rules and can get an account banned. That is your own risk.",
    ]),
    ("Stopping it", [
        "Your Stop key, or the mouse in a corner of the screen, ends a run at once. Try both in a dry run before you use real orbs.",
    ] + (["On a Mac the F keys may need Fn held. macOS asks for Accessibility and Input Monitoring: allow both, then open the program again."] if MAC else
         ["On Wayland desktops the system may ask whether this program may control the mouse and keyboard."])),
    ("Good to know", [
        "Reading a map from a picture only works on Windows.",
        "Please tell us what works and what doesn't: which system, which desktop, and what you did.",
    ]),
]


# =====================================================================
def install(g):
    """Swaps what asks Windows for something. g: the globals of chaos_map_ui.py."""
    safe, m = g["SAFE"], Mac() if MAC else X11()
    App = g["App"]
    if getattr(sys, "frozen", False):
        certificates(os.environ)
        for_others(os.environ)

    # ---------- the game's window, the mouse, the keys
    g["is_game_title"] = is_game
    g["game_in_focus"] = lambda: m.in_front() is True
    g["game_open"] = m.is_open
    g["own_window_here"] = m.own_at_mouse
    g["mask_alt"] = lambda: None                       # only Windows switches its keyboard language with Alt + Shift

    def game_rect():
        r = m.rect()
        return r if r and r[2] > 300 else (0, 0, *g["pyautogui"].size())

    def shift_down():
        try:
            return m.shift()
        except Exception:
            return False                               # "can't tell" ends the run: the orb may be gone from the mouse

    def hk_of_key(key):
        n = getattr(key, "name", None)
        if isinstance(n, str) and n:
            return n.lower()
        try:
            ch = m.key_char(key)
        except Exception:
            ch = ""
        ch = ch or getattr(key, "char", None)
        return ch.lower() if isinstance(ch, str) and ch else None

    def over_game(win, clickthrough=False):
        if clickthrough:
            try:
                m.click_through(win)
            except Exception:
                pass
    g["_game_rect"], g["shift_down"], g["hk_of_key"], g["win_noactivate"] = game_rect, shift_down, hk_of_key, over_game

    show_boxes = g["Highlight"].show

    def show(self, rects, *a, **k):
        show_boxes(self, rects, *a, **k)
        if self.win is not None:
            x0, y0 = min(r[0] for r in rects) - 4, min(r[1] for r in rects) - 22          # its corner, as in Highlight.show
            m.only_lines(self.win, [tuple(int(v) for v in (r[0] - x0, r[1] - y0, r[2] - x0, r[3] - y0)) for r in rects])
    g["Highlight"].show = show

    if safe:                                           # pop-ups open next to the mouse
        type(g["pyautogui"]).position, type(g["pyautogui"]).size = lambda self: m.mouse(), lambda self: m.size()
    else:
        guard(g, m)

    # ---------- the clipboard
    if LINUX:
        clip = XClipboard()

        def paste():
            """Text copied in a box of this program is Tk's, and Tk hands it over only while the main loop runs: the main thread would wait for
            itself."""
            if threading.current_thread() is threading.main_thread() and OWN["win"] is not None:
                try:
                    OWN["win"].winfo_pointerx()        # what Tk still has to tell the X server goes out first
                    if m.owns_clipboard():
                        return OWN["win"].clipboard_get()
                except Exception:
                    return ""
            return clip.paste()
        g["pyperclip"].copy, g["pyperclip"].paste = clip.copy, paste

    # ---------- the window
    app_init, frame_init, hframe_init = App.__init__, g["ScrollFrame"].__init__, g["HScrollFrame"].__init__

    def init(self, *a, **k):
        load_fonts()
        app_init(self, *a, **k)
        OWN.update(id=self.winfo_id(), win=self)
        for cls in ("TSpinbox", "TCombobox"):          # as with <MouseWheel>: scrolling the page must not change numbers under the mouse
            for ev in ("<Button-4>", "<Button-5>") if LINUX else ():
                self.unbind_class(cls, ev)
        if MAC:                                        # the right mouse button is number 2 there
            self.bind_class("Treeview", "<Button-2>", lambda e: e.widget.event_generate("<Button-3>", x=e.x, y=e.y, rootx=e.x_root, rooty=e.y_root))
        if not safe:
            self.title(f"{g['APP_NAME']} {g['APP_VERSION']} (test version)")
    App.__init__ = init
    if not safe:                                       # the first thing to see is that this is a test version, then the setup guide's button
        App._show_welcome = lambda self: self.show_whats_new()

    def scrolling(first):
        def build(self, *a, **k):
            first(self, *a, **k)
            if MAC:
                self.canvas.configure(yscrollincrement=12, xscrollincrement=12)
                return
            for ev, delta in (("<Button-4>", 120), ("<Button-5>", -120)):

                def turn(e, delta=delta):
                    e.delta = delta
                    self._wheel(e)
                self.bind_all(ev, turn, add="+")
        return build
    g["ScrollFrame"].__init__, g["HScrollFrame"].__init__ = scrolling(frame_init), scrolling(hframe_init)
    if MAC:
        made = g["tk"].Misc._substitute

        def substitute(self, *args):
            """macOS counts the lines to scroll, Windows 120 for each notch of the wheel."""
            out = made(self, *args)
            if len(out) == 1 and str(getattr(out[0], "type", "")) == "38" and isinstance(out[0].delta, int):          # 38: MouseWheel
                out[0].delta *= 120
            return out
        g["tk"].Misc._substitute = substitute

    # ---------- the log of the game, updates, news
    g["CL"].LOG_PATHS = log_paths()
    name = asset_name(safe)

    def latest():
        import json
        with g["_http_get"](f"https://api.github.com/repos/{g['GITHUB_REPO']}/releases?per_page=30") as r:
            return pick_release(json.loads(r.read().decode("utf-8")), name)
    g["fetch_latest_release"], g["launch_swap"] = latest, swap_and_restart
    if MAC:
        show = App._show_update

        def show_update(self, info):                   # a Mac doesn't let a program replace itself without asking: the page instead
            show(self, info)
            self.update_btn.config(text="Open download page", command=lambda: g["webbrowser"].open(info.get("page") or g["RELEASES_PAGE"]))
        App._show_update = show_update
    g["WHATS_NEW"] = NEWS_SAFE if safe else NEWS_FULL
    g["WHATS_NEW_ID"] = "1.5.0-" + SYSTEM.lower()


class Held:
    """macOS wants to be told with every click and key which of Shift, Ctrl and Alt are down; pyautogui doesn't say it, and a Shift + click
    can arrive as a plain one. osx: pyautogui's part for macOS, quartz: Apple's events."""
    FLAGS = {"shift": 0x20000, "shiftleft": 0x20000, "shiftright": 0x20000, "ctrl": 0x40000, "ctrlleft": 0x40000, "ctrlright": 0x40000,
             "alt": 0x80000, "altleft": 0x80000, "altright": 0x80000, "option": 0x80000, "command": 0x100000}

    def __init__(self, osx, quartz):
        self.osx, self.q, self.down = osx, quartz, {}
        osx._keyDown, osx._keyUp = lambda key: self.key(key, True), lambda key: self.key(key, False)
        osx._sendMouseEvent = lambda kind, x, y, button: self.post(quartz.CGEventCreateMouseEvent(None, kind, (x, y), button))

    def post(self, event):
        flags = 0
        for f in list(self.down.values()):
            flags |= f
        self.q.CGEventSetFlags(event, flags)
        self.q.CGEventPost(self.q.kCGHIDEventTap, event)

    def key(self, key, down):
        code = self.osx.keyboardMapping.get(key)
        if code is None:
            return
        if key in self.FLAGS:
            self.down.pop(key, None)
            if down:
                self.down[key] = self.FLAGS[key]
        self.post(self.q.CGEventCreateKeyboardEvent(None, code, down))
        time.sleep(0.01)


def guard(g, m):
    """The full version: every click and key first asks whether the game is in front, and Start asks whether the system plays along."""
    ag, Covered, DRY = g["pyautogui"], g["Covered"], g["DRY"]
    if MAC:
        import Quartz
        Held(ag.platformModule, Quartz)
    away = "Path of Exile isn't the window in front, so nothing was clicked or typed."

    def asks(fn):
        def go(*a, **k):
            if m.in_front() is not True:
                raise Covered(away)
            return fn(*a, **k)
        return go

    def asks_click(fn):
        def go(*a, **k):
            if not DRY["on"] and m.in_front() is not True:
                raise Covered(away)
            return fn(*a, **k)
        return go
    ag.click = asks_click(ag.click)
    for n in ("keyDown", "press", "write", "typewrite", "hotkey", "mouseDown", "rightClick", "doubleClick"):
        if hasattr(ag, n):
            setattr(ag, n, asks(getattr(ag, n)))

    import poe1_screen
    ag.screenshot = lambda region=None: poe1_screen.picture(m, region)
    box = g["messagebox"]

    def starts(fn):
        def go(self, *a, **k):
            why = m.why_not()
            if why:
                box.showinfo("Can't start", why)
                return False
            return fn(self, *a, **k)
        return go
    for cls in ("App", "CraftTab", "HortiTab", "EssenceTab"):
        g[cls].start = starts(g[cls].start)
    g["StashTab"]._work = starts(g["StashTab"]._work)
    # a player tries it dry first, one plain click for each orb: the ways that hold Shift or Alt were only measured on Windows
    g["DEFAULTS"].update(dry_run=True, hold_orb=False, hold_alt=False, focus_guard=True)
