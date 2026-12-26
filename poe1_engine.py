"""
The damage and survivability check (no window): what a new item does to the player's own build, calculated by Path of Building's own engine.

- data/pob_engine.tar.xz holds that engine (MIT licence, github.com/PathOfBuildingCommunity/PathOfBuilding, packed by tools/build_engine.py),
  data/pob_trees.tar.xz the passive trees of the older leagues, data/pob_jewels.tar.xz the tables of five timeless jewels. It is written in Lua and
  runs in LuaJIT (the library "lupa"), in a process of its own: it takes 2 to 3 seconds to start and about 400 MB, so it only runs while it is
  used (Engine.IDLE), and the window never waits for it.
- Engine: the window's side. ask(...) puts a question in the queue, the answer comes back through a function.
- serve(): the other side. One question and one answer per line, as JSON, over the process's own input and output. Nothing goes online.
- check(): the numbers the code brought along against the engine's own. Tried with four real builds of 3.30 (24 Dec 2026): all 382 are the same.
- damage(), rows(), verdict(): the engine's numbers in the player's words.

Every number is an estimate: the engine knows the game's rules, not the player's fight. Not in it, because their tables are too big (23 to 30 MB
each): what a Glorious Vanity and the abyss jewels of 3.30 change on the tree. The answer to "load" names them.
"""
import json
import lzma
import os
import queue
import re
import subprocess
import sys
import tarfile
import threading
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(getattr(sys, "_MEIPASS", HERE), "data")
FILES = {k: os.path.join(DATA, f"pob_{k}.tar.xz") for k in ("engine", "trees", "jewels")}
FLAG = "--pob-engine"
LEFT_OUT = {"Data/TradeSiteStats.lua": b"return {}", "Data/QueryMods.lua": b"return {}", "UpdateCheck.lua": b""}       # not packed: never asked for updates
PICTURES = (".png", ".jpg", ".zst", ".dds", ".webp")

# ---------------------------------------------------------------------------------------------------------------
# the engine's side
# ---------------------------------------------------------------------------------------------------------------
LUA = r'''
local read, unpacked = ...
loadfile = function(name)
  local s = read(name)
  if not s then return nil, "cannot open " .. tostring(name) end
  if s:sub(1, 1) == "#" then s = "--" .. s end
  return loadstring(s, "@" .. name)
end
dofile = function(name) return assert(loadfile(name))() end
io.open = function(name, mode)
  if mode and mode:find("[wa+]") then return nil, "nothing is written" end
  local s, at = read(name), 1
  if not s then return nil, name .. ": No such file or directory" end
  local f = {}
  function f:read(what)
    if what == "*a" or what == "a" or what == "*all" then local r = s:sub(at); at = #s + 1; return r end
    if at > #s then return nil end
    local e = s:find("\n", at, true) or #s + 1
    local r = s:sub(at, e - 1); at = e + 1; return r
  end
  function f:lines() return function() return f:read("*l") end end
  function f:seek() return #s end
  function f:close() end
  return f
end
io.read = function() error("the engine stopped: " .. tostring(__mainObject__ and __mainObject__.promptMsg)) end
os.execute, io.popen, os.remove, os.rename = nil, nil, nil, nil
package.path, package.cpath = "", ""
table.insert(package.loaders, 2, function(name)
  local file = name:gsub("%.", "/") .. ".lua"
  local s = read(file) or read(name .. "/init.lua")
  if s then return assert(loadstring(s, "@" .. file)) end
end)
utf8 = { reverse = string.reverse, gsub = string.gsub, find = string.find, sub = string.sub, match = string.match,
         next = function(s, i, d) i = i + d; if i < 1 or i > #s + 1 then return nil end; return i end }
package.loaded["lua-utf8"] = utf8
arg, print = {}, function() end
dofile("HeadlessWrapper.lua")
Inflate = function(d) return unpacked(d) end

-- a jewel whose table isn't packed changes nothing on the tree, and is named
local uncounted = {}
local function without_table(name, kinds)
  local real = data[name]
  data[name] = function(...)
    local a = { ... }
    local kind = data.timelessJewelTypes[a[kinds]]
    local file = "Data/TimelessJewelData/" .. tostring(kind):gsub("%s+", "")
    if not kind or not (read(file .. ".zip", true) or read(file .. ".zip.part0", true)) then uncounted[kind or "a timeless jewel"] = true; return {} end
    return real(...)
  end
end
without_table("readLUT", 3)
without_table("readAbyssJewelLUT", 3)

local GEAR = { "Weapon 1", "Weapon 2", "Helmet", "Body Armour", "Gloves", "Boots", "Amulet", "Ring 1", "Ring 2", "Ring 3", "Belt" }
local KEEP = { "Life", "EnergyShield", "Ward", "Mana", "LifeUnreserved", "ManaUnreserved", "Armour", "Evasion", "FireResist", "ColdResist", "LightningResist", "ChaosResist",
  "FireResistOverCap", "ColdResistOverCap", "LightningResistOverCap", "ChaosResistOverCap", "MissingFireResist", "MissingColdResist", "MissingLightningResist", "MissingChaosResist",
  "TotalEHP", "PhysicalMaximumHitTaken", "FireMaximumHitTaken", "ColdMaximumHitTaken", "LightningMaximumHitTaken", "ChaosMaximumHitTaken", "EffectiveMovementSpeedMod",
  "TotalDPS", "CombinedDPS", "CombinedAvg", "AverageDamage", "AverageHit", "Speed", "CritChance", "HitChance", "Str", "Dex", "Int", "ReqStr", "ReqDex", "ReqInt",
  "EffectiveBlockChance", "EffectiveSpellBlockChance", "EffectiveSpellSuppressionChance", "LifeRegenRecovery" }

local function numbers(o)
  local r = {}
  for _, k in ipairs(KEEP) do if type(o[k]) == "number" and o[k] == o[k] and math.abs(o[k]) < 1e15 then r[k] = o[k] end end
  if type(o.Minion) == "table" then r.MinionDPS = o.Minion.CombinedDPS or o.Minion.TotalDPS end
  return r
end
local function average()                       -- damage a hit, not a second
  local env = build.calcsTab.mainEnv
  local skill = env and env.player and env.player.mainSkill
  return skill and skill.skillData.showAverage and true or false
end
local function real(name)                      -- the second weapon set has slots of its own
  local set = build.itemsTab.activeItemSet
  return (name == "Weapon 1" or name == "Weapon 2") and set and set.useSecondWeaponSet and name .. " Swap" or name
end
local function settle() for _ = 1, 3 do runCallback("OnFrame") end end
local function problem() local m = __mainObject__.promptMsg; __mainObject__.promptMsg = nil; return m end
local function worn(slot) slot = real(slot); return build.itemsTab.items[build.itemsTab.slots[slot] and build.itemsTab.slots[slot].selItemId or 0] end
local function item_of(text)
  local ok, it = pcall(function() local i = new("Item"):Item(text); i:BuildModList(); return i end)
  if not ok or not it or not it.base then return nil end
  return it
end
-- why the off hand can't stay beside this weapon, or nil. The rules are those of Path of Building's own drop-downs (ItemsTab:IsItemValidForSlot); its
-- calculation only knows that a sword, axe, mace or staff for both hands leaves no room
local function in_the_way(weapon, off)
  if not weapon.base.weapon or not off or not off.base then return nil end
  local w, o, kinds = weapon.base.type, off.base.type, data.weaponTypeInfo
  if o == "Quiver" then return w ~= "Bow" and "quiver" or nil end
  if not (kinds[w] and kinds[w].oneHand) then return "hands" end
  return kinds[o] and (w == "Wand") ~= (o == "Wand") and "wand" or nil
end
local function open(slot) return slot and not slot.inactive and (not slot.shown or type(slot.shown) ~= "function" or slot.shown()) end
local function places(it)
  local r = {}
  if it.clusterJewel then return r end                 -- its own passives would have to be put on the tree first
  for _, name in ipairs(GEAR) do
    if open(build.itemsTab.slots[real(name)]) and build.itemsTab:IsItemValidForSlot(it, real(name)) then r[#r + 1] = name end
  end
  if it.type == "Jewel" then
    for id, slot in pairs(build.itemsTab.sockets or {}) do
      if build.spec.allocNodes[id] and build.itemsTab:IsItemValidForSlot(it, slot.slotName) then
        local old = build.itemsTab.items[slot.selItemId or 0]
        if not (old and old.clusterJewel) then r[#r + 1] = slot.slotName end
      end
    end
    for name, slot in pairs(build.itemsTab.slots) do
      if type(name) == "string" and name:find("Abyssal Socket") and open(slot) and build.itemsTab:IsItemValidForSlot(it, name) then r[#r + 1] = name end
    end
    table.sort(r)
  end
  return r
end
local do_ = {}
function do_.load(q)
  uncounted = {}
  loadBuildFromXML(q.xml, "build"); settle()
  local m = problem()
  if m then error(m) end
  local slots = {}
  for _, name in ipairs(GEAR) do
    local it = open(build.itemsTab.slots[real(name)]) and worn(name)
    if it then slots[name] = { name = it.name, base = it.baseName, type = it.type, rarity = it.rarity } end
  end
  local left = {}
  for name in pairs(uncounted) do left[#left + 1] = name end
  table.sort(left)
  return { now = numbers(build.calcsTab.mainOutput), slots = slots, tree = build.spec.treeVersion, main = build.mainSocketGroup, level = build.characterLevel,
           average = average(), uncounted = left }
end
function do_.skills()
  local r, was = {}, build.mainSocketGroup
  for i, g in ipairs(build.skillsTab.socketGroupList) do
    if g.enabled and g.displaySkillList and #g.displaySkillList > 0 then
      build.mainSocketGroup, build.buildFlag = i, true; settle()
      if not problem() then r[#r + 1] = { index = i, label = StripEscapes(g.displayLabel or ""), now = numbers(build.calcsTab.mainOutput), average = average() } end
    end
  end
  build.mainSocketGroup, build.buildFlag = was, true; settle()
  return { skills = r, main = was }
end
function do_.skill(q)
  build.mainSocketGroup, build.buildFlag = q.index, true; settle()
  return { now = numbers(build.calcsTab.mainOutput), main = build.mainSocketGroup, average = average() }
end
function do_.item(q)
  local it = item_of(q.text)
  if not it then return { places = {}, unknown = true } end
  local calc, base = build.calcsTab:GetMiscCalculator()
  local r = {}
  for _, name in ipairs(places(it)) do
    local old, off = worn(name), name == "Weapon 1" and worn("Weapon 2") or nil
    local hand, held = build.itemsTab.slots[real("Weapon 2")], nil
    local why = off and in_the_way(it, off)
    if why then held, hand.selItemId = hand.selItemId, 0 else off = nil end
    local ok, new = pcall(calc, { repSlotName = real(name), repItem = it })
    if held then hand.selItemId = held end
    if not ok then error(new) end
    r[#r + 1] = { slot = name, old = old and old.name or "", off = off and off.name or "", why = why or "", new = numbers(new) }
  end
  local left = {}
  for _, l in ipairs(it.explicitModLines or {}) do if l.extra and l.line:find("%S") then left[#left + 1] = StripEscapes(l.line) end end
  return { now = numbers(base), places = r, left = left, name = it.name, type = it.type, cluster = it.clusterJewel and true or false }
end
function do_.lines(q)
  -- what each line is worth on one item: worn as it is, and once without each of its lines
  local it = worn(q.slot)
  if not it then return { lines = {} } end
  local calc = build.calcsTab:GetMiscCalculator()
  local raw = it:BuildRaw()
  local whole, r = item_of(raw), {}
  if not whole then return { lines = {} } end
  local slot = real(q.slot)
  local now = numbers(calc({ repSlotName = slot, repItem = whole }))
  for i, l in ipairs(whole.explicitModLines) do
    local less = item_of(raw)
    if not less.CheckModLineVariant or less:CheckModLineVariant(l) then
      table.remove(less.explicitModLines, i); less:BuildAndParseRaw()
      r[#r + 1] = { line = StripEscapes(l.line), new = numbers(calc({ repSlotName = slot, repItem = less })), extra = l.extra and true or false }
    end
  end
  return { now = now, lines = r, name = it.name, base = it.baseName }
end
function do_.worth(q)
  -- what each line would bring: the item in this place without its own lines (or the base given, where nothing or a unique is worn), then
  -- with each of the given ones alone
  local calc, old = build.calcsTab:GetMiscCalculator(), worn(q.slot)
  local raw = q.base
  if old and old.rarity == "RARE" then
    local less = item_of(old:BuildRaw())
    less.explicitModLines = {}; less.prefixes, less.suffixes = less.prefixes and {}, less.suffixes and {}
    less:BuildAndParseRaw(); raw = less:BuildRaw()
  end
  local bare = item_of(raw)
  if not bare then return { worth = {}, unknown = true } end
  local slot = real(q.slot)
  local base, r = numbers(calc({ repSlotName = slot, repItem = bare })), {}
  for i, line in ipairs(q.lines) do
    local it = item_of(raw .. "\n" .. line)
    r[i] = it and numbers(calc({ repSlotName = slot, repItem = it })) or false
  end
  return { now = base, worth = r }
end
return function(what, q) return do_[what](q) end
'''


def _members(path, wanted=None):
    """{name: bytes} of a packed file; with wanted (a test on the name) only those, without keeping the rest in memory."""
    out = {}
    with lzma.open(path) as f, tarfile.open(fileobj=f, mode="r|") as t:
        for m in t:
            if m.isfile() and (wanted is None or wanted(m.name)):
                out[m.name] = t.extractfile(m).read()
    return out


def _reader(files):
    """read(name) for the engine: its own files, the tree of an older league and the table of a timeless jewel when they are asked for."""
    asked = set()

    def fetch(kind, folder):
        if (kind, folder) not in asked:
            asked.add((kind, folder))
            try:
                files.update(_members(FILES[kind], lambda n: n.startswith(folder)))
            except (OSError, lzma.LZMAError, tarfile.TarError):
                pass

    def read(name, there=False):
        name = (name.decode("utf-8", "replace") if isinstance(name, bytes) else str(name)).replace("\\", "/")
        name = re.sub(r"^(\./)?(src/)?/*", "", name)
        if name.lower().endswith(PICTURES):
            return b""                                    # the numbers don't need them, only that they are there
        tree = re.match(r"TreeData/[^/]+/", name)
        if name not in files and tree:
            fetch("trees", tree.group(0))
        jewel = re.match(r"Data/TimelessJewelData/\w+\.zip", name)
        if name not in files and jewel:
            fetch("jewels", jewel.group(0))
        got = files.get(name, LEFT_OUT.get(name))
        return got is not None if there else got
    return read


def _plain(v, lua_type):
    """A Lua table as Python's own lists and dictionaries."""
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    if lua_type(v) != "table":
        return v
    d = {k.decode() if isinstance(k, bytes) else k: _plain(x, lua_type) for k, x in v.items()}
    return [d[i] for i in range(1, len(d) + 1)] if all(isinstance(k, int) for k in d) else d              # an empty one: a list


def start_engine():
    """(ask function, version). ask("item", {...}) -> the answer as Python values. Raises when the engine or the library isn't there."""
    import lupa.luajit21 as lj
    files = _members(FILES["engine"])
    about = json.loads(files["engine.json"])
    lua = lj.LuaRuntime(encoding=None, unpack_returned_tuples=True, register_eval=False)
    call = lua.execute(LUA.encode(), _reader(files), lambda packed: zlib.decompress(packed) if packed else b"")

    def table(v):
        if isinstance(v, str):
            return v.encode("utf-8", "replace")
        if isinstance(v, dict):
            return lua.table_from({k.encode(): table(x) for k, x in v.items()})
        if isinstance(v, (list, tuple)):
            return lua.table_from([table(x) for x in v])
        return v
    return lambda what, q: _plain(call(what.encode(), table(q)), lj.lua_type), about["version"]


class Gone(Exception):
    """The window closed: nobody is there for the answer."""


def serve(inp=None, out=None):
    """The engine's process: one question per line, one answer per line. It ends when the window does, quietly, whatever it was doing."""
    try:
        _serve(inp or os.fdopen(os.dup(0), "rb"), out or os.fdopen(os.dup(1), "wb", 0))
    except Gone:
        pass


def _serve(inp, out):
    def say(d):
        line = memoryview(json.dumps(d).encode() + b"\n")
        try:
            while line:
                line = line[out.write(line) or 0:]
            out.flush()
        except (OSError, ValueError):
            raise Gone from None
    try:
        ask, version = start_engine()
    except Exception as e:
        say({"id": 0, "error": f"{type(e).__name__}: {e}"[:400]})
        return
    say({"id": 0, "version": version})
    for line in inp:
        q = {}
        try:
            q = json.loads(line)
            t = time.time()
            say({"id": q["id"], "answer": ask(q["do"], q.get("with") or {}), "seconds": round(time.time() - t, 3)})
        except Gone:
            raise
        except Exception as e:
            say({"id": q.get("id"), "error": re.sub(r"\^(x[0-9A-Fa-f]{6}|\d)", "", f"{e}").strip()[:400]})


# ---------------------------------------------------------------------------------------------------------------
# the window's side
# ---------------------------------------------------------------------------------------------------------------
def missing():
    """What the check needs and isn't there: "library", "file" or ""."""
    import importlib.util
    if not getattr(sys, "frozen", False) and importlib.util.find_spec("lupa") is None:
        return "library"
    return "" if all(os.path.exists(p) for p in FILES.values()) else "file"


def command():
    if getattr(sys, "frozen", False):
        return [sys.executable, FLAG]
    return [sys.executable, os.path.join(HERE, "poe1_engine.py")]


class Engine:
    """Starts the engine's process for the first question and stops it when nobody asked for a while. Every answer comes to then(answer, error) on
    a thread of its own: the window passes it on to itself. The build is given once and again after a new start."""
    IDLE = 300                            # seconds without a question, then the memory is free again
    PATIENCE = 15                         # seconds it gets to end by itself. A packed app unpacks itself into a folder in the temporary files
                                          # and removes it at its end: killed, it leaves the folder behind, every time (PoE2 0.21, measured)

    def __init__(self, cmd=None):
        self.cmd = cmd or command()
        self.q, self.p, self.version = queue.Queue(), None, ""
        self.build = None                 # the question that loads the build, asked again after a new start
        self.skill = None
        threading.Thread(target=self._run, daemon=True).start()

    def load(self, xml, then):
        self.q.put(("load", {"xml": xml}, then))

    def pick_skill(self, index, then):
        self.q.put(("skill", {"index": index}, then))

    def ask(self, what, with_, then):
        self.q.put((what, with_, then))

    def close(self):
        self.q.put(None)

    def _stop(self):
        p, self.p = self.p, None
        if p is not None:
            try:
                p.stdin.close()                   # no more questions: it ends by itself
            except Exception:
                pass
            try:
                p.wait(self.PATIENCE)
            except Exception:
                p.kill()

    def _start(self):
        flags = {"creationflags": 0x08000000 | 0x00004000} if sys.platform.startswith("win") else {}      # no window, below normal priority
        env = {k: v for k, v in os.environ.items() if not k.startswith(("_PYI", "_MEI"))}
        self.p = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env, **flags)
        self.version = self._hear(0).get("version", "")

    def _hear(self, number):
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("the engine stopped")
            d = json.loads(line)
            if d.get("id") == number:
                if d.get("error"):
                    raise ValueError(d["error"])
                return d

    def _one(self, n, what, with_):
        self.p.stdin.write(json.dumps({"id": n, "do": what, "with": with_}).encode() + b"\n")
        self.p.stdin.flush()
        answer = self._hear(n)["answer"]
        if what == "load":
            answer["slots"] = answer["slots"] or {}        # Lua has one kind of table: an empty one arrives as a list
        return answer

    def _run(self):
        n = 0
        while True:
            try:
                job = self.q.get(timeout=self.IDLE if self.p is not None else None)
            except queue.Empty:
                self._stop()
                continue
            if job is None:
                self._stop()
                return
            what, with_, then = job
            if what == "load":
                self.build, self.skill = (what, with_), None
            answer, error = None, ""
            for _again in (False, True):
                try:
                    if self.p is None:
                        self._start()
                        for before in (self.build, self.skill) if what != "load" else ():
                            if before:                     # a new process knows nothing of the build yet
                                n += 1
                                self._one(n, *before)
                    if what == "skill":
                        self.skill = (what, with_)
                    n += 1
                    answer, error = self._one(n, what, with_), ""
                    break
                except ValueError as e:                    # the engine's own answer: asking again won't change it
                    error = str(e)
                    break
                except Exception as e:                     # its process is gone: once more with a new one
                    error = f"{type(e).__name__}: {e}"
                    self._stop()
            try:
                then(answer, error)
            except Exception:
                pass


# ---------------------------------------------------------------------------------------------------------------
# the build's code
# ---------------------------------------------------------------------------------------------------------------
def saved_numbers(xml):
    """{name: number} that Path of Building put in the code."""
    out = {}
    for name, value in re.findall(r'<PlayerStat stat="([^"]+)" value="([^"]+)"', xml or ""):
        try:
            out[name] = float(value)
        except ValueError:
            pass
    return out


def middle(text):
    """A modifier's text with the middle of its ranges, one line for each stat: "+(100-119) to maximum Life" -> "+110 to maximum Life"."""
    def mid(m):
        a, b = float(m.group(1)), float(m.group(2))
        decimals = max(len(x.split(".")[1]) if "." in x else 0 for x in m.groups())
        return f"{round((a + b) / 2, decimals):g}" if decimals else str(int((a + b) / 2 + 0.5))
    return "\n".join(re.sub(r"\((-?[\d.]+)-(-?[\d.]+)\)", mid, text).split(" / "))


def ranking(now, worth, stats, which, least=0.1):
    """[(gain in %, *stat)], best first. worth: the numbers with each of stats alone. which: 0 damage, 1 survivability. A line that the engine
    can't read is left out."""
    out = []
    for new, s in zip(worth, stats):
        p = verdict(now, new)[which] if new else None
        if p is not None and p >= least:
            out.append((p, *s))
    return sorted(out, key=lambda x: -x[0])


SAME = ("Life", "EnergyShield", "Mana", "Armour", "Evasion", "FireResist", "ColdResist", "LightningResist", "ChaosResist", "TotalEHP", "CombinedDPS")


def check(saved, now):
    """(numbers compared, [(name, in the code, the engine's)] that are more than 1% apart). saved: saved_numbers of the code."""
    both = [(k, saved[k], now[k]) for k in SAME if saved.get(k) is not None and now.get(k) is not None]
    return len(both), [(k, a, b) for k, a, b in both if abs(a - b) > max(abs(a) * 0.01, 1)]


# ---------------------------------------------------------------------------------------------------------------
# the numbers in the player's words
# ---------------------------------------------------------------------------------------------------------------
def damage(n):
    """The one damage number: what the skill does per second with everything that burns, bleeds or poisons; a minion build's minions; for a skill
    without a rate the average hit."""
    for k in ("MinionDPS", "CombinedDPS", "TotalDPS", "CombinedAvg", "AverageDamage", "AverageHit"):
        if (n.get(k) or 0) > 0:
            return n[k]
    return 0.0


def change(new, old):
    """In percent; None without something to compare with."""
    return (new / old - 1) * 100 if old else None


def verdict(now, new):
    """(damage in %, survivability in %): None where the build has none."""
    return change(damage(new), damage(now)), change(new.get("TotalEHP") or 0, now.get("TotalEHP") or 0)


ROWS = (("Life", "Life", ""), ("EnergyShield", "Energy shield", ""), ("Ward", "Ward", ""), ("Mana", "Mana", ""), ("Armour", "Armour", ""), ("Evasion", "Evasion", ""),
        ("FireResist", "Fire resistance", "%"), ("ColdResist", "Cold resistance", "%"), ("LightningResist", "Lightning resistance", "%"), ("ChaosResist", "Chaos resistance", "%"),
        ("EffectiveSpellSuppressionChance", "Spell suppression", "%"), ("EffectiveBlockChance", "Block", "%"), ("EffectiveSpellBlockChance", "Spell block", "%"),
        ("HitChance", "Hit chance", "%"), ("Str", "Strength", ""), ("Dex", "Dexterity", ""), ("Int", "Intelligence", ""))


def rows(now, new):
    """[(name, before, after, unit)] of what changes, whole numbers."""
    out = []
    for k, name, unit in ROWS:
        a, b = round(now.get(k) or 0), round(new.get(k) or 0)
        if a != b:
            out.append((name, a, b, unit))
    a, b = (round(((n.get("EffectiveMovementSpeedMod") or 1) - 1) * 100) for n in (now, new))
    return out + ([("Movement speed", a, b, "%")] if a != b else [])


def warnings(now, new):
    """What the player loses that a percentage hides."""
    out = []
    for k, name in (("Fire", "fire"), ("Cold", "cold"), ("Lightning", "lightning")):
        r, under = new.get(k + "Resist") or 0, new.get(f"Missing{k}Resist")
        if r < (now.get(k + "Resist") or 0):
            out.append(f"Your {name} resistance falls to {r:.0f}%" + ("." if under is None else f" ({under:.0f}% under the cap)." if under > 0 else ", because its maximum gets lower."))
    for k, name in (("Str", "Strength"), ("Dex", "Dexterity"), ("Int", "Intelligence")):
        short = (new.get("Req" + k) or 0) - (new.get(k) or 0)
        if short > 0 and short > (now.get("Req" + k) or 0) - (now.get(k) or 0):
            out.append(f"You'd be {short:.0f} {name} short for your gear or gems.")
    left, had = new.get("ManaUnreserved"), now.get("ManaUnreserved")
    if left is not None and left < 0 and left < (had or 0):
        out.append(f"You'd be {-left:.0f} mana short for what you reserve: an aura would switch off.")
    return out


def percent(p):
    """"+4.2%", "no change", "unknown"."""
    if p is None:
        return "unknown"
    return "no change" if abs(p) < 0.05 else f"{p:+.1f}%" if abs(p) < 100 else f"{p:+,.0f}%"


if __name__ == "__main__":
    serve()
