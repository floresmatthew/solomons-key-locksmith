from __future__ import annotations

from flask import Blueprint, abort, current_app, jsonify, redirect, render_template, url_for

from skrand.services import InvalidSeedCodeError, Services

SERVICES_KEY = "skrand.services"

blueprint = Blueprint("main", __name__)


def _services() -> Services:
    return current_app.extensions[SERVICES_KEY]


@blueprint.get("/")
def index():
    return render_template("index.html", seeds=_services().seeds.recent_seeds())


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
