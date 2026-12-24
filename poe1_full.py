"""Linux and macOS: what only the full version does. Clicks and keys, each after a look whether the game is in front, and pictures of the screen
for Find orb and the stash tools. The downloads of the Safe version and those for Windows are built without this file."""
import sys
import time


def picture(system, region=None):
    """The screen, or region (x, y, width, height) of it, in the size the mouse counts in. system: poe1_system's X11 or Mac."""
    x, y, w, h = map(int, region or (0, 0, *system.size()))
    if sys.platform == "darwin":
        from PIL import ImageGrab
        img, size = ImageGrab.grab().convert("RGB"), system.size()
        img = img if img.size == size else img.resize(size)          # a Retina screen has twice as many points
        return img.crop((x, y, x + w, y + h))
    from PIL import Image
    from Xlib import X

    def take(win, x, y):
        got = win.get_image(x, y, w, h, X.ZPixmap, 0xFFFFFFFF)
        return Image.frombuffer("RGB", (w, h), got.data, "raw", "BGRX", 0, 1).copy()
    img = take(system.d.screen().root, x, y)
    if img.getbbox() is None:                                        # a Wayland desktop shows X programs a black screen: ask the game's window
        game, at = system.game(), system.rect()
        if game and at and at[0] <= x and at[1] <= y and x + w <= at[0] + at[2] and y + h <= at[1] + at[3]:
            img = take(game, x - at[0], y - at[1])
    return img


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
    if sys.platform == "darwin":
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

    ag.screenshot = lambda region=None: picture(m, region)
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
