from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Mapping


@dataclass(frozen=True)
class SeedRecord:
    """One generated seed, the details it was generated with, and its patch.

    No ROM data is ever stored here. The patch only says which bytes of the
    player's own ROM to copy where (spec story 12), so it holds no game data.
    ``source_crc`` is the checksum of the ROM the patch is for; ``target_crc``
    is the finished ROM's checksum, filled in when a browser first reports it.
    """

    seed_code: str
    generator_version: str
    created_at: datetime
    settings: Mapping[str, Any] = field(default_factory=dict)
    source_crc: str | None = None
    patch: bytes | None = None
    target_crc: str | None = None
