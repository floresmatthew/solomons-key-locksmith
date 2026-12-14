"""ROMs the site knows, by checksum.

The browser computes each checksum of the player's file, with and without the
16-byte iNES header, and looks it up here (story 1). The values come from
``docs/rom/rom_reference.md``; Japan and Europe are still to be collected.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

HEADER_SIZE = 16
ROM_SIZE = 65_552  # 16-byte header, 32 KB program, 32 KB graphics


@dataclass(frozen=True)
class KnownRom:
    name: str
    region: str
    supported: bool
    crc32: str          # whole file, upper-case hex
    crc32_no_header: str
    sha1: str           # whole file, lower-case hex
    sha1_no_header: str


KNOWN_ROMS: tuple[KnownRom, ...] = (
    KnownRom(
        name="Solomon's Key (USA)",
        region="US",
        supported=True,
        crc32="B7A00D99",
        crc32_no_header="40684E95",
        sha1="5ef1aa6e8d9a811bf19149df6b23ee3469acb111",
        sha1_no_header="222e19511d64872e0b47a47d77ecc9bb3ebc52dc",
    ),
)


def find_rom(crc32: str) -> KnownRom | None:
    """The known ROM with this CRC32, whole file or without the header."""
    value = crc32.upper()
    for rom in KNOWN_ROMS:
        if value in (rom.crc32, rom.crc32_no_header):
            return rom
    return None


def known_roms_for_browser() -> list[dict]:
    """The table as plain dicts, for the page's ROM panel script."""
    return [asdict(rom) for rom in KNOWN_ROMS]
