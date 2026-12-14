# Solomon's Key ROM reference

What is known about how the game stores its levels and secrets. This file is the
source of truth for ROM facts used by the Locksmith editor and randomizer
([product spec](../spec.md)). Where to find each thing in the ROM is in
[`rom_map.md`](rom_map.md); confirmed names live in the Mesen label file
[`solomons_key_us.mlb`](solomons_key_us.mlb), and facts the research tool needs
in [`research.json`](research.json). The tool itself is in `tools/rom-peek/`.

**Addresses the site patches:** the server builds patches without a ROM, so every
address a patch touches must be recorded here first (spec, "Patching"). In use
today: the item and enemy pointer tables and the level block slots (Short race,
`skrand.core.rom`).

**Keeping it current:** when research confirms, corrects or adds a fact, change it
here in the same commit as the label change, and say how it was confirmed (ROM
map, old editor, this repo's tools, or an emulator check). Mark guesses as
inferred. Offsets below are file offsets (with the 16-byte header), as the public
ROM maps give them; `sk-rom-peek addr` converts them.

Target ROM: the US release (`Solomon's Key (USA).nes`).

| Checksum | Whole file | Without header |
| --- | --- | --- |
| CRC32 | `B7A00D99` | `40684E95` |
| SHA-1 | `5ef1aa6e8d9a811bf19149df6b23ee3469acb111` | `222e19511d64872e0b47a47d77ecc9bb3ebc52dc` |

From `sk-rom-peek info`: mapper 3, 32 KB program and 32 KB graphics ROM,
horizontal mirroring; NMI $8000, RESET $8C00. The IRQ vector points into RAM
($00FF), so IRQ is probably unused.

## Sources

- [Kai E. Frøland's ROM map](https://otakon273.duckdns.org/Consoles/RomHacking.net/rhdn_20240801/documents/[902]solomon%27s_key_rom_map.html)
  (archived from romhacking.net): level data layout, enemy and item codes, extras.
- [Data Crystal ROM map](https://datacrystal.tcrf.net/wiki/Solomon%27s_Key/ROM_map):
  agrees on block, item and enemy layouts; adds item meanings.
- The original Locksmith C# editor (archived in the Locksmith repo): read and wrote
  blocks, items and pointers successfully.
- NES Maps sheet by Rick N. Bruns (2006): room images, used for constellation
  positions, colors and tilesets.
- [Speed Demos Archive](https://kb.speeddemosarchive.com/Solomon%27s_Key_(NES)/Game_Mechanics)
  and [StrategyWiki](https://strategywiki.org/wiki/Solomon%27s_Key/Console_Bonus):
  room flow and bonus rooms.

## Level data

53 levels, each a 16×12 grid.

| Section | US/JP offset | EU offset | Size (bytes) |
| --- | --- | --- | --- |
| Enemy pointer table | 0x5CFC | 0x5C7C | 106 |
| Enemy data | 0x5D66 | 0x5CE6 | 726 |
| Block data | 0x603C | 0x5FBC | 2544 |
| Item pointer table | 0x6A2C | 0x69AC | 106 |
| Item data | 0x6A96 | 0x6A16 | 1402 |

- Pointer tables hold all 53 low bytes first, then all 53 high bytes, with no
  slack between them. The file offset of a pointer is `(hi << 8 | lo) - 0x8000 + 0x10`.
- Positions are one byte: high nibble is row + 1, low nibble is column. A high
  nibble of 0 puts something off screen (used to hide the key and door in special rooms).
- Each level has 48 block bytes: a 24-byte breakable mask, then a 24-byte solid
  mask. Each mask is 12 rows of 2 bytes (columns 0–7, then 8–15, most significant
  bit first). Solid wins where both are set. The old editor confirms 24 bytes per
  mask; the ROM map's "12 bytes" is wrong.
- The rightmost column is solid in the original game; a gap there lets Dana walk
  through and wrap around.
- Item data starts with a 10-byte header: mirror 2 schedule, mirror 1 schedule,
  mirror 2 enemy set, mirror 1 enemy set, key status and timer rate, door, key,
  start, mirror 1 position, mirror 2 position.
- Then item code and position pairs. Codes 0xC0–0xDF repeat the next item
  (count = code − 0xC0 + 1, then the item code, then that many positions).
- The list ends with 0x00 or 0xE0–0xEF (the code's bits 2–3 give the tileset), or
  with a constellation picture code 0xF0–0xFB followed by its position.
- Enemy data is a spawn lifetime byte (rotated right 3 bits), then enemy code and
  position pairs, ended by 0x00.

### Level loader (this project's disassembly; not yet checked in an emulator)

Both pointer tables are read by code, indexed by the current level (RAM `$0428`,
`CurrentLevelIndex`, 0-based), with the high byte read 53 bytes after the low one.
The first pointers land on the first byte of their data sections and the last
ones inside them: items $EA86 to $EFB7, enemies $DD56 to $E02A, which leaves exactly
the 2 bytes before the block data for the last enemy list.

- **`LoadLevelItems`** ($97C8, called from $9071) puts the item pointer in $30/$31,
  then:
  - header bytes 0 and 1 index the demon mirror drop-rate pointer tables (16
    entries), and the resulting pointers go to $36–$39;
  - header bytes 2 and 3 index the mirror enemy-set pointer tables (17 entries),
    and the resulting pointers go to $3A–$3D;
  - header byte 4 is kept whole in $00 (bit 7 is tested later); its low nibble
    indexes a table at $99BF (`MaybeTimerRateTable`) and the result goes to
    `$0436`. That fits the ROM map's "key status and timer rate"; the rest of the
    routine has not been read yet.
- **`LoadLevelEnemies`** ($961B, called from $9091) puts the enemy pointer in
  $2C/$2D, splits the first byte into $0426 (top 3 bits) and $0427 (low 5 bits),
  then reads code and position pairs until 0x00.
- The code from $9066 to $9098 calls the item loader, other setup routines, then
  the enemy loader, so it looks like the level-start sequence.
- The mirror tables are only ever indexed by header bytes, so an edited header
  byte past 15 (drop rate) or 16 (enemy set) would silently read the next table.

**Order at level start** ($902A onward): pick the room (special rooms below),
`LoadLevelBlocks` ($9045), `LoadLevelItems` ($9071), `LoadLevelEnemies` ($9091).
A per-level handler (`RunLevelHandler`, below) runs as a task and waits for the
items to be loaded before adding seals, masks and other extras.

**The tile map** (`TileMap`, RAM $0304 + position, positions $00–$DF) is what all
of these write, one byte per tile:

| Value | Meaning | Written by |
| --- | --- | --- |
| $10 | Empty | `LoadLevelBlocks` fills everything first |
| $F8 | Solid block | Rows $00–$0F and $D0–$DF (border above and below the playfield), then the solid mask |
| $90 | Breakable block | The breakable mask, before the solid mask, so solid wins |
| $02 / $07 | Door / open door | Header byte 5; `TakeKey` writes $07 |
| $06 | Key | Header byte 6 |
| $05 | Demon mirror | Header bytes 8 and 9 |
| other | Item code, +$40 hidden, +$80 in a block | The item stream, written over whatever the masks put there |

The masks are unpacked by `UnpackTileMask` ($9A4B): it reads the 24 bytes from the
last one, low bit first, from tile $CF downward, which is the same as "2 bytes per
row, most significant bit = leftmost column". `sk-rom-peek level <n>` decodes a level
this way and prints the grid.

**Header byte 4 and the key** (`LoadLevelItems` $9853–$986E):

- Bit 7 set: the key is written as $46 (hidden). Bit 6 set: $86 (in a block). If
  both are set, in a block wins (it is stored last).
- So the key ends up with the same flag bits as any other item (hidden $40, in a
  block $80); only the header bits are swapped. This settles the conflict in the
  hidden-items section below. Not yet checked in an emulator.
- Low nibble: index into `MaybeTimerRateTable` ($99BF, 3 entries), result in
  $0436. Values seen: 0, 1 and 2.
- Header byte 7 (start) is skipped here and read elsewhere.
- No key (byte 6 = 0, levels 49 and 50): $35 is written at the door position instead.

**Item stream** ($98C2–$98FE):

- Codes $C0–$DF repeat: count = code − $C0 + 1, then the item, then the positions.
- Codes $E0 and up, or $00, end the list (`CurrentTileset` $7D = bits 2–3). With bit
  4 set ($F0–$FB) the next byte is the constellation picture's position (`PicturePos`).
- Item codes whose low 6 bits are $2E or more are placed only on the first load of
  a level: `LoadLevelItems` sets bit 0 of $7C at the end ($994C) and the level-change
  code clears it. These are probably the bonus items that do not come back after a
  lost life (inferred). 27 such items appear across the game.
- Level 51 (index $32) also gets 16 items from `BonusRoomItemTable` ($99E2), placed
  from a random start in the 32-entry `BonusRoomPositionTable` ($99C2).

**Hidden and in-block items as stored** (all 53 levels, `sk-rom-peek level all`):

- 138 hidden items and 100 in-block items.
- No hidden item sits on a tile the block masks fill.
- 89 in-block items also have their tile set in the breakable mask, but 11 (three of
  them keys, in levels 43, 45 and 46) sit on empty tiles. The item overwrites the
  mask's $90 either way, and $90 is $10 + $80, so the in-block flag itself is
  probably what draws the block (inferred; check in an emulator).

### Per-level handlers (this project's disassembly)

`RunLevelHandler` ($B808) jumps to `LevelHandlerGroupTable[level index / 8]` +
`LevelHandlerOffsetTable[level index]`. The handler is chosen by **level number**,
so it does not move with a level's data:

| Levels | Handler | What it does |
| --- | --- | --- |
| 9, 13, 17, 19, 21, 29, 46, 47 | `LDA #bit` then `PlaceSeal` | Seal bits $01, $02, $04, $08, $10, $20, $40, $80 |
| 17 | $B87A (after its seal) | Bomb Jack: 11 hits on tile $7E (`BombJackLevel17Pos`) spawn an object at $6E |
| 39 | $B974 | Bomb Jack: 11 hits on tile $56 (`BombJackLevel39Pos`) spawn an object at $36 |
| 20 | $B8B0 | Writes item $04 on every tile of `Level20BatMask`, then runs $B8CC with tile $20 |
| 38 | $B99A | Runs $B8CC with tile $9E. Levels 20 and 38 are the Tecmo bunny levels, so $B8CC is probably the bunny (unconfirmed) |
| 30 | $B95F | Writes item $27 on every tile of `Level30OpalMask` |
| 4, 5, 7, 10, 18, 19, 24, 30, 46 | $B924 (alone or after the above) | Waits for $057F bit 7, then sets bit 6 of $04F7. Meaning unknown |
| 49–53 | $B9B0, $BA34, $B9AF, $B9F8, $B9FC | Special rooms: level 49 adds breakable blocks at the 12 positions in `Level49BlockPosTable`; 52 and 53 write item $21 (probably a page) at $37 and $A7 |
| all others | an RTS | Nothing |

### Item pickups and the room after a level

Touching an item runs `JumpTableAfterCall` ($8EA9) with the code − 6 at $C4D0;
the table follows the call (`ItemPickupHandlerTable`, codes $06–$22):

- $06 key: `TakeKey` writes the open door ($07) at header byte 5's position.
- $07 open door: `ExitLevel` ($C587).
- $1C–$1F constellation sign: `TakeConstellationSign` sets bit 3 of $78.
- $20 seal: `TakeSeal` adds 1 to the seal count ($79) and this level's bit to $7A.
- $21 (probably a page): sets bit 6 of $78 if the real level index is below 30,
  else bit 7.
- $22 golden wings: sets bit 6 of $28; `ExitLevel` then adds 5 to the level index.

`ExitLevel` picks the next room:

1. With the wings, it adds 5 to the level index.
2. It then moves on one level, except after level 48: with all 8 seals the next
   is 49 (the princess room), otherwise 50.
3. If a sign was taken in this level (bit 3 of $78), it sets the room flags in $78:
   - room 52 if this was level 20 and at least 4 seals are held;
   - room 53 if this was level 44 and at least 6 seals are held;
   - room 51 (the bonus room) in every other case.
4. The next level start sees the flags, saves the real level in `SavedLevelIndex`
   ($0429), loads room 51, 52 or 53, and restores the real level afterwards.

So **the sign item, not the level number, sends the player to the bonus room**:
any level whose item list holds a $1C–$1F sign does it. Only rooms 52 and 53 also
depend on the level number (20 and 44) and the seal count.

### Tasks

`SwitchTask` ($8DB4) saves the stack pointer in `$12 + task`, moves the task
index in `$0302` to the next of 8 slots, loads that task's stack pointer, sets carry
and returns. A `JSR SwitchTask` therefore returns into another task, and the
`BCS` after it always branches. Much of the game probably runs as tasks entered
by stack switches, which is why `sk-rom-peek trace` reaches only about 3 KB of
code. Its "BRK reached" conflict at $8D26 is the never-taken path after one
of these `BCS`.

## Constellations, tilesets and colors

The 48 levels form 12 sets of four, one per constellation in zodiac order. Each set
has one color, but the tileset changes from level to level, so color and tileset
are separate in the ROM.

- **Color:** the background palette. Four are used (red, teal, purple, green), one
  per set. The game reads it from `SetColorTable` ($9122, file 0x1132), one byte
  per four levels, indexed by level index / 4 ($90C6): $07 red, $1C teal, $04
  purple, $09 green, and $80 for levels 49 onward (gray). All 12 entries match the
  color column below. Because the index is the level number, a level moved to
  another slot takes the color of its new set. This project's disassembly; not yet
  changed and checked in an emulator.
- **Tileset:** which of three graphics banks draws walls and background: 0 small
  bricks, 1 large bricks, 2 rubble. Set per level by the item list's end code.
- **Constellation picture:** the large picture in the first level of a set: end code
  0xF0–0xFB plus a position. The code also sets that level's tileset, because each
  graphics bank holds four of the pictures.
- **Constellation item:** the collectible symbol in the fourth level of a set.
  Collecting it sends the player to the bonus room on exit. It is item code
  0x1C–0x1F (Data Crystal: the Aries, Taurus, Gemini and Cancer shrines); its
  symbol depends on the level's tileset.

| Set | Levels | Constellation | Color | Tilesets of the four levels | Picture (first level) | Sign item (fourth level) |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 1–4 | Aries | Red | 0, 0, 1, 0 | $F0 at (6, 2) | $1C at (7, 1) = $27 |
| 2 | 5–8 | Taurus | Teal | 2, 0, 1, 0 | $F8 at (6, 4) | $1D at (7, 2) = $37 |
| 3 | 9–12 | Gemini | Purple | 0, 1, 1, 0 | $F1 at (6, 1) | $1E at (12, 1) = $2C |
| 4 | 13–16 | Cancer | Green | 1, 0, 1, 0 | $F4 at (6, 5) | $1F at (7, 4) = $57 |
| 5 | 17–20 | Leo | Teal | 2, 2, 0, 1 | $F9 at (6, 2) | $1C at (10, 1) = $2A, hidden |
| 6 | 21–24 | Virgo | Red | 0, 1, 2, 1 | $F2 at (6, 2) | $1D at (14, 11) = $CE, in a block |
| 7 | 25–28 | Libra | Purple | 2, 2, 1, 1 | $FA at (6, 9) | $1E at (14, 0) = $1E, hidden |
| 8 | 29–32 | Scorpio | Red | 1, 0, 1, 1 | $F5 at (6, 2) | $1F at (14, 6) = $7E, hidden |
| 9 | 33–36 | Sagittarius | Green | 2, 0, 2, 2 | $FB at (9, 5) | $1C at (3, 1) = $23 |
| 10 | 37–40 | Capricorn | Teal | 1, 1, 2, 2 | $F6 at (6, 3) | $1D at (3, 5) = $63, hidden |
| 11 | 41–44 | Aquarius | Red | 0, 1, 1, 2 | $F3 at (6, 1) | $1E at (0, 4) = $50, in a block |
| 12 | 45–48 | Pisces | Purple | 1, 1, 0, 2 | $F7 at (6, 1) | $1F at (4, 3) = $44, hidden |

Colors from the NES Maps sheet, confirmed by `SetColorTable`. Tilesets, pictures and
sign items from `sk-rom-peek level all` on the US ROM; every value the map showed
agrees, and the gaps it left (covered backgrounds, invisible items) are filled.
Positions are (x, y) with the position byte. Levels 49–53 are gray. Several hidden
signs and seals were spot-checked in play on 2026-12-11 and matched.

| Tileset | Pictures (first level of a set) | Item symbols (fourth level of a set) |
| --- | --- | --- |
| 0, small bricks | Aries, Gemini, Virgo, Aquarius | Aries, Taurus, Gemini, Cancer |
| 1, large bricks | Cancer, Scorpio, Capricorn, Pisces | Leo, Virgo, Libra, Scorpio |
| 2, rubble | Taurus, Leo, Libra, Sagittarius | Sagittarius, Capricorn, Aquarius, Pisces (Sagittarius seen on the map) |

- Picture groups: the ROM map's code table (0xF0–0xF3 tileset 0, 0xF4–0xF7
  tileset 1, 0xF8–0xFB tileset 2); all 12 first levels agree.
- Item groups: confirmed in the ROM. The sign in set n is code
  0x1C + ((n − 1) mod 4), and its level has tileset (n − 1) div 4 (sets 1–4 tileset
  0, 5–8 tileset 1, 9–12 tileset 2), so each code is used three times. That the
  symbol drawn follows the tileset is still inferred from the map (levels 4–16, 36).
- The old editor draws pictures from bank tiles 0xC0, 0xD0, 0xE0 and 0xF0, which
  fits four pictures per bank.
- Project decision: constellation and tileset stay tied together as in the original
  game. Only color is changed on its own.

## Bonus rooms and special items

| Item | Levels | Where it is stored | Effect |
| --- | --- | --- | --- |
| Constellation sign | 4, 8, …, 48 | Item list, code 0x1C–0x1F | Finish the level with it to visit the bonus room |
| Solomon's Seal | 9, 13, 17, 19, 21, 29, 46, 47 | One position byte each, not in the item lists: 0x3FD6–0x3FDD (US/EU), 0x3BA6–0x3BAD (JP). Placed by each level's handler as item $60 (seal $20, always hidden) | Needed for the time, space and princess rooms |
| Golden wings (warp item, 0x22) | 7, 15, 23, 31, 39 | Item list, always hidden ($62) | Finishing with them skips the next five rooms |
| Bomb Jack | 17, 39 | One position byte each, the operand of a `CMP` in the level's handler: 0x389F and 0x3994 (US/EU), 0x346F and 0x3564 (JP) | Hit the block at that spot 11 times |
| Bat symbols | 20 | 24-byte mask at 0x3FF2 (US/EU), 0x3BC2 (JP); the handler writes item $04 on each tile | Fills the level with bat symbols |
| Blue opals | 30 | 24-byte mask at 0x400A (US/EU), 0x3BDA (JP); the handler writes item $27 on each tile | Fills the level with opals |
| Tecmo bunny | 20, 38 | Probably routine $B8CC, given tile $20 (level 20) or $9E (level 38) by the handler | Bonus |
| Pages of time and space | Rooms 52 and 53 | Probably item $21, written at $37 (room 52) and $A7 (room 53) by those rooms' handlers | Needed for the best ending |

- **Bonus room:** ROM level 51, after any level where a constellation sign was
  taken (confirmed by the code; see "Item pickups and the room after a level").
- **Time and space rooms:** ROM level 52 after level 20 (Leo) with at least 4 seals,
  and ROM level 53 after level 44 (Aquarius) with at least 6 seals, both only when
  that level's sign was taken; otherwise the sign leads to room 51. Which is "time"
  and which "space" is still to be checked in play.
- **Princess room:** ROM level 49, after level 48, only with all eight seals;
  otherwise the game goes to level 50. Solomon's room follows it.
- **Numbering:** the old editor's ROM order is 49 princess, 50 Solomon, 51 hidden
  (bonus), 52 time, 53 space. Speed Demos Archive calls Solomon's room "room 49",
  so displayed numbers may differ from ROM order.
- Seal and Bomb Jack positions are tied to their levels by the per-level handlers,
  chosen by level number (see "Per-level handlers"). The seal table's order is the
  seal bit order, levels 9 to 47. A seal already collected is not placed again.
- Seal positions, all hidden: level 9 (9, 7), 13 (7, 8), 17 (13, 1), 19 (4, 4),
  21 (11, 5), 29 (7, 10), 46 (13, 0), 47 (14, 0).

## Hidden and in-block items

- **Hidden:** invisible until Dana creates and then breaks a block on its tile.
- **In-block:** a breakable block is already on the item's tile; breaking it
  reveals the item.

Both are flag bits on the item code (base codes 0x01–0x3F).

| Case | Bit | Source reading | Status |
| --- | --- | --- | --- |
| Item, hidden | 0x40 | ROM map, Data Crystal, old editor `IsItemHidden` | Sources agree |
| Item, in-block | 0x80 | ROM map, Data Crystal, old editor `IsItemInBlock` | Sources agree |
| Key, hidden | 0x80 of header byte 4 | ROM map; old editor `KeyState.Hidden`; `LoadLevelItems` turns it into $46 | Confirmed by disassembly |
| Key, in-block | 0x40 of header byte 4 | ROM map; old editor `KeyState.HiddenInBlock`; `LoadLevelItems` turns it into $86 | Confirmed by disassembly |

The key flags sit in header byte 4, which the old editor never read or wrote. They
are not a conflict: the header uses its own bits, and the loader converts them to the
item bits ($40 hidden, $80 in a block) when it writes the key into the tile map. If
both are set, in a block wins. An emulator check is still worth doing before the
editor relies on it.

## Open questions

- [x] Check the level data offsets and the starter labels against the US ROM
  (`sk-rom-peek`). The pointer tables, seal, Bomb Jack and mask labels are all
  confirmed by disassembly (see `rom_map.md`).
- [ ] Find what the `$B924` handler does (levels 4, 5, 7, 10, 18, 19, 24, 30, 46).
  Levels 4, 5, 10, 18 and 24 are story 3 candidates, so this decides whether they
  can move.
- [ ] Collect CRC32 and SHA-1 of the US, Japan and Europe ROMs, with and without
  header. US done (above).
- [ ] Test the key's hidden and in-block bits in an emulator (the code is read:
  see "Header byte 4 and the key").
- [x] Scan every level: picture entries and items 0x1C–0x1F with positions and
  flags (`sk-rom-peek level all --code 1C-1F`); gaps filled above.
- [x] Find the level loader: `LoadLevelBlocks`, `LoadLevelItems`, `LoadLevelEnemies`
  and `RunLevelHandler`. Still to do: confirm with Mesen breakpoints, and find where
  the start position (header byte 7) is read.
- [ ] Confirm in an emulator that an in-block item draws its own block on an empty tile.
- [ ] Teach `trace` that `SwitchTask` returns with carry set, and find the task
  entry points, so it stops falling through and reaches more code.
- [x] Find what triggers the bonus room: the sign item sets a flag that `ExitLevel`
  reads. Still to do: check which of rooms 52 and 53 is time and which is space, and
  what item $21 and $B924 do.
- [x] Find where each set's color is chosen: `SetColorTable`. Still to do: change
  one entry and check it in an emulator.
- [x] Find how seal and Bomb Jack positions are tied to their levels: the per-level
  handlers.
- [ ] Find what `$0436` (timer rate?) and enemy data's first byte ($0426/$0427) control.
- [ ] Find how the title screen is drawn (spec story 6): where its text ("PUSH START
  BUTTON", "© TECMO,LTD. 1987", the score line) is stored and in what form, and the
  tile number of each letter and digit in its graphics bank. Lead: work out the
  tile numbers from the font, then `sk-rom-peek find` "TECMO" spelled in them; if
  nothing matches, the text is compressed or written by code, so find what writes
  the screen at start-up.
- [ ] Record the file offset of each level's item-list end code (0x00, 0xE0–0xEF or
  0xF0–0xFB) for all 53 levels, so the server can patch tilesets and constellation
  pictures without reading a ROM (`sk-rom-peek level all` decodes the lists).
- [ ] Dana's movement and block rules, and enemy behavior, for the solver.
- [ ] For the in-game timer and results QR code (spec stories 14 and 15): find
  unused program space (the encoder needs roughly 1–2 KB), a few spare RAM bytes,
  how to hook the NMI handler ($8000) and `ExitLevel` ($C587) safely, the score's
  RAM address, the code that ends the game, and 16 free tile slots in the graphics
  bank shown at the end.
