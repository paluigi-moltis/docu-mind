"""Full extraction → LLM → storage pipeline."""

from __future__ import annotations

import logging
import uuid
from datetime import date
from typing import Any

import pydantic

from docu_mind.database import Database
from docu_mind.extraction import extract_text
from docu_mind.llm_pipeline import process_document

logger = logging.getLogger(__name__)


def run_pipeline(
    source: str,
    source_type: str,
    is_file: bool,
    db: Database,
    schema_model: type[pydantic.BaseModel],
) -> str | None:
    """End-to-end pipeline: extract text → LLM processing → store in LanceDB.

    Parameters
    ----------
    source:
        File path (when ``is_file=True``) or URL (when ``is_file=False``).
    source_type:
        One of ``"upload"``, ``"link"``, ``"rss"``.
    is_file:
        Whether *source* is a local file path.
    db:
        The LanceDB database wrapper.
    schema_model:
        The dynamic Pydantic model for structured extraction.

    Returns
    -------
    str | None
        The document ID on success, or ``None`` on failure.
    """

    doc_id = str(uuid.uuid4())

    try:
        # Step 1: Extract text
        logger.info("[%s] Extracting text from %s …", doc_id[:8], source)
        text = extract_text(source, is_file=is_file)
        if not text.strip():
            logger.warning("[%s] No text extracted — skipping.", doc_id[:8])
            return None

        # Step 2: LLM structured extraction
        logger.info("[%s] Running LLM extraction …", doc_id[:8])
        structured = process_document(text, schema_model)
        if not structured:
            logger.warning("[%s] LLM returned empty data — skipping.", doc_id[:8])
            return None

        # Step 3: Store in LanceDB
        record = {
            "id": doc_id,
            "source_type": source_type,
            "source": source,
            "created_at": str(date.today()),
            **structured,
        }

        db.documents.add([record])
        logger.info("[%s] Document stored successfully.", doc_id[:8])
        return doc_id

    except Exception:
        logger.error("[%s] Pipeline failed for %s", doc_id[:8], source, exc_info=True)
        return None
