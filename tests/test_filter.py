# The loot filter copy: the player's own file is never touched, ours goes on top. No window. Run: python tests/test_filter.py
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import poe1_filter as FL

ok = 0


def check(good, what):
    global ok
    if not good:
        raise SystemExit(f"FAIL {what}")
    ok += 1


def fails(call):
    try:
        call()
    except (OSError, ValueError) as e:
        return str(e)
    return ""


d = tempfile.mkdtemp()
MINE = "#name:My filter \u00e4\u00f6\u00fc\r\nShow\r\n    Class \"Rings\"\r\n    SetFontSize 40\r\n".encode("utf-8")
open(os.path.join(d, "NeverSink.filter"), "wb").write(b"\xef\xbb\xbf" + MINE)
open(os.path.join(d, "alt.FILTER"), "wb").write(b"Hide\n")
open(os.path.join(d, "notes.txt"), "wb").write(b"x")
check(FL.list_filters(d) == ["alt", "NeverSink"], FL.list_filters(d))
path = FL.write("NeverSink", "Opal Ring", 84, (), d)
new = open(path, "rb").read()
check(os.path.basename(path) == "NeverSink + RollsOfExile1.filter" and new.endswith(MINE), "the copy has the player's filter in it, byte for byte")
check(open(os.path.join(d, "NeverSink.filter"), "rb").read() == b"\xef\xbb\xbf" + MINE, "his own file is as it was")
text = new.decode("utf-8")
check(text.startswith(FL.MARK) and text.index('BaseType == "Opal Ring"') < text.index("Class \"Rings\"") and "ItemLevel >= 84" in text and "HasInfluence" not in text, text[:400])
check(FL.list_filters(d) == ["alt", "NeverSink"], "the copy isn't offered as a filter to copy")
FL.write("NeverSink", "Vaal Regalia", 86, (1, 2), d)
text = open(path, encoding="utf-8").read()
check(text.count(FL.MARK) == 1 and "Opal Ring" not in text and "Vaal Regalia" in text and "HasInfluence Shaper Elder" in text, "written again: one block, the new base")
os.rename(path, os.path.join(d, "Renamed.filter"))
again = open(FL.write("Renamed", "Opal Ring", 84, (), d), encoding="utf-8").read()
check(again.count(FL.MARK) == 1 and "Vaal Regalia" not in again and again.count('Class "Rings"') == 1, "a copy of our copy doesn't have two blocks")
check(open(FL.write("", "Opal Ring", 84, (), d), encoding="utf-8").read().startswith(FL.MARK) and "RollsOfExile1" not in FL.list_filters(d), "without a filter of his own: only our block")
open(os.path.join(d, "alt + RollsOfExile1.filter"), "wb").write(b"my own work")
check("didn't make" in fails(lambda: FL.write("alt", "Opal Ring", 84, (), d)) and open(os.path.join(d, "alt + RollsOfExile1.filter"), "rb").read() == b"my own work", "a file of that name that isn't ours stays")
check(fails(lambda: FL.write("gone", "Opal Ring", 84, (), d)) and fails(lambda: FL.write("NeverSink", "", 84, (), d)), "no such filter, or no base")
open(os.path.join(d, "wide.filter"), "wb").write("Show\nBaseType \"\u00c4\"\n".encode("utf-16"))
check('BaseType "\u00c4"' in open(FL.write("wide", "Opal Ring", 84, (), d), encoding="utf-8").read(), "a filter saved as UTF-16")
check('"' not in FL.block('Opal" Ring\nHide', 84).split("BaseType == ")[1].split("\n")[0].strip('"') and "\nHide" not in FL.block('Opal" Ring\nHide', 84), "a base name can't add a line")
check("ItemLevel >= 100" in FL.block("X", 500) and FL.block("", 5) == "", "odd values")
FL.documents = lambda: [os.path.join(d, "nowhere")]
check(FL.filter_folder() is None and "wasn't found" in fails(lambda: FL.write("NeverSink", "Opal Ring", 84)), "no game folder")
os.makedirs(os.path.join(d, "docs", FL.GAME))
FL.documents = lambda: [os.path.join(d, "nowhere"), os.path.join(d, "docs")]
check(FL.filter_folder() == os.path.join(d, "docs", FL.GAME), "the first folder that is there")
print(ok, "checks passed")
