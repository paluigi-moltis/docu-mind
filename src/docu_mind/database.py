"""LanceDB database initialisation and helpers."""

from __future__ import annotations

import enum
import uuid
from datetime import date
from pathlib import Path
from typing import Any

import lancedb
import pydantic
from lancedb.pydantic import LanceModel


def build_document_lance_model(
    dynamic_schema: type[pydantic.BaseModel],
) -> type[LanceModel]:
    """Create a LanceDB ``LanceModel`` merging system columns with the
    dynamic extraction fields.  Uses ``pydantic.create_model``."""

    dynamic_annotations: dict[str, Any] = {}
    dynamic_defaults: dict[str, Any] = {}

    for name, field_info in dynamic_schema.model_fields.items():
        outer_type = field_info.annotation
        # Enums → store as string in LanceDB
        if isinstance(outer_type, type) and issubclass(outer_type, enum.Enum):
            outer_type = str  # type: ignore[assignment]
        dynamic_annotations[name] = outer_type
        dynamic_defaults[name] = None

    all_annotations: dict[str, Any] = {
        "id": str,
        "source_type": str,
        "source": str,
        "created_at": date,
        **dynamic_annotations,
    }

    all_defaults: dict[str, Any] = {
        "id": str(uuid.uuid4()),
        "source_type": ...,
        "source": ...,
        "created_at": date.today(),
        **dynamic_defaults,
    }

    model = pydantic.create_model(
        "DocumentRecord",
        __base__=LanceModel,
        __module__=__name__,
        **{
            name: (all_annotations[name], all_defaults[name])
            for name in all_annotations
        },
    )
    return model  # type: ignore[return-value]


class RssFeedRecord(LanceModel):
    """Schema for the ``rss_feeds`` LanceDB table."""

    id: str = str(uuid.uuid4())
    feed_url: str
    added_on: date = date.today()


class Database:
    """Thin wrapper around a local LanceDB instance."""

    def __init__(self, db_path: Path) -> None:
        self._db = lancedb.connect(str(db_path))
        self._documents_table: lancedb.table.Table | None = None
        self._rss_feeds_table: lancedb.table.Table | None = None

    # ── Documents table ────────────────────────────────────────────────

    def init_documents_table(
        self, dynamic_schema: type[pydantic.BaseModel]
    ) -> lancedb.table.Table:
        """Create (or open) the documents table with merged schema."""
        model = build_document_lance_model(dynamic_schema)
        table_name = "documents"
        try:
            self._documents_table = self._db.create_table(
                table_name, schema=model, mode="create"
            )
        except Exception:
            self._documents_table = self._db.open_table(table_name)
        return self._documents_table

    @property
    def documents(self) -> lancedb.table.Table:
        if self._documents_table is None:
            raise RuntimeError(
                "Documents table not initialised. Call init_documents_table first."
            )
        return self._documents_table

    # ── RSS Feeds table ────────────────────────────────────────────────

    def init_rss_feeds_table(self) -> lancedb.table.Table:
        """Create (or open) the RSS feeds table."""
        table_name = "rss_feeds"
        try:
            self._rss_feeds_table = self._db.create_table(
                table_name, schema=RssFeedRecord, mode="create"
            )
        except Exception:
            self._rss_feeds_table = self._db.open_table(table_name)
        return self._rss_feeds_table

    @property
    def rss_feeds(self) -> lancedb.table.Table:
        if self._rss_feeds_table is None:
            raise RuntimeError(
                "RSS feeds table not initialised. Call init_rss_feeds_table first."
            )
        return self._rss_feeds_table
