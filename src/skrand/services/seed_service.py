from __future__ import annotations

import re
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from skrand.core import bps
from skrand.core.randomizer import Built, GenerationError, build_patch, normalize_seed_code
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


class UnknownSeedError(LookupError):
    """No seed is recorded under that code."""


_CRC = re.compile(r"^[0-9A-F]{8}$")


@dataclass(frozen=True)
class GeneratedSeed:
    """A seed's patch, ready for the browser to apply."""

    seed_code: str
    preset: str
    patch: bytes  # with the finished ROM's checksum filled in once it is known
    target_crc: str | None
    moved: list[tuple[int, int]]  # (slot, original level)
    reused: bool  # True when the seed already existed and its stored patch was used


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

    def generate(self, preset: str, source_crc: str, seed_code: str | None = None) -> GeneratedSeed:
        """Build (or reuse) a seed's patch and record it (spec story 12).

        With no ``seed_code`` a new random seed is made. A code that is already
        recorded gets its stored patch back, made with its own preset, so
        everyone who uses a seed gets the identical ROM. Raises the core's
        ``GenerationError`` with a message for the player.
        """
        if seed_code and seed_code.strip():
            code, _, _ = normalize_seed_code(seed_code)
            existing = self._repository.get(code)
            if existing is not None and existing.patch is not None:
                if existing.source_crc != source_crc.strip().upper():
                    raise GenerationError("This seed was made for a different ROM.")
                return self._stored(existing)
            built = build_patch(code, preset, source_crc)
            if existing is None:
                self._record(built)
            return self._fresh(built)

        for _ in range(self.MAX_ATTEMPTS):
            built = build_patch(format_seed_code(self._seed_source()), preset, source_crc)
            try:
                self._record(built)
            except DuplicateSeedError:
                continue
            return self._fresh(built)
        raise SeedGenerationError("could not generate a unique seed")

    def _record(self, built: Built) -> None:
        self._repository.add(SeedRecord(
            seed_code=built.seed_code,
            generator_version=GENERATOR_VERSION,
            created_at=self._clock(),
            settings={"preset": built.preset},
            source_crc=built.source_crc,
            patch=built.patch,
        ))

    @staticmethod
    def _fresh(built: Built) -> GeneratedSeed:
        return GeneratedSeed(built.seed_code, built.preset, built.patch, None, built.moved, False)

    def _stored(self, record: SeedRecord) -> GeneratedSeed:
        preset = str(record.settings.get("preset", ""))
        # Re-plan only to list the moves; the stored patch is what is served.
        moved = build_patch(record.seed_code, preset, record.source_crc).moved
        return GeneratedSeed(
            record.seed_code, preset, self._finished_patch(record), record.target_crc, moved, True
        )

    @staticmethod
    def _finished_patch(record: SeedRecord) -> bytes:
        if record.target_crc is None:
            return record.patch
        return bps.finalize_patch(record.patch, int(record.target_crc, 16))

    def report_target_crc(self, seed_code: str, target_crc: str) -> str:
        """Store the finished ROM's checksum a browser computed after applying.

        Returns "recorded" the first time, "matches" when it agrees with the
        stored value, or "mismatch" when it does not (the stored value is kept).
        """
        crc = target_crc.strip().upper()
        if not _CRC.match(crc):
            raise ValueError("A checksum is 8 hexadecimal digits.")
        record = self._repository.get(seed_code)
        if record is None or record.patch is None:
            raise UnknownSeedError(seed_code)
        if record.target_crc is None:
            self._repository.set_target_crc(seed_code, crc)
            return "recorded"
        return "matches" if record.target_crc == crc else "mismatch"

    def finished_patch(self, seed_code: str) -> bytes | None:
        """The stored patch with every checksum filled in, or ``None`` if not ready."""
        record = self._repository.get(seed_code)
        if record is None or record.patch is None or record.target_crc is None:
            return None
        return self._finished_patch(record)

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
