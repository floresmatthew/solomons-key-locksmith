import struct
import zlib

import pytest

from skrand.core.bps import (
    BpsError, Copy, Literal, apply_edits, apply_patch, create_patch, encode_number,
    finalize_patch, literal_bytes, patch_from_edits, patch_info,
)


def _source():
    return bytes((i * 31 + 7) & 0xFF for i in range(4096))


@pytest.mark.parametrize("value", [0, 1, 127, 128, 129, 16511, 16512, 2**32 - 1])
def test_numbers_round_trip(value):
    patch = b"BPS1" + encode_number(value) + b"\0" * 12
    from skrand.core.bps import _Reader

    assert _Reader(patch, len(patch)).number() == value


def test_identical_files_give_a_tiny_patch():
    source = _source()
    patch = create_patch(source, source)
    assert apply_patch(source, patch) == source
    assert literal_bytes(patch) == 0
    assert len(patch) < 40


def test_moved_data_is_copied_not_carried():
    source = _source()
    target = bytearray(source)
    target[100:148], target[2000:2048] = source[2000:2048], source[100:148]
    patch = create_patch(source, bytes(target))
    assert apply_patch(source, patch) == bytes(target)
    assert literal_bytes(patch) == 0


def test_new_bytes_are_carried_literally():
    source = bytes(4096)  # all zero, so 0xAB appears nowhere
    target = bytearray(source)
    target[10:14] = b"\xab\xab\xab\xab"
    patch = create_patch(source, bytes(target))
    assert apply_patch(source, patch) == bytes(target)
    assert literal_bytes(patch) == 4


def test_patch_header_and_checksums():
    source = _source()
    target = source[::-1]
    patch = create_patch(source, target)
    assert patch[:4] == b"BPS1"
    source_crc, target_crc, size = patch_info(patch)
    assert source_crc == zlib.crc32(source)
    assert target_crc == zlib.crc32(target)
    assert size == len(source)


def test_a_different_source_is_refused():
    source = _source()
    patch = create_patch(source, source[::-1])
    with pytest.raises(BpsError, match="different ROM"):
        apply_patch(bytes(len(source)), patch)


def test_a_damaged_patch_is_refused():
    source = _source()
    patch = bytearray(create_patch(source, source[::-1]))
    patch[6] ^= 1
    with pytest.raises(BpsError, match="damaged"):
        apply_patch(source, bytes(patch))


def test_target_copy_from_another_tool_applies():
    # Hand-built: write "AB" literally, then copy 4 bytes from output offset 0.
    source = b"\0" * 6
    target = b"ABABAB"
    body = b"BPS1" + encode_number(6) + encode_number(6) + encode_number(0)
    body += encode_number(((2 - 1) << 2) | 1) + b"AB"
    body += encode_number(((4 - 1) << 2) | 3) + encode_number(0)
    body += struct.pack("<II", zlib.crc32(source), zlib.crc32(target))
    body += struct.pack("<I", zlib.crc32(body))
    assert apply_patch(source, body) == target


def test_patch_from_edits_needs_no_source():
    source = _source()
    edits = [Copy(100, 2000, 48), Copy(2000, 100, 48), Literal(10, b"\xab\xcd"), Copy(7, 7, 3)]
    patch = patch_from_edits(len(source), zlib.crc32(source), edits)
    expected = apply_edits(source, edits)
    assert apply_patch(source, patch, verify_target=False) == expected
    assert literal_bytes(patch) == 2
    finished = finalize_patch(patch, zlib.crc32(expected))
    assert apply_patch(source, finished) == expected
    with pytest.raises(BpsError, match="checksum does not match"):
        apply_patch(source, patch)  # the empty target checksum fails a full check


def test_patch_from_edits_rejects_bad_edits():
    with pytest.raises(ValueError, match="overlap"):
        patch_from_edits(100, 0, [Copy(10, 50, 5), Literal(12, b"x")])
    with pytest.raises(ValueError, match="past the end"):
        patch_from_edits(100, 0, [Literal(99, b"xy")])
    with pytest.raises(ValueError, match="reads past"):
        patch_from_edits(100, 0, [Copy(0, 98, 5)])
