"""Point d'entrée ASGI : `uvicorn ledgerlens.interfaces.api.main:app`."""

from .app import create_app

app = create_app()
