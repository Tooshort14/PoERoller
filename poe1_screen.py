"""Takes pictures of the screen on Linux and macOS, for Find orb and the stash tools. Only the full version has this file: the downloads of
the Safe version and those for Windows are built without it."""
import sys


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
