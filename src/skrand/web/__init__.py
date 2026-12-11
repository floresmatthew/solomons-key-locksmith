"""UI layer. May use ``skrand.services`` and ``skrand.core``; never ``skrand.data``."""

from skrand.web.app import create_app

__all__ = ["create_app"]
