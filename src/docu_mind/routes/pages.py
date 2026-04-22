"""Page routes — serve full HTML pages via Jinja2."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

router = APIRouter(tags=["pages"])

templates = Jinja2Templates(directory="src/docu_mind/templates")


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request) -> HTMLResponse:
    """Render the main dashboard page."""

    schema_model = request.app.state.schema_model
    return templates.TemplateResponse(
        "dashboard.html",
        {"request": request, "schema_model": schema_model},
    )


@router.get("/setup", response_class=HTMLResponse)
async def setup(request: Request) -> HTMLResponse:
    """Render the setup / management page."""

    return templates.TemplateResponse(
        "setup.html",
        {"request": request},
    )
