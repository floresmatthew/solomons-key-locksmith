import pytest

from site_helpers import FakeClock
from skrand.data import InMemorySeedRepository
from skrand.services import SeedService, Services
from skrand.web import create_app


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
