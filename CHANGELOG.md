# Changelog

## 1.1.2 (beta)
- Drop-down lists: clicking or dragging the scroll bar no longer closes the list.
- Odds windows: added the Jewels item type (Crimson, Viridian, Cobalt Jewel and Mycelium Core bases).
- Base list: hover shows every base in the group, and typing a base name finds its group; a single group reads "All bases".

## 1.1.1 (beta)
- Essence odds: the Craft list follows the item type, each essence shows its guaranteed modifier on hover, and the
  search matches the essence name or the stat it gives on that item type.
- Horticrafting odds: Fetch prices fills the lifeforce prices from poe.ninja.
- Essence and lifeforce prices can be typed per divine; cost totals also show divines.

## 1.1.0 (beta)
- Renamed to **PoE Roller**. Launcher files are now `Start_PoERoller.bat` / `Start-PoERoller.ps1`.
- New "Alteration crafting" tab: spam Alterations to a regex, then Augment, Regal (+Exalt), Annul or Scour.
- New **Horticrafting** tab with every station craft, odds and lifeforce cost (Monte Carlo, current 3.30 game data).
- New **Essence crafting** tab (Deafening essences) with odds, Scouring/direct reroll modes and chaos cost from poe.ninja prices.
- **Annul / Exalt fix-up** for Horticrafting and Essence: annul down to only the wanted mods, require a
  prefix/suffix split, or exalt when one wanted mod is missing.
- New **Settings** tab: rebind Start / Stop / Pause; delays, countdown, focus guard, alert, always-on-top
  and the debug log are shared by every tab.
- Searchable drop-downs that narrow as you type. Item Regex Editor hides stats that can never roll.
- Price fetching uses poe.ninja's current endpoints. Cost breakdowns show a total and update as prices change.

## 1.0.1
- Removed the Hold Shift option. The program now picks up a new chaos orb for every roll.
- Added an automatic update check: a bar appears when a newer release is on GitHub, and Update now replaces the exe.

## 1.0.0
- First public release.
