from datetime import datetime, timedelta, timezone

import pytest

from skrand.data import InMemorySeedRepository
from skrand.services import SeedService, Services
from skrand.web import create_app


class FakeClock:
    """Moves forward one minute per call, so ordering is predictable."""

    def __init__(self):
        self._now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def __call__(self):
        self._now += timedelta(minutes=1)
        return self._now


def sequence_source(*values):
    """A seed source that returns the given values in order."""
    iterator = iter(values)
    return lambda: next(iterator)


@pytest.fixture
def repository():
    return InMemorySeedRepository()


@pytest.fixture
def services(repository):
    return Services(seeds=SeedService(repository, clock=FakeClock()))


@pytest.fixture
def app(services):
    return create_app(services)


@pytest.fixture
def client(app):
    return app.test_client()
