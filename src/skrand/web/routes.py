from __future__ import annotations

import base64

from flask import (
    Blueprint, Response, abort, current_app, jsonify, redirect, render_template, request, url_for,
)

from skrand.core.randomizer import PRESETS, GenerationError
from skrand.core.rom import KNOWN_ROMS
from skrand.services import InvalidSeedCodeError, Services, UnknownSeedError

SERVICES_KEY = "skrand.services"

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
        known_roms={crc: rom.name for crc, rom in KNOWN_ROMS.items()},
    )


@blueprint.post("/api/generate")
def api_generate():
    """Build (or reuse) a seed's patch. The request carries the player's ROM
    checksum, never the ROM; the patch only copies bytes within that ROM."""
    body = request.get_json(silent=True) or {}
    preset, rom_crc = body.get("preset"), body.get("rom_crc")
    if not isinstance(preset, str) or not isinstance(rom_crc, str):
        return jsonify(error="A preset and the ROM's checksum are needed."), 400
    seed_code = body.get("seed_code") if isinstance(body.get("seed_code"), str) else None
    try:
        generated = _services().seeds.generate(preset, rom_crc, seed_code)
    except GenerationError as error:
        return jsonify(error=str(error)), 400
    return jsonify(
        seed_code=generated.seed_code,
        preset=generated.preset,
        preset_name=PRESETS[generated.preset].name if generated.preset in PRESETS else generated.preset,
        moved=generated.moved,
        target_crc=generated.target_crc,
        reused=generated.reused,
        patch=base64.b64encode(generated.patch).decode("ascii"),
        report_url=url_for("main.api_report_target_crc", seed_code=generated.seed_code),
    ), 201


@blueprint.post("/api/seeds/<seed_code>/target-crc")
def api_report_target_crc(seed_code: str):
    body = request.get_json(silent=True) or {}
    crc = body.get("crc")
    if not isinstance(crc, str):
        return jsonify(error="A checksum is needed."), 400
    try:
        status = _services().seeds.report_target_crc(seed_code, crc)
    except ValueError as error:
        return jsonify(error=str(error)), 400
    except UnknownSeedError:
        abort(404)
    return jsonify(status=status)


@blueprint.get("/seeds/<seed_code>/patch.bps")
def seed_patch(seed_code: str):
    patch = _services().seeds.finished_patch(seed_code)
    if patch is None:
        abort(404)
    return Response(
        patch,
        mimetype="application/octet-stream",
        headers={"Content-Disposition": f"attachment; filename=SolomonsKey-{seed_code}.bps"},
    )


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
