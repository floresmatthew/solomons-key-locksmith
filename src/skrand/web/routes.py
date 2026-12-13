from __future__ import annotations

import io
import zipfile
from functools import lru_cache
from pathlib import Path

from flask import (
    Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request, url_for,
)

import skrand.core
from skrand.core.randomizer import PRESETS
from skrand.services import InvalidSeedCodeError, Services

SERVICES_KEY = "skrand.services"
PYODIDE_URL_KEY = "SK_PYODIDE_URL"
DEFAULT_PYODIDE_URL = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/"

blueprint = Blueprint("main", __name__)


def _services() -> Services:
    return current_app.extensions[SERVICES_KEY]


@blueprint.get("/")
def index():
    return render_template("index.html", seeds=_services().seeds.recent_seeds())


@blueprint.get("/randomize")
def randomize():
    return render_template(
        "randomize.html",
        presets=list(PRESETS.values()),
        default_preset="short-race",
        pyodide_url=current_app.config.get(PYODIDE_URL_KEY, DEFAULT_PYODIDE_URL),
    )


@lru_cache(maxsize=1)
def _core_archive() -> bytes:
    """The pure-Python core as a zip the browser loads into Pyodide.

    Only ``skrand.core`` is sent (with an empty ``skrand`` package around it):
    it has no I/O and no storage, which is why it can run in the browser.
    """
    core_dir = Path(skrand.core.__file__).parent
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("skrand/__init__.py", '"""Locksmith core, as loaded in the browser."""\n')
        for path in sorted(core_dir.glob("*.py")):
            archive.write(path, f"skrand/core/{path.name}")
    return buffer.getvalue()


@blueprint.get("/py/skrand-core.zip")
def core_archive():
    return Response(_core_archive(), mimetype="application/zip")


@blueprint.post("/api/seeds")
def api_create_seed():
    body = request.get_json(silent=True) or {}
    preset = body.get("preset")
    if preset not in PRESETS:
        return jsonify(error="Unknown preset."), 400
    summary = _services().seeds.create_seed({"preset": preset})
    return jsonify(seed_code=summary.seed_code), 201


@blueprint.post("/seeds")
def create_seed():
    _services().seeds.create_seed()
    return redirect(url_for("main.index"))


@blueprint.get("/seeds/<seed_code>")
def seed_detail(seed_code: str):
    try:
        summary = _services().seeds.get_seed(seed_code)
    except InvalidSeedCodeError:
        abort(400)
    if summary is None:
        abort(404)
    return jsonify(
        seed_code=summary.seed_code,
        generator_version=summary.generator_version,
        created_at=summary.created_at.isoformat(),
        settings=summary.settings,
    )


@blueprint.get("/health")
def health():
    return jsonify(status="ok")
