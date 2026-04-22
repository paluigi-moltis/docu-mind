"""Document text extraction using markitdown."""

from __future__ import annotations

from pathlib import Path

from markitdown import MarkItDown


def extract_text(source: str, is_file: bool = False) -> str:
    """Extract markdown text from a document.

    Parameters
    ----------
    source:
        A URL (for links / RSS entries) or a local file path (for uploads).
    is_file:
        When ``True``, *source* is treated as a local file path.
        When ``False``, *source* is treated as a URL.

    Returns
    -------
    str
        The extracted markdown content.
    """

    md = MarkItDown()

    if is_file:
        result = md.convert(str(Path(source).resolve()))
    else:
        result = md.convert(source)

    return result.text_content
