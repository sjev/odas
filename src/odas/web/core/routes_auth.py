"""Auth routes: login, the callback of pocket-id, logout."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response

from odas import access
from odas.config import get_config
from odas.web.core.templating import templates

router = APIRouter()


@router.get("/login", tags=["auth"])
async def login(request: Request, next: str = "/zaken", error: str = "") -> Response:
    if error:
        return templates.TemplateResponse(
            request=request, name="login.html", context={"error": error}
        )
    if get_config().demo is not None:
        return RedirectResponse("/zaken", status_code=303)  # a demo has no door to knock on
    return await access.start_login(request, next)


@router.get("/auth/callback", tags=["auth"])
async def auth_callback(
    request: Request, code: str = "", state: str = "", error: str = ""
) -> Response:
    try:
        return await access.finish_login(request, code, state, error)
    except access.LoginFailed as e:
        return RedirectResponse(f"/login?error={e}", status_code=302)


@router.get("/logout", tags=["auth"])
async def logout(request: Request) -> Response:
    if get_config().demo is not None:
        return RedirectResponse("/zaken", status_code=303)
    return await access.log_out(request)
