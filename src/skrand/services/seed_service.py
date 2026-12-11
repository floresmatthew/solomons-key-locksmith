from __future__ import annotations

import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from skrand.core.seeds import (
    GENERATOR_VERSION,
    SEED_BITS,
    format_seed_code,
    parse_seed_code,
)
from skrand.data import DuplicateSeedError, SeedRecord, SeedRepository


class InvalidSeedCodeError(ValueError):
    """The text is not a well-formed seed code."""


class SeedGenerationError(RuntimeError):
    """A unique seed could not be generated."""


@dataclass(frozen=True)
class SeedSummary:
    """What callers outside the services layer get to see about a seed."""

    seed_code: str
    generator_version: str
    created_at: datetime
    settings: dict[str, Any] = field(default_factory=dict)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _random_seed() -> int:
    return secrets.randbits(SEED_BITS)


def _summary(record: SeedRecord) -> SeedSummary:
    return SeedSummary(
        seed_code=record.seed_code,
        generator_version=record.generator_version,
        created_at=record.created_at,
        settings=dict(record.settings),
    )


class SeedService:
    MAX_ATTEMPTS = 5

    def __init__(
        self,
        repository: SeedRepository,
        *,
        clock: Callable[[], datetime] = _utc_now,
        seed_source: Callable[[], int] = _random_seed,
    ) -> None:
        self._repository = repository
        self._clock = clock
        self._seed_source = seed_source

    def create_seed(self, settings: Mapping[str, Any] | None = None) -> SeedSummary:
        """Generate a seed, record it, and return its summary."""
        for _ in range(self.MAX_ATTEMPTS):
            record = SeedRecord(
                seed_code=format_seed_code(self._seed_source()),
                generator_version=GENERATOR_VERSION,
                created_at=self._clock(),
                settings=dict(settings or {}),
            )
            try:
                self._repository.add(record)
            except DuplicateSeedError:
                continue
            return _summary(record)
        raise SeedGenerationError("could not generate a unique seed")

    def recent_seeds(self, limit: int = 10) -> list[SeedSummary]:
        return [_summary(r) for r in self._repository.list_recent(limit)]

    def get_seed(self, seed_code: str) -> SeedSummary | None:
        """Look up a seed. Raises ``InvalidSeedCodeError`` for a malformed code."""
        try:
            parse_seed_code(seed_code)
        except ValueError as error:
            raise InvalidSeedCodeError(str(error)) from None
        record = self._repository.get(seed_code)
        return None if record is None else _summary(record)
