"""Architecture rules: the UI must never reach the data layer.

Three kinds of test:
  1. The real source tree obeys the layer rules (static, nothing is imported).
  2. The checker itself catches every way of importing data that we could think
     of, so a green result in (1) means something.
  3. At runtime the web app is handed services only, and services do not leak
     data-layer objects.

Python cannot make an attribute truly private, so these tests guard the usual
routes: imports, wiring and return types. A determined developer can still
bypass them on purpose; code review covers that.
"""

from pathlib import Path

import pytest

import import_rules
from import_rules import ALLOWED_IMPORTS, check_source, collect_violations

SRC = Path(__file__).resolve().parent.parent / "src"


# 1. The real tree ---------------------------------------------------------

def test_source_tree_respects_layer_rules():
    violations = collect_violations(SRC)
    assert not violations, "\n".join(str(v) for v in violations)


def test_every_top_level_package_and_module_has_a_layer():
    names = {p.stem for p in (SRC / "skrand").glob("*.py") if p.stem != "__init__"}
    names |= {p.name for p in (SRC / "skrand").iterdir() if p.is_dir() and not p.name.startswith("__")}
    unknown = names - set(ALLOWED_IMPORTS)
    assert not unknown, f"add to ALLOWED_IMPORTS in tests/import_rules.py: {sorted(unknown)}"


@pytest.mark.parametrize(
    "importer, imported",
    [
        ("web", "data"),
        ("core", "data"),
        ("core", "services"),
        ("core", "web"),
        ("data", "services"),
        ("data", "web"),
        ("services", "web"),
    ],
)
def test_policy_forbids(importer, imported):
    """Guards the policy table itself against being loosened by accident."""
    assert imported not in ALLOWED_IMPORTS[importer]


# 2. The checker catches what it should ------------------------------------

WEB = "skrand.web.routes"


@pytest.mark.parametrize(
    "source",
    [
        "import skrand.data",
        "import skrand.data.memory",
        "import skrand.data.memory as store",
        "from skrand.data import SeedRecord",
        "from skrand.data.memory import InMemorySeedRepository",
        "from skrand import data",
        "from skrand import data as storage",
        "from ..data import SeedRecord",
        "from .. import data",
        "from ..data.memory import InMemorySeedRepository",
        "def f():\n    from skrand.data import SeedRecord",
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from skrand.data import SeedRecord",
    ],
)
def test_checker_flags_every_static_way_for_web_to_import_data(source):
    assert check_source(source, WEB), source


@pytest.mark.parametrize(
    "source",
    [
        "import importlib\nimportlib.import_module('skrand.data')",
        "from importlib import import_module\nimport_module('skrand' + '.data')",
        "__import__('skrand.data')",
    ],
)
def test_checker_flags_dynamic_imports_in_web(source):
    assert check_source(source, WEB), source


@pytest.mark.parametrize(
    "source",
    [
        "from flask import Flask",
        "from skrand.services import Services",
        "from skrand.core.seeds import format_seed_code",
        "from skrand import services",
        "from . import routes",
        "from .routes import blueprint",
        "from ..services import Services",
        "import os, sys",
    ],
)
def test_checker_allows_legitimate_web_imports(source):
    assert check_source(source, WEB) == [], source


def test_checker_resolves_relative_imports_from_a_package_init():
    # skrand/web/__init__.py: "from .app import x" is skrand.web.app, allowed;
    # "from ..data import x" is skrand.data, not allowed.
    assert check_source("from .app import create_app", "skrand.web", is_package=True) == []
    assert check_source("from ..data import SeedRecord", "skrand.web", is_package=True)


@pytest.mark.parametrize(
    "module, source",
    [
        ("skrand.core.seeds", "from skrand.data import SeedRecord"),
        ("skrand.core.seeds", "from skrand.services import Services"),
        ("skrand.data.memory", "from skrand.services import Services"),
        ("skrand.data.memory", "from skrand.web import create_app"),
        ("skrand.services.seed_service", "from skrand.web import create_app"),
        ("skrand.wsgi", "from skrand.data import InMemorySeedRepository"),
    ],
)
def test_checker_flags_other_forbidden_directions(module, source):
    assert check_source(source, module), (module, source)


def test_checker_allows_services_and_bootstrap_to_use_data():
    assert check_source("from skrand.data import SeedRepository", "skrand.services.seed_service") == []
    assert check_source("from skrand.data import InMemorySeedRepository", "skrand.bootstrap") == []


def test_checker_flags_unknown_layers():
    assert check_source("import os", "skrand.newthing.module")


def test_checker_ignores_other_packages_named_like_layers():
    # "data" and "web" are only forbidden as skrand.data / skrand.web.
    assert check_source("import data\nfrom web import thing", WEB) == []


# 3. Runtime wiring --------------------------------------------------------

def test_web_app_holds_services_and_no_data_objects(app, services):
    from skrand.data import SeedRepository
    from skrand.services import Services
    from skrand.web.app import SERVICES_KEY

    assert app.extensions[SERVICES_KEY] is services
    assert isinstance(app.extensions[SERVICES_KEY], Services)

    reachable = [*app.config.values(), *app.extensions.values(), *app.jinja_env.globals.values()]
    assert not [v for v in reachable if isinstance(v, SeedRepository)]


def test_services_container_holds_only_services(services):
    from skrand.data import SeedRepository
    from skrand.services import SeedService

    assert all(isinstance(value, SeedService) for value in vars(services).values())
    for value in vars(services).values():
        public = [v for k, v in vars(value).items() if not k.startswith("_")]
        assert not [v for v in public if isinstance(v, SeedRepository)]


def test_service_results_are_not_data_layer_types(services):
    created = services.seeds.create_seed()
    results = [created, services.seeds.recent_seeds(), services.seeds.get_seed(created.seed_code)]
    flat = [r for item in results for r in (item if isinstance(item, list) else [item])]
    assert flat
    for result in flat:
        assert not type(result).__module__.startswith("skrand.data"), type(result)
