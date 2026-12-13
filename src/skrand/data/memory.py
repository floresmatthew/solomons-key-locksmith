from __future__ import annotations

import threading
from dataclasses import replace

from skrand.data.models import SeedRecord
from skrand.data.repository import DuplicateSeedError, SeedRepository


class InMemorySeedRepository(SeedRepository):
    """Process-local storage. Everything is lost on restart.

    Each worker process has its own copy, so run a single worker (several
    threads are fine) until a real store replaces this.
    """

    def __init__(self) -> None:
        self._records: dict[str, SeedRecord] = {}
        self._lock = threading.Lock()

    def add(self, record: SeedRecord) -> None:
        with self._lock:
            if record.seed_code in self._records:
                raise DuplicateSeedError(record.seed_code)
            self._records[record.seed_code] = record

    def get(self, seed_code: str) -> SeedRecord | None:
        with self._lock:
            return self._records.get(seed_code)

    def set_target_crc(self, seed_code: str, target_crc: str) -> None:
        with self._lock:
            record = self._records[seed_code]
            self._records[seed_code] = replace(record, target_crc=target_crc)

    def list_recent(self, limit: int = 20) -> list[SeedRecord]:
        if limit < 1:
            raise ValueError("limit must be at least 1")
        with self._lock:
            return list(reversed(self._records.values()))[:limit]
