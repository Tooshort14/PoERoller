# "Is it safe?": the list of websites is the whole truth, every request is noted, and the download check tells a real copy from a changed
# one. No window, no internet. Run: python tests/test_trust.py
import email.message
import glob
import hashlib
import io
import os
import re
import ssl
import sys
import tempfile
import urllib.error
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)
import poe1_trust as TU

ok = 0


def check(good, what):
    global ok
    if not good:
        raise SystemExit(f"FAIL {what}")
    ok += 1


# ----- every web address in the program is on the page's list, or only opened in the player's browser
hosts = {}
for f in ["chaos_map_ui.py"] + sorted(os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "poe1_*.py"))):
    if f != "poe1_trust.py":
        for h in re.findall(r"https?://([A-Za-z0-9.-]+\.[a-z]{2,})", open(os.path.join(ROOT, f), encoding="utf-8").read()):
            hosts.setdefault(h.lower(), f)
check(len(hosts) >= 9, hosts)
for h, f in hosts.items():
    check(TU.site_of(h) or h in TU.BROWSER_ONLY, (h, f, "contacts a website the page doesn't list"))
code = open(os.path.join(ROOT, "chaos_map_ui.py"), encoding="utf-8").read()
for h in TU.BROWSER_ONLY:
    at = [m.start() for m in re.finditer(r"https?://" + re.escape(h), code)]
    check(at and all("webbrowser.open" in code[max(0, i - 220):i] for i in at), (h, "is only opened in the browser"))
for h in ("evil.com", "notpathofexile.com", "pathofexile.com.evil.com", "xpoe.ninja", "discord.com.evil.io", ""):
    check(TU.site_of(h) is None, (h, "isn't one of ours"))
for h in ("www.pathofexile.com", "poe.ninja", "api.github.com", "release-assets.githubusercontent.com", "codeload.github.com", "pobb.in",
          "pastebin.com", "repoe-fork.github.io", "ntfy.sh", "canary.discord.com"):
    check(TU.site_of(h), h)
check(all(s.why and s.sent for s in TU.SITES), "each says why, and what it's told")
TU.own_address("https://my-own-ntfy.example.org:8443/topic")
check(TU.site_of("my-own-ntfy.example.org").name == TU.ALERTS and TU.site_of("example.org") is None, "the player's own address for alerts")
TU.own_address("not an address"), TU.own_address(None)
check(TU.own_hosts == {"my-own-ntfy.example.org"}, TU.own_hosts)
TU.own_hosts.clear()

# ----- one damaged certificate in Windows' own list makes Python refuse every secure connection (ssl loads them all at once, up to 3.12 at least).
# The program sets this up as it opens, so it has to open all the same: seen in the Windows-like run of 2026-12-25
real_ = ssl._create_default_https_context


def damaged(*a, **k):
    raise ssl.SSLError("[ASN1: NOT_ENOUGH_DATA] not enough data")


ssl._create_default_https_context = damaged
check(TU.watch() is False and urllib.request._opener is None, "nothing is changed, and nothing is raised")
ssl._create_default_https_context = real_

# ----- requests are noted as they go out, also the ones a site sends on
check(TU.watch(), "it works")


class Fake(urllib.request.BaseHandler):
    handler_order = 100

    def https_open(self, req):
        head = email.message.Message()
        if "moved" in req.full_url:
            head["Location"] = "https://release-assets.githubusercontent.com/file"
        r = urllib.request.addinfourl(io.BytesIO(b"{}"), head, req.full_url, 302 if "moved" in req.full_url else 200)
        r.msg = "OK"
        return r


urllib.request._opener.add_handler(Fake())
urllib.request.urlopen("https://poe.ninja/poe1/api/economy/leagues")
urllib.request.urlopen(urllib.request.Request("https://poe.ninja/x", headers={"User-Agent": "t"}), timeout=5)
urllib.request.urlopen("https://github.com/moved")
urllib.request.urlopen("https://somewhere-else.com/x")
check(TU.contacted == {"poe.ninja": 2, "github.com": 1, "release-assets.githubusercontent.com": 1, "somewhere-else.com": 1}, TU.contacted)
by = {r["name"]: r for r in TU.site_rows()}
check(by["poe.ninja"]["asked"] == 2 and by["GitHub"]["asked"] == 2 and by["Path of Exile"]["asked"] == 0, by)
check([r["name"] for r in TU.site_rows() if r["unknown"]] == ["somewhere-else.com"], "a site that isn't on the list stands out")
TU.contacted.clear()


# ----- is this the real download?
class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def web(files):
    asked = []

    def get(url, timeout=30):
        asked.append(url)
        name = url.rsplit("/", 1)[-1]
        if name not in files:
            raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)
        return Resp(files[name])
    get.asked = asked
    return get


def down(url, timeout=30):
    raise OSError("no internet")


d = tempfile.mkdtemp()
exe = os.path.join(d, "MapChaosRoller (1).exe")
open(exe, "wb").write(b"MZ real" * 500)
sha = hashlib.sha256(open(exe, "rb").read()).hexdigest()
g = web({"RollsOfExile1.exe.sha256": f"{sha}  RollsOfExile1.exe\n".encode()})
st, text = TU.check_exe(exe, "1.5.0", get=g)
check(st == "real" and "1.5.0" in text, (st, text))
check(g.asked == ["https://github.com/Tooshort14/PoERoller/releases/download/v1.5.0/RollsOfExile1.exe.sha256"], g.asked)
st, text = TU.check_exe(exe, "1.5.0", True, web({"RollsOfExile1-Safe.exe.sha256": b"0" * 64}))
check(st == "changed" and "github.com/Tooshort14/PoERoller" in text and "Safe" in text, (st, text))
st, text = TU.check_exe(exe, "9.9.9", get=web({}))
check(st == "unknown" and "9.9.9" in text, ("a version GitHub doesn't have", st, text))
check(TU.check_exe(exe, "1.5.0", get=web({"RollsOfExile1.exe.sha256": b"<html>"}))[0] == "unknown", "an answer that isn't a checksum proves nothing")
st, text = TU.check_exe(exe, "1.5.0", get=down)
check(st == "unknown" and "no internet" in text, (st, text))
# the version that runs from its folder: each file against GitHub's copy
folder = os.path.join(d, "PoERoller")
os.makedirs(folder)
files = {"chaos_map_ui.py": b"a = 1\r\n" * 300, "poe1_tools.py": b"b = 2\n", "Start_RollsOfExile1.bat": b"start", "README.md": b"hello",
         "tests/smoke_app.py": b"x", ".github/x.py": b"y", "data/pob_engine.tar.xz": b"\xfd7zXZ"}


def packed(**more):
    z = io.BytesIO()
    with zipfile.ZipFile(z, "w") as zz:
        for n, b in dict(files, **more).items():
            zz.writestr("PoERoller-1.5.0/" + n, b)
    return z.getvalue()


def put(**change):
    os.makedirs(os.path.join(folder, "data"), exist_ok=True)
    for n, b in files.items():
        if "/" not in n or n.startswith("data/"):
            open(os.path.join(folder, *n.split("/")), "wb").write(change.get(n.split("/")[-1].split(".")[0], b))


rel = {"v1.5.0.zip": packed()}
put()
g = web(rel)
st, text = TU.check_folder(folder, "1.5.0", g)
check(st == "real" and "4 program files" in text, (st, text))
check(g.asked == ["https://github.com/Tooshort14/PoERoller/archive/refs/tags/v1.5.0.zip"], g.asked)
put(chaos_map_ui=b"a = 1\n" * 300)
check(TU.check_folder(folder, "1.5.0", web(rel))[0] == "real", "only the line ends differ")
put(poe1_tools=b"b = 3\n")
st, text = TU.check_folder(folder, "1.5.0", web(rel))
check(st == "changed" and "poe1_tools.py" in text and "chaos_map_ui.py" not in text, (st, text))
put(pob_engine=b"\xfd7zXZ, changed")
st, text = TU.check_folder(folder, "1.5.0", web(rel))
check(st == "changed" and "data/pob_engine.tar.xz" in text, ("the damage check's engine is a program too", st, text))
put()
os.remove(os.path.join(folder, "poe1_tools.py"))
st, text = TU.check_folder(folder, "1.5.0", web(rel))
check(st == "changed" and "poe1_tools.py (missing)" in text, (st, text))
put()
open(os.path.join(folder, "poe1_extra.py"), "wb").write(b"import os\n")
st, text = TU.check_folder(folder, "1.5.0", web(rel))
check(st == "changed" and "poe1_extra.py" in text, ("a program file the release doesn't have", st, text))
os.remove(os.path.join(folder, "poe1_extra.py"))
open(os.path.join(folder, "chaos_map_config.json"), "w").write("{}")
check(TU.check_folder(folder, "1.5.0", web(rel))[0] == "real", "the player's own settings don't count")
check(TU.check_folder(folder, "1.5.0", web({"v1.5.0.zip": b"<html>"}))[0] == "unknown", "an answer that isn't a zip proves nothing")
check(TU.check_folder(folder, "9.9.9", web({}))[0] == "unknown", "no such version")

# ----- the words
for safe in (True, False):
    facts = TU.facts(safe)
    text = " ".join(t for _good, t in facts)
    if safe:
        check("0 clicks" in text and "0 keys" in text and all(g for g, _t in facts), facts)
        check("asks you where to save" in text and "nothing into the game's folder" in text and "Write filter" not in text, ("the loot filter: only where the player says", text))
    else:
        check("clicks" in facts[0][1] and facts[0][0] is False and "own risk" in facts[0][1], ("the full version says it first", facts[0]))
        check(not re.search(r"\b\d[\d,]* (clicks|keys)", text), ("the full version shows no count", text))
        check('"Write filter"' in text and "into the game's filter folder" in text, ("the loot filter goes into the game's folder", text))
    check("memory" in text and "password" in text, text)
    check("Path of Building" in text and "sent" in text.split("Path of Building")[1], "the damage check stays on this PC")
print(ok, "checks passed")
