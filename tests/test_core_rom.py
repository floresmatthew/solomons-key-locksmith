from site_helpers import build_test_rom, known_test_roms
from skrand.core.rom import (
    BLOCK_BYTES, ENEMY_PTR_LO, HEADER_SIZE, ITEM_PTR_LO, KNOWN_ROMS, LEVEL_BLOCKS, LEVELS,
    check_rom, reorder_levels,
)

import pytest


def _item_pointer(rom, slot):
    i = slot - 1
    return rom[HEADER_SIZE + ITEM_PTR_LO + i] | rom[HEADER_SIZE + ITEM_PTR_LO + LEVELS + i] << 8


def _enemy_pointer(rom, slot):
    i = slot - 1
    return rom[HEADER_SIZE + ENEMY_PTR_LO + i] | rom[HEADER_SIZE + ENEMY_PTR_LO + LEVELS + i] << 8


def _blocks(rom, slot):
    start = HEADER_SIZE + LEVEL_BLOCKS + (slot - 1) * BLOCK_BYTES
    return rom[start:start + BLOCK_BYTES]


def test_the_us_rom_is_known():
    assert KNOWN_ROMS["B7A00D99"].region == "US"


def test_a_known_rom_is_supported():
    check = check_rom(build_test_rom(), known_test_roms())
    assert check.supported
    assert check.known.name == "Test ROM"
    assert check.size == 65552
    assert len(check.crc32) == len(check.crc32_no_header) == 8


def test_an_unknown_rom_is_not_supported():
    check = check_rom(build_test_rom())  # the real list does not hold the made-up ROM
    assert not check.supported
    assert "not one Locksmith supports" in check.problems[0]


def test_wrong_size_and_mapper_are_reported():
    rom = bytearray(build_test_rom())
    rom[6] = 0x10  # mapper 1
    check = check_rom(bytes(rom) + b"\0", known_test_roms())
    assert not check.supported
    text = " ".join(check.problems)
    assert "65,553 bytes" in text
    assert "mapper 1" in text


def test_a_file_without_a_header_is_reported():
    check = check_rom(b"\0" * 100)
    assert "no NES header" in check.problems[1]


def test_reorder_moves_pointers_and_blocks_together():
    rom = build_test_rom()
    contents = list(range(1, LEVELS + 1))
    contents[0], contents[11] = 12, 1  # swap levels 1 and 12
    out = reorder_levels(rom, contents)
    assert _item_pointer(out, 1) == _item_pointer(rom, 12)
    assert _enemy_pointer(out, 1) == _enemy_pointer(rom, 12)
    assert _blocks(out, 1) == _blocks(rom, 12)
    assert _item_pointer(out, 12) == _item_pointer(rom, 1)
    assert _blocks(out, 12) == _blocks(rom, 1)
    assert _blocks(out, 2) == _blocks(rom, 2)
    assert len(out) == len(rom)


def test_reorder_with_no_moves_changes_nothing():
    rom = build_test_rom()
    assert reorder_levels(rom, list(range(1, LEVELS + 1))) == rom


def test_reorder_needs_every_level_once():
    with pytest.raises(ValueError):
        reorder_levels(build_test_rom(), [1] * LEVELS)
