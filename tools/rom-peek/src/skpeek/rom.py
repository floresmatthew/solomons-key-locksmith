"""Loading a Solomon's Key ROM and converting between address forms.

Solomon's Key uses mapper 3 (CNROM): 32 KB of program ROM always mapped at CPU
$8000-$FFFF, with no program bank switching, and 32 KB of graphics (CHR) ROM in
four 8 KB banks. So every program address has exactly one CPU address.

Three address forms are used in this project:

    $XXXX     CPU address. $8000-$FFFF is program ROM; below that is RAM and
              registers.
    0xNNNN    File offset, counting the 16-byte iNES header. This is the form
              the public ROM maps (Kai E. Froland's and Data Crystal's) use.
    p:NNNN    Program ROM offset, without the header. This is the form Mesen
              label files use.
"""

from __future__ import annotations

import hashlib
import zlib
from dataclasses import dataclass
from pathlib import Path

HEADER_SIZE = 16
PRG_CPU_BASE = 0x8000


class AddressError(ValueError):
    pass


@dataclass(frozen=True)
class Header:
    prg_size: int
    chr_size: int
    mapper: int
    vertical_mirroring: bool
    has_trainer: bool


class Rom:
    def __init__(self, data: bytes):
        if data[:4] != b"NES\x1a":
            raise ValueError("not an iNES file (missing NES<1A> header)")
        self.data = bytes(data)
        h = data[:HEADER_SIZE]
        self.header = Header(
            prg_size=h[4] * 0x4000,
            chr_size=h[5] * 0x2000,
            mapper=(h[6] >> 4) | (h[7] & 0xF0),
            vertical_mirroring=bool(h[6] & 1),
            has_trainer=bool(h[6] & 4),
        )
        if self.header.has_trainer:
            raise ValueError("ROMs with a trainer are not supported")
        if self.header.prg_size != 0x8000:
            raise ValueError(
                f"expected 32 KB of program ROM, found {self.header.prg_size} bytes"
            )
        expected = HEADER_SIZE + self.header.prg_size + self.header.chr_size
        if len(data) != expected:
            raise ValueError(f"file is {len(data)} bytes; the header says {expected}")
        self.prg = self.data[HEADER_SIZE:HEADER_SIZE + self.header.prg_size]
        self.chr = self.data[HEADER_SIZE + self.header.prg_size:]

    @classmethod
    def load(cls, path: str | Path) -> "Rom":
        return cls(Path(path).read_bytes())

    # Conversions ------------------------------------------------------------

    @staticmethod
    def cpu_to_prg(cpu: int) -> int:
        if not 0x8000 <= cpu <= 0xFFFF:
            raise AddressError(f"${cpu:04X} is not in program ROM ($8000-$FFFF)")
        return cpu - PRG_CPU_BASE

    @staticmethod
    def prg_to_cpu(prg: int) -> int:
        if not 0 <= prg < 0x8000:
            raise AddressError(f"p:{prg:04X} is outside program ROM")
        return prg + PRG_CPU_BASE

    @staticmethod
    def file_to_prg(offset: int) -> int:
        prg = offset - HEADER_SIZE
        if not 0 <= prg < 0x8000:
            raise AddressError(f"0x{offset:X} is not in program ROM (0x10-0x800F)")
        return prg

    @staticmethod
    def prg_to_file(prg: int) -> int:
        return prg + HEADER_SIZE

    # Reading ------------------------------------------------------------------

    def byte(self, prg: int) -> int:
        return self.prg[prg]

    def word(self, prg: int) -> int:
        return self.prg[prg] | (self.prg[prg + 1] << 8)

    def vectors(self) -> dict[str, int]:
        return {
            "NMI": self.word(0x7FFA),
            "RESET": self.word(0x7FFC),
            "IRQ": self.word(0x7FFE),
        }

    def checksums(self) -> dict[str, str]:
        body = self.data[HEADER_SIZE:]
        return {
            "crc32 (whole file)": f"{zlib.crc32(self.data) & 0xFFFFFFFF:08X}",
            "crc32 (without header)": f"{zlib.crc32(body) & 0xFFFFFFFF:08X}",
            "sha1 (whole file)": hashlib.sha1(self.data).hexdigest(),
            "sha1 (without header)": hashlib.sha1(body).hexdigest(),
        }


@dataclass(frozen=True)
class Address:
    """A parsed address. ``prg`` is set for program ROM, ``ram`` below $8000."""

    prg: int | None = None
    ram: int | None = None

    @property
    def cpu(self) -> int:
        return self.ram if self.ram is not None else Rom.prg_to_cpu(self.prg)

    def describe(self) -> str:
        if self.ram is not None:
            return f"${self.ram:04X} (RAM or register)"
        return (
            f"${Rom.prg_to_cpu(self.prg):04X}  p:{self.prg:04X}  "
            f"file 0x{Rom.prg_to_file(self.prg):04X}"
        )


def parse_address(text: str) -> Address:
    """Parse ``$XXXX``, ``0xNNNN`` or ``p:NNNN``. Bare hex is rejected as ambiguous."""
    t = text.strip()
    try:
        if t.startswith("$"):
            value = int(t[1:], 16)
            if value >= 0x8000:
                return Address(prg=Rom.cpu_to_prg(value))
            return Address(ram=value)
        if t.lower().startswith("0x"):
            return Address(prg=Rom.file_to_prg(int(t, 16)))
        if t.lower().startswith("p:"):
            prg = int(t[2:], 16)
            Rom.prg_to_cpu(prg)
            return Address(prg=prg)
    except ValueError as error:
        if isinstance(error, AddressError):
            raise
        raise AddressError(f"cannot read address {text!r}") from None
    raise AddressError(
        f"{text!r}: write $XXXX (CPU), 0xNNNN (file offset) or p:NNNN (program ROM offset)"
    )
