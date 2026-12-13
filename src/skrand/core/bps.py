"""Writing and applying BPS patches.

Format (byuu's BPS): ``BPS1``, the source, target and metadata sizes as
variable-length numbers, metadata, a list of actions, then three CRC32s
(source, target, and the patch up to that point), little-endian.

Actions, each a number ``((length - 1) << 2) | mode``:

    0 SourceRead  copy from the source at the current output position
    1 TargetRead  literal bytes follow in the patch
    2 SourceCopy  copy from elsewhere in the source (a signed relative offset follows)
    3 TargetCopy  copy from earlier in the output (a signed relative offset follows)

The writer uses SourceRead, SourceCopy and TargetRead. Any changed run that
already exists somewhere in the source is written as a SourceCopy, so a patch
that only moves the game's own data around holds none of that data (spec story
12); literal bytes are kept for what the project creates. The applier supports
all four modes, so patches from other tools apply too.
"""

from __future__ import annotations

import struct
import zlib

MAGIC = b"BPS1"
SOURCE_READ, TARGET_READ, SOURCE_COPY, TARGET_COPY = range(4)


class BpsError(ValueError):
    """The patch is malformed or does not fit the file it is applied to."""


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


def apply_patch(source: bytes, patch: bytes) -> bytes:
    """Apply ``patch`` to ``source``, checking all three checksums."""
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
    if _crc(bytes(target)) != target_crc:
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
