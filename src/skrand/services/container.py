from __future__ import annotations

from dataclasses import dataclass

from skrand.services.seed_service import SeedService


@dataclass(frozen=True)
class Services:
    """Everything the UI is given. It holds services only, never storage."""

    seeds: SeedService
