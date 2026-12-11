"""Test helpers for the website. Import these from here, not from conftest,
because the ROM tool's tests have a conftest.py of their own."""

from datetime import datetime, timedelta, timezone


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
