"""Checking a Solomon's Key ROM and finding its level tables (story 1).

All offsets here are PRG offsets (file offset minus the 16-byte header); see
docs/rom/rom_reference.md and docs/rom/rom_map.md for where each was confirmed.
This module only reads bytes it is given: the ROM itself never leaves the
player's browser.
"""

from __future__ import annotations

import hashlib
import zlib
from dataclasses import dataclass, field

from skrand.core.bps import Copy, apply_edits

HEADER_SIZE = 16
PRG_SIZE = 0x8000
CHR_SIZE = 0x8000
ROM_SIZE = HEADER_SIZE + PRG_SIZE + CHR_SIZE  # 65,552 bytes
MAPPER = 3

LEVELS = 53
BLOCK_BYTES = 48  # 24-byte breakable mask, then 24-byte solid mask

# PRG offsets of the level tables (CPU address - $8000).
ENEMY_PTR_LO = 0x5CEC  # $DCEC; high bytes follow 53 bytes later
ITEM_PTR_LO = 0x6A1C  # $EA1C; high bytes follow 53 bytes later
LEVEL_BLOCKS = 0x602C  # $E02C, 53 x 48 bytes


@dataclass(frozen=True)
class KnownRom:
    name: str
    region: str


# CRC32 of the whole file (header included) -> the ROM it identifies.
KNOWN_ROMS: dict[str, KnownRom] = {
    "B7A00D99": KnownRom("Solomon's Key (USA)", "US"),
}


@dataclass(frozen=True)
class RomCheck:
    """The result of checking a ROM file, safe to show to the player."""

    size: int
    crc32: str  # whole file
    crc32_no_header: str
    sha1: str
    sha1_no_header: str
    known: KnownRom | None
    problems: tuple[str, ...] = field(default_factory=tuple)

    @property
    def supported(self) -> bool:
        return self.known is not None and not self.problems


def crc32_hex(data: bytes) -> str:
    return f"{zlib.crc32(data) & 0xFFFFFFFF:08X}"


def check_rom(data: bytes, known_roms: dict[str, KnownRom] | None = None) -> RomCheck:
    """Check size, header, mapper, pointer tables and checksum.

    ``known_roms`` defaults to :data:`KNOWN_ROMS`; tests pass their own, since
    they never use the real game.
    """
    known_roms = KNOWN_ROMS if known_roms is None else known_roms
    problems: list[str] = []
    body = data[HEADER_SIZE:]
    crc = crc32_hex(data)

    if len(data) != ROM_SIZE:
        problems.append(f"The file is {len(data):,} bytes; Solomon's Key is {ROM_SIZE:,} bytes.")
    if data[:4] != b"NES\x1a":
        problems.append("The file has no NES header.")
    elif len(data) >= HEADER_SIZE:
        mapper = (data[6] >> 4) | (data[7] & 0xF0)
        if data[4] != PRG_SIZE // 0x4000 or data[5] != CHR_SIZE // 0x2000:
            problems.append("The header's program or graphics size is wrong for Solomon's Key.")
        if mapper != MAPPER:
            problems.append(f"The header says mapper {mapper}; Solomon's Key uses mapper {MAPPER}.")
    if not problems:
        prg = body[:PRG_SIZE]
        for name, lo in (("item", ITEM_PTR_LO), ("enemy", ENEMY_PTR_LO)):
            for index in range(LEVELS):
                pointer = prg[lo + index] | prg[lo + LEVELS + index] << 8
                if pointer < 0x8000:
                    problems.append(f"The {name} pointer table does not look like Solomon's Key.")
                    break

    known = known_roms.get(crc)
    if known is None and not problems:
        problems.append("This ROM is not one Locksmith supports, or it has been modified.")

    return RomCheck(
        size=len(data),
        crc32=crc,
        crc32_no_header=crc32_hex(body),
        sha1=hashlib.sha1(data).hexdigest(),
        sha1_no_header=hashlib.sha1(body).hexdigest(),
        known=known,
        problems=tuple(problems),
    )


def _pointer_offsets(lo: int, index: int) -> tuple[int, int]:
    return lo + index, lo + LEVELS + index


def level_move_edits(contents: list[int]) -> list[Copy]:
    """The copies that put levels in new slots, as file offsets.

    ``contents[slot - 1]`` is the original level number that slot now holds.
    A level moves whole by copying its 48 block bytes and its item and enemy
    pointers from where they are in the player's ROM, so no data grows, nothing
    is repacked, and no game data is needed to plan it (story 3). Everything the
    game chooses by slot number (color, per-level extras, special rooms) stays
    with the slot.
    """
    if sorted(contents) != list(range(1, LEVELS + 1)):
        raise ValueError("contents must hold each level 1-53 exactly once")
    edits: list[Copy] = []
    for slot, level in enumerate(contents, start=1):
        if slot == level:
            continue
        s, l = slot - 1, level - 1
        for table in (ITEM_PTR_LO, ENEMY_PTR_LO):
            for dst, src in zip(_pointer_offsets(table, s), _pointer_offsets(table, l)):
                edits.append(Copy(HEADER_SIZE + dst, HEADER_SIZE + src, 1))
        edits.append(Copy(
            HEADER_SIZE + LEVEL_BLOCKS + s * BLOCK_BYTES,
            HEADER_SIZE + LEVEL_BLOCKS + l * BLOCK_BYTES,
            BLOCK_BYTES,
        ))
    return edits


def reorder_levels(rom: bytes, contents: list[int]) -> bytes:
    """Apply :func:`level_move_edits` to ROM bytes directly (for tests and tools)."""
    return apply_edits(rom, level_move_edits(contents))
