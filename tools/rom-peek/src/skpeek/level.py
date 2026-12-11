"""Decoding one level the way the game's loaders build it (US ROM addresses).

Each step mirrors a routine found by disassembly; see docs/rom/rom_reference.md.

    $99F2 LoadLevelBlocks   fill the tile map at $0304+pos with $10, solid border
                            rows, then the breakable mask as $90 and the solid
                            mask as $F8 (so solid wins)
    $97C8 LoadLevelItems    header: mirror tables, key flags and timer, door ($02),
                            key ($06, +$40 hidden, +$80 in a block), mirrors ($05);
                            then the item stream, each code written over the tile
    $961B LoadLevelEnemies  first byte, then code and position pairs up to $00
    $B808 per-level handler seals ($60 = seal $20 + hidden), Bomb Jack, masks

A position byte is (row + 1) << 4 | column, so the playfield is $10-$CF.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from skpeek.disasm import decode
from skpeek.rom import Rom

LEVELS = 53

ENEMY_PTR_LO, ENEMY_PTR_HI = 0xDCEC, 0xDD21
LEVEL_BLOCKS = 0xE02C
ITEM_PTR_LO, ITEM_PTR_HI = 0xEA1C, 0xEA51
HANDLER_BASES, HANDLER_OFFSETS = 0xB824, 0xB832
PLACE_SEAL = 0xBFAA
SEAL_POSITIONS = 0xBFC6
BONUS_ROOM_INDEX = 0x32  # level 51: items placed at random by LoadLevelItems

EMPTY, BREAKABLE, SOLID = 0x10, 0x90, 0xF8
DOOR, OPEN_DOOR, KEY, MIRROR, SEAL = 0x02, 0x07, 0x06, 0x05, 0x20
HIDDEN, IN_BLOCK = 0x40, 0x80
CONDITIONAL_FROM = 0x2E  # codes (& $3F) from here are skipped when $7C bit 0 is set


def position(pos: int) -> str:
    """A position byte as (x, y), with y counted from the top playfield row."""
    if pos < 0x10:
        return f"${pos:02X} (off screen)"
    return f"${pos:02X} ({pos & 0x0F}, {(pos >> 4) - 1})"


@dataclass
class Placed:
    code: int  # as stored in the tile map, flags included
    pos: int
    source: str
    block_under: int = EMPTY  # what the block masks put on this tile

    @property
    def base(self) -> int:
        return self.code & 0x3F

    def flags(self) -> list[str]:
        out = []
        if self.code & HIDDEN:
            out.append("hidden")
        if self.code & IN_BLOCK:
            out.append("in block")
        return out


@dataclass
class Level:
    number: int
    item_ptr: int
    enemy_ptr: int
    header: bytes
    tiles: list[int]
    placed: list[Placed] = field(default_factory=list)
    end_code: int = 0
    picture_pos: int | None = None
    enemies: list[tuple[int, int]] = field(default_factory=list)
    enemy_first: int = 0
    handler: int = 0
    seal_bit: int | None = None
    notes: list[str] = field(default_factory=list)

    @property
    def tileset(self) -> int:
        return (self.end_code & 0x0C) >> 2

    @property
    def picture(self) -> int | None:
        return self.end_code if self.end_code >= 0xF0 else None


def _cpu(rom: Rom, cpu: int) -> int:
    return rom.prg[cpu - 0x8000]


def _ptr(rom: Rom, lo: int, hi: int, index: int) -> int:
    return _cpu(rom, lo + index) | (_cpu(rom, hi + index) << 8)


def handler_address(rom: Rom, index: int) -> int:
    """Where $B808 jumps for this level: base[index / 8] + offset[index]."""
    group = (index >> 3) * 2
    base = _cpu(rom, HANDLER_BASES + group) | (_cpu(rom, HANDLER_BASES + group + 1) << 8)
    return base + _cpu(rom, HANDLER_OFFSETS + index)


def _handler_seal(rom: Rom, address: int) -> int | None:
    """The seal bit a handler passes, if it starts LDA #bit then JSR/JMP PlaceSeal."""
    b = [_cpu(rom, address + i) for i in range(5)]
    if b[0] == 0xA9 and b[2] in (0x20, 0x4C) and b[3] | (b[4] << 8) == PLACE_SEAL:
        return b[1]
    return None


def _mask_tiles(rom: Rom, start: int) -> list[int]:
    """$9A4B: the tiles a 24-byte mask sets, read from its last byte, low bit first,
    tile $CF downward (so each byte's high bit is the leftmost of its 8 columns)."""
    tiles, tile = [], 0xCF
    for i in range(23, -1, -1):
        byte = _cpu(rom, start + i)
        for _ in range(8):
            if byte & 1:
                tiles.append(tile)
            byte >>= 1
            tile -= 1
    return tiles


def _masks(rom: Rom, index: int, tiles: list[int]) -> None:
    start = LEVEL_BLOCKS + index * 48
    for offset, value in ((0, BREAKABLE), (24, SOLID)):
        for t in _mask_tiles(rom, start + offset):
            tiles[t] = value


def _handler_end(rom: Rom, start: int, limit: int = 40) -> int:
    """The address just past the handler's first RTS or JMP, so a search of its
    bytes never runs into the next level's handler."""
    p = start - 0x8000
    for _ in range(limit):
        ins = decode(rom.prg, p)
        if ins is None or ins.op is None:
            break
        p += len(ins.raw)
        if ins.op.mnemonic in ("RTS", "JMP"):
            break
    return p + 0x8000


def _find(rom: Rom, start: int, end: int, pattern: list[int | None]) -> int | None:
    for a in range(start, end - len(pattern) + 1):
        if all(v is None or _cpu(rom, a + i) == v for i, v in enumerate(pattern)):
            return a
    return None


def _handler_extras(rom: Rom, level: Level, put) -> None:
    """Masks the handler unpacks ($9A4B with a pointer in $00/$01) and Bomb Jack
    tiles (a loop comparing the last hit tile $7F with an immediate). Only the
    handler's own straight-line code is searched."""
    end = _handler_end(rom, level.handler)
    a = _find(rom, level.handler, end,
              [0xA9, None, 0x85, 0x00, 0xA9, None, 0x85, 0x01, 0xA9, None, 0x20, 0x4B, 0x9A])
    if a is not None:
        mask = _cpu(rom, a + 1) | (_cpu(rom, a + 5) << 8)
        code = _cpu(rom, a + 9)
        tiles = _mask_tiles(rom, mask)
        for t in tiles:
            level.tiles[t] = code
        level.notes.append(f"handler fills {len(tiles)} tiles with ${code:02X} "
                           f"from the mask at ${mask:04X}")
    a = _find(rom, level.handler, end, [0xA9, None, 0x85, 0x88, 0x4C, 0xCC, 0xB8])
    if a is not None:
        level.notes.append(f"handler runs $B8CC with tile {position(_cpu(rom, a + 1))} "
                           "(probably the Tecmo bunny; unconfirmed)")
    a = _find(rom, level.handler, end, [0xA5, 0x7F, 0xC9, None])
    if a is not None:
        level.notes.append(f"Bomb Jack: hit tile {position(_cpu(rom, a + 3))} 11 times "
                           f"(compare at ${a + 2:04X})")


def decode_level(rom: Rom, number: int) -> Level:
    if not 1 <= number <= LEVELS:
        raise ValueError(f"levels run from 1 to {LEVELS}")
    index = number - 1
    item_ptr = _ptr(rom, ITEM_PTR_LO, ITEM_PTR_HI, index)
    enemy_ptr = _ptr(rom, ENEMY_PTR_LO, ENEMY_PTR_HI, index)
    data = rom.prg[item_ptr - 0x8000:]

    tiles = [EMPTY] * 0xE0
    for t in list(range(0x00, 0x10)) + list(range(0xD0, 0xE0)):
        tiles[t] = SOLID
    _masks(rom, index, tiles)
    blocks = list(tiles)

    level = Level(number, item_ptr, enemy_ptr, bytes(data[:10]), tiles)

    def put(code: int, pos: int, source: str) -> None:
        tiles[pos] = code
        level.placed.append(Placed(code, pos, source, blocks[pos]))

    h = data[:10]
    door, key = h[5], h[6]
    if door:
        put(DOOR, door, "header byte 5 (door)")
    if key:
        code = KEY
        if h[4] & 0x80:
            code = KEY | HIDDEN
        if h[4] & 0x40:
            code = KEY | IN_BLOCK
        put(code, key, "header byte 6 (key; flags from header byte 4)")
    else:
        put(0x35, door, "no key: $35 written at the door position")
        level.notes.append("no key in the header")
    for i in (8, 9):
        put(MIRROR, h[i], f"header byte {i} (mirror)")
    if index == BONUS_ROOM_INDEX:
        level.notes.append("level 51: 16 items placed at random from tables at $99C2 and $99E2")

    y = 10
    while True:
        code = data[y]
        y += 1
        if code >= 0xE0 or code == 0:
            level.end_code = code
            break
        if code >= 0xC0:
            item = data[y]
            y += 1
            for _ in range(code - 0xC0 + 1):
                put(item, data[y], f"stream +{y} (repeat)")
                y += 1
            continue
        if (code & 0x3F) >= CONDITIONAL_FROM:
            level.notes.append(f"item ${code:02X} at {position(data[y])} is skipped "
                               "when $7C bit 0 is set")
        put(code, data[y], f"stream +{y}")
        y += 1
    if level.end_code >= 0xF0:
        level.picture_pos = data[y]

    e = rom.prg[enemy_ptr - 0x8000:]
    level.enemy_first = e[0]
    y = 1
    while e[y]:
        level.enemies.append((e[y], e[y + 1]))
        y += 2

    level.handler = handler_address(rom, index)
    if not 0x8000 <= level.handler <= 0xFFC0:
        level.notes.append(f"handler ${level.handler:04X} is outside program ROM")
        return level
    _handler_extras(rom, level, put)
    level.seal_bit = _handler_seal(rom, level.handler)
    if level.seal_bit:
        slot = level.seal_bit.bit_length() - 1
        put(SEAL | HIDDEN, _cpu(rom, SEAL_POSITIONS + slot),
            f"seal bit ${level.seal_bit:02X} from handler ${level.handler:04X} "
            "(skipped if already collected)")
    return level


def render_grid(level: Level) -> str:
    """12 rows of 16 tiles: # solid, + breakable, . empty, else the item code."""
    rows = []
    for row in range(12):
        cells = []
        for col in range(16):
            t = level.tiles[(row + 1) << 4 | col]
            cells.append({SOLID: " #", BREAKABLE: " +", EMPTY: " ."}.get(t, f"{t:02X}"))
        rows.append(f"{row:2} " + " ".join(cells))
    header = "   " + " ".join(f"{c:2}" for c in range(16))
    return "\n".join([header, *rows])


def render(level: Level, grid: bool = True) -> str:
    out = [f"level {level.number}: items ${level.item_ptr:04X}, enemies ${level.enemy_ptr:04X}, "
           f"handler ${level.handler:04X}"]
    h = level.header
    out.append("header " + " ".join(f"{b:02X}" for b in h)
               + f"  (mirror drop {h[0]},{h[1]}; enemy sets {h[2]},{h[3]}; "
                 f"byte 4 ${h[4]:02X}; start {position(h[7])})")
    end = (f"picture ${level.end_code:02X} at {position(level.picture_pos)}"
           if level.picture is not None else f"end ${level.end_code:02X}")
    out.append(f"tileset {level.tileset}; {end}")
    for p in level.placed:
        under = {SOLID: "solid", BREAKABLE: "breakable"}.get(p.block_under, "")
        bits = p.flags() + ([f"mask: {under}"] if under else [])
        out.append(f"  ${p.code:02X} (base ${p.base:02X}) at {position(p.pos)}"
                   + (f" [{', '.join(bits)}]" if bits else "") + f"  <- {p.source}")
    out.append(f"enemies (first byte ${level.enemy_first:02X}): "
               + ", ".join(f"${c:02X}@{p:02X}" for c, p in level.enemies))
    out.extend("note: " + n for n in level.notes)
    if grid:
        out.append(render_grid(level))
    return "\n".join(out)
