"""Rebuilds the built-in sample of real Originator maps inside chaos_map_ui.py.

    python tools/make_baseline.py path/to/chaos_map_samples.json [max_maps]

Reads the samples file the roller writes, keeps the newest Originator maps (default 6000) and rewrites the
BASELINE block in chaos_map_ui.py. Run it before a release so every user starts with measured odds.
"""
import base64
import json
import os
import re
import sys
import zlib

src = sys.argv[1]
cap = int(sys.argv[2]) if len(sys.argv) > 2 else 6000
rows = []
seen = set()
with open(src, "r", encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("t") == "orig" and line not in seen:
            seen.add(line)
            rows.append(line)
rows = rows[-cap:]
blob = base64.b64encode(zlib.compress("\n".join(rows).encode("utf-8"), 9)).decode("ascii")
wrapped = "\n".join('    "%s"' % blob[i:i + 100] for i in range(0, len(blob), 100)) or '    ""'
block = "# BASELINE-BEGIN\nBASELINE_ORIG_B64 = (\n%s\n)\n# BASELINE-END" % wrapped
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "chaos_map_ui.py")
text = open(path, "r", encoding="utf-8").read()
text2 = re.sub(r"# BASELINE-BEGIN.*?# BASELINE-END", lambda m: block, text, flags=re.S)
if text2 == text and "# BASELINE-BEGIN" not in text:
    sys.exit("BASELINE block not found in chaos_map_ui.py")
open(path, "w", encoding="utf-8").write(text2)
print(len(rows), "Originator maps built in,", len(blob), "bytes")
