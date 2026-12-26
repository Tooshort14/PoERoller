# Changelog

## 1.6.1

Fixed:

- **Horticrafting: the lifeforce of the element swaps.** Eight of the twelve (fire to cold resistance, for example) named the wrong kind: in a swap Cold is Primal and Lightning is Vivid, the other way round than in a reforge. The divination card gamble takes 1,000 of all three kinds; the app counted Wild only. "Cost per craft", "Lifeforce used" and how many crafts you can afford were wrong there.
- **Horticrafting: swapping a stack** (essences, fossils, oils, catalysts, Delirium Orbs, fragments and others) takes its lifeforce for each one in the stack. The app counted it once, so with 9 essences and 3,000 lifeforce it said 100 swaps instead of 11. "Lifeforce used", your limits and the budget go by the stack now, and the run stops before a swap that your lifeforce doesn't cover.
- Horticrafting: a run stops before a craft that would pass your budget. With a budget of 600 chaos and crafts at 500 it made two.
- **Damage check: your own resistance cap.** It always took 75% for the maximum. With a cap of 80% it said nothing when an item left you at 76%, and at 74% it said "1% under the cap" instead of 6%. It also says when the cap itself gets lower.
- Damage check: when a weapon can't go with what is in your off hand, it says what comes off. With a bow the shield was still counted, and so was the off hand when a wand met another kind of weapon (those two can't be held together): the item looked much better than it is.
- "Shorten names" in the item regex editor: six stats on Shaper's and Elder's rune daggers, sceptres, wands and rings got a piece that a gem modifier has too, so a run could stop on the wrong item ("tru" is also in "Controlled Destruction"). Make those regexes again. The game data is that of 3.30.0f now; no odds changed.
- **Another orb on the position after a pause ends the run.** Orb spam takes any orb and Essence crafting any essence, so they used the new one on your item. Map chaos and Alteration crafting did it when the pause began while the run was waiting for an orb's answer.
- **Test read and Test positions stay out of a run.** Pressed during a run on another page, they moved the mouse to their own item in the middle of it, and an orb of the run could land there. Now there is no test during a run, and starting a run, or the stop key, calls a waiting test off.
- Test read and Test positions press the copy keys only while the game is in front (with "Only run while Path of Exile is the active window" ticked, as it is at first). Another program, or the app itself, got them before. Test read waits up to 12 seconds for the game.
- Map chaos: when you count open prefixes or suffixes and the copies don't name the modifiers, the run stops at the first map that fits your regex. It couldn't count, and rolled over it. An unidentified map is skipped then.
- When another program keeps Ctrl+Alt+C from the game, the price check, the Stash tools and a map run that counts prefixes and suffixes read with Ctrl+C, as the other pages do.
- Stash tools: when nothing in a tab could be read, it says so. It said "Done", with 0 items.
- Search regex: the list shows all searches, and the buttons are above it. The last ones were out of sight, and nothing said so. "Copy" without a pick says what to do.
- Two monitors: tips and the windows of the app open on the monitor where the app is, not on the main one.
- When the trade site asks for a long pause, the message says how long. It said "try again in a minute" when it was 10 minutes.
- Craft planner: it says what a Chaos Orb does to a side that is locked at the bench, and that a small lock picks at random which modifiers it keeps when that side has more than it covers.

## 1.6.0

- **New page: Damage check.** What an item does to the damage and survivability of your own build before you buy or craft it, for every place it fits, with what you would lose (resistances under the cap, missing attributes or mana). It also shows what each line of your gear gives you, and which modifiers help most on a new item. Path of Building's own engine (Community fork 2.69.1, MIT licence) works it out on your PC; nothing is sent. Price check has the same line under the price; you can switch it off there. The engine takes about 400 MB of memory while it runs and stops after five minutes. It gives the numbers of your code for normal builds; what a Glorious Vanity or the abyss jewels change on the tree isn't counted, and the page says so. The download is about 14 MB bigger for it. All numbers are estimates.
- **Fast mode** (Map chaos, Alteration crafting, Orb spam; full version only). The app types your item's name and your regex into the search box of your stash, holds the orb with Shift, uses orb after orb and reads the item only when the game lights it up, and once every 25 orbs. It is off until you tick it. A slider sets the speed: 1 to 6 orbs a second, 3 at the start, or no limit. The item has to be in your stash (a normal tab, or the big slot of the Currency tab); where the app can't see the light, the run goes on the normal way and says why. It never uses an orb before the last roll is on the screen, and it empties the search box when the run is over. With no limit that is about 6 orbs a second (measured in PoE1 3.30.0f). On the Alteration page Smart augment counts here too: with one wanted stat, an item that an Orb of Augmentation could finish lights up as well and gets one. That saves about a quarter of the Alterations, but every stop takes about 1.4 seconds, so a hit takes longer: about 40% longer at 3 orbs a second, twice as long with no limit, and more than that when the stat can be a prefix or a suffix (estimates). When the Augmentations run out, the run goes on without them. Clicking this fast is easier for GGG to notice: higher ban risk.
- **Build crafter: craft or buy.** What an item costs to craft on average, what one like it sells for, and whether an item of an earlier stage can be crafted further instead. "Price this stage" adds up what you still need. A price is only shown when at least three sellers ask about the same, and a missing price stays unknown.
- **Craft planner: your own item.** With an item loaded it also works out the cheapest way to finish that one: Exalted and Annulment Orbs, the crafting bench, the Horticrafting Station, and when to start over.
- Craft planner: makes a copy of your loot filter (a file of yours, or one you follow on the website) that shows the base you're crafting on in big text, with a sound and a star on the minimap. Your own filter isn't changed. The Safe version asks you where to save the copy.
- **New page: Is it safe?** What the app does and never does, every website it can contact and what each is told, and a check of your copy against the one on GitHub.
- Luck card: after a run that hit, how many orbs it took, the average, and how lucky that was. "Copy for Discord" copies it as a picture. You can switch it off in Settings.
- Share codes: a craft (Alteration page), a map search or a plan as one line of text, to send to others.
- Copying an item works with keyboards that have no Latin letters (Russian, Greek and others), and when another program has taken Ctrl+Alt+C for itself.
- Home has a card for each page; Settings and Is it safe? are at the bottom of the menu.
- **Safe version: live helper.** You craft, it watches: press Ctrl+Alt+C on your item after each orb, and a small window over the game, and a voice, say what you got and what comes next. Copy an orb before you use it, and it says whether it's the right one. It reads what you copied once for each press, and nothing else.
- **Safe version: Stash sweep.** Copy the items of a tab one by one; at the end one search lights up the ones worth keeping.

Fixed:

- **Your regex means the same as in the game's stash search.** A number in it (`"7. to maximum life"`) never matched the detailed copy, which has the range behind it (`+75(70-79)`), and `^` and `$` stood for the whole item instead of a line. Runs rolled past such items, on every crafting page. A regex made for the detailed copy, with the range in it, still works.
- "Your own results" leave out tries of older versions whose regex had one of these in it. Your file stays as it is.
- The item regex editor wrote `(?m)` into some regexes, and the stash search finds nothing with that. It no longer does, and older saved regexes are copied and pasted without it.
- Craft planner: its words for a modifier with two lines (armour and life) work in a run. With linked pages they went to the crafting pages, where no item could match them.
- **Craft planner: the odds count exactly the tiers and rolls that your regex matches**, and it says which ones. Before, `"[789]. to maximum life"` counted any life, about 4 times too good, and a name such as `"virile"` counted every tier. Two terms on one stat, avoided rolls, essences (with the rolls and names they really give) and the mods on your own item are worked out the same way. Checked against more than 30 kinds of pretend crafts with real rolls. As before, all odds are estimates; game data 3.30.
- Craft planner: an influence's Exalted Orb works once on an item, so each try takes another one; the price counted the same item again. Shaper's and Elder's Exalted Orbs (in the game since 3.26) are counted too. With influences ticked that your item doesn't have, the plan says so instead of planning on it.
- "Plan this item" (Build crafter): about 1 in 10 modifiers, for example flat life on body armour, got a search term that no real item has, so with linked pages a run never stopped. They get one that works now.
- **A slow server is no longer taken for a missed click.** When the game took more than about a second to show what an orb did, the next orb landed on the new roll, even if that was the hit. Now the run waits for the roll, up to about 6 seconds, also when you pause in between or another window comes to the front. Maps, Alterations, Orb spam, essences, Horticrafting and the Annul / Exalt fix-up.
- A click that the game missed doesn't count as a used orb when the run goes on (the orb stack is read to be sure), and one missed Alt + click no longer switches that setting off. An Augmentation that missed is tried again; before, an Alteration went on top. Missed clicks on a map are no longer taken for two maps that trade places, which ended the run.
- When orbs do nothing to the item, the message names one more cause: a remove-only stash tab, where the game lets no orb work.
- **Smart augment works on items of a low level.** Since 1.4.0 it went by a list with only the best tiers of each stat. When your item's level was too low for all of those, it took your stat for impossible and never used an Orb of Augmentation.
- **Find** looks for an orb at full sharpness and at any size. Up to 1.5.0 it often said "Found 0" for an orb you had just picked. The number on the stack may change, and an orb that looks nearly the same isn't taken for it.
- **Nothing is cut off where Windows shows text larger** (Settings > Display > Scale 125% or 150%, usual on laptops). The window, its lists and its texts grow along. Buttons at the right edge were out of sight, and the menu lost its last pages in a low window. The Safe version's letters are sharp there now.
- Odds windows of Horticrafting and Essence / Chaos: "Prefix" and "Suffix" above the list were missing, and a price box and "Refresh on open" were cut off.
- The list beside the Regex builder and the odds beside the item regex editor open by themselves only where there is room beside them. Their buttons ("Selected list", "Odds window") open them on every screen.
- The Find button is readable while the mouse is on it.
- Updating: no "Close?" question in the middle, which froze the program after a "No". With a run going it waits for you to press "Restart now". No black window. It works from a folder with any letter in its name, where the program closed and didn't come back, and when a file can't be replaced the old version opens again. (The update *to* 1.6.0 is still done by your old version: answer its question with Yes.)

## 1.5.0

- **New name: Rolls of Exile 1** (it was PoE Roller), with a new icon. Same program: your settings, regexes and history stay, and it updates itself as usual.
- **New: Rolls of Exile 1 Safe**, a second download without any automation. It never clicks, types, moves the mouse or takes a picture of the screen, and it looks at the clipboard only when you press its key or button. It keeps the Build crafter, Craft planner, Recombinator, Price check, Profit finder, Flip finder, Map tracker, Search regex, the map regex builder with its odds, and the regex and odds tools of the three crafting pages. It is the lowest-risk way to use the program, not a promise: Grinding Gear Games approves no tool. Each version updates only itself.
- The "Update available" bar is on every page. In 1.4.0 it was on the Map chaos page only, and the program opens on Home, so you could miss it.
- Map odds say whose maps were counted: the T16 Originator maps that come with the program were called "your own".

## 1.4.0

- Keep the orb in hand (Map chaos, Alteration, Orb spam): the roller holds Shift, so the orb stays on the cursor and every further orb is one click on the item. That is about a third faster. With an Alteration in hand it uses an Orb of Augmentation with Alt + click. Both are on and have a tick box. While it runs, pause before you click anything yourself: your click would use the orb.
- **Find works again in the downloaded app.** The library it takes pictures of the screen with (Pillow) was missing in the exe, and with Python 3.12 or newer, so "Find" kept asking to Pick the orb first, also after you had.
- The roller never clicks into its own window. That window stays on top of the game, so with one monitor it could lie over a spot, and the click would press something in the roller. The run stops now and says so.
- When a run ends because the item doesn't change any more, clicks that did nothing no longer count as used orbs or lifeforce (cost, history, "Lifeforce you have"): nothing was used.
- Alteration page: when the next orb of a hit does nothing (a missed click), the run stops and leaves the hit to you. "Regal, then check" scoured it, "Augment" and "Annul, then check" went on rerolling it, and "Annul until" could use a second Annulment. Transmutations and Scourings that do nothing end the run too, instead of clicking on until their Max. The Annul / Exalt fix-up of Horticrafting and Essence / Chaos stops in the same way.
- Orb stacks are read before an orb is clicked. An empty stack or the wrong orb stops the run before any click, so the item is never picked up instead.
- Safer pauses: after a pause, or when another window was in front, the orb stack and the item are read again before the next orb. If you put another item in the slot meanwhile, it is checked first. Runs look at the window in front right before every click and copy, so another program gets neither.
- New Build crafter page (Plan): load a Path of Building code or pobb.in link, pick a stage and an item, and see the tier of every modifier, summed lines worked out. "Plan this item" hands it to the Craft planner with a tier floor for each modifier.
- Craft planner: a tier floor for every wanted stat (T1 only, T2 or better...). Names, tiers and rolls come from the game's own text (3.30).
- Craft planner and odds windows know the bases with rules of their own (Simplex and Focused Amulet, Cogwork, Geodesic, Cryonic Ring, attack wands and others), 20 Atlas bases that were missing, and that Harvest's "add and remove" can't be used on influenced items.
- **Make your Alteration target regex again.** "Shorten names" in the item regex editor made short pieces that other modifiers have too, for about 1 in 4 stats: 35% movement speed was "hel", which is also in "of the Whelpling" (6 to 11% fire resistance), so a run could stop on the wrong item. Pieces are checked against every affix name and stat text of the item type now, lower tiers included. Start asks first when your regex still has such a piece.
- Cluster jewels: a run for a notable could stop at any other one. "Unspeakable Gifts" became "uns", which is also in the "Unscalable Value" that the game writes after every notable. That mark is left out now, and the editor says when two modifiers share a name ("of the Cloud").
- "Annul only to this regex" checks the item before the first Annulment. It used one on items that were finished already. An item with one modifier is never annulled: it could only lose your target.
- Alteration odds in the item regex editor use the modifier weights of game version 3.30. They were from an older version, so many weapon and shield odds were off by 10 to 50%, some by much more. Wands, rings, jewels, shields and warstaves have a base type drop-down where their bases roll different modifiers, and flasks have odds now.
- Attack modifiers count half on caster and minion wands, sceptres, staves and rune daggers, as in the game, in every odds window and in the Craft planner.
- With OR, a wanted stat that can't roll on a base or at the item level no longer makes the odds of the others 0. With no base type picked, the odds are the average of the bases that can roll it, and the window names each with its own odds. Stats that the game never puts on one item (modifiers of the same group, or no base that can have them all) say so instead of showing a number, in the full-craft estimate too.
- Alteration page: a magic Simplex or Focused Amulet can't have modifiers, so no orb is used on one. Smart augment knows that a magic Cogwork Ring takes suffixes only, and skips stats that the item's level can't roll.
- Recombinator: since patch 3.30.0e a crafted modifier on both items no longer helps. Odds, routes and tips use the new rule.
- Fossil weights follow the wiki's exact table, and influenced copies of a modifier are kept apart from the normal ones.
- Price check compares what a buyer would search for: cluster jewels (enchant, passives, notables), transfigured and Vaal gems, maps, Valdo maps, timeless and Forbidden jewels, Foulborn uniques, fractured and influenced items, weapon damage and defences. It says which lines it compared and which the trade site doesn't know.
- "What does it sell for?" searches at the lowest rolls your plan accepts, and shows no price when a wanted stat can't be searched or no exchange rate is known.
- A missing price is unknown, never 0. A budget that can't count what a try costs is refused at the start.
- Map chaos: the last orb's map is judged before the run stops at its limit; gear left in a selected slot is skipped, never rerolled; Delirium Orb rolls no longer count towards your own Chaos Orb odds.
- A hit counts as a match when the run stops right after it (budget, orb limit, no Regal Orb). "Own results" count every time the target came up.
- "Augment, then check" uses no orb on an item that already has two modifiers, and checks that the target is still there afterwards.
- The stop key works on the number pad and while Shift is held. The pause key, and pause and resume from your phone, work on the run that is going whichever page of the roller is open; with another page open the key did nothing.
- Horticrafting: "Lifeforce you have" goes down by the craft that ran, also when you picked another one during the run. The Annul / Exalt fix-up reads the item and the orb stack as carefully as the other pages.
- Essence / Chaos: Chaos spam is now Orb spam: any orb that rerolls the item works, including Eldritch Embers and Ichors for Eldritch implicits and Eldritch Chaos / Exalted Orbs.
- Unsafe: Factory (Stash tools) fills the inventory from the open stash tab, runs Map chaos or Alteration crafting on what it took, empties the results into a done tab, and repeats until the tab is empty. What is in your inventory at the start (your orbs) stays there. It stops when a run doesn't get to its end, for example when the orbs are gone, when the done tab is full, or when a tab's name opens another tab than the one you picked it for.
- Unsafe: Load the map device (Stash tools, or one key on the Hotkeys page) opens the device, puts in the first map of your inventory and presses Activate if you want. It finds the device's panel over any area of the Atlas, and looks at the map in the slot before it presses Activate. Threads go in by hand.
- New Stash tools page: reads a stash tab or your inventory by hovering and copying each cell (empty-looking cells are skipped), prices everything (poe.ninja, plus the trade site for rares and uniques if you want), suggests sell / vendor, finds chaos and regal recipe sets, and draws boxes on screen around items you pick or search for.
- Unsafe (behind the switch): move selected items, every 'vendor' item, or the next recipe set with Ctrl+click. Each item is read again before the click, and it stops at one that isn't the item it read before.
- Your own odds for every craft: Alteration, Horticrafting and Essence / Chaos runs remember how many tries each target took, and the log shows your real hit rate for it, kept apart for each orb or essence, item base and item level (and enchant on cluster jewels). Clicks that changed nothing, like the last ones when the orbs are gone, don't count.
- Price check > Your build: paste a Path of Building code or pobb.in link, and price checks show how the item compares with what you wear in that slot (life and resistances).
- New Search regex page: ready-made stash searches (links, sockets, item level, influence and more) plus your saved map regexes. Pick one and press the paste key in the game to drop it into the search box.
- Phone control: with an ntfy address in Phone alerts, reply stop, pause, resume or status from the ntfy app.
- Settings > Profiles: save and load a set of settings per character or league. (Importing settings while "Linked tabs" was on gave every page the same target regex. That is fixed too.)
- New Map tracker page: reads the game's log file (Client.txt, read-only) for each map's time and deaths, maps per hour, and profit per strategy (cost per map and what you earned). The current map's clock shows in the status panel over the game, and stops when the game is closed.
- A run pauses when someone whispers you (Map tracker, on by default), with a pop-up showing the message.
- Dashboard > Value: type (or price on the trade site) what a passing map is worth, and see the run's profit and whether each hit pays. Start warns you when the target costs more on average than it is worth, and you can stop after a number of chaos orbs without a match.
- New Flip finder page: scans the bulk exchange for the most valuable currency, fragments, Threads, essences and more, and shows what each costs, what buyers pay, and the margin.
- Craft planner: "What does it sell for?" searches the trade site for your base with the wanted stats and compares it with the cost of the best method.
- New Profit finder page: every craft you priced, cost against sell price, best profit first; Recheck all refreshes the prices.
- Price check (new Market page): hover an item in the game and press F7. It searches the official trade site for the same item (total resistances and life added up, like buyers search) and shows the price over the game, plus a price for your Merchant's Tab. Things that trade in bulk (currency, Threads, essences, fragments, cards) show poe.ninja's price for one and for the stack. Public data only, no login.
- Over the game: pop-ups next to the mouse and a status panel in a corner while something runs. They never take the keyboard from the game; the panel lets clicks through. Settings > Over the game.
- Hotkeys page: up to 8 keys that each send one chat command (/hideout, /exit, @last ty...). During a run these, the price check key and the search key do nothing until you pause it.
- Settings > Unsafe features: one switch, off by default, for the features that run long click chains on their own.
- New look, matching PoE2 Roller: a darker menu on the left with icons and colour-coded sections (Roll maps, Craft, Plan), Settings at the bottom, and a green dot next to a page while it is running. Cards have rounded corners and titles in their section's colour; every page has a header with its section name.
- New Home page: a banner with your saved-map count and current map odds, a tile for every page, and live numbers.
- The window opens at 1300 x 940 with the left menu (it still never opens larger than the screen).

## 1.3.8

- Dashboard: "Find a cheaper target". Type the most chaos you want to spend per map that passes, and it lists the highest stat minimums that still fit, counted on your saved maps. Your Want / Avoid and counts stay the same.
- Phone alerts (Settings): paste a Discord webhook or an ntfy.sh address to get a message for every map match and when a run ends. A short sound now also plays for each match in whole-inventory mode.

## 1.3.7

- Menu on the left: the sections are listed down the left side instead of tabs along the top. Settings has a switch to go back to tabs (applies after a restart).
- New first-launch Setup guide (also on the Map tab): Positions, Target, Check the odds (with a plain verdict and cost) and Roll. Every step can be skipped.
- New Dashboard tab: live chaos used, rolls per minute, matches and chaos per match, a chart of matches found against what the odds predict, and a "what if you loosened a minimum" table counted from your own saved maps.
- Map tab: "Compact view" opens a small always-on-top window with the odds, progress, a mini inventory and Start / Pause / Stop, so you can watch a run while you play.
- Map odds line now also counts real odds: every map the roller rerolls is remembered (chaos_map_samples.json next to the program) and the line shows how many of your own maps matched and the chaos per match, with a range. The simulation is a rough guess for Originator maps (real ones roll many more modifiers than it assumes), so the counted odds are shown first once about 150 maps are known. About 4,900 real Originator maps ship built in, so the counted odds work from the first launch.
- Map rolling: the run now stops with a clear message when the chaos orb stack runs out. It catches a map vanishing from its slot mid-roll (picked up by the click) and two maps swapping places on every click, instead of carrying on and shuffling your maps.
- Map tab: a live "is this likely to roll?" line under the regex. It uses the Needs at least / Wanted mods counts and what you marked in the Regex builder, and says whether the combination is likely, rare or not possible, with the chaos per match. Pick the map tier it is worked out for next to it.
- Settings: "Pause when I move the mouse, resume when it is still". While a run is going, moving the mouse yourself pauses it (the title bar says so), and it carries on after the mouse has been still for 2 seconds. Off by default.

## 1.3.6

- Layout: long hint text wraps to the window, the map inventory legend sits under the grid, and the Item Regex Editor, Odds window and Run history tables fit without cutting text off.
- Essence tab is now **Essence / Chaos**: tick "Chaos spam" to put a Chaos Orb stack at the first position and reroll a Rare item until it matches the shared regex (no Scouring, max-rolls and stall limits, budget in chaos).
- Craft planner: tick the item's influences and influenced modifiers can be wanted and roll; the plan can use the influence reforge or a Crusader / Redeemer / Hunter / Warlord Exalted Orb (adds the influence and one modifier), and the step lines say so. Steps now name the essence or bench craft to use and what to look for, and the planner picks the Horticrafting craft for you.
- Craft planner: an "Estimated total for the finished item" line, a numbered "Do this, in order" guide for the best method, and a "Show the fastest way too" option that lists the quickest method when it is clearly faster but costs much more.
- **Linked tabs**: one wanted-stats regex and one item (type, base, level) are shared by the Craft planner, Horticrafting, Essence, Alteration and Recombinator tabs, so a stat line you make in one is ready in all. Map regexes and the final-check regex stay separate. The "Use Horticrafting / Essence / Alteration regex" buttons are gone. Turn it off in Settings > Linked tabs and automation.
- Craft planner works out the plan by itself when you open the tab or change stats, item or fractured mod. Items copied in game (Ctrl+Alt+C) load into the Craft planner, or into Recombinator item A then B, without pressing Paste.
- Cards fold away when you click their title (remembered); Screen positions, Finding orbs, Keyboard shortcuts and the First-run checklist start folded.
- Recombinator route costs include the Alterations needed for each wanted modifier, and Compare routes, Alts column and the close confirmation.

- Bases are ranked best to worst by item level requirement, in tier sections (Top 75+, High 65-74, Mid 50-64, Low 30-49, Starter): in the base hover tips and notes on the odds windows and Craft planner, and as headed sections in the Recombinator base list, which now lists each base.

- Recombinator tab: modifier search (item type, base and item level; type words or load the Horticrafting, Essence or Craft planner regex) that adds modifiers to item A or B with side and weight filled in.
- Recombinator tab: Find a route (fewest combines or fewest items, optional crafted doubling) lists each bench craft and recombine step with odds and expected tries.
- Recombinator: one prefix on one item plus one suffix on the other uses the measured 63% one-mod result.
- **New Recombinator tab** (patch 3.30 Covens of Umbra). Paste two items with Ctrl+Alt+C (or add modifiers by hand), tick the modifiers you want and see the chance the Unpredictable Recombinator keeps them, the average combines per success, and what to do instead. Uses the community-measured 3.30 pool tables (pools 1-3 from the patch-day testing, 4-6 assumed unchanged), square-root mod weights and the crafted-doubling trick (about 40% for 1 + 1 -> 2, against 4% plain). A simulation of community data, not checked in game by this app. Gold, Thaumaturgic Dust and item level are not modelled.
- Map Regex Builder: removed the **More Scarabs** stat minimum (Scarabs are gone in 3.30; Threads remain).
- Craft planner: results now list the 3.30 bench mod-lock prices (1 mod 1 Divine, 2 mods 2 Divines, full side 4 Divines + extras). Not simulated as a route, because how a Chaos reroll treats a locked side is not confirmed.
- Fracture cost window: a note that 3.30 removed most league sources of Fractured items, so bought fractured bases are likely dearer.
- Closing a map-builder window while an odds estimate runs no longer logs an error.

## 1.3.4 (beta)
- Map Regex Builder: **Estimated chaos to roll**. Choose a tier (T1-T17 or T16 Originator) and the Want / Avoid mods or stat minimums, and it estimates the chance per reroll and the chaos needed (a simulation from game data 3.30.0.6). Leaving All tiers shows every tier at once. Off by default; tick Show estimate.
- Map Regex Builder: the tier dropdown filters the list to mods that can roll on that tier; Tier 17 mods are shown in purple.
- Map Regex Builder: **Any ONE of these minimums is enough (OR)** for stat minimums (for example 120% currency OR 140% rarity).
- Window is taller so the Breakdown box stays visible.

## 1.3.3 (beta)
- Map chaos tab: **Wanted mods, at least N prefixes / N suffixes** (Off, 1-3; Either or Both). The Roller counts how many of the modifiers you marked Want in the Regex builder each rolled map has and stops when enough match. Works in the Roller only (not in the stash search box); maps are read with Ctrl+Alt+C.
- Map Regex Builder: a **Selected modifiers** side window lists every Want / Avoid modifier as you pick them (button: Selected list).

## 1.3.2 (beta)
- Map chaos tab: the prefix / suffix filter is now **Needs at least N open prefixes / N open suffixes** (Any, 1-3), not an exact count. "At least 1 open suffix" accepts maps with 1 or 2 suffixes. Replaces the 1.3.1 exact-count version.

## 1.3.1 (beta)
- Map Regex Builder: new **Currency / more** column (more currency, maps, scarabs or threads), and the category dropdown has **Highest currency / atlas drops / rarity / pack size** views that list only the biggest bonuses. The window is wider and the columns tidier.
- Map chaos tab: **Only maps with exactly N prefixes / N suffixes** (Any, 0-3 each). Counted while rolling, so it works in the Roller only; maps are read with Ctrl+Alt+C while it is on.

## 1.3.0 (beta)
- **Find** next to every Pick: locates the orb in your inventory or stash from what it looked like when you Picked it (Annulment and Exalted backup stacks included). Settings > Finding orbs on screen sets the stash tab type (Currency, Quad or Normal). The window goes invisible during the search and returns in front. Pick always still works.
- Mod text no longer shows raw `[Key|Shown]` game markup.
- Alteration tab: tidier saved-craft button row.

## 1.2.1 (beta)
- Craft planner: clearer wording. The no-fossil baseline is now "Chaos Orbs" (reroll the Rare with Chaos Orbs, no fossils) and fossil options read "Put X + Y in a 2-socket resonator, and use it on the item".

## 1.2.0 (beta)
- **Odds, Cost & regex...** is the new name of the "Odds and cost..." button on the Horticrafting and Essence tabs, so the regex builder is easy to find.
- Odds windows: the Clear all and Paste item buttons are no longer cut off in a narrow window, and a 0% result with several stats ticked now says to press Clear all (hidden Want marks from an earlier item made results impossible).
- **Craft planner: Annul / Exalt fix-up.** Like the Horticrafting fix-up, an item that is a wanted stat short is Annulled down to its wanted mods (an Annul that hits a wanted mod spoils it) and Exalted for the missing one. Each result shows the odds and cost with and without the fix-up and the difference; orb prices come from poe.ninja (or type your own).
- Craft planner: pick a fractured mod already on the item (veiled jewel mods included) so the plan does not tell you to fracture it again; the Result box now scrolls.
- The "Odds, Cost & regex..." buttons are now solid gold and larger.
- **Fractured mod** (Horticrafting and Essence odds windows): pick the fractured mod your item already has. It cannot
  be rerolled or removed, so it stays through the craft, takes up one prefix or suffix slot (the craft can no longer roll
  that slot), blocks the other mods of its group and counts as met if it is a Want stat. The odds, the per-stat Odds
  column, Compare crafts and Best base all use it. Works for every craft type (Reforge, Essence, Influence, More / Less
  likely, Augment).
- **Best base...** (the same windows): works out the odds on every base of the item type and lists them best first.
- **Craft planner tab**: enter wanted stats (a regex) and get the cheapest route across fossil resonator combinations (up to 4 fossils, fossil and resonator prices from poe.ninja), Horticrafting crafts, essences and fracture-first routes. Optionally paste or open a picture of your item (read with Windows text recognition) or paste item text; its mods and any fractured mod are used. Fossil effects come from poedb; Tangled, Hollow, Bloodstained, Glyphic, Gilded and Fractured fossils are not modelled.
- **Backup stacks for Annul and Exalt orbs** (Horticrafting and Essence fix-up): pick up to two extra inventory stacks for each orb. When a stack runs out (the item stops changing) the run switches to the next stack and remembers it; Test positions visits them too.
- **Searches match every word** in any order and as part of a word ("max life" finds "increased maximum Life") in the odds windows, the Map regex builder and the Item regex editor.
- **Veiled mods as the fractured mod** (Jewels and Abyss Jewels): the Fractured mod list also offers the 3.30 veiled jewel mods (30 and 22). A veiled mod takes one prefix or suffix slot like any fractured mod, but blocks no craftable group.
- **Fracture cost...** (Horticrafting and Essence odds windows): for the stats you want, shows the average cost of plain crafting against fracturing one of them first (land it on a 4+ mod item, Fracturing Orb 1 in k, then craft the rest) or buying a base that is already fractured, in chaos and divine. The Fracturing Orb price is fetched from poe.ninja and can be typed. Shows the break-even price for a bought fractured base.
- **Price check on trade site** (Fracture cost window): opens pathofexile.com/trade with your wanted stats as fractured stats in a "count" group (at least 1 by default, adjustable), filtered to the item type, cheapest first.
- Settings: **Dry run** (moves the mouse and reads items, never clicks; stops after a few would-be clicks),
  **Stop when spent** budget in chaos or divines (uses the price boxes; Annulment orbs have no price box and are not
  counted), and **Copy bug report** (version, settings without screen positions, last log lines, last item read).
- Test positions on the Alteration, Horticrafting and Essence tabs now also reads the item back at the item spot and
  says whether item text (and affix headers with Ctrl+Alt+C) came through.
- Every run ends with a session summary in the log: what was used, lifeforce, total cost in chaos / divines, and how
  many fix-ups were tried, reached a match, lost a wanted mod or gave up.
- Fix-up: new "Wanted mods missing" box (1 = as before) for three or four wanted stats, and an odds line on the card
  showing the chance an Annul run keeps every wanted mod.
- Odds windows: click the Odds or Modifier header to sort; save, load and delete Want / Avoid / Have presets per item
  type; prices refresh when the window opens (option "Refresh on open", kept 15 minutes); the League box is a drop-down
  of poe.ninja's leagues; Horticrafting gets **Compare crafts** (every craft for the same stats, cheapest first).
- Essence odds window: **Compare crafts** ranks the essences that guarantee one of your Want stats (cost uses the one
  essence price in the price box for all of them).
- Settings: **First-run checklist** (set positions, Test positions, Test read, Dry run); steps 2-4 tick themselves.
- Map chaos tab: **Chaos in stash** box (the run never uses more than you have and the box counts down after each
  run; not after a dry run) and a **Matched maps** list: every match in inventory mode with its slot and map name;
  click one to see the item and outline its slot on the grid, or Copy list.
- Alteration tab clean-up: only the position and limit rows the chosen setup uses are shown ("Show all positions"
  brings the rest back); Max per item moved to a new Limits card; Smart augment and Check my orbs sit under a
  collapsible Advanced options; the "Then" actions have shorter names.
- Alteration tab: a DRY RUN badge in the status box, a worst-case cost line under Start (from the price boxes), a setup
  check before a run (same-spot or off-screen positions, a stat the final regex excludes, missing final regex), a
  plain "Next step" line when a run stops, and "(item 3 of 9)" in the status.
- Alteration tab: Quick recipes (one click sets how the item is finished), an **In stash** box per orb (the run stops
  before running out, Check my orbs fills it in, and it counts down after a run), a Finished items list (click one to
  see it and outline its slot), and the settings for each item type are remembered when you switch back to it.
- `chaos_map_history.json` is no longer tracked in the repository (it is written by the program, and is now ignored).

## 1.1.3 (beta)
- Odds windows: mods that share a group but give different stats (damage with Maces / Axes, added damage per
  weapon type, hybrid armour mods, ...) are now separate rows, each with its own tiers; they still exclude each
  other. Jewels now list 145 affixes (was 98) and Abyss Jewels 143.
- Mods that share a tier name (influence mods, Abyss "of Sin" on attacks vs spells) get their own label and regex row.
- Item Regex Editor: Jewels and Abyss Jewels hide stats that cannot roll on them (or on the chosen base); added the
  missing Abyss Jewel "of Readiness" spell block suffix.
- Fix-up: new option "Annul a useless mod first, then Exalt for the missing one". With one wanted mod missing and a
  useless mod on the item, it Annuls (if the wanted mod is removed the item is started over), then Exalts.
- Horticrafting tab: "Lifeforce you have" boxes. The run stops when that lifeforce runs out (max crafts is capped to
  what it pays for) and the amount is reduced after each run. Leave blank for no limit.
- Horticrafting / Essence odds windows: new Odds column in the stats list, the chance one craft of the chosen kind
  leaves that modifier on the item (any tier). Updates with the craft, item, level, influences and Have ticks.
- Fix-up: mods are now counted one by one against your regex, so a regex written as one term with | (for example
  `crit multi spell|crit multi global`) no longer makes it annul away a wanted mod. It never annuls below the number
  of mods that match, stops as soon as an annul removes a wanted mod, and does nothing when the regex has no positive term.
- Copy keys: Ctrl+C / Ctrl+Alt+C are now held key by key (the game could miss the Alt key). If Ctrl+Alt+C comes back
  as a plain copy the copy is retried once and the log says so; Test read reports whether it worked.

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
