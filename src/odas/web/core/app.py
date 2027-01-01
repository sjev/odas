"""FastAPI application — wiring only (mounts, middleware, routers)."""

from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

from odas import PACKAGE_DIR, migrations
from odas.access import AuthMiddleware, setup_security_log
from odas.config import (
    Config,
    FlagField,
    all_types,
    get_config,
    intake_type,
    setup_logging,
    startup_banner,
)
from odas.web.api.routes_api import router as api_router
from odas.web.core.routes_auth import router as auth_router
from odas.web.core.upload_log import UploadLogMiddleware
from odas.web.log.routes_log import router as log_router
from odas.web.public.routes_intake import router as intake_router
from odas.web.public.routes_inzien import router as inzien_router
from odas.web.reference.routes_handleiding import router as handleiding_router
from odas.web.reference.routes_wetten import router as wetten_router
from odas.web.team.routes_admin import router as admin_router
from odas.web.team.routes_team import router as team_router
from odas.web.zaken.routes_summary import router as summary_router
from odas.web.zaken.routes_zaak import router as zaak_router
from odas.web.zaken.routes_zaak_edit import router as zaak_edit_router

_BASE_DIR = PACKAGE_DIR
log = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Build the app for the data dir's config; intake/inzien are opt-in per org."""
    get_config.cache_clear()  # startup is when config is (re)read; invalid config fails here
    setup_logging("app")  # here, not at import: the log belongs to the data dir this app serves
    setup_security_log()
    config = Config()
    migrations.ensure()  # migrate or refuse here, never halfway through serving the data
    mode = "DEV MODE (auth bypassed)" if config.test_mode else "production"
    startup_banner("web app starting", {"org": config.org.display_name, "mode": mode})
    if not any(isinstance(f, FlagField) for t in all_types().values() for f in t.values()):
        # The migration wrote the flags, but nothing reads them until a type declares one.
        log.warning("No type declares a flag field: an IN marks no zaak in the overview")
    app = FastAPI()
    app.mount("/static", StaticFiles(directory=str(_BASE_DIR / "static")), name="static")
    # An org's logo belongs to its data dir, never to this package.
    if (assets := config.data_dir / "assets").is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")
    app.add_middleware(AuthMiddleware)
    app.add_middleware(UploadLogMiddleware)  # outside auth: a refused upload is logged too
    # Caddy terminates TLS and is a container of its own, so uvicorn's default
    # (trust 127.0.0.1 only) drops X-Forwarded-Proto: every mailed link came out
    # http:// and no session cookie carried Secure. Added last, so it wraps the
    # others and the scheme is right before any route reads it. `*` is safe
    # because the port is exposed to the compose network, never published.
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")
    routers = [auth_router]
    if intake_type():  # the route exists because a type declares it, never because of a flag
        routers.append(intake_router)
    routers += [
        zaak_router,
        zaak_edit_router,
        inzien_router,
        log_router,
        summary_router,
        team_router,
        admin_router,
        # Unconditional: a law can be fetched while the app runs, so the page carries
        # its own empty state rather than the route disappearing at startup.
        wetten_router,
        handleiding_router,
        api_router,
    ]
    # Not include_router: it builds each route a second time, which dominated the cost of an app.
    # shortcut: options on FastAPI() do not reach these routes; use include_router when one is set.
    for router in routers:
        app.router.routes.extend(router.routes)

    # Case data and a demo's hourly sandbox alike must never reach an index.
    # llms.txt is the exception: an assistant that obeys robots.txt must still read it.
    @app.get("/robots.txt", response_class=PlainTextResponse)
    def robots() -> str:
        return "User-agent: *\nAllow: /llms.txt\nDisallow: /\n"

    # How an AI assistant should prepare a public submission. The org writes it.
    @app.get("/llms.txt", response_class=PlainTextResponse)
    def llms() -> str:
        if not (own := config.data_dir / "llms.txt").is_file():
            raise HTTPException(status_code=404)
        return own.read_text(encoding="utf8")

    return app


app: FastAPI = create_app()
