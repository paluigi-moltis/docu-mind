"""Dynamic Pydantic schema loader.

Reads a JSON file at startup and builds a flat ``pydantic.BaseModel``
using ``pydantic.create_model``.  The JSON keys become field names; the
values encode the Python type.

Supported type hints in JSON:
    "string"          → str
    "int"             → int
    "float"           → float
    "bool"            → bool
    "enum:A,B,C"      → enum of the comma-separated literals
"""

from __future__ import annotations

import enum
import json
from pathlib import Path
from typing import Any

import pydantic


def _parse_field_type(value: str) -> type:
    """Convert a JSON type-hint string into a Python type."""

    if value.startswith("enum:"):
        literals = [lit.strip() for lit in value[5:].split(",") if lit.strip()]
        if not literals:
            raise ValueError("enum type hint must contain at least one value")
        return enum.Enum(  # type: ignore[return-value]
            "DynamicEnum", {lit.upper(): lit for lit in literals}
        )

    type_map: dict[str, type] = {
        "string": str,
        "str": str,
        "int": int,
        "float": float,
        "bool": bool,
    }

    resolved = type_map.get(value.lower())
    if resolved is None:
        raise ValueError(
            f"Unsupported type hint '{value}'. "
            f"Supported: {', '.join(type_map)}, enum:A,B,C"
        )
    return resolved


def load_schema(path: Path) -> type[pydantic.BaseModel]:
    """Load a JSON schema file and return a dynamically created Pydantic model.

    Parameters
    ----------
    path:
        Path to a JSON file whose top-level keys are field names and values
        are type-hint strings.

    Returns
    -------
    type[pydantic.BaseModel]
        A Pydantic model class with the described fields.
    """

    with open(path, encoding="utf-8") as fh:
        raw: dict[str, str] = json.load(fh)

    if not raw:
        raise ValueError(f"Schema file {path} is empty — no fields defined.")

    fields: dict[str, Any] = {}
    for name, type_hint in raw.items():
        python_type = _parse_field_type(type_hint)
        fields[name] = (python_type, ...)

    model_name = "DynamicDocumentSchema"
    return pydantic.create_model(model_name, **fields)  # type: ignore[call-overload]
