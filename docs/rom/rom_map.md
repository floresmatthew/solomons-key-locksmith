# Where things live

Start here when researching the ROM. Each row says where to begin, in program ROM
offsets (`p:`) and CPU addresses for the US version. When you have to search to
find something, add a row before you finish. What is known about each topic is in
[`rom_reference.md`](rom_reference.md).

Sources: [Kai E. Frøland's ROM map](https://otakon273.duckdns.org/Consoles/RomHacking.net/rhdn_20240801/documents/[902]solomon%27s_key_rom_map.html)
(archived from romhacking.net), the [Data Crystal ROM map](https://datacrystal.tcrf.net/wiki/Solomon%27s_Key/ROM_map),
and the original Locksmith editor. Rows not yet checked against the ROM with
this tool say so.

| Topic | Start at | Label | Status |
| --- | --- | --- | --- |
| Level item and header data | p:6A1C / $EA1C (pointers), p:6A86 / $EA86 (data); read by p:17C8 / $97C8 | `ItemPtrLoTable`, `ItemData`, `LoadLevelItems` | Pointers confirmed by disassembly |
| Level enemies | p:5CEC / $DCEC (pointers), p:5D56 / $DD56 (data); read by p:161B / $961B | `EnemyPtrLoTable`, `EnemyData`, `LoadLevelEnemies` | Pointers confirmed by disassembly |
| Level blocks | p:602C / $E02C; read by p:19F2 / $99F2 through a computed pointer (level × 48), so `find-refs` finds no direct reference | `LevelBlockData`, `LoadLevelBlocks`, `UnpackTileMask` | Confirmed by disassembly |
| Tile map in RAM (blocks and items as loaded) | RAM $0304 + position | `TileMap` | Found by disassembly; `sk-rom-peek level` decodes it |
| Demon mirror schedules and enemy sets | p:5C00 / $DC00; read by `LoadLevelItems` at $97E2 and $97FB | `MirrorDropRatePtrLoTable`, `MirrorEnemySetPtrLoTable` | Pointer tables confirmed by disassembly |
| Solomon's Seal positions | p:3FC6 / $BFC6; read by `PlaceSeal` $BFAA, called from each seal level's handler | `SolomonSealPosTable`, `PlaceSeal` | Confirmed by disassembly |
| Bomb Jack positions | p:388F, p:3984 (operands of `CMP #` in the level 17 and 39 handlers) | `BombJackLevel17Pos`, `BombJackLevel39Pos` | Confirmed by disassembly |
| Level 20 bats, level 30 opals | p:3FE2, p:3FFA; the pointers are loaded as immediates in the handlers at $B8B0 and $B95F | `Level20BatMask`, `Level30OpalMask` | Confirmed by disassembly |
| Per-level extras (seals, Bomb Jack, masks, bunny, special rooms) | `RunLevelHandler` p:3808 / $B808; tables at $B824 and $B832 | `RunLevelHandler`, `LevelHandlerGroupTable`, `LevelHandlerOffsetTable` | Found by disassembly |
| Background and sprite graphics | graphics ROM, file 0x8010 onward (sprites in bank 0's first half; backgrounds in the second half of banks 0-2) | none yet | Old editor |
| Palettes (set colours) | p:1122 / $9122 (file 0x1132), read at $90C6 by level index / 4 | `SetColourTable` | Found by disassembly; emulator check pending |
| Bonus room trigger | sign pickup `TakeConstellationSign` $C55C sets $78 bit 3; `ExitLevel` $C587 picks room 51, 52 or 53; the level start at $902A loads it | `TakeConstellationSign`, `ExitLevel`, `MaybeProgressFlags` | Found by disassembly |
| Item pickups | jump table after `JSR JumpTableAfterCall` at $C4D0 | `ItemPickupHandlerTable` | Found by disassembly |
| Jump tables after a call (the trace cannot follow them) | `JumpTableAfterCall` p:0EA9 / $8EA9, 14 callers | `JumpTableAfterCall` | Found by disassembly; in `research.json` as no_return |
| Level loader routine | level start $902A-$9098: $99F2 (blocks), $97C8 (items), $961B (enemies) | `LoadLevelBlocks`, `LoadLevelItems`, `LoadLevelEnemies` | Found by disassembly; emulator check pending |
| Current level number | RAM $0428 (0-based); written at $9042, $90B8, $9136, $C5A4, $C5CA, $C954, $CB17 | `CurrentLevelIndex` | Found by disassembly |
| Key status and timer rate | item header byte 4: bit 7 hidden key, bit 6 key in a block ($9853-$986E); low nibble indexes p:19BF / $99BF, result to RAM $0436 | `MaybeTimerRateTable` | Key bits found by disassembly; timer a lead |
| Seals collected, sign taken, room flags | RAM $78-$7C | `MaybeProgressFlags`, `SealCount`, `CollectedSealMask`, `LevelLoadFlags` | Found by disassembly |
| Task switcher (why `trace` reaches little code) | p:0DB4 / $8DB4 | `SwitchTask` | Found by disassembly |
| Title screen text (seed hash, spec story 6) | unknown; search for "TECMO" spelled in the title font's tile numbers | none yet | Open question |

The EU version moves the level data 0x80 bytes earlier, and the JP version moves
the seal, Bomb Jack and mask data; a separate label file would be needed for each.
