# Solomon's Key ROM reference

What is known about how the game stores its levels and secrets. This file is the
source of truth for ROM facts used by the Locksmith editor and randomizer
([product spec](../spec.md)). Where to find each thing in the ROM is in
[`rom_map.md`](rom_map.md); confirmed names live in the Mesen label file
[`solomons_key_us.mlb`](solomons_key_us.mlb), and facts the research tool needs
in [`research.json`](research.json). The tool itself is in `tools/rom-peek/`.

**Keeping it current:** when research confirms, corrects or adds a fact, change it
here in the same commit as the label change, and say how it was confirmed (ROM
map, old editor, this repo's tools, or an emulator check). Mark guesses as
inferred. Offsets below are file offsets (with the 16-byte header), as the public
ROM maps give them; `sk-rom-peek addr` converts them.

Target ROM: the US release (`Solomon's Key (USA).nes`).

## Sources

- [Kai E. Frøland's ROM map](https://otakon273.duckdns.org/Consoles/RomHacking.net/rhdn_20240801/documents/[902]solomon%27s_key_rom_map.html)
  (archived from romhacking.net): level data layout, enemy and item codes, extras.
- [Data Crystal ROM map](https://datacrystal.tcrf.net/wiki/Solomon%27s_Key/ROM_map):
  agrees on block, item and enemy layouts; adds item meanings.
- The original Locksmith C# editor (archived in the Locksmith repo): read and wrote
  blocks, items and pointers successfully.
- NES Maps sheet by Rick N. Bruns (2006): room images, used for constellation
  positions, colours and tilesets.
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

## Constellations, tilesets and colours

The 48 levels form 12 sets of four, one per constellation in zodiac order. Each set
has one colour, but the tileset changes from level to level, so colour and tileset
are separate in the ROM.

- **Colour:** the background palette. Four are used (red, teal, purple, green), one
  per set. Where the game chooses it is not known yet.
- **Tileset:** which of three graphics banks draws walls and background: 0 small
  bricks, 1 large bricks, 2 rubble. Set per level by the item list's end code.
- **Constellation picture:** the large picture in the first level of a set: end code
  0xF0–0xFB plus a position. The code also sets that level's tileset, because each
  graphics bank holds four of the pictures.
- **Constellation item:** the collectible symbol in the fourth level of a set.
  Collecting it sends the player to the bonus room on exit. It is item code
  0x1C–0x1F (Data Crystal: the Aries, Taurus, Gemini and Cancer shrines); its
  symbol depends on the level's tileset.

| Set | Levels | Constellation | Colour | Tilesets of the four levels | Item position, fourth level |
| --- | --- | --- | --- | --- | --- |
| 1 | 1–4 | Aries | Red | 0, 0, 1, 0 | (7, 1) = 0x27 |
| 2 | 5–8 | Taurus | Teal | 2, 0, 1, 0 | (7, 2) = 0x37 |
| 3 | 9–12 | Gemini | Purple | 0, 1, 1, 0 | (12, 1) = 0x2C |
| 4 | 13–16 | Cancer | Green | 1, 0, 1, 0 | (7, 4) = 0x57 |
| 5 | 17–20 | Leo | Teal | 2, 2, 0, ? | Not visible |
| 6 | 21–24 | Virgo | Red | 0, 1, 2, 1 | Not visible |
| 7 | 25–28 | Libra | Purple | 2, 2, 1, 1 | Not visible |
| 8 | 29–32 | Scorpio | Red | 1, 0, ?, 1 | Not visible |
| 9 | 33–36 | Sagittarius | Green | 2, 0, 2, 2 | (3, 1) = 0x23 |
| 10 | 37–40 | Capricorn | Teal | 1, ?, 2, 2 | Not visible |
| 11 | 41–44 | Aquarius | Red | 0, ?, 1, ? | Not visible |
| 12 | 45–48 | Pisces | Purple | 1, 1, ?, 2 | Not visible |

All from the NES Maps sheet; a ? means the background is covered on the map.
Positions are (x, y) with the position byte; the sheet's grid was checked against
the ROM map's level 1 example (a golem at (7, 5)). Items not visible are probably
hidden or inside a block. Levels 49–53 are grey.

| Tileset | Pictures (first level of a set) | Item symbols (fourth level of a set) |
| --- | --- | --- |
| 0, small bricks | Aries, Gemini, Virgo, Aquarius | Aries, Taurus, Gemini, Cancer |
| 1, large bricks | Cancer, Scorpio, Capricorn, Pisces | Leo, Virgo, Libra, Scorpio (inferred) |
| 2, rubble | Taurus, Leo, Libra, Sagittarius | Sagittarius, Capricorn, Aquarius, Pisces (Sagittarius seen, rest inferred) |

- Picture groups: the ROM map's code table (0xF0–0xF3 tileset 0, 0xF4–0xF7
  tileset 1, 0xF8–0xFB tileset 2); all 12 first levels on the map agree.
- Item groups: levels 4, 8, 12 and 16 use tileset 0 and show Aries to Cancer;
  level 36 uses tileset 2 and shows Sagittarius. Expected pattern: item code
  0x1C + ((set − 1) mod 4) with tileset (set − 1) div 4, so each code is used three
  times, matching the ROM map's count.
- The old editor draws pictures from bank tiles 0xC0, 0xD0, 0xE0 and 0xF0, which
  fits four pictures per bank.
- Project decision: constellation and tileset stay tied together as in the original
  game. Only colour is changed on its own.

## Bonus rooms and special items

| Item | Levels | Where it is stored | Effect |
| --- | --- | --- | --- |
| Constellation sign | 4, 8, …, 48 | Item list, code 0x1C–0x1F | Finish the level with it to visit the bonus room |
| Solomon's Seal | 9, 13, 17, 19, 21, 29, 46, 47 | One position byte each, not in the item lists: 0x3FD6–0x3FDD (US/EU), 0x3BA6–0x3BAD (JP). Item code 0x20 also exists (Data Crystal) | Needed for the time, space and princess rooms |
| Golden wings (warp item, 0x22) | 7, 15, 23, 31, 39 | Item list | Finishing with them skips the next five rooms |
| Bomb Jack | 17, 39 | One position byte each: 0x389F and 0x3994 (US/EU), 0x346F and 0x3564 (JP) | Hit the block at that spot 11 times |
| Bat symbols | 20 | 24-byte mask at 0x3FF2 (US/EU), 0x3BC2 (JP) | Fills the level with bat symbols |
| Blue opals | 30 | 24-byte mask at 0x400A (US/EU), 0x3BDA (JP) | Fills the level with opals |
| Tecmo bunny | 20, 38 | Not found yet | Bonus |
| Pages of time and space | Time and space rooms | Not found yet | Needed for the best ending |

- **Bonus room:** after any fourth level, if its constellation sign was taken.
  Probably ROM level 51, which the old editor calls the hidden room.
- **Time and space rooms:** from level 20 (Leo) with the first four seals, and from
  level 44 (Aquarius) with six. The two sources disagree on which room comes from
  which level; check in play.
- **Princess room:** after level 48, only with all eight seals; otherwise the game
  ends. Solomon's room follows it.
- **Numbering:** the old editor's ROM order is 49 princess, 50 Solomon, 51 hidden
  (bonus), 52 time, 53 space. Speed Demos Archive calls Solomon's room "room 49",
  so displayed numbers may differ from ROM order.
- How each seal or Bomb Jack position is tied to its level is not known (an open
  question in the ROM map too).

## Hidden and in-block items

- **Hidden:** invisible until Dana creates and then breaks a block on its tile.
- **In-block:** a breakable block is already on the item's tile; breaking it
  reveals the item.

Both are flag bits on the item code (base codes 0x01–0x3F).

| Case | Bit | Source reading | Status |
| --- | --- | --- | --- |
| Item, hidden | 0x40 | ROM map, Data Crystal, old editor `IsItemHidden` | Sources agree |
| Item, in-block | 0x80 | ROM map, Data Crystal, old editor `IsItemInBlock` | Sources agree |
| Key, hidden | 0x80 | ROM map ("first bit set, key is hidden"); old editor `KeyState.Hidden` | Conflicts with items; untested |
| Key, in-block | 0x40 | ROM map ("second bit set, key is in a block"); old editor `KeyState.HiddenInBlock` | Conflicts with items; untested |

The key flags sit in header byte 4, which the old editor never read or wrote. To
settle them, set each bit on one item and on the key in an emulator and record the
result here.

## Open questions

- [ ] Check the level data offsets and the starter labels against the US ROM (`sk-rom-peek`).
- [ ] Collect CRC32 and SHA-1 of the US, Japan and Europe ROMs, with and without header.
- [ ] Test the key's hidden and in-block bits in an emulator.
- [ ] Scan every level: picture entries (expected in levels 1, 5, …, 45) and items
  0x1C–0x1F (expected in 4, 8, …, 48) with positions and flags; fill the gaps above.
- [ ] Find the level loader.
- [ ] Find what triggers the bonus room, and which rooms the time and space pages lead to.
- [ ] Find where each set's colour (palette) is chosen.
- [ ] Find how seal and Bomb Jack positions are tied to their levels.
- [ ] Dana's movement and block rules, and enemy behaviour, for the solver.
