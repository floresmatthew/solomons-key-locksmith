"""Contract every SeedRepository implementation must meet.

Add a new implementation (for example a database one) to ``IMPLEMENTATIONS``
and it is held to the same rules.
"""

from datetime import datetime, timezone

import pytest

from skrand.data import DuplicateSeedError, InMemorySeedRepository, SeedRecord

IMPLEMENTATIONS = [InMemorySeedRepository]


def record(code, minute=0):
    return SeedRecord(
        seed_code=code,
        generator_version="0.1.0",
        created_at=datetime(2026, 1, 1, 0, minute, tzinfo=timezone.utc),
        settings={"mode": "test"},
    )


@pytest.fixture(params=IMPLEMENTATIONS, ids=lambda cls: cls.__name__)
def repo(request):
    return request.param()


def test_add_then_get(repo):
    repo.add(record("0.1.0-00000001"))
    assert repo.get("0.1.0-00000001") == record("0.1.0-00000001")


def test_get_unknown_returns_none(repo):
    assert repo.get("0.1.0-FFFFFFFF") is None


def test_duplicate_codes_are_rejected(repo):
    repo.add(record("0.1.0-00000001"))
    with pytest.raises(DuplicateSeedError):
        repo.add(record("0.1.0-00000001", minute=5))


def test_list_recent_is_newest_first_and_limited(repo):
    for n in range(1, 5):
        repo.add(record(f"0.1.0-0000000{n}", minute=n))
    codes = [r.seed_code for r in repo.list_recent(limit=3)]
    assert codes == ["0.1.0-00000004", "0.1.0-00000003", "0.1.0-00000002"]


def test_list_recent_rejects_a_limit_below_one(repo):
    with pytest.raises(ValueError):
        repo.list_recent(limit=0)


def test_patch_fields_are_stored(repo):
    from dataclasses import replace

    rec = replace(record("0.1.0-00000009"), source_crc="B7A00D99", patch=b"BPS1...")
    repo.add(rec)
    assert repo.get("0.1.0-00000009").patch == b"BPS1..."
    assert repo.get("0.1.0-00000009").target_crc is None


def test_set_target_crc(repo):
    repo.add(record("0.1.0-00000001"))
    repo.set_target_crc("0.1.0-00000001", "12345678")
    assert repo.get("0.1.0-00000001").target_crc == "12345678"
    with pytest.raises(KeyError):
        repo.set_target_crc("0.1.0-FFFFFFFF", "12345678")
