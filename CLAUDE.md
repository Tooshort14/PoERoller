# Rolls of Exile 1 (Path of Exile 1; called PoE Roller up to 1.4.0)

Crafting helper for Windows (Python, tkinter): repeats a craft until the item matches the player's regex, and works
out odds and costs. Public repo: github.com/Tooshort14/PoERoller. Real players use it and spend real currency on what
it does, so a wrong click or a wrong number costs them. The Path of Exile 2 app is a separate repo, RollsOfExile:
PoE2 rules, data and prices don't carry over in either direction.

## Working with the owner

- Plain language, short answers, result first. Explain any coding word you need.
- Deliver what was asked for. A question gets an answer. Change the app only when asked to change the app.
- Before a new feature, or a change to how something works: say back what you think they want, ask at least 3
  questions, one at a time, each with your recommendation and a few options, then wait for the OK. If the owner says
  "just do it", stop asking and start.
- Inside an agreed job, pick the small things yourself (a color, a layout detail, some wording) and say which in the
  report.
- On long jobs, message the owner only when it's done or you're stuck.
- Challenge ideas that look wrong, including the owner's and your own. Say so before building.
- If notes, code and the owner's words disagree, show the conflict. The owner's latest decision wins.

## Every change

1. **Understand.** Read the code involved. For a bug, reproduce it and name the cause.
2. **Test first.** Add a check that fails now and passes after: `tests/smoke_app.py` for the window, settings and
   rolling (it has a pretend game), `tests/test_recomb.py` for the Recombinator and planner numbers.
3. **Build.** Change what the task needs. Any bug you find while testing gets reproduced, fixed and tested too, and
   the report says so (owner, 2026-12-21). Bigger changes to how something works still get asked first.
4. **Prove it.** Run `python tests/run_all.py`. It also runs by itself when you finish (`.claude/hooks/check.py`).
   If a cost, chance, price or profit changed, have the `numbers-checker` agent review the diff before committing.
   For a screen change, use the changed button or feature the way a player would (dry run for anything that clicks),
   and send the owner a screenshot of it working before saying it's done. If you can't take one, say so. Take as long
   as this needs.
5. **Report.** What changed, what was tested and the result, what was NOT tested (say "not tried in the game" when
   true), and any other problems found.

## Ask first, every time

- **Push or release**: only when the owner says so for that exact change. One yes covers one push. A push or merge to
  main with a new `APP_VERSION` publishes a release, and the in-app updater offers it to every player. A release
  needs the new `APP_VERSION`, a `CHANGELOG.md` entry, and `WHATS_NEW` with a new `WHATS_NEW_ID`.
- Adding any website the app contacts.
- Deleting or changing players' saved settings, history or map samples. A renamed setting must still load the old name.
- Taking over the owner's PC while they may be playing.

## Hard limits

- Nothing that evades detection. Keep the at-your-own-risk notice.
- Everything that clicks obeys the stop key, pause, the screen-corner abort (`pyautogui.FAILSAFE`), dry run (`DRY`)
  and the orb limit. A new run loop gets its own checks for these in `tests/smoke_app.py`.
- When the item can't be read, stop. Never spend an orb on an unknown item. Read an orb stack before clicking it
  (`OrbGuard`): an empty cell makes the next click lift the item.
- The random 0-3 pixel aim and random waits between clicks stay as they are (owner, 2026-12-21).

## Numbers players rely on

- Every cost, chance and price is an estimate and is labelled as one, with its source (game version, community test).
- A missing price shows as unknown. It never counts as 0 or free.
- Check game facts against poedb.tw, the PoE wiki or the game text, and note the source and patch beside the data.

## On the owner's PC (rules from both apps)

- Chrome stays open and untouched: view-only, never click, type in, minimise or close it.
- Full-screen control hides every app that isn't granted, Discord included: grant Discord first (second monitor) and
  never click, type in or close it. Prefer background control.
- Keys go to the app in front: check with a screenshot that the game is in front before pressing any. To put the
  game in front, click an empty inventory cell, never the bottom edge (that's the taskbar when the game isn't in front).
- Never touch password prompts. In-game tests: dry run first; real orbs only with the owner's OK and a junk item.
  Test runs write to the owner's own history: say so, and ask before removing anything.
- Ask which launcher PoE1 uses before starting the game.

## Where things are

Everything is in `chaos_map_ui.py` (about 22,500 lines, of which about 5,000 are packed data). Search for the class
and read that part. Skip the insides of `BASELINE_ORIG_B64`, `_CRAFT_DATA_B64`, `_CRAFT_W_B64` and `_HORTI_B64`, and
search with `grep -nE "..." chaos_map_ui.py | cut -c1-160`.

| Page | Class |
| --- | --- |
| Main window, map rolling (`_run`), settings file | `App` |
| Alteration crafting | `CraftTab` |
| Horticrafting; Essence / Chaos | `HortiTab`; `EssenceTab` |
| Craft planner | `PlannerTab` |
| Recombinator | `RecombTab`, functions `recomb_*` |
| Dashboard; Settings | `DashboardTab`; `SettingsTab` |
| Map regex builder; item regex editor | `MapRegexBuilder`; `CraftRegexEditor` |
| Safe version (never clicks, types or looks at the screen) | `SAFE`, `NoInput`, `SafeCraftTab`; `poe1_edition.py`; `tests/smoke_safe.py` |
| Linux and macOS: everything that differs from Windows | `poe1_system.py`, `poe1_screen.py` (Windows never loads them); `tools/build_linux_mac.py`; `tests/test_system.py`; branch `linux-mac` |

`python tools/build_exe.py` builds both downloads: `RollsOfExile1.exe` (also published as `MapChaosRoller.exe`, for the
updater of old versions) and `RollsOfExile1-Safe.exe`.

`python tools/make_baseline.py <samples file>` rebuilds the built-in map sample from the owner's own
`chaos_map_samples.json`.

## Keeping this file useful

When the owner corrects you on something that will come up again, propose one short rule for this file.
