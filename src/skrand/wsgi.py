"""WSGI entry point: ``gunicorn skrand.wsgi:app``."""

from skrand.bootstrap import build_app

app = build_app()
