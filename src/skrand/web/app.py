from __future__ import annotations

from flask import Flask

from skrand.services import Services
from skrand.web.routes import SERVICES_KEY, blueprint


def create_app(services: Services) -> Flask:
    """Build the web app. It is handed services and nothing else."""
    app = Flask(__name__)
    app.extensions[SERVICES_KEY] = services
    app.register_blueprint(blueprint)
    return app
