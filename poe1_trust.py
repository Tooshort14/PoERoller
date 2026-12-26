"""
"Is it safe?" (no window): what the app contacts and tells, what it never does, and whether a copy is the real download.

- SITES: every website the app can contact, why, and what it is told. tests/test_trust.py fails when the code has another one.
- watch(): notes every request the program makes from then on (contacted: {host: how often}), also to a site that isn't listed.
- check_exe(), check_folder(): this copy against the files of the same version on GitHub. A fake could lie about itself, so the page
  also says how to check it from outside.
"""
import hashlib
import io
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from collections import namedtuple

REPO = "Tooshort14/PoERoller"
DOWNLOADS = f"https://github.com/{REPO}/releases"
UA = "RollsOfExile1 (check of this copy)"

Site = namedtuple("Site", "name hosts why sent")
ALERTS = "Your alerts"
SITES = (
    Site("Path of Exile", ("pathofexile.com",), "The official trade site: what items sell for, and the names of its stats.",
         "What a price check looks for (item type, base, stats) and your league."),
    Site("poe.ninja", ("poe.ninja",), "Prices of currency, essences, fossils and the like.", "The name of your league."),
    Site("GitHub", ("github.com", "githubusercontent.com"), "New versions of this app, and the check on this page.", "Nothing about you."),
    Site("RePoE", ("repoe-fork.github.io",), "The game's list of base items, only when you press Refresh base data in Settings.",
         "Nothing about you."),
    Site("pobb.in, Pastebin", ("pobb.in", "pastebin.com"), "Only when you paste such a link on the Build crafter page.",
         "The link you pasted."),
    Site(ALERTS, ("ntfy.sh", "discord.com", "discordapp.com"), "Only when you typed an address for phone alerts in Settings.",
         "Your alert: a match, or how a run ended."),
)
BROWSER_ONLY = ("poedb.tw", "poe.re")                           # opened in the player's own browser, never asked by the app

contacted, own_hosts = {}, set()
_lock = threading.Lock()


def host_of(url):
    try:
        return (urllib.parse.urlsplit(str(url or "").strip()).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""


def own_address(url):
    """The player's own address for alerts can be anywhere: it belongs to Your alerts."""
    host = host_of(url)
    if host:
        own_hosts.add(host)


def site_of(host):
    """The SITES entry a host belongs to, or None."""
    h = (host or "").lower().rstrip(".")
    found = next((s for s in SITES if any(h == x or h.endswith("." + x) for x in s.hosts)), None)
    return found or (next(s for s in SITES if s.name == ALERTS) if h in own_hosts else None)


class _Note(urllib.request.BaseHandler):
    """Sees each request right before it goes out, also when a site sends the app on to another address."""

    def _note(self, req):
        host = host_of(req.full_url)
        with _lock:
            contacted[host] = contacted.get(host, 0) + 1
        return req
    http_request = https_request = _note


def watch():
    """From now on every request of the program is noted. Nothing about the requests changes. False when it can't be set up: one damaged certificate
    in Windows' own list is enough for Python to refuse every secure connection. The program still opens then, and a request says what's wrong."""
    try:
        urllib.request.install_opener(urllib.request.build_opener(_Note()))
    except Exception:
        return False
    return True


def site_rows():
    """[{name, why, sent, asked, unknown}]: the listed sites, then any other one that was contacted."""
    with _lock:
        now = dict(contacted)
    rows = [{"name": s.name, "why": s.why, "sent": s.sent, "unknown": False,
             "asked": sum(n for h, n in now.items() if site_of(h) is s)} for s in SITES]
    return rows + [{"name": h, "why": "Not on the list. Please report this.", "sent": "Unknown.", "asked": n, "unknown": True}
                   for h, n in sorted(now.items()) if site_of(h) is None]


def facts(safe):
    """[(good, sentence)]"""
    first = ((True, "0 clicks and 0 keys pressed. This version never clicks, types or moves your mouse: the library that the full version does it with isn't in it."),
             (True, "It reads what you copied only after your own key press or button, once each time. It never looks at your screen."),
             (True, "It hears your copy key only while the live helper or a Stash sweep is on.")) if safe else (
             (False, "This version clicks in the game for you, on the pages where you start a run. That goes against Grinding Gear Games' rules "
                     "and can get an account banned: it's at your own risk. The Safe version can't click at all."),
             (True, "It clicks or types only in a run you start or when you press its key, and the Stop key ends a run."),
             (True, "It reads the clipboard to know your item, and looks at the screen to find your orbs and, in Fast mode, to see your item change. All of it stays on this PC."))
    return list(first) + [
        (True, "It watches the keyboard only for its own keys. Nothing you type is kept."),
        (True, "It never reads the game's memory and never changes the game's files."),
        (True, "It has no login. It never asks for a password, a login cookie or your email."),
        (True, "It sends nobody your settings, logs or files. They stay on this PC, unless you post a bug report yourself."),
        (True, "It reads the game's log file, for the Map tracker, and your loot filter when you press \"Save filter...\" in the Craft planner. It asks "
               "you where to save the copy, and puts nothing into the game's folder by itself. Yours isn't changed.") if safe else
        (True, "It reads the game's log file, for the Map tracker. When you press \"Write filter\" in the Craft planner, it reads your loot filter "
               "and writes a new one into the game's filter folder. Yours isn't changed."),
        (True, "The damage check runs Path of Building's own engine on this PC. Your build and your items aren't sent anywhere for it."),
        (True, "The whole code is public, so anyone can check this.")]


# ---------------------------------------------------------------------------------------------------------------
# is this the real download?
# ---------------------------------------------------------------------------------------------------------------
AGAIN = f"Delete this copy and download it again from github.com/{REPO}."
DOUBT = ("A fake copy could lie here. If you doubt yours, download the app again from GitHub: every file there has a SHA-256 number "
         "next to it (its fingerprint).")


def _get(url, timeout=30):
    return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=timeout)


def _why(e, version):
    if isinstance(e, urllib.error.HTTPError) and e.code == 404:
        return f"GitHub has no version {version} to compare with."
    return f"Couldn't check it: {e}"


def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for part in iter(lambda: f.read(1 << 20), b""):
            h.update(part)
    return h.hexdigest()


def check_exe(path, version, safe=False, get=None):
    """("real" | "changed" | "unknown", sentence) for the single-file program, whatever it is called on this PC."""
    name = "RollsOfExile1-Safe.exe" if safe else "RollsOfExile1.exe"
    try:
        with (get or _get)(f"{DOWNLOADS}/download/v{version}/{name}.sha256") as r:
            word = (r.read(300).decode("utf-8", "replace").split() or [""])[0].lower()
        if not re.fullmatch(r"[0-9a-f]{64}", word):
            raise ValueError("GitHub's answer isn't a checksum")
        mine = file_sha(path)
    except Exception as e:
        return "unknown", _why(e, version)
    if mine == word:
        return "real", f"This is the real {name}, version {version}: it matches the one on GitHub exactly."
    return "changed", f"This is NOT the {name} from GitHub. {AGAIN}"


PROGRAM = (".py", ".pyw", ".bat", ".cmd", ".ps1", ".exe", ".dll", ".zip", ".xz")


def check_folder(folder, version, get=None):
    """The same for the version that runs from its folder: every program file against GitHub's copy of that version. Line ends don't
    count, and neither do the player's settings and logs."""
    def same(b):
        return b.replace(b"\r\n", b"\n")
    try:
        with (get or _get)(f"https://github.com/{REPO}/archive/refs/tags/v{version}.zip") as r:
            z = zipfile.ZipFile(io.BytesIO(r.read()))
        want = {}
        for n in z.namelist():                                  # <repo>-<version>/chaos_map_ui.py: only the program itself, not its tests
            rel = n.split("/", 1)[-1]
            if rel and not n.endswith("/") and rel.lower().endswith(PROGRAM) and rel.split("/")[0] not in ("tests", "tools", ".github", ".claude"):
                want[rel] = z.read(n)
        if "chaos_map_ui.py" not in want:
            raise ValueError("GitHub's answer isn't this program")
        other = []
        for rel, b in sorted(want.items()):
            try:
                with open(os.path.join(folder, *rel.split("/")), "rb") as f:
                    if same(f.read()) != same(b):
                        other.append(rel)
            except OSError:
                other.append(rel + " (missing)")
        other += [n for n in sorted(os.listdir(folder)) if n.lower().endswith((".py", ".pyw", ".exe", ".dll")) and n not in want]
    except Exception as e:
        return "unknown", _why(e, version)
    if not other:
        return "real", f"This is the real Rolls of Exile 1, version {version}: all {len(want)} program files match the ones on GitHub."
    show = ", ".join(other[:4]) + (f" and {len(other) - 4} more" if len(other) > 4 else "")
    one = len(other) == 1
    return "changed", (f"{len(other)} {'file isn' if one else 'files aren'}'t the same as in version {version} on GitHub: {show}. "
                       f"If you didn't change {'it' if one else 'them'} yourself: {AGAIN[0].lower() + AGAIN[1:]}")
