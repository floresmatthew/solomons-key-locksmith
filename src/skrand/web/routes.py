"""Every page on the site map in docs/spec.md.

Pages whose features are not built yet (accounts, community levels, admin
review) render their layout with an empty state that says what is coming.
No route accepts a ROM: all ROM work happens in the browser.
"""

from __future__ import annotations

from flask import (
    Blueprint,
    abort,
    current_app,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from skrand.core.roms import known_roms_for_browser
from skrand.core.seeds import GENERATOR_VERSION
from skrand.services import InvalidSeedCodeError, Services

SERVICES_KEY = "skrand.services"

blueprint = Blueprint("main", __name__)


def _services() -> Services:
    return current_app.extensions[SERVICES_KEY]


@blueprint.app_context_processor
def _site_context():
    # No accounts until story 9: nobody is signed in and nobody is an admin.
    return {
        "current_user": None,
        "known_roms": known_roms_for_browser(),
        "generator_version": GENERATOR_VERSION,
    }


# Pages for everyone ------------------------------------------------------------

@blueprint.get("/")
def index():
    return render_template("home.html")


@blueprint.get("/randomize")
def randomize():
    return render_template("randomize.html", seeds=_services().seeds.recent_seeds(5))


@blueprint.post("/seeds")
def create_seed():
    seed = _services().seeds.create_seed({"preset": request.form.get("preset", "original")})
    return redirect(url_for("main.seed_page", seed_code=seed.seed_code))


@blueprint.get("/seed/<seed_code>")
def seed_page(seed_code: str):
    try:
        seed = _services().seeds.get_seed(seed_code)
    except InvalidSeedCodeError:
        abort(400)
    if seed is None:
        abort(404)
    return render_template("seed.html", seed=seed)


@blueprint.get("/seeds/<seed_code>")
def seed_detail(seed_code: str):
    """The seed record as JSON."""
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


@blueprint.get("/editor")
def editor():
    return render_template("editor.html")


@blueprint.get("/editor/<int:level_id>")
def editor_level(level_id: int):
    abort(404)  # community levels arrive with stories 9 and 10


@blueprint.get("/levels")
def levels():
    return render_template("levels.html")


@blueprint.get("/levels/<int:level_id>")
def level_page(level_id: int):
    abort(404)


@blueprint.get("/users/<name>")
def profile(name: str):
    abort(404)  # no accounts yet


@blueprint.get("/login")
def login():
    return render_template("login.html")


@blueprint.get("/logout")
def logout():
    return redirect(url_for("main.index"))


@blueprint.get("/about")
def about():
    return render_template("about.html")


@blueprint.get("/terms")
def terms():
    return render_template("terms.html")


@blueprint.get("/privacy")
def privacy():
    return render_template("privacy.html")


# Admin pages -------------------------------------------------------------------

ADMIN_PAGES = {
    "review": ("Review queue", "Approve or reject submitted levels."),
    "reports": ("Reports", "Deal with reported levels and comments."),
    "settings": ("Admin settings", "Give the admin role and choose the default level pool."),
}


@blueprint.get("/admin/<page>")
def admin(page: str):
    if page not in ADMIN_PAGES:
        abort(404)
    title, purpose = ADMIN_PAGES[page]
    # Nobody can be an admin until Discord sign-in exists, so this is always 403.
    return render_template("admin.html", title=title, purpose=purpose), 403


@blueprint.get("/health")
def health():
    return jsonify(status="ok")


@blueprint.app_errorhandler(400)
def bad_request(error):
    return render_template("error.html", code=400, message="That address is not well formed."), 400


@blueprint.app_errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="There is nothing at this address."), 404
