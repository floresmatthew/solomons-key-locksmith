import pytest

from site_helpers import FakeClock, sequence_source
from skrand.core.seeds import GENERATOR_VERSION
from skrand.data import InMemorySeedRepository
from skrand.services import InvalidSeedCodeError, SeedGenerationError, SeedService


def test_create_seed_records_and_returns_a_summary(repository):
    service = SeedService(repository, clock=FakeClock(), seed_source=sequence_source(0xC0FFEE))
    summary = service.create_seed({"difficulty": "hard"})

    assert summary.seed_code == f"{GENERATOR_VERSION}-00C0FFEE"
    assert summary.generator_version == GENERATOR_VERSION
    assert summary.settings == {"difficulty": "hard"}
    stored = repository.get(summary.seed_code)
    assert stored is not None and dict(stored.settings) == {"difficulty": "hard"}


def test_create_seed_retries_after_a_duplicate(repository):
    service = SeedService(repository, clock=FakeClock(), seed_source=sequence_source(1, 1, 2))
    first = service.create_seed()
    second = service.create_seed()
    assert first.seed_code != second.seed_code


def test_create_seed_gives_up_after_repeated_duplicates():
    repository = InMemorySeedRepository()
    service = SeedService(repository, clock=FakeClock(), seed_source=lambda: 7)
    service.create_seed()
    with pytest.raises(SeedGenerationError):
        service.create_seed()


def test_recent_seeds_are_newest_first(services):
    codes = [services.seeds.create_seed().seed_code for _ in range(3)]
    assert [s.seed_code for s in services.seeds.recent_seeds()] == codes[::-1]


def test_get_seed_finds_a_recorded_seed(services):
    created = services.seeds.create_seed()
    assert services.seeds.get_seed(created.seed_code) == created


def test_get_seed_returns_none_for_an_unknown_code(services):
    assert services.seeds.get_seed(f"{GENERATOR_VERSION}-FFFFFFFF") is None


@pytest.mark.parametrize("code", ["", "nonsense", "0.1.0-XYZ", "0.1.0-123", "-00000001"])
def test_get_seed_rejects_a_malformed_code(services, code):
    with pytest.raises(InvalidSeedCodeError):
        services.seeds.get_seed(code)


def test_summary_settings_are_a_copy(services):
    summary = services.seeds.create_seed({"a": 1})
    summary.settings["a"] = 2
    assert services.seeds.get_seed(summary.seed_code).settings == {"a": 1}
