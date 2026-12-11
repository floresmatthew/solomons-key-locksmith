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
| Level item and header data | p:6A1C / $EA1C (pointers), p:6A86 / $EA86 (data) | `ItemPtrLoTable`, `ItemData` | Used by the old editor |
| Level enemies | p:5CEC / $DCEC (pointers), p:5D56 / $DD56 (data) | `EnemyPtrLoTable`, `EnemyData` | Used by the old editor |
| Level blocks | p:602C / $E02C | `LevelBlockData` | Used by the old editor |
| Demon mirror schedules and enemy sets | p:5C00 / $DC00 | `MirrorDropRatePtrLoTable` | ROM map only |
| Solomon's Seal positions | p:3FC6 / $BFC6 | `SolomonSealPosTable` | ROM map only |
| Bomb Jack positions | p:388F, p:3984 | `BombJackLevel17Pos`, `BombJackLevel39Pos` | ROM map only |
| Level 20 bats, level 30 opals | p:3FE2, p:3FFA | `Level20BatMask`, `Level30OpalMask` | ROM map only |
| Background and sprite graphics | graphics ROM, file 0x8010 onward (sprites in bank 0's first half; backgrounds in the second half of banks 0-2) | none yet | Old editor |
| Palettes (set colours) | unknown | none yet | Open question |
| Bonus room trigger | unknown | none yet | Open question |
| Level loader routine | unknown; start from `find-refs` on `ItemPtrLoTable` | none yet | Open question |

The EU version moves the level data 0x80 bytes earlier, and the JP version moves
the seal, Bomb Jack and mask data; a separate label file would be needed for each.
