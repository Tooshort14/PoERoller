# Rolls of Exile 1

Your crafting buddy for Path of Exile 1 (Windows, beta).

*Formerly PoE Roller. Same program, new name: if you already have it, it updates itself as usual and keeps your settings.*

## Two versions

| | **RollsOfExile1.exe** | **RollsOfExile1-Safe.exe** |
| --- | --- | --- |
| Planners, odds, prices, damage check, map tracker, regex tools | yes | yes |
| Rolls maps and crafts items for you, stash tools, chat keys | yes | no |
| Live helper with a voice and Stash sweep, for crafting by hand | no | yes |
| Clicks, types, moves the mouse or takes pictures of the screen | yes | never |
| Looks at the clipboard | by itself while it runs, and when you copy an item | only after your own key press or button, once each time |
| Risk for your account | automation goes against Grinding Gear Games' rules and can get an account banned | the lowest-risk way to use it, not a promise: GGG approves no tool |

The Safe version is built without the library that clicks and presses keys. Each version updates only itself. Both use the same
settings, so don't keep both open at the same time: the one you close last saves its settings over the other's.

The rest of this page is about the full version unless it says otherwise.

A Windows desktop tool that repeats crafts until the item matches the regex you
choose. Pages: **Map chaos** (rolls rare maps with Chaos Orbs, a whole inventory at a time), **Alteration crafting**,
**Horticrafting**, **Essence / Chaos**, **Build crafter** (the tiers of a Path of Building build, and what each item costs to
craft or buy), **Damage check** (what an item does to your build), **Craft planner** (works out the cheapest way to get the
stats you want), **Recombinator**, **Price check**, **Profit finder**, **Flip finder**, **Map tracker**, **Stash tools**,
**Is it safe?** (what the app does, and every website it contacts) and **Settings** (the Start, Stop and Pause keys and the
options every page shares). It includes a map regex builder, an item regex editor and odds / cost calculators.

> **Beta: please report bugs.** Odds, costs and prices are estimates, from the game data (3.30), Craft of Exile's model,
> poe.ninja and the trade site. Try a few items first, and open an issue with what you did, what you expected and the log
> (Copy log) if something looks wrong.

> **Status: experimental.** The logic is covered by simulated tests, but behaviour in the live game can
> differ with your screen, UI scale and connection. Start with a few maps.

> **Read this first.** Automating gameplay goes against Grinding Gear Games' rules and can get an
> account banned. This project is provided as is, for you to use at your own risk.
> This product isn't affiliated with or endorsed by Grinding Gear Games in any way. *Path of Exile* is a trademark of
> Grinding Gear Games.

## Features

- **Whole-inventory rolling.** Pick the first and last inventory slots, drag over the cells that hold
  maps, and it rolls each one in turn. Maps that already match are kept without spending a Chaos Orb.
- **Pause and resume** (F10) from the exact tile it stopped on, shown in purple. F8 stops, F9 starts,
  and moving the mouse into a screen corner aborts instantly.
- **Regex support** that matches the stash search style: quoted terms are ANDed, `|` is OR, and a
  leading `!` means the map must *not* match.
- **Saved regexes** with names, a dropdown, and unsaved-change warnings.
- **Map Regex Builder** (second window): choose modifiers to avoid or want, set stat minimums, and get
  a ready regex with a plain-English breakdown, a character counter against the 250-character stash
  limit, and a self-test. It lists 134 modifiers from poedb.tw with their drop bonuses, plus danger
  ratings and short descriptions.
- **Read map from clipboard** teaches the builder modifiers it does not know, and **Import poedb text**
  adds whole poedb tables.
- **Diagnostics:** Test positions, Test read, a debug log, and a Copy log button.
- **Fast mode** (off until you tick it, higher ban risk): the game's own stash search says when an orb hit, so the item is
  only read when it lights up. For one item in your stash, with a slider for the speed.

## Quick start

1. Download **RollsOfExile1.exe** or **RollsOfExile1-Safe.exe** from the [latest release](https://github.com/Tooshort14/PoERoller/releases/latest).
2. Double-click it. Nothing to install.
   To run it from the source code instead, double-click `Start_RollsOfExile1.bat`: it finds Python, or offers to download it
   from python.org, and sets up its libraries. That takes a minute or two the first time.
3. In Path of Exile use **Windowed Fullscreen**, open your stash and put your maps in your inventory.
4. In the program:
   1. **Pick** the chaos orb position (hover your stack in the game until the countdown ends).
   2. **Pick** *First slot* (top-left inventory cell) and *Last slot* (bottom-right cell of the full
      inventory).
   3. Drag over the inventory grid to select the slots that hold maps.
   4. Set a regex, either by typing one or with **Regex builder...**.
   5. Try **Test positions** and **Test read**, then press **Start (F9)**.

Windows may show "Windows protected your PC" for downloaded scripts. Click **More info**, then
**Run anyway**.

## Offline version (no library downloads)

On a computer with working internet, double-click `make_offline_bundle.bat`. It collects the libraries
and makes `RollsOfExile1-offline.zip`. Whoever receives that zip does not need to download any
libraries; the launcher installs them from the included `wheels` folder. Build it with Python 3.12 for
the best match, because that is the version the launcher installs. If the other computer has no Python
at all, the launcher still downloads it from python.org.

## Building the .exe files

If you would rather send one file that needs no Python on the other computer:

1. Install Python 3 on the computer that builds it.
2. Double-click `build_exe.bat`.
3. Send `dist\RollsOfExile1.exe` or `dist\RollsOfExile1-Safe.exe`.

Settings and logs are stored in `%APPDATA%\MapChaosRoller` (the first name of this program) for the `.exe`, and next to
`chaos_map_ui.py` when run as a script. Antivirus programs sometimes flag packaged Python programs
that control the mouse. Scanning the file at virustotal.com first is a good idea.

## Running from source

```
pip install -r requirements.txt
python chaos_map_ui.py
```

Requires Python 3.9 or newer on Windows, with tkinter (included in the standard installer).

## How the matching works

The program presses Ctrl+C over each map, reads the copied item text, and tests it against your regex.
Lines the stash search never sees (advanced `{ Prefix Modifier ... }` headers and parenthesised
reminder text) are ignored when matching. Delays below roughly 0.08 to 0.12 seconds are raised
automatically, because the game needs time to register the cursor before a copy returns the right item.

## Data and credits

Modifier names, values and drop bonuses in the builder are game data taken from
[poedb.tw](https://poedb.tw). The descriptions and danger ratings are original and are only opinions.
The builder's layout is modelled on [poe.re](https://poe.re/maps). Modifier text changes between
leagues, so check anything important in the game. A small number of entries are marked as not
confirmed against poedb.

The damage check runs the engine of [Path of Building](https://github.com/PathOfBuildingCommunity/PathOfBuilding)
(Community fork, MIT licence, packed in `data/` with its licence) on your PC, through [lupa](https://github.com/scoder/lupa).

## Known limits

This is a beta, used at your own risk. Things worth knowing before you trust it:

- **The odds are estimates.** The Horticrafting and Essence numbers follow Craft of Exile's model and 3.30 game data.
  The station's real rules are not published, so check a few crafts in game before spending a lot.
- **Fix-up clicks are unverified in the game.** Using an Annulment or Exalted orb on the station item relies on the
  positions you set. Run Test positions and a Dry run first.
- **Lifeforce units.** Prices from poe.ninja are read as per single unit and shown per 1,000 for Wild / Vivid / Primal.
  If a fetched price looks wrong, type your own.
- **Ctrl+Alt+C** must be enabled in the game's options for mod counting and the Fix-up. Test read says if it worked.
- **Budget and cost** only count currencies that have a price box. Annulment orbs are not priced.
- **Items with the same text** (for example an influenced and a normal version of a mod) can share a regex row.
- The program has only been tried on a few screen setups. If positions land in the wrong place, check the display
  scaling and the game's window mode, then use Copy bug report in Settings when asking for help.

## Troubleshooting

- **Nothing happens or it only moves the mouse:** run **Test positions** to see where the cursor goes,
  and check that *Last slot* is the true bottom-right cell. Slot spacing that looks uneven triggers a
  warning when you press Start.
- **Reads come back empty:** run **Test read** over a map. If the clipboard is empty, the position or
  the game window focus is wrong.
- **"The program's libraries could not be downloaded":** the computer could not reach pypi.org, which
  is where Python libraries come from. Turn off any VPN, try another network (a phone hotspot works),
  or pause the antivirus web/HTTPS protection for a few minutes, then open the launcher again. It carries
  on where it stopped. If it still fails, use the offline version below or the single `.exe`.
- **Anything else:** click **Copy log** and include the text when you report a problem. Errors are also
  written to `chaos_map_crash.log`.

## License

MIT. See [LICENSE](LICENSE).

## Updates

The exe checks this project's GitHub releases when it starts. If a newer version exists, a bar
appears at the top with **Update now**. It downloads the new exe, verifies its checksum, replaces
itself and restarts. Your settings and presets are kept. If it ever fails, use **Manual download**.
`MapChaosRoller.exe` in a release is the same file as `RollsOfExile1.exe`: versions up to 1.4.0 look for that name.

**Publishing a new version:** raise `APP_VERSION` in `chaos_map_ui.py` and push to main. The *Build exe* workflow runs
the tests, builds both versions (`tools/build_exe.py`) and publishes the release the updater reads.

## Alteration crafting tab

The second tab spams Alteration orbs on one magic item until your target regex matches, then does
what you choose: stop, Augmentation, Regal (optionally followed by an Exalted orb), Annulment or
Scouring. With Augmentation or Annulment you can set a *final regex*: if the item doesn't match it
after the follow-up, the run goes back to Alterations. Set the position of each orb you use, plus
the item, with the Pick buttons. F8 stops, F9 starts, F10 pauses, as on the first tab.
