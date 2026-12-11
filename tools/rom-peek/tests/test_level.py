"""Level decoding, on made-up level data planted in the hand-built ROM."""

import pytest

import romkit
from skpeek.cli import main
from skpeek.level import BREAKABLE, EMPTY, SOLID, decode_level, render
from skpeek.rom import Rom

ITEMS = 0xEA86
ENEMIES = 0xDD56


def _plant(prg: bytearray, cpu: int, data) -> None:
    prg[cpu - 0x8000:cpu - 0x8000 + len(data)] = bytes(data)


def level_rom() -> bytes:
    """Level 1 with blocks, a hidden key, items and a picture; level 9 with a seal."""
    raw = bytearray(romkit.build())
    prg = bytearray(raw[16:16 + 0x8000])

    # Pointers: level 1 (index 0) and level 9 (index 8) share data, low then high
    # bytes 53 apart.
    for index in (0, 8):
        _plant(prg, 0xEA1C + index, [ITEMS & 0xFF])
        _plant(prg, 0xEA51 + index, [ITEMS >> 8])
        _plant(prg, 0xDCEC + index, [ENEMIES & 0xFF])
        _plant(prg, 0xDD21 + index, [ENEMIES >> 8])

    # Blocks for level 1: breakable mask byte 0 = $80 (tile $10), and byte 1 = $01
    # (tile $1F); solid mask byte 0 = $C0 (tiles $10 and $11), so solid wins on $10.
    blocks = [0] * 48
    blocks[0], blocks[1] = 0x80, 0x01
    blocks[24] = 0xC0
    _plant(prg, 0xE02C, blocks)

    header = [0, 0, 0, 0, 0x80, 0xA7, 0x7C, 0x82, 0x27, 0x28]  # key hidden
    stream = [0xC1, 0x15, 0x44, 0x4A,   # repeat: two $15 at $44 and $4A
              0x98, 0x1F,               # $18 in a block, on the breakable tile $1F
              0x2E, 0x55,               # a code placed only on the first load
              0xF5, 0x36]               # picture $F5 (tileset 1) at $36
    _plant(prg, ITEMS, header + stream)
    _plant(prg, ENEMIES, [0x20, 0x71, 0x67, 0x00])

    # Handlers: group 0 base $B867 (an RTS), group 1 base $B86B, which passes seal
    # bit $02; the seal table's second entry is $97.
    _plant(prg, 0xB824, [0x67, 0xB8, 0x6B, 0xB8])
    _plant(prg, 0xB832, [0] * 16)
    _plant(prg, 0xB867, [0x60])
    _plant(prg, 0xB86B, [0xA9, 0x02, 0x4C, 0xAA, 0xBF])
    _plant(prg, 0xBFC6, [0x89, 0x97])

    raw[16:16 + 0x8000] = prg
    return bytes(raw)


@pytest.fixture
def lrom():
    return Rom(level_rom())


def test_blocks_border_and_solid_wins(lrom):
    level = decode_level(lrom, 1)
    assert level.tiles[0x00] == SOLID and level.tiles[0xD5] == SOLID  # border rows
    assert level.tiles[0x10] == SOLID       # in both masks
    assert level.tiles[0x11] == SOLID
    assert level.tiles[0x20] == EMPTY


def test_items_header_and_flags(lrom):
    level = decode_level(lrom, 1)
    by_pos = {p.pos: p for p in level.placed}
    assert by_pos[0xA7].code == 0x02                        # door
    assert by_pos[0x7C].code == 0x46                        # key, header bit 7 -> hidden
    assert by_pos[0x7C].flags() == ["hidden"]
    assert by_pos[0x27].code == 0x05 and by_pos[0x28].code == 0x05  # mirrors
    assert by_pos[0x44].code == 0x15 and by_pos[0x4A].code == 0x15  # repeat code
    item = by_pos[0x1F]
    assert item.flags() == ["in block"] and item.block_under == BREAKABLE
    assert level.tiles[0x1F] == 0x98                        # the item replaces the block
    assert any("$2E" in n for n in level.notes)
    assert level.picture == 0xF5 and level.tileset == 1 and level.picture_pos == 0x36
    assert level.enemy_first == 0x20 and level.enemies == [(0x71, 0x67)]
    assert level.seal_bit is None


def test_key_in_block_bit_wins(lrom):
    raw = bytearray(lrom.data)
    raw[16 + ITEMS - 0x8000 + 4] = 0xC0  # both key bits: the in-block store comes last
    level = decode_level(Rom(bytes(raw)), 1)
    assert {p.pos: p.code for p in level.placed}[0x7C] == 0x86


def test_seal_from_the_level_handler(lrom):
    level = decode_level(lrom, 9)
    assert level.handler == 0xB86B and level.seal_bit == 0x02
    seal = level.placed[-1]
    assert (seal.code, seal.pos) == (0x60, 0x97)
    assert "seal" in render(level)


def test_level_number_is_checked(lrom):
    with pytest.raises(ValueError):
        decode_level(lrom, 54)


def test_level_command_filters_by_code(capsys, tmp_path):
    path = tmp_path / "levels.nes"
    path.write_bytes(level_rom())
    main(["--rom", str(path), "level", "1", "--code", "18"])
    out = capsys.readouterr().out
    assert "level  1: $98 at $1F (15, 0) [in block, mask: breakable]" in out
