from __future__ import annotations

from abc import ABC, abstractmethod

from skrand.data.models import SeedRecord


class DuplicateSeedError(Exception):
    """Raised when a seed code is added twice."""


class SeedRepository(ABC):
    """Storage contract for generated seeds."""

    @abstractmethod
    def add(self, record: SeedRecord) -> None:
        """Store a record. Raises ``DuplicateSeedError`` if the code exists."""

    @abstractmethod
    def get(self, seed_code: str) -> SeedRecord | None:
        """Return the record for a seed code, or ``None``."""

    @abstractmethod
    def list_recent(self, limit: int = 20) -> list[SeedRecord]:
        """Return up to ``limit`` records, newest first. ``limit`` must be >= 1."""
