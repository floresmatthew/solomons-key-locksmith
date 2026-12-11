"""Composition root: the one place that wires the layers together.

This is the only module besides ``skrand.services`` allowed to import
``skrand.data``. The web app is built from ``Services`` and never receives a
repository.
"""

from __future__ import annotations

from flask import Flask

from skrand.data import InMemorySeedRepository, SeedRepository
from skrand.services import SeedService, Services
from skrand.web import create_app


def build_services(repository: SeedRepository | None = None) -> Services:
    repository = repository if repository is not None else InMemorySeedRepository()
    return Services(seeds=SeedService(repository))


def build_app(repository: SeedRepository | None = None) -> Flask:
    return create_app(build_services(repository))
