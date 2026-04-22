"""LLM pipeline — structured data extraction with outlines."""

from __future__ import annotations

import json
import logging
from typing import Any

import outlines
import pydantic

from docu_mind.config import LLM_API_BASE_URL, LLM_API_KEY, LLM_MODEL

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a document analysis assistant. Your task is to carefully read the \
provided document text and extract structured information from it.

You MUST respond with a valid JSON object whose keys match the schema exactly. \
Follow these rules:
- Return ONLY a valid JSON object — no markdown, no explanation, no preamble.
- If a field cannot be determined from the text, use null for that field.
- For enum fields, use one of the exact allowed values.
- For the "summary" field, provide a concise 2-3 sentence summary of the document.
- For the "key_topics" field, provide a comma-separated list of main topics.
- For the "relevance_score" field (if present), provide a float between 0.0 and 1.0.
"""


def _build_json_schema(model: type[pydantic.BaseModel]) -> dict[str, Any]:
    """Return the JSON Schema for a Pydantic model."""

    schema = model.model_json_schema()
    # Remove the top-level title/description that outlines doesn't need
    schema.pop("title", None)
    schema.pop("description", None)
    # Ensure required fields are listed
    if "required" not in schema:
        properties = schema.get("properties", {})
        schema["required"] = list(properties.keys())
    return schema


def extract_structured_data(
    text: str,
    schema_model: type[pydantic.BaseModel],
) -> dict[str, Any]:
    """Send extracted document text to the LLM and receive structured data.

    Parameters
    ----------
    text:
        The markdown text extracted from the document.
    schema_model:
        The dynamic Pydantic model that defines the expected output structure.

    Returns
    -------
    dict[str, Any]
        A dictionary matching the schema fields.
    """

    model = outlines.models.openai(
        base_url=LLM_API_BASE_URL,
        api_key=LLM_API_KEY,
        model=LLM_MODEL,
    )

    generator = outlines.generate.json(model, schema=schema_model)

    json_schema = _build_json_schema(schema_model)
    user_message = (
        f"Extract the following information from this document according to "
        f"this JSON schema:\n\n{json.dumps(json_schema, indent=2)}\n\n"
        f"---\n\nDOCUMENT TEXT:\n\n{text[:15_000]}"
    )

    result = generator(SYSTEM_PROMPT, user_message)

    # Parse the result into the schema model for validation
    if isinstance(result, str):
        parsed = json.loads(result)
    else:
        parsed = result

    validated = schema_model.model_validate(parsed)
    return validated.model_dump()


def process_document(
    text: str,
    schema_model: type[pydantic.BaseModel],
) -> dict[str, Any]:
    """High-level wrapper: extract structured data with error handling.

    Returns the validated dictionary, or an empty dict on failure.
    """

    try:
        return extract_structured_data(text, schema_model)
    except Exception as exc:
        logger.error("LLM extraction failed: %s", exc, exc_info=True)
        return {}
