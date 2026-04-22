"""FastAPI application entry point."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

import polars as pl
import pydantic
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from docu_mind.config import RSS_POLL_INTERVAL, LANCEDB_DIR, SCHEMAS_DIR
from docu_mind.database import Database
from docu_mind.pipeline import run_pipeline
from docu_mind.rss_service import parse_feed
from docu_mind.schema_loader import load_schema
from docu_mind.routes.api import router as api_router
from docu_mind.routes.pages import router as pages_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
)
logger = logging.getLogger(__name__)


# ── Background RSS task ───────────────────────────────────────────────────

async def _rss_poll_loop(app: FastAPI) -> None:
    """Periodically fetch RSS feeds and process new entries."""

    while True:
        try:
            db: Database = app.state.db
            schema_model: type[pydantic.BaseModel] = app.state.schema_model

            # Get all registered feeds
            try:
                feeds_df = pl.from_arrow(db.rss_feeds.search().to_arrow())
            except Exception:
                feeds_df = None

            if feeds_df is not None and len(feeds_df) > 0:
                for row in feeds_df.iter_rows(named=True):
                    feed_url = row["feed_url"]
                    if not feed_url:
                        continue

                    entries = parse_feed(feed_url)
                    for entry in entries:
                        if not entry.link:
                            continue
                        # Check if already processed (simple dedup by source)
                        try:
                            existing = pl.from_arrow(
                                db.documents.search().where(
                                    f'source = "{entry.link}"'
                                ).limit(1).to_arrow()
                            )
                            if existing is not None and len(existing) > 0:
                                continue  # already processed
                        except Exception:
                            pass

                        # Process in a thread to avoid blocking
                        await asyncio.to_thread(
                            run_pipeline,
                            entry.link,
                            "rss",
                            False,
                            db,
                            schema_model,
                        )

        except Exception:
            logger.exception("RSS poll loop error")

        await asyncio.sleep(RSS_POLL_INTERVAL)


# ── Lifespan ──────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application startup / shutdown lifecycle."""

    # ── Startup ───────────────────────────────────────────────────────
    logger.info("Loading dynamic schema from %s …", SCHEMAS_DIR)
    schema_model = load_schema(SCHEMAS_DIR / "active_schema.json")
    logger.info("Schema loaded: %s", list(schema_model.model_fields.keys()))

    logger.info("Initialising LanceDB at %s …", LANCEDB_DIR)
    db = Database(LANCEDB_DIR)
    db.init_documents_table(schema_model)
    db.init_rss_feeds_table()

    app.state.schema_model = schema_model
    app.state.db = db

    # Start RSS background task
    rss_task = asyncio.create_task(_rss_poll_loop(app))

    yield

    # ── Shutdown ──────────────────────────────────────────────────────
    rss_task.cancel()
    logger.info("Application shutdown complete.")


# ── App factory ───────────────────────────────────────────────────────────

app = FastAPI(
    title="docu-mind",
    description="Internal intranet document extraction pipeline",
    version="0.1.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory="src/docu_mind/static"), name="static")
app.include_router(pages_router)
app.include_router(api_router)
