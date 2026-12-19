"""Entry point: run the FastAPI app with uvicorn."""

from __future__ import annotations

import uvicorn

from odas.config import ServerSettings


def _settings() -> ServerSettings:
    """Where to listen. Neutral defaults while the config is missing or broken:
    the app's own startup check reports what is wrong, once it is running."""
    from odas.config import get_config

    try:
        return get_config().server
    except Exception:
        return ServerSettings()


def main(port: int | None = None) -> None:
    settings = _settings()
    uvicorn.run("odas.web.core.app:app", host=settings.host, port=port or settings.port)
