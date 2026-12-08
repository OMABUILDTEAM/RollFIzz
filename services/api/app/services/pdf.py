"""PDF validation and text extraction.

Pure-Python (`pypdf` first, `pdfplumber` as a fallback) so it works on Render
without system libraries. OCR is deliberately out of scope for Release 1: an
image-only PDF must fail with `unreadable_pdf` rather than silently producing
an empty résumé.
"""

from __future__ import annotations

import io

from app.core.logging import get_logger

logger = get_logger(__name__)

PDF_MAGIC = b"%PDF-"
MIN_EXTRACTED_CHARS = 40

ENGINE_VERSION = "extract-v1"


class UnreadablePdfError(Exception):
    """The file is not a usable text-based PDF."""


def validate_pdf_bytes(data: bytes, *, max_bytes: int) -> None:
    if not data:
        raise UnreadablePdfError("empty upload")
    if len(data) > max_bytes:
        raise UnreadablePdfError(f"file exceeds {max_bytes // (1024 * 1024)} MB limit")
    if not data.startswith(PDF_MAGIC):
        raise UnreadablePdfError("not a PDF file")


def _extract_with_pypdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception as exc:  # noqa: BLE001 - encrypted PDFs are unsupported
            raise UnreadablePdfError("encrypted PDF") from exc

    chunks: list[str] = []
    for page in reader.pages:
        chunks.append(page.extract_text() or "")
    return "\n".join(chunks)


def _extract_with_pdfplumber(data: bytes) -> str:
    import pdfplumber

    chunks: list[str] = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            chunks.append(page.extract_text() or "")
    return "\n".join(chunks)


def extract_text(data: bytes) -> str:
    """Return normalized text, or raise `UnreadablePdfError`."""
    text = ""
    for name, extractor in (
        ("pypdf", _extract_with_pypdf),
        ("pdfplumber", _extract_with_pdfplumber),
    ):
        try:
            text = extractor(data)
        except UnreadablePdfError:
            raise
        except Exception as exc:  # noqa: BLE001 - malformed PDFs vary by library
            logger.warning("pdf_extract_failed", engine=name, error=str(exc))
            text = ""
        if len(text.strip()) >= MIN_EXTRACTED_CHARS:
            break

    cleaned = _normalize(text)
    if len(cleaned) < MIN_EXTRACTED_CHARS:
        # Either the PDF is corrupt or it is a scan/image with no text layer.
        raise UnreadablePdfError("no extractable text (image-only or corrupt PDF)")
    return cleaned


def _normalize(text: str) -> str:
    lines = [line.strip() for line in text.replace("\r\n", "\n").split("\n")]
    collapsed: list[str] = []
    blank_run = 0
    for line in lines:
        if not line:
            blank_run += 1
            if blank_run > 1:
                continue
        else:
            blank_run = 0
        collapsed.append(line)
    return "\n".join(collapsed).strip()
