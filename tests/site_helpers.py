"""Test helpers for the website. Import these from here, not from conftest,
because the ROM tool's tests have a conftest.py of their own."""

from datetime import datetime, timedelta, timezone


class FakeClock:
    """Moves forward one minute per call, so ordering is predictable."""

    def __init__(self):
        self._now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def __call__(self):
        self._now += timedelta(minutes=1)
        return self._now


def sequence_source(*values):
    """A seed source that returns the given values in order."""
    iterator = iter(values)
    return lambda: next(iterator)


def build_test_rom() -> bytes:
    """A made-up 65,552-byte mapper 3 ROM with Solomon's Key's level tables.

    It is not the game: each level's pointers and block bytes are invented so
    that every level is different and moves can be traced. Pair it with
    ``known_test_roms`` so the checksum check accepts it.
    """
    from skrand.core.rom import (
        BLOCK_BYTES, ENEMY_PTR_LO, HEADER_SIZE, ITEM_PTR_LO, LEVEL_BLOCKS, LEVELS,
    )

    header = b"NES\x1a" + bytes([2, 4, 0x30, 0x00]) + bytes(8)
    prg = bytearray((i * 7 + 3) & 0xFF for i in range(0x8000))
    for index in range(LEVELS):
        item = 0xEA86 + index * 20
        enemy = 0xDD56 + index * 12
        prg[ITEM_PTR_LO + index], prg[ITEM_PTR_LO + LEVELS + index] = item & 0xFF, item >> 8
        prg[ENEMY_PTR_LO + index], prg[ENEMY_PTR_LO + LEVELS + index] = enemy & 0xFF, enemy >> 8
        start = LEVEL_BLOCKS + index * BLOCK_BYTES
        prg[start:start + BLOCK_BYTES] = bytes((index * 5 + j * 3 + 1) & 0xFF for j in range(BLOCK_BYTES))
    assert len(header) == HEADER_SIZE
    return header + bytes(prg) + bytes(range(256)) * 128


def known_test_roms() -> dict:
    """``known_roms`` that accepts the made-up ROM from ``build_test_rom``."""
    from skrand.core.rom import KnownRom, crc32_hex

    return {crc32_hex(build_test_rom()): KnownRom("Test ROM", "US")}

