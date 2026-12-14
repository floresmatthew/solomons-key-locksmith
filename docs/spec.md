# Locksmith spec

Locksmith is a level editor and randomizer for the NES game Solomon's Key, built as
a website. This file is the source of truth for goals, user stories and design;
edit it here. ROM facts (level format, constellations, tilesets, colors, bonus
rooms, item flags) live in the [ROM reference](rom/rom_reference.md), and the
research tool in `tools/rom-peek/`.

Moved from the Claude Doc "Solomon's Key randomizer spec" on 2026-12-11.

## Goal and scope

Build a Python website that randomizes the levels of Solomon's Key into challenging
but beatable layouts, with an online level editor.

- The user loads their own ROM in the browser, enters a seed, previews levels and
  downloads the randomized ROM. The ROM is never uploaded.
- The randomizer writes the same level files the editor uses.
- Functionality comes first; UI polish comes later.
- Target ROM: the US release.
- The original C# editor (in `archive/csharp-locksmith/`) could view and edit
  layouts, set start, key and door points, and add items.

## User stories

Built in this order. Each is done when every box under it is ticked.

| # | Story | Depends on | Status |
| --- | --- | --- | --- |
| 1 | Verify the ROM's checksum | None | Built in the ROM panel; needs a browser check |
| 2 | Keep the ROM in this browser | 1 | Built in the ROM panel; needs a browser check |
| 3 | Patch in 8 random levels from the game | 1 | Not started |
| 4 | A constellation in level 4 leads to a bonus stage | 3 | Research done; build not started |
| 5 | Change a set's color | None | Research done; build not started |
| 6 | Show a seed hash on the title screen | 3, ROM research | Not started |
| 7 | Custom levels in a JSON format | 1 | Not started |
| 8 | Web level editor | 7, 9 (for submitting) | Not started |
| 9 | Discord accounts, ratings and comments | None | Not started |
| 10 | Admin review and the community level pool | 7, 9 | Not started |
| 11 | Move the Solomon's Seals and show where they are | 3 | Not started |
| 12 | Keep every generated patch | 3 | Not started |
| 13 | A daily challenge seed | 12 | Not started |
| 14 | An in-game timer | ROM research | Not started |
| 15 | A results QR code at the end of the game | 14, ROM research | Not started |
| 16 | Daily leaderboards from scanned results | 9, 13, 15 | Not started |

### 1. Verify the ROM's checksum

As a player, I want the site to check my ROM's checksum, so I know the randomizer
supports my copy before I patch it.

- [x] The checksum is computed in the browser, and the ROM is not uploaded
  (`web/static/js/randomizer.js`; `skrand.core.rom.check_rom` is the Python twin for
  tools and tests).
- [ ] The page shows the ROM's CRC32 (the checksum BPS patches check) and its SHA-1.
  The CRC32 is shown, with and without the header; the SHA-1 is not computed in the
  browser yet.
- [x] Checksums are computed with and without the 16-byte header, because dump
  databases and tools differ on whether they include it.
- [x] A known ROM is named, with its region (US/JP or Europe).
- [x] An unknown or modified ROM gets a clear message, and patching stays blocked.
  The header, size, mapper and pointer tables are checked too.
- [ ] The list of known checksums is filled in. US done (in the ROM reference:
  CRC32 `B7A00D99` whole file, `40684E95` without header); Japan and Europe still
  to collect.

### 2. Keep the ROM in this browser

As a player, I want my ROM kept in my browser's storage, so I don't have to pick the
file on every visit.

- [ ] A loaded ROM is kept automatically, across refreshes and visits, until the
  player forgets it. (Changed 2026-12-14: it used to be opt-in, through a "Remember
  this ROM on this device" choice.)
- [ ] It is stored in the browser's own storage (IndexedDB) and never sent to the server.
- [ ] On a later visit the kept ROM loads, and its checksum is checked again
  (story 1) before it is used.
- [ ] A "Forget ROM" button deletes it.
- [ ] If browser storage is unavailable or has been cleared, for example in a
  private window, the page asks for the file instead.

### 3. Patch in 8 random levels from the game

As a player, I want a patched ROM whose first 8 levels are picked at random from the
game's own levels, so each run feels new and every level is known to be beatable.

- [x] Levels 1–8 are filled with 8 different levels chosen from levels 1–48. The
  special levels 49–53 are never picked.
- [x] The chosen levels swap places with levels 1–8, so every level still appears
  exactly once in the game.
- [x] A level moves whole: blocks, start, key, door, items, enemies, demon mirrors,
  timer rate and tileset.
- [x] A level is moved by swapping its 48-byte block slot and its item and enemy
  pointers, so no data grows and nothing is repacked (`skrand.core.rom.reorder_levels`).
- [x] Levels with extras tied to their level number are left out at first, because
  the extras would not move with them: levels 9, 13, 17, 19, 20, 21, 29, 30, 38, 39,
  46 and 47 (see the ROM reference's special items). The ROM confirms these extras
  are chosen by level number (the per-level handlers). Levels 4, 5, 7, 10, 18 and 24
  also have a handler whose effect is not yet known (the ROM reference's $B924);
  they are not left out, and a displaced level can land in slots 10, 18 or 24.
- [x] Levels with golden wings (7, 15, 23, 31, 39) are left out at first, because
  finishing with the wings skips five rooms and would jump past level 8. Level 7,
  which starts in slot 7, always moves out, and only to a slot no later than 42, so
  its skip stays within the 48 regular levels.
- [x] Levels that end a constellation set (4, 8, …, 48) swap only with each other,
  so slots 4 and 8 always hold a level with a constellation item (story 4).
- [ ] Expected side effects, all because the ROM chooses them by level number: a
  moved level takes the color of its new set (`SetColorTable`), and the time and
  space room triggers stay with slots 20 and 44. Neither needs extra work; the
  preview should show the new color.
- [x] The same ROM and seed always give the same 8 levels, and the seed code is
  shown and recorded. The seeded random numbers come from the project's own
  generator (`skrand.core.rng`, SplitMix64), pinned by a test, so they are the same
  on any Python version. Every seed is recorded with its patch, whether the site
  picked it or it was typed in; typing a recorded seed gives back its stored patch.
- [ ] The page previews the 8 levels, then offers the patched ROM and its BPS patch
  for download. The downloads work (the ROM downloads on Generate, the patch from a
  button) and the page lists which levels moved; the drawn preview is not built yet.
- [ ] A patched ROM is played through levels 1–8 in an emulator.

Open: should the game end after level 8? That needs a code change, so for now play
continues into level 9.

### 4. A constellation in level 4 leads to a bonus stage

The game is built from 12 sets of four levels, one set per constellation. The fourth
level of every set holds a constellation item, and collecting it sends the player to
the bonus room on exit. As a player, I want level 4 of the patched ROM to keep that
working. What is known is in the ROM reference's "Constellations, tilesets and
colors" and "Bonus rooms" sections.

- [x] Scan the ROM: list each level's picture entry (expected in levels 1, 5, …, 45)
  and every item with code 0x1C–0x1F (expected in levels 4, 8, …, 48), with
  positions and flag bits (`sk-rom-peek level all --code 1C-1F`).
- [x] Check the scan against the ROM reference tables, and fill in the missing item
  positions and tilesets there.
- [ ] Confirm the item codes and symbols. Expected: code 0x1C + ((set − 1) mod 4),
  with the symbol chosen by the level's tileset. The codes are confirmed in the ROM;
  the symbols still need an emulator check.
- [x] Find what decides the bonus trip, and which bonus room it leads to: the level
  number, the item code, or both (ROM research). Answer: any 0x1C–0x1F item sets a
  flag, and the exit then goes to room 51. Only after levels 20 and 44, with enough
  seals, does it go to room 52 or 53 instead.
- [ ] Slots 4 and 8 of the patched ROM each hold a level that ends a set (the story 3
  rule), so the constellation item comes with the level and no data grows.
- [ ] Collecting the item and exiting level 4 sends the player to the bonus room.
  Not collecting it leaves the normal level order unchanged.
- [ ] A patched ROM is played through the bonus room in an emulator.

### 5. Change a set's color

As a player, I want to change a set's color, so that, for example, Aries can be
blue, green or purple instead of always red. The constellation and tileset stay tied
together as in the original game.

- [x] Find where the game chooses each set's color: by level number, by set, or
  from level data (ROM research). Answer: by level number, one byte per set in
  `SetColorTable` ($9122), so a level moved by story 3 takes the color of its new
  set, and changing a set's color is a one-byte patch.
- [ ] The level model has a color setting, separate from the tileset and constellation.
- [ ] The writer stores the color in `SetColorTable`, without touching the tileset
  or constellation.
- [ ] The choice starts with the game's own four colors, as stored in
  `SetColorTable`: red $07, teal $1C, purple $04 and green $09.
- [ ] A patched ROM with Aries in a color other than red is checked in an emulator.

### 6. Show a seed hash on the title screen

As a racer, I want the title screen to show a short hash of my seed and settings, so
I can confirm at a glance that my ROM matches my opponent's, and that it is the seed
I generated.

- [ ] Find how the title screen is drawn: where its text is stored and in what form
  (a plain list of tile numbers, compressed data, or written by code), and which
  tile number each letter and digit uses. Start by searching for "TECMO" or "PUSH
  START BUTTON" spelled in those tile numbers (ROM research).
- [ ] Choose the line to replace, for example "PUSH START BUTTON" or the copyright
  line, keeping the same length so no free space is needed.
- [ ] The hash is computed from the seed, the settings and the generator version,
  so the same three always give the same hash and any difference changes it.
- [ ] It uses only characters the title screen already shows, in a form such as
  `SEED 3F9A 21C7`, with characters that are hard to confuse.
- [ ] The website shows the same hash before download, stores it with the seed
  record, and puts it in the downloaded file's name.
- [ ] A patched ROM shows the hash on the title screen in an emulator, and the rest
  of the title screen is unchanged.

Later option: show the hash as item pictures instead of characters, as many
randomizers do, if item graphics are available on the title screen.

### 7. Custom levels in a JSON format

As a level designer, I want to save levels as JSON files and load them into my ROM,
so I can make, share and play my own levels.

- [ ] The level format is documented in `docs/level_format.md` and carries a format
  version. One file holds one level: blocks as 12 text rows of 16 characters,
  start, key and door positions, the key's hidden and in-block flags, items by name
  and (x, y) with their hidden and in-block flags, enemies, demon mirrors (positions,
  drop rate and enemy set), timer rate, tileset, and the constellation picture or
  sign if any.
- [ ] Extras chosen by level number (seals, Bomb Jack, bats, opals, bunny) are not
  part of a level file, because the ROM attaches them to the slot, not the level.
- [ ] Any level can be exported from the user's ROM to this format (pipeline step 2),
  and converting a level to bytes and back gives the same JSON.
- [ ] A JSON level can be loaded into a chosen slot, and the result is written as a
  BPS patch (story 3's patching).
- [ ] A level that breaks a rule is refused with a message naming the problem: a
  position off the grid, the key or door on a solid block, header values out of
  range, a sign symbol its tileset cannot draw, or an item list too long for the
  space available.
- [ ] Levels exported from the original ROM are never committed or hosted, because
  they are the game's content; levels people make themselves can be shared.
- [ ] Later: a level pack format that holds several levels, for a whole custom game.
- [ ] Later: the solver marks a level as beatable before it is accepted.

### 8. Web level editor

As a level designer, I want to edit levels graphically in the browser, then save my
level as JSON or submit it to the site, so I don't have to write JSON by hand.

- [ ] The editor opens a blank level, a JSON file, or a level from the user's own
  ROM (read in the browser, never uploaded).
- [ ] The grid is drawn with the ROM's own graphics when a ROM is loaded, and with
  simple placeholder tiles otherwise, since the game's art is not hosted.
- [ ] Tools place and erase breakable and solid blocks, items (with hidden and
  in-block toggles), enemies, demon mirrors, and the start, key and door; settings
  cover the tileset, the set's color (story 5) and the constellation, offering only
  combinations the ROM can draw.
- [ ] The rules from story 7 are checked as the user edits, with a meter showing how
  much of the level's space is used.
- [ ] Undo and redo.
- [ ] Save downloads the level as JSON. Test play patches the user's ROM with the
  level in slot 1 and downloads it for an emulator.
- [ ] Submit needs the author to be signed in with Discord (story 9), and sends the
  JSON to the site under their account with their consent to share it. It is stored
  through the services layer (the UI never touches the data layer), and an admin
  approves it before it is shown publicly (story 10).

### 9. Discord accounts, ratings and comments

As a player, I want to sign in with Discord, so I can submit levels under my name and
rate and comment on other people's levels.

- [ ] Sign-in uses Discord (OAuth). The site stores only the Discord user ID, display
  name and avatar, never a password. The Discord app's secret is kept in the server's
  environment and never committed.
- [ ] Submitting a level needs a signed-in account, and the level shows its author's
  Discord name.
- [ ] Signed-in users can rate a published level once (and change their rating later)
  and comment on it. Authors cannot rate their own levels.
- [ ] Authors can edit or withdraw their own levels from My Levels, and people can delete their own
  comments. Editing a published level sends the new version back for approval.
- [ ] Anyone signed in can report a level or comment; reports go to the admins, who
  can hide a level or comment.
- [ ] A browse page lists published levels, sortable by rating and by date, with each
  level's average rating and comment count.
- [ ] Accounts, levels, ratings and comments are stored through the services layer
  in a real database, replacing the in-memory stub. The architecture tests keep the
  UI away from the data layer.
- [ ] Basic abuse limits: a cap on how often one account can submit, rate or comment.

### 10. Admin review and the community level pool

As a site admin, I want to approve or reject submitted levels, so only good levels are
published and used when the randomizer builds level sets.

- [ ] Admins are ordinary Discord accounts given the admin role by the site; the
  first admin is set in the server's configuration.
- [ ] An admin sees a queue of submitted levels and can preview each one in the
  editor (story 8) and test it.
- [ ] Approving a level publishes it: it appears on the browse page and joins the pool
  of levels the randomizer can draw from.
- [ ] Rejecting a level needs a comment. The author sees the rejection and the comment
  on their level, can revise it, and can submit it again.
- [ ] Each decision is recorded with the admin, the time and any comment.
- [ ] A random level set can draw from the game's own levels, from approved community
  levels, or from both, as a setting.
- [ ] Unpublishing a level takes it out of the pool for new seeds. Seeds already made
  keep working, because a seed records exactly which level versions it used and its
  patch is stored (story 12).

### 11. Move the Solomon's Seals and show where they are

As a player, I want the option to have the Solomon's Seals moved to other levels, and
to be told where they are, so a randomized game also changes the seal hunt.

Until this story is done, the seals stay in their original levels (9, 13, 17, 19, 21,
29, 46 and 47) in every seed.

- [ ] Find whether a seal can be placed in another level: the seals are placed by
  per-level handlers chosen by level number, so moving one means changing the
  handler tables or the seal position table, not the level data (ROM research).
- [ ] A setting moves the seals to other levels, keeping each one reachable.
- [ ] The player is told where each seal is: on the seed page and in a spoiler log
  that is hidden until asked for, so racers can choose not to see it.
- [ ] A patched ROM with moved seals is played to the princess room in an emulator.

### 12. Keep every generated patch

As a player, I want every seed's patch kept by the site, so anyone with the seed's
link gets exactly the same ROM, even after the generator changes, and old seeds stay
playable for history.

- [x] Storing the patch is part of generating a seed, not a separate action: there
  is no button for it and no sign-in is needed.
- [x] The server builds the patch when the seed is generated and stores it with the
  seed record: seed code, preset and settings, generator version, and the CRC32 of
  the ROM it applies to (the browser sends that checksum; the ROM is never
  uploaded). The title-screen hash (story 6) joins the record when it exists.
- [x] The finished ROM's checksum, which a server without the ROM cannot compute, is
  filled in by the first browser that applies the patch and reported back; later
  reports are compared with it (`mismatch` would point to a bad ROM or a bug). Until
  then the stored patch is not offered on its own.
- [ ] Patches are stored in cheap object storage (S3), with their record in the
  database. They are kept indefinitely and never edited. Today they are kept in
  memory and lost on restart.
- [ ] The seed page applies the stored patch to the visitor's own ROM in the browser,
  and offers the patch itself for download. The randomizer page already does this
  for a typed seed, and `/seeds/<code>/patch.bps` serves a completed patch.
- [x] A stored patch holds no game data. Bytes the patch moves from elsewhere in the
  ROM (for example a level's block data) are written as BPS copy-from-the-original
  actions, never as literal bytes; only bytes the project creates are literal. A test
  checks this.
- [ ] Because generating is open to everyone, the server limits how many seeds one
  visitor can generate in a short time, so the patch storage can't be flooded.

### 13. A daily challenge seed

As a player, I want one seed per day that everyone plays, so we can compete on the
same levels.

- [ ] The site chooses each day's seed and preset from the date. The first browser to
  generate it stores its patch (story 12), so every player gets the same levels.
- [ ] A player who wants to post results downloads today's seed while signed in. Their
  copy is personalized: the browser writes their player ID and their own secret key
  for the day (both from the site) into a few fixed bytes of the ROM, on top of the
  stored patch. The levels, and the title-screen hash (story 6), are the same for
  everyone; only those bytes differ.
- [ ] The player ID is the site's own short number for the account, not the Discord
  ID, so a QR code shown on a stream reveals nothing else. The key is stored by the
  site and never shown.
- [ ] Anyone can still play the daily seed without signing in; that copy carries no
  player ID, and its QR code says so, so its results can't be posted.
- [ ] The day runs midnight to midnight in one fixed time zone for everyone (which
  one is an open question).
- [ ] The home page and the daily page link to today's seed; past days' seeds stay
  playable but no longer count for the leaderboards.

### 14. An in-game timer

As a racer, I want the game to time my run, so times are measured the same way for
everyone.

- [ ] Find the ROM facts the timer needs (ROM research): unused program space for the
  new code, a few spare RAM bytes, how to hook the once-per-frame NMI handler ($8000)
  and `ExitLevel` ($C587), and where the score is kept in RAM.
- [ ] The patch counts frames (60 a second) from the start of level 1 to the end of
  the run, and keeps each level's split when `ExitLevel` runs.
- [ ] Whether pausing stops the clock is decided and documented.
- [ ] Optional: the running time is shown on screen, reusing the game's digit tiles.
- [ ] Checked in an emulator against a stopwatch.

### 15. A results QR code at the end of the game

As a player, I want the game to show a QR code when my run ends, so I can scan it with
my phone and post my result without typing anything.

- [ ] When the run ends (game over, or the seed's last level is finished), the game
  shows a QR code for a site address whose query string holds the result: the
  player ID (story 13), the seed, the score, the time in frames, how far the player
  got, the seals collected, a run number that tells two runs apart, the patch's
  generator version, and a check code (below).
- [ ] The check code is a checksum the game computes over all those fields with the
  player's own secret key, so a changed or hand-typed value fails validation, and one
  player can't make valid codes for another.
- [ ] The QR code is built by 6502 code in the patch: alphanumeric mode (uppercase
  address and fields, which keeps it small), around version 3 or 4 (29 or 33
  modules a side), low error correction. It is drawn with 16 graphics tiles, each
  holding one 2×2 block of modules, so the whole code fits on screen with its border.
- [ ] Find the space this needs (ROM research): roughly 1–2 KB of program space for
  the encoder and error correction tables, and 16 free tile slots in the graphics bank
  shown at the end. The program ROM is a fixed 32 KB, so if there is not enough room,
  this story needs a bigger change, such as moving the game to a mapper with more space.
- [ ] A seed that is shorter than the full game ends after its last level instead of
  carrying on, so the code appears (this settles the open question on story 3).
- [ ] Scanned with real phones from an emulator screen, and the decoded address checked.

### 16. Daily leaderboards from scanned results

As a player, I want my scanned result to post to today's leaderboards, so I can
compete for the day's high score and fastest time.

- [ ] The QR code is a plain link: a GET request to `/daily/submit` with the whole
  result encoded in the query string. Opening it submits the result at once, with no
  form or confirm button; the page then shows what was recorded (or why it was
  refused) and the player's place on the boards.
- [ ] No sign-in is needed to submit: the player ID in the query string says whose
  result it is, and the check code, made with that player's key, proves it came from
  their copy of the ROM. Any phone can scan it.
- [ ] Opening the link more than once is safe: the same result is recorded once, and
  opening it again just shows it. A chat app's link preview that opens it only posts
  the player's own genuine result, once.
- [ ] The server validates every submission before it counts: the player ID exists;
  the check code matches the fields under that player's key for that day; the seed is today's daily seed and the day has not ended (no submitting
  for past days); the values are possible (for example, no time faster than a set
  minimum per level); and the same result has not been submitted before, by anyone.
- [ ] Two boards per day: highest score and fastest time to finish the seed. Each
  player's best result of the day counts (assumed).
- [ ] A daily page shows today's boards and links to past days, which are read-only.
- [ ] Admins can remove an entry, and the removal is recorded.
- [ ] Limits, stated on the page: the check code proves a result came from the patched
  ROM, not that the run was fair. Each player's key is inside their own ROM, so a
  determined player could pull it out and forge codes for themselves (not for
  others), and save states or slowdown still give genuine codes. Video proof for top
  places is an option (open question).

## Site map

Draft for discussion. Every page that needs the game uses the same ROM panel, and the
ROM never leaves the browser.

Mockups (design canvases, not site code): the
[home page](https://claude.ai/artifact/DZZnETPBqhToNebLFtbqwi) (option B chosen, in
dark and light mode) and the
[randomizer page](https://claude.ai/artifact/FtrX3pHCwMVQLN9fbBgsRX) (dark mode). The
real pages are Flask templates built on `src/skrand/web/templates/base.html`.

The site has a dark and a light theme, sharing one layout: dark is navy with gold
and teal accents; light is warm off-white with white cards and darker gold and
teal so text keeps its contrast. Both live in `src/skrand/web/static/css/locksmith.css`
as color tokens; pages use the tokens, never raw colors. The theme follows the
device's setting until the player uses the sun/moon toggle in the site header
(`static/js/theme.js`), which applies the other theme and remembers it in this
browser's local storage. Dark is used when the device states no preference.

| # | Page | Address | Who | Stories |
| --- | --- | --- | --- | --- |
| – | ROM panel (shared component) | on every page that needs it | Everyone | 1, 2 |
| 1 | Home | `/` | Everyone | – |
| 2 | Randomizer | `/randomize` | Everyone | 3–6, 10 |
| 3 | Seed page | `/seed/<code>` | Everyone | 3, 6 |
| 4 | Level editor | `/editor`, `/editor/<level id>` | Everyone; submitting needs sign-in | 7, 8 |
| 5 | Level browser | `/levels` | Everyone | 9 |
| 6 | Level page | `/levels/<id>` | Everyone; rating and comments need sign-in | 9 |
| 7 | Profile | `/users/<name>` | Everyone | 9 |
| 8 | My Levels | `/my/levels` | Signed in; shows only your own levels | 9, 10 |
| 9 | Sign in and out | `/login`, `/logout` | Everyone | 9 |
| 10 | Review queue | `/admin/review` | Admins | 10 |
| 11 | Reports | `/admin/reports` | Admins | 9, 10 |
| 12 | Admin settings | `/admin/settings` | Admins | 10 |
| 13 | About and help | `/about` | Everyone | – |
| 14 | Terms and privacy | `/terms`, `/privacy` | Everyone | 9, 10 |
| 15 | Daily challenge | `/daily`, `/daily/submit` | Everyone; a copy that can post results needs sign-in to download | 13, 16 |

Who can use what (decided 2026-12-13). Playing never needs an account; only putting
something on the site, or admin work, does.

| Access | Pages and actions |
| --- | --- |
| Public, no sign-in | Home, about, terms and privacy; the randomizer and seed pages, including generating a seed (which stores its patch, story 12); the level browser, level pages and profiles; the daily challenge page and leaderboards, and submitting a scanned result (the QR link carries the player ID); the level editor, including saving JSON and test play |
| Signed in with Discord | Submitting, editing and withdrawing your own levels; rating, commenting and reporting; downloading a personal copy of the daily seed, which is needed to post results; My Levels, the list of your own submissions |
| Admins only | The review queue, reports and admin settings |

Build order: the ROM panel and pages 1–3 first (a usable randomizer, stories 1–6),
then the editor (4), then accounts, browsing, level pages, profiles and My
Levels (5–9), then the admin pages (10–12). Pages 13 and 14 are needed before the site goes public.

Status, 2026-12-14: every page exists in `src/skrand/web/`, styled only with the
tokens in `web/static/css/locksmith.css`. The ROM panel works (checksum, remember,
forget) in the header's dialog and on the home page; the randomizer page's drop zone
hands its file to the same panel, so the two always agree. The randomizer builds
seeds through the patch flow below, and a seed page opens its seed in the
randomizer (`/randomize?seed=<code>`). The editor draws blocks, start, key and door
with undo, redo, problem checks and a draft JSON file (version 0, until
`docs/level_format.md` is written). Everything else shows its layout and says
which story it waits on: the level browser is empty, level pages, profiles and
`/editor/<id>` are 404, sign-in is not open, and the admin pages are 403 for
everyone. The site runs in Docker (`docker compose up --build -d`).

### ROM panel (shared component)

Lets the player give the site their ROM once and see whether it is supported.

- Pick a ROM file, or drop it on the panel. It is read in the browser only.
- Shows the checksum result: the ROM's name and region if known, or a clear message
  that it is unknown or modified, in which case patching stays blocked.
- A note that the ROM is kept in this browser, and a "Forget ROM" button (story 2).
- Collapses to a one-line status ("Solomon's Key (USA) loaded") once a ROM is ready.

### 1. Home

Explains Locksmith in a few lines and gets the player started. Layout chosen on
2026-12-13: "three doors" (option B of the home page mockups).

- Header: the ROM status as a pill ("No ROM loaded · Load ROM") beside "Sign in
  with Discord".
- A centered headline and one line on what the site does, and that players bring
  their own ROM.
- Three cards: Randomize (the main one), Community levels, and a smaller Level
  editor card.
- A "Before you play: load your ROM" band with the ROM panel's drop zone.
- "From the community": a placeholder for now ("Community levels are coming", with a
  link to the editor). Revisit once stories 9 and 10 give real data: the plan is a
  row of level cards with a Newest / Top rated toggle.

### 2. Randomizer

Builds a randomized ROM from the player's settings and seed.

- Presets, chosen first. Picking one fills in the settings; changing a setting
  afterwards shows the preset as "Custom". Each preset is defined here, and more
  are added later with their definitions.
  - **Original game:** no changes. All 53 levels in their original order, with
    their original colors, tilesets, constellations and seals.
  - **Short race:** story 3. Levels 1–8 are 8 levels picked at random from the
    game's own levels, under story 3's rules; everything else is as in the original.
- Settings, each with a short explanation:
  - Game length: how many levels before the ending.
  - Level order: original, shuffled, or shuffled within limits.
  - Level source: the game's own levels, approved community levels, or both.
  - Colors: original, shuffled, or chosen per set.
  - Shuffle tilesets and constellations: a single on/off toggle. When on, the
    generator shuffles them, keeping only combinations the ROM can draw. The
    player never picks a tileset or constellation for a level.
  - Solomon's Seals stay in their original levels (9, 13, 17, 19, 21, 29, 46 and
    47), so there is no setting for them yet. Moving them, and telling the player
    where they went, is story 11.
- A seed box with a "Random seed" button.
- Preview: a strip of the generated levels, drawn with the player's ROM graphics, and
  the seed hash that will appear on the title screen (story 6).
- Downloads: the patched ROM and the BPS patch, named with the seed hash.
- A link to the seed page to share with others.
- Settings that need the ROM research still open are shown but disabled, with a note.

### 3. Seed page

A shareable link for one seed, mainly for races.

- The seed code, the hash, the settings and the generator version.
- The list of levels the seed uses (with links to community level pages).
- The ROM panel and a download button that applies the seed's stored patch (story
  12) to the player's own copy, so everyone gets the identical ROM even after the
  generator changes; the site never sends a ROM.
- A link to download the stored BPS patch itself.

### 4. Level editor

Draws and edits one level graphically (story 8).

- Opens a blank level, a JSON file, a level from the player's ROM, or the player's own
  community level.
- The grid in the middle, drawn with the ROM's graphics or placeholder tiles; a tool
  palette for blocks, items (with hidden and in-block toggles), enemies, demon mirrors,
  start, key and door.
- A settings side panel: tileset, color, constellation, demon mirror settings and
  timer rate.
- A problems list and a space meter that update as the player edits; undo and redo.
- Buttons: Save JSON, Load JSON, Test play (download the ROM with this level in slot 1),
  and Submit (signed-in users; shows the sharing terms and asks for consent).

### 5. Level browser

Lists published community levels.

- A grid of level cards: preview, name, author, average rating, comment count, date.
- Sort by rating or date, search by name or author, filter by tileset or constellation.
- Paged results.

### 6. Level page

Everything about one community level.

- A large preview, name, author (linked to their profile), date and version.
- Average rating and the number of ratings; signed-in users can rate (not their own levels).
- Buttons: Test play, Open in editor (makes a copy for the player), Download JSON, Report.
- Comments, newest first; signed-in users can comment and delete their own; admins
  can hide comments.
- For the author: Edit (sends the new version back for approval) and Withdraw.

### 7. Profile

One account's public page.

- Discord name and avatar, and the account's published levels.
- The same for everyone, including the account's owner; a player's own unpublished
  submissions are on My Levels.

### 8. My Levels

Everything the signed-in player has submitted, in one list (stories 9 and 10). Only
the player sees it.

- One row per level: a small preview, the name, the date submitted or last changed,
  and its status: pending review, published, rejected, or withdrawn.
- Published levels show their average rating and number of ratings, and their
  comment count, with a link to the level page.
- Rejected levels show the admin's comment and a "Revise" button that opens the level
  in the editor; saving it there and submitting sends it back for review.
- "Withdraw" on a pending or published level, after a confirmation. A withdrawn level
  leaves the browse page and the randomizer pool for new seeds; seeds already made
  keep working because their patches are stored (story 12). A withdrawn level can be
  submitted again later (assumed).
- Sorting by date or status, and an empty state that links to the editor.
- Linked from the header ("My Levels") once the player is signed in.

### 9. Sign in and out

Not a page so much as a flow.

- "Sign in with Discord" in the header sends the player to Discord and back.
- The header then shows their name and avatar, a link to their profile, "My Levels"
  and "Sign out".
- Admins also see an "Admin" link.

### 10. Review queue

Where admins approve or reject submitted levels (story 10).

- The list of pending levels, oldest first, with author and date.
- Opening one shows the preview, the problems check, and Test play.
- Approve publishes the level and adds it to the randomizer pool. Reject needs a comment,
  which the author sees.
- A history tab with past decisions: admin, time, decision and comment.

### 11. Reports

Where admins deal with reported levels and comments.

- Open reports with the reason, the reporter and a link to the level or comment.
- Actions: hide the level or comment, or dismiss the report; each action is recorded.

### 12. Admin settings

Site settings for admins; can wait until there is more than one admin.

- Give or remove the admin role for an account.
- Which levels are in the randomizer pool by default.

### 13. About and help

- How to get started, step by step, and why players bring their own ROM.
- Frequently asked questions (checksum problems, emulators, races).
- Credits: the ROM maps by Kai E. Frøland and Data Crystal, the NES Maps sheet by Rick N.
  Bruns, jdharms' NES Open tools, and the original Locksmith editor.

### 14. Terms and privacy

- Terms: what authors agree to when submitting a level (the open question on sharing
  terms), and the rules for comments.
- Privacy: the site keeps only the Discord ID, name and avatar, plus levels, ratings,
  comments and daily results; never a ROM. A daily copy of the game carries the
  player's site number (not their Discord ID), which shows in its QR code.

### 15. Daily challenge

Today's seed and leaderboards (stories 13 and 16).

- Today's seed with a "Play today's seed" button (the randomizer's download flow),
  and the time left before the day ends. Signed in, the download is the player's
  personal copy, which can post results; signed out, the page says results from that
  copy can't be posted.
- Two leaderboards, highest score and fastest time, with each player's Discord name,
  result and time of submission.
- Links to past days' boards, which are read-only.
- `/daily/submit` is where a scanned QR code lands. The link itself submits the
  result (a GET with the result and player ID in the query string), with no sign-in:
  the site validates and records it, then shows what was recorded and the player's
  place, or why it was refused.

## The level pipeline

The work follows the process the NES Open Golf randomizer used, with the online
level editor at its center:

1. Learn how levels are stored in the ROM. Done for the level data, the loaders,
   the per-level extras, the bonus rooms and the colors (see the ROM reference);
   the remaining gaps are listed under open questions.
2. Read every level from the ROM into human-readable JSON: one file per level,
   blocks as 12 text rows like the concept level below, and items, enemies, start,
   key and door by name and (x, y) position, with hidden and in-block flags spelled
   out. A ROM dump tool exports every level and the fixed-address extras (seals,
   Bomb Jacks, masks) this way. `sk-rom-peek level` already decodes every level the
   way the game loads it, so the exporter builds on that decoder.
3. Render level JSON as images, drawn in the browser with the ROM's own graphics.
4. Create and edit level JSON in the online level editor (stories 7 and 8). The
   randomizer is a second way to make the same JSON, and the solver checks it.
5. Write level JSON back to the ROM as a BPS patch, passing the round-trip test.

After that: build the solver, then generate fully new levels and tune difficulty.

## Architecture and generation rules

- The Flask site in `src/skrand/` (run with Docker) serves the pages and records
  seed details, accounts, community levels, ratings and comments through its data
  layer. The UI never touches the data layer; tests in
  `tests/test_architecture.py` enforce this.
- Accounts come only from Discord sign-in (story 9); the site keeps no passwords.
- Hosting is AWS, sized for a low-traffic site. The database is the cheapest managed
  option that fits, such as the smallest PostgreSQL instance on RDS. The data layer
  goes through a database library (for example SQLAlchemy), so tests and local
  development can use SQLite and production uses RDS without code changes. Secrets
  (database password, Discord app secret) live in AWS's secret storage, never in the repo.
- The server builds patches; the browser applies them (decided 2026-12-13). The
  server never sees a ROM, so a patch may only copy bytes within the player's ROM at
  addresses known from the ROM research, or write bytes the project creates. Every
  address a patch touches must be recorded in `docs/rom/rom_reference.md` before the
  server uses it; the server never reads one from a ROM. The randomizer logic stays
  on the server.

| Module | Job | Status |
| --- | --- | --- |
| `core/rom.py` | Check a ROM; move levels between slots | Built |
| `core/rng.py` | Seeded random numbers, identical everywhere | Built |
| `core/randomizer.py` | Presets, level plans from a seed, `build_patch()` | Built |
| `core/bps.py` | BPS patches from known edits, finishing and applying | Built |
| `core/seeds.py` | Seed codes with the generator version | Built |
| solver | Reject unbeatable levels | Not started |
| `services/seed_service.py` | Generate or reuse a seed's patch, store it, take the reported checksum | Built |
| `web/static/js/bps.js` | CRC32, apply a BPS patch, fill in the finished checksum (twin of `core/bps.py`) | Built |
| `web/static/js/randomizer.js` | Check the ROM locally, ask for the patch, apply, download, report the checksum | Built |

The flow: the page checks the ROM and sends only its CRC32 with the preset and seed
to `POST /api/generate`. The server answers with the seed code, the moves and the
patch. The page applies the patch, fills in the finished checksum, offers the ROM
and the patch, and reports the checksum to `POST /api/seeds/<code>/target-crc`.
`tools/browser-check/randomizer_check.py` runs this in Chromium against the made-up
test ROM, and `tests/test_bps_js.py` runs `bps.js` with Node.

What the server can patch with today's research:

| Feature | Addresses | Ready |
| --- | --- | --- |
| Short race (story 3) and the sign that moves with it (story 4) | Item and enemy pointer tables, block slots | Yes |
| Set colors (story 5) | `SetColorTable` | Yes |
| Tileset and constellation shuffle | Each level's item-list end code, whose position depends on the list's length | No: record all 53 positions first |
| Seed hash on the title screen (story 6) | Title-screen text | No: open research |
| Moving seals (story 11) | Per-level handler tables | Partly |
| Timer and QR code (stories 14, 15) | Free space, hooks, score address | No: open research |

Rules:

- The same ROM, seed and settings give the same output.
- The key and then the door must be reachable.
- The first solver assumes only jumping and creating or breaking blocks, with no fireballs.
- The rightmost column stays solid to prevent wrap-around.
- Stay within the ROM's existing space (726 enemy bytes, 1,402 item bytes) with no
  repacking, and cap items and enemies per level so no single level overloads its share.
- Item header bytes 0 and 1 (demon mirror drop rates) must be 0–15, and bytes 2 and
  3 (mirror enemy sets) 0–16. The loader indexes those tables without a check, so a
  larger value silently reads the next table.
- Difficulty comes from enemies, timer rate and path length. Playtesting confirms
  enemy fairness.
- Once the key's flags are confirmed in an emulator (the code is read: header byte
  4 bit 7 hidden, bit 6 in a block): a hidden or in-block key counts as reachable
  only if Dana can reach its tile and create or break a block there; a hidden item
  is never required to finish a level.
- In the original levels no hidden item sits on a block-mask tile, and an in-block
  item is never on a solid tile. Most in-block items also set the breakable mask
  bit, but 11 do not, because the item's own flag probably draws the block. Open:
  should the editor always set the breakable bit under an in-block item? The
  item overwrites it either way, so it looks harmless.

## Patching: built on the server, applied in the browser

The ROM never leaves the user's computer, so the site never hosts or receives a
copyrighted file. The server builds a BPS patch from the seed and preset alone,
using only addresses known from the ROM research; the browser applies it to the
player's ROM in memory and saves the result. This is not legal advice.

The server cannot compute the finished ROM's checksum, which a BPS file ends with,
so it leaves that field empty. The browser fills it in after applying (so the
downloaded patch works in other tools) and reports it, completing the stored patch.

Flow:

1. The user picks their ROM, or the page loads the copy they chose to keep in this
   browser (story 2). It is never uploaded.
2. The page checks the file: size (65,552 bytes: 16-byte header, 32 KB program,
   32 KB graphics), NES header, mapper 3, and the ROM's CRC32 against the known list.
3. The user picks a preset and enters a seed, or leaves it empty for a new one.
4. The page sends the preset, the seed and the ROM's CRC32. The server plans the
   levels, builds the patch, records the seed with its patch, and sends it back.
5. The page applies the patch, fills in the finished checksum, offers the patched ROM
   and the BPS file for download, and reports the checksum. (Previews drawn from the
   ROM's own graphics come later.)

BPS patch details:

- A BPS file is the header `BPS1`, the original, patched and metadata sizes, a list
  of actions, and three CRC32 checksums (original ROM, patched ROM, patch).
- The server's writer uses three action modes: read from the original at the same
  position, copy from elsewhere in the original, and read new bytes from the patch.
  The appliers (Python and JavaScript) also support the fourth (copy from earlier in
  the output), so patches from other tools apply.
- A patch holds only copy instructions, the project's new bytes and checksums, no
  original ROM data.
- The applier checks the original's size and CRC32 first and refuses anything else,
  such as another region or a different header. It checks the patched ROM's CRC32
  after applying.
- These details were checked against the python-bps library (see project checks).

Rules:

- Nothing from the ROM is uploaded, logged or committed to the repository.
- Previews are drawn in the browser from the loaded ROM. The archived C# editor's
  `Resources/*.gif` files look like game art, so they are not reused until checked.
- Tests use made-up data. Tests that need a real ROM run only on a developer's
  machine, with the path in an environment variable.
- `core/bps.py` and `web/static/js/bps.js` implement the same format and change
  together; `tests/test_bps_js.py` holds them to each other.
- A seed code includes the generator version, because a changed algorithm gives
  different levels from the same seed.

## Round-trip test

A byte-identical save is not the pass condition. In earlier tests of the old editor,
an unchanged level came back with different bytes, so the original ROM data is not a
canonical encoding.

The test is semantic: decode every level, encode it, decode it again, and require the
two decoded levels to match (blocks, start, key, door, items, enemies, tileset).
Every differing byte is logged with its offset so the differences can be explained.

Candidate causes, from reading the old code and not yet confirmed:

- A tile set in both masks counts as solid, so tidying it changes bytes but not the level.
- Items are regrouped by type and recompressed on save, which changes their order and length.
- Items are written in place with no length check, so a longer list overwrites the
  start of the next level's data. This best fits the overwritten bytes described.

Levels the randomizer does not change are never re-encoded, so their original bytes
stay as they are.

## Old C# editor reference

The original editor, in `archive/csharp-locksmith/`, is the starting point for the
Python port. Its data layer is reusable; its WinForms screens and the `Romulus.dll`
framework are not ported.

| Concern | Old code | Python home | Plan |
| --- | --- | --- | --- |
| Pointer table lookup | `SolRom.GetAddressByPointers` | `rom.py` | Reuse the logic |
| Block masks (24 bytes, 2 per row) | `Level.LoadBlocksFromROM`, `SolRom.SaveBlocks` | `rom.py` | Reuse the logic |
| Item stream read | `Level.LoadItemList` | `rom.py` | Reuse; also accept end code 0x00 |
| Item stream write | `Level.GetItemListOutput` | `rom.py` | Rewrite: keep order, check length |
| Enemy list read | `Level.LoadEnemyList` | `rom.py` | Rewrite: code and position are read from the same byte, and the lifetime rotation is not decoded |
| Enemy list write | none | `rom.py` | New |
| Patch output | `IPS.cs`, `IPSPatch.cs` | `core/bps.py` (built) | Replace: the project uses BPS, and the old IPS writer used the wrong field sizes |
| Tile graphics and palettes | `SolRom` constructor, `SolKeySprites.cs` | preview | Reuse tile offsets and the tile map; palettes are hard-coded |
| Level validation | `Level.ValidateLevel` (stub) | `solver.py` | New |
| Editor screens, undo | `Forms/*`, `UndoRedo.cs` | none | Not ported |

## Concept level

A hand-designed layout showing the intended feel; not yet verified as beatable.

```
................
.D.........WKB..
BBBB.......WBW..
......J.........
....BBBWW....BBB
..........E.....
WW...........B..
.....BB..BBBBB..
...J............
..BBBB...WW...E.
..........BB.BBB
.S...BB.........
```

S start, K key, D door, E enemy, J jewel, B breakable, W solid. It omits the solid
right column required above.

## Open questions

Updated 2026-12-11 after the level loader research.

**Design decisions** (no research needed):

- [ ] Should the game end after level 8 in story 3, or carry on into level 9? Story
  15 needs a shorter seed to end after its last level, so the results code can appear.
- [ ] Is the per-level space cap the original size of each level's slot, or may
  space move between levels (which needs pointer rewrites)?
- [ ] Should the editor always set the breakable-mask bit under an in-block item?
  (It looks harmless either way; see the architecture rules.)
- [ ] Which special rooms and hidden items stay unchanged by the randomizer?
- [ ] Should later difficulty settings require fireballs?
- [ ] Should generated levels be dense puzzle rooms or open platforms?
- [x] Where patches are built. Decided 2026-12-13: on the server, from known
  addresses, applied in the browser with plain JavaScript. (A first version ran the
  Python core in the browser with Pyodide; it was replaced the same day.)
- [ ] What terms cover sharing a community level (for example, the author lets the
  site publish it and use it in random level sets)? Settled: authors sign in with
  Discord, others rate and comment, and admins approve or reject (stories 9 and 10).
- [ ] Which database engine on RDS: PostgreSQL (suggested: the usual choice with
  Python and no license cost) or SQL Server Express. Settled: hosting on AWS with a
  cheap managed database.
- [ ] Definitions of further presets beyond "Original game" and "Short race".
- [ ] Fonts (Inter, Space Grotesk, Press Start 2P) load from Google Fonts, so
  visitors' browsers contact Google. Host them on the site instead?
- [ ] Daily challenge: which time zone sets the day, whether a run started before
  midnight can be submitted shortly after it, which preset the daily seed uses, and
  whether top places need video proof (stories 13 and 16).

Decided on 2026-12-13: presets exist, starting with "Original game" and "Short race";
seals stay in their original levels until story 11; tilesets and constellations are
one shuffle toggle, never chosen per level; every generated patch is stored (story 12)
instead of warning about older generator versions.

**ROM research still open** (details in the ROM reference's open questions):

- [ ] What the `$B924` handler does. It runs on levels 4, 5, 7, 10, 18, 19, 24, 30
  and 46. Levels 7, 19, 30 and 46 are already excluded from story 3, but 4, 5, 10,
  18 and 24 are candidates, so this decides whether they can move.
- [ ] Emulator checks of what the disassembly found: the key's hidden and in-block
  bits, an in-block item drawing its own block, a changed color byte, the sign
  symbols following the tileset, which of rooms 52 and 53 is time and which is
  space, and the loaders with breakpoints.
- [ ] What header byte 4's timer rate (`$0436`) and the enemy list's first byte
  control, what item $21 is, and where the start position is read.
- [ ] Japan and Europe checksums (story 1).
- [ ] How the title screen is drawn, and the tile numbers of its letters and
  digits (story 6).
- [ ] Dana's movement and block rules, and enemy behavior, for the solver.
- [ ] For the timer and results QR code (stories 14 and 15): unused program space,
  spare RAM, the NMI and `ExitLevel` hooks, the score's RAM address, how the game
  ends, and 16 free tile slots in a graphics bank.

**Project checks:**

- [ ] Build the Docker images once (`docker compose up --build`); they have not been built yet.
- [x] Verify the BPS writer against a reference BPS tool before trusting it. Checked
  against the python-bps library (byuu's format): it applied 25 generated patches
  and produced the same ROMs. Still worth one check with Flips or beat on the real ROM.

**Settled:** the old C# code is archived in this repo; the NES Open Golf randomizer
reference is [jdharms/nes-open-tools](https://github.com/jdharms/nes-open-tools);
the target ROM is the US release. From ROM research: the sign item (not the level
number) sends the player to the bonus room; colors come from `SetColorTable` by
level number; seals, Bomb Jack, bats, opals and special rooms come from per-level
handlers chosen by level number; every sign and picture position is known.
