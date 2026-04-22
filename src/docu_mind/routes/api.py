"""API routes — HTMX endpoints for data operations."""

from __future__ import annotations

import logging
import uuid
from datetime import date
from pathlib import Path
from typing import Any

import polars as pl
import pydantic
from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates

from docu_mind.config import UPLOADS_DIR
from docu_mind.database import Database
from docu_mind.pipeline import run_pipeline
from docu_mind.rss_service import parse_feed

logger = logging.getLogger(__name__)

router = APIRouter(tags=["api"])
templates = Jinja2Templates(directory="src/docu_mind/templates")


# ── Helper ────────────────────────────────────────────────────────────────

def _to_polars(arrow_table) -> pl.DataFrame:
    """Convert a PyArrow table to a Polars DataFrame."""
    return pl.from_arrow(arrow_table)


def _get_db(request: Request) -> Database:
    return request.app.state.db


def _get_schema(request: Request) -> type[pydantic.BaseModel]:
    return request.app.state.schema_model


# ── Dashboard search / filter ─────────────────────────────────────────────

@router.get("/search", response_class=HTMLResponse)
async def search_documents(request: Request) -> HTMLResponse:
    """Search / filter documents and return an HTML fragment of cards."""

    db = _get_db(request)
    schema_model = _get_schema(request)

    # Build WHERE clause from query parameters (only non-empty, schema fields)
    conditions: list[str] = []
    for field_name in schema_model.model_fields:
        value = request.query_params.get(field_name, "").strip()
        if value:
            conditions.append(f'{field_name} LIKE "%{value}%"')

    # Also allow filtering by source_type
    source_type = request.query_params.get("source_type", "").strip()
    if source_type:
        conditions.append(f'source_type = "{source_type}"')

    where_clause = " AND ".join(conditions) if conditions else None

    try:
        if where_clause:
            results = db.documents.search().where(where_clause).to_arrow()
        else:
            results = db.documents.search().to_arrow()
        df = _to_polars(results)
    except Exception as exc:
        logger.error("Search failed: %s", exc)
        df = None

    documents = []
    if df is not None and len(df) > 0:
        for row in df.iter_rows(named=True):
            doc = {
                "id": row["id"] if row["id"] else "",
                "source_type": row["source_type"] if row["source_type"] else "",
                "source": row["source"] if row["source"] else "",
                "created_at": str(row["created_at"]) if row["created_at"] else "",
            }
            # Add all schema fields
            for field_name in schema_model.model_fields:
                val = row[field_name]
                if hasattr(val, "value"):
                    val = val.value  # unwrap Enum
                doc[field_name] = val
            documents.append(doc)

    return templates.TemplateResponse(
        "partials/document_cards.html",
        {"request": request, "documents": documents, "schema_model": schema_model},
    )


# ── File upload ───────────────────────────────────────────────────────────

@router.post("/upload", response_class=HTMLResponse)
async def upload_file(
    request: Request,
    file: UploadFile = File(...),
) -> HTMLResponse:
    """Handle file upload (PDF / DOCX) and process through the pipeline."""

    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided.")

    # Save to uploads directory
    file_id = str(uuid.uuid4())
    extension = Path(file.filename).suffix.lower()
    saved_name = f"{file_id}{extension}"
    save_path = UPLOADS_DIR / saved_name
    save_path.write_bytes(await file.read())

    # Run pipeline
    db = _get_db(request)
    schema_model = _get_schema(request)
    doc_id = run_pipeline(
        source=str(save_path),
        source_type="upload",
        is_file=True,
        db=db,
        schema_model=schema_model,
    )

    if doc_id:
        # Return updated search results
        return await search_documents(request)
    else:
        return HTMLResponse(
            content='<div class="alert alert-danger">Failed to process document.</div>',
            status_code=500,
        )


# ── URL submission ────────────────────────────────────────────────────────

@router.post("/submit-url", response_class=HTMLResponse)
async def submit_url(
    request: Request,
    url: str = Form(...),
) -> HTMLResponse:
    """Submit a URL for processing."""

    db = _get_db(request)
    schema_model = _get_schema(request)
    doc_id = run_pipeline(
        source=url,
        source_type="link",
        is_file=False,
        db=db,
        schema_model=schema_model,
    )

    if doc_id:
        return await search_documents(request)
    else:
        return HTMLResponse(
            content='<div class="alert alert-danger">Failed to process URL.</div>',
            status_code=500,
        )


# ── RSS feed management ───────────────────────────────────────────────────

@router.post("/rss/add", response_class=HTMLResponse)
async def add_rss_feed(
    request: Request,
    feed_url: str = Form(...),
) -> HTMLResponse:
    """Add a new RSS feed to the monitored list."""

    db = _get_db(request)
    record = {
        "id": str(uuid.uuid4()),
        "feed_url": feed_url,
        "added_on": str(date.today()),
    }
    db.rss_feeds.add([record])

    return await _rss_feed_list(request)


@router.post("/rss/remove", response_class=HTMLResponse)
async def remove_rss_feed(
    request: Request,
    feed_id: str = Form(...),
) -> HTMLResponse:
    """Remove an RSS feed from the monitored list."""

    db = _get_db(request)
    db.rss_feeds.delete(f'id = "{feed_id}"')

    return await _rss_feed_list(request)


@router.get("/rss/list", response_class=HTMLResponse)
async def _rss_feed_list(request: Request) -> HTMLResponse:
    """Return the current RSS feed list as an HTML fragment."""

    db = _get_db(request)
    try:
        results = db.rss_feeds.search().to_arrow()
        df = _to_polars(results)
    except Exception:
        df = None

    feeds = []
    if df is not None and len(df) > 0:
        for row in df.iter_rows(named=True):
            feeds.append(
                {
                    "id": row["id"] if row["id"] else "",
                    "feed_url": row["feed_url"] if row["feed_url"] else "",
                    "added_on": str(row["added_on"]) if row["added_on"] else "",
                }
            )

    return templates.TemplateResponse(
        "partials/rss_feed_list.html",
        {"request": request, "feeds": feeds},
    )


# ── Download endpoint ─────────────────────────────────────────────────────

@router.get("/download/{file_id}")
async def download_file(request: Request, file_id: str) -> FileResponse:
    """Serve an uploaded file from the uploads directory."""

    # Search for the file by looking up the document source
    db = _get_db(request)
    try:
        results = db.documents.search().where(f'id = "{file_id}"').to_arrow()
        df = _to_polars(results)
    except Exception:
        df = None

    if df is None or len(df) == 0:
        raise HTTPException(status_code=404, detail="Document not found.")

    row = df.row(0, named=True)
    source_path = str(row["source"])
    if not source_path.startswith(str(UPLOADS_DIR)):
        raise HTTPException(status_code=400, detail="Cannot download this resource.")

    file = Path(source_path)
    if not file.exists():
        raise HTTPException(status_code=404, detail="File not found on disk.")

    return FileResponse(
        path=file,
        filename=file.name,
        media_type="application/octet-stream",
    )
