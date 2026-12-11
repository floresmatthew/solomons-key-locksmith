"""Data layer (stub).

Only ``skrand.services`` and the composition root (``skrand.bootstrap``) may
import this package. The UI (``skrand.web``) must never import it; the rules
are enforced by tests/test_architecture.py.

Nothing is persisted yet: the only implementation is in memory. A real store
(for example SQLite or PostgreSQL) is added by implementing ``SeedRepository``
and passing it to the composition root.
"""

from skrand.data.memory import InMemorySeedRepository
from skrand.data.models import SeedRecord
from skrand.data.repository import DuplicateSeedError, SeedRepository

__all__ = [
    "DuplicateSeedError",
    "InMemorySeedRepository",
    "SeedRecord",
    "SeedRepository",
]
