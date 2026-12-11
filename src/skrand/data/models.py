from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Mapping


@dataclass(frozen=True)
class SeedRecord:
    """One generated seed and the details it was generated with.

    No ROM data is ever stored here, only the seed and its settings.
    """

    seed_code: str
    generator_version: str
    created_at: datetime
    settings: Mapping[str, Any] = field(default_factory=dict)
