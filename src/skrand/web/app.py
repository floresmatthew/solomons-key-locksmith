from __future__ import annotations

import os

from flask import Flask

from skrand.services import Services
from skrand.web.routes import PYODIDE_URL_KEY, SERVICES_KEY, blueprint


def create_app(services: Services) -> Flask:
    """Build the web app. It is handed services and nothing else."""
    app = Flask(__name__)
    app.extensions[SERVICES_KEY] = services
    # Where the browser loads Pyodide from: a CDN by default; a local copy for
    # offline testing, e.g. SK_PYODIDE_URL=/static/pyodide/.
    if os.environ.get(PYODIDE_URL_KEY):
        app.config[PYODIDE_URL_KEY] = os.environ[PYODIDE_URL_KEY]
    app.register_blueprint(blueprint)
    return app
