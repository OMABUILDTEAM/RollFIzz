"""ATS-friendly single-column PDF export (ReportLab, pure Python)."""

from __future__ import annotations

import io
from typing import Any

from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

PDF_ENGINE_VERSION = "export-v1"

SECTION_HEADINGS = {
    "summary",
    "experience",
    "education",
    "skills",
    "projects",
    "certifications",
    "achievements",
    "contact",
}

HEADING_WORDS = {heading.upper() for heading in SECTION_HEADINGS} | SECTION_HEADINGS


def _styles() -> dict[str, ParagraphStyle]:
    return {
        "name": ParagraphStyle(
            "Name", fontName="Helvetica-Bold", fontSize=17, leading=21, alignment=TA_LEFT
        ),
        "contact": ParagraphStyle("Contact", fontName="Helvetica", fontSize=9.5, leading=13),
        "heading": ParagraphStyle(
            "Heading",
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=14,
            spaceBefore=9,
            spaceAfter=3,
        ),
        "body": ParagraphStyle("Body", fontName="Helvetica", fontSize=10, leading=13.5),
        "bullet": ParagraphStyle(
            "Bullet",
            fontName="Helvetica",
            fontSize=10,
            leading=13.5,
            leftIndent=10,
            bulletIndent=2,
        ),
    }


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def structured_lines(structured: dict[str, Any] | None) -> list[str]:
    """Flatten optional structured JSON into plain lines (source of truth is text)."""
    if not structured:
        return []
    lines: list[str] = []
    for key in ("summary", "experience", "education", "skills", "projects"):
        value = structured.get(key)
        if isinstance(value, str) and value.strip():
            lines.extend([key.upper(), value.strip()])
        elif isinstance(value, list):
            items = [str(item).strip() for item in value if str(item).strip()]
            if items:
                lines.append(key.upper())
                lines.extend(f"- {item}" for item in items)
    return lines


def build_resume_pdf(text: str, structured: dict[str, Any] | None = None) -> bytes:
    """Render plain résumé text to a single-column, text-extractable PDF."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    if not any(line.strip() for line in lines):
        # Fall back to structured JSON when a scratch résumé has no text yet.
        lines = structured_lines(structured)
    if not any(line.strip() for line in lines):
        raise ValueError("resume has no content to export")

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="Résumé",
        author="RoleFizz",
    )
    styles = _styles()
    story: list[Any] = []

    emitted_name = False
    for raw in lines:
        line = raw.strip()
        if not line:
            story.append(Spacer(1, 3))
            continue

        stripped = line.lstrip("-•*· ").strip()
        upper = stripped.upper()

        if not emitted_name:
            story.append(Paragraph(_escape(stripped), styles["name"]))
            emitted_name = True
            continue

        if upper in HEADING_WORDS and len(stripped) <= 30:
            story.append(Paragraph(_escape(upper), styles["heading"]))
            continue

        if line[:1] in {"-", "•", "*", "·"}:
            story.append(Paragraph(_escape(stripped), styles["bullet"], bulletText="•"))
            continue

        story.append(Paragraph(_escape(line), styles["body"]))

    document.build(story)
    return buffer.getvalue()
