"""Writing and applying BPS patches.

Format (byuu's BPS): ``BPS1``, the source, target and metadata sizes as
variable-length numbers, metadata, a list of actions, then three CRC32s
(source, target, and the patch up to that point), little-endian.

Actions, each a number ``((length - 1) << 2) | mode``:

    0 SourceRead  copy from the source at the current output position
    1 TargetRead  literal bytes follow in the patch
    2 SourceCopy  copy from elsewhere in the source (a signed relative offset follows)
    3 TargetCopy  copy from earlier in the output (a signed relative offset follows)

The site builds patches on the server, which never sees a ROM, with
:func:`patch_from_edits`: every change is either "copy these bytes from
elsewhere in the player's ROM" (SourceCopy) or bytes the project creates
(TargetRead), at addresses known from the ROM research. Everything else is
SourceRead. So a patch holds none of the game's data (spec story 12).

The server cannot compute the finished ROM's checksum, so such a patch is made
with that field empty (``TARGET_CRC_UNKNOWN``); the browser fills it in with
:func:`finalize_patch` (or its JavaScript twin) after applying, and the server
stores the reported value.

:func:`create_patch` (diffing two files) is for tests and tools only. The
applier supports all four modes, so patches from other tools apply too.
"""

from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass
from typing import Union

MAGIC = b"BPS1"
SOURCE_READ, TARGET_READ, SOURCE_COPY, TARGET_COPY = range(4)


class BpsError(ValueError):
    """The patch is malformed or does not fit the file it is applied to."""


TARGET_CRC_UNKNOWN = 0


def _crc(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def encode_number(value: int) -> bytes:
    if value < 0:
        raise ValueError("BPS numbers are not negative")
    out = bytearray()
    while True:
        low = value & 0x7F
        value >>= 7
        if value == 0:
            out.append(0x80 | low)
            return bytes(out)
        out.append(low)
        value -= 1


def _encode_offset(delta: int) -> bytes:
    return encode_number((abs(delta) << 1) | (1 if delta < 0 else 0))


def _longest_source_match(source: bytes, target: bytes, start: int, end: int) -> tuple[int, int]:
    """Longest prefix of ``target[start:end]`` found in ``source``: (offset, length)."""
    best_offset, best_length = -1, 0
    low, high = 1, end - start
    while low <= high:  # binary search on the prefix length
        middle = (low + high) // 2
        found = source.find(target[start:start + middle])
        if found >= 0:
            best_offset, best_length = found, middle
            low = middle + 1
        else:
            high = middle - 1
    return best_offset, best_length


def create_patch(source: bytes, target: bytes, metadata: bytes = b"") -> bytes:
    """Return a BPS patch that turns ``source`` into ``target``."""
    out = bytearray(MAGIC)
    out += encode_number(len(source)) + encode_number(len(target)) + encode_number(len(metadata))
    out += metadata

    def action(mode: int, length: int) -> None:
        out.extend(encode_number(((length - 1) << 2) | mode))

    source_relative = 0
    position = 0
    while position < len(target):
        # A run that matches the source in place.
        run = position
        while run < len(target) and run < len(source) and target[run] == source[run]:
            run += 1
        if run > position:
            action(SOURCE_READ, run - position)
            position = run
            continue
        # A changed run: up to where the source matches in place again.
        end = position
        while end < len(target) and not (end < len(source) and target[end] == source[end]):
            end += 1
        while position < end:
            offset, length = _longest_source_match(source, target, position, end)
            if length:
                action(SOURCE_COPY, length)
                out += _encode_offset(offset - source_relative)
                source_relative = offset + length
            else:
                length = 1
                while position + length < end and _longest_source_match(
                    source, target, position + length, position + length + 1
                )[1] == 0:
                    length += 1
                action(TARGET_READ, length)
                out += target[position:position + length]
            position += length

    out += struct.pack("<II", _crc(source), _crc(target))
    out += struct.pack("<I", _crc(bytes(out)))
    return bytes(out)


@dataclass(frozen=True)
class Copy:
    """Copy ``length`` bytes from ``source_offset`` in the player's ROM."""

    target_offset: int
    source_offset: int
    length: int


@dataclass(frozen=True)
class Literal:
    """Bytes the project creates, written at ``target_offset``."""

    target_offset: int
    data: bytes


Edit = Union[Copy, Literal]


def _edit_length(edit: Edit) -> int:
    return edit.length if isinstance(edit, Copy) else len(edit.data)


def patch_from_edits(
    source_size: int, source_crc: int, edits: list[Edit], target_crc: int = TARGET_CRC_UNKNOWN,
) -> bytes:
    """Build a patch without the source: only ``edits`` change the file.

    The target is the same size as the source. Edits may come in any order but
    must not overlap. A copy whose source and target offsets are equal is left
    out, since SourceRead already covers it.
    """
    edits = sorted(
        (e for e in edits if not (isinstance(e, Copy) and e.source_offset == e.target_offset)),
        key=lambda e: e.target_offset,
    )
    out = bytearray(MAGIC)
    out += encode_number(source_size) + encode_number(source_size) + encode_number(0)

    def action(mode: int, length: int) -> None:
        out.extend(encode_number(((length - 1) << 2) | mode))

    position = 0
    source_relative = 0
    for edit in edits:
        length = _edit_length(edit)
        if length <= 0:
            continue
        if edit.target_offset < position:
            raise ValueError("edits overlap")
        if edit.target_offset + length > source_size:
            raise ValueError("an edit runs past the end of the file")
        if isinstance(edit, Copy) and edit.source_offset + length > source_size:
            raise ValueError("a copy reads past the end of the file")
        if edit.target_offset > position:
            action(SOURCE_READ, edit.target_offset - position)
        if isinstance(edit, Copy):
            action(SOURCE_COPY, length)
            out += _encode_offset(edit.source_offset - source_relative)
            source_relative = edit.source_offset + length
        else:
            action(TARGET_READ, length)
            out += edit.data
        position = edit.target_offset + length
    if position < source_size:
        action(SOURCE_READ, source_size - position)
    out += struct.pack("<II", source_crc, target_crc)
    out += struct.pack("<I", _crc(bytes(out)))
    return bytes(out)


def finalize_patch(patch: bytes, target_crc: int) -> bytes:
    """Fill in the finished file's checksum and recompute the patch's own."""
    if len(patch) < 16 or patch[:4] != MAGIC:
        raise BpsError("This is not a BPS patch.")
    body = patch[:-8] + struct.pack("<I", target_crc)
    return body + struct.pack("<I", _crc(body))


def apply_edits(source: bytes, edits: list[Edit]) -> bytes:
    """What applying ``patch_from_edits`` gives, computed directly (for tests)."""
    out = bytearray(source)
    for edit in edits:
        if isinstance(edit, Copy):
            out[edit.target_offset:edit.target_offset + edit.length] = (
                source[edit.source_offset:edit.source_offset + edit.length]
            )
        else:
            out[edit.target_offset:edit.target_offset + len(edit.data)] = edit.data
    return bytes(out)


class _Reader:
    def __init__(self, data: bytes, end: int) -> None:
        self.data, self.position, self.end = data, 4, end

    def byte(self) -> int:
        if self.position >= self.end:
            raise BpsError("The patch ends early.")
        value = self.data[self.position]
        self.position += 1
        return value

    def number(self) -> int:
        value, shift = 0, 1
        while True:
            x = self.byte()
            value += (x & 0x7F) * shift
            if x & 0x80:
                return value
            shift <<= 7
            value += shift

    def take(self, length: int) -> bytes:
        if self.position + length > self.end:
            raise BpsError("The patch ends early.")
        chunk = self.data[self.position:self.position + length]
        self.position += length
        return chunk


def patch_info(patch: bytes) -> tuple[int, int, int]:
    """Return (source CRC32, target CRC32, source size) without applying."""
    if len(patch) < 16 or patch[:4] != MAGIC:
        raise BpsError("This is not a BPS patch.")
    source_crc, target_crc, patch_crc = struct.unpack("<III", patch[-12:])
    if _crc(patch[:-4]) != patch_crc:
        raise BpsError("The patch is damaged (its checksum does not match).")
    source_size = _Reader(patch, len(patch) - 12).number()
    return source_crc, target_crc, source_size


def apply_patch(source: bytes, patch: bytes, verify_target: bool = True) -> bytes:
    """Apply ``patch`` to ``source``, checking its checksums.

    ``verify_target=False`` skips the finished file's checksum, for a patch the
    server made before that checksum was known.
    """
    source_crc, target_crc, _ = patch_info(patch)
    if _crc(source) != source_crc:
        raise BpsError("This patch is for a different ROM (the source checksum does not match).")
    reader = _Reader(patch, len(patch) - 12)
    source_size = reader.number()
    target_size = reader.number()
    reader.take(reader.number())  # metadata
    if source_size != len(source):
        raise BpsError("This patch is for a file of a different size.")

    target = bytearray()
    source_relative = target_relative = 0
    while reader.position < reader.end:
        data = reader.number()
        mode, length = data & 3, (data >> 2) + 1
        if len(target) + length > target_size:
            raise BpsError("The patch writes past the end of the file.")
        if mode == SOURCE_READ:
            start = len(target)
            if start + length > len(source):
                raise BpsError("The patch reads past the end of the source.")
            target += source[start:start + length]
        elif mode == TARGET_READ:
            target += reader.take(length)
        else:
            offset = reader.number()
            delta = -(offset >> 1) if offset & 1 else offset >> 1
            if mode == SOURCE_COPY:
                source_relative += delta
                if source_relative < 0 or source_relative + length > len(source):
                    raise BpsError("The patch copies from outside the source.")
                target += source[source_relative:source_relative + length]
                source_relative += length
            else:
                target_relative += delta
                if target_relative < 0 or target_relative >= len(target):
                    raise BpsError("The patch copies from outside the output.")
                for _ in range(length):  # may overlap what it is writing
                    target.append(target[target_relative])
                    target_relative += 1
    if len(target) != target_size:
        raise BpsError("The patch did not produce a file of the expected size.")
    if verify_target and _crc(bytes(target)) != target_crc:
        raise BpsError("The patched file's checksum does not match.")
    return bytes(target)


def literal_bytes(patch: bytes) -> int:
    """How many bytes the patch carries literally (TargetRead), for tests and checks."""
    reader = _Reader(patch, len(patch) - 12)
    for _ in range(2):
        reader.number()
    reader.take(reader.number())
    total = 0
    while reader.position < reader.end:
        data = reader.number()
        mode, length = data & 3, (data >> 2) + 1
        if mode == TARGET_READ:
            reader.take(length)
            total += length
        elif mode in (SOURCE_COPY, TARGET_COPY):
            reader.number()
    return total
