"""Résumé upload, scratch résumé, scan, export and allowance behaviour."""

from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import UUID, uuid4

import asyncpg
import pytest

from app.services import pdf
from tests import helpers

OTHER_STUDENT_ID = UUID("00000000-0000-0000-0000-000000000005")


@pytest.fixture(autouse=True)
async def clean_student_data(database: str) -> AsyncIterator[None]:
    """Each test starts from a fresh allowance and no résumés."""
    conn = await asyncpg.connect(helpers.raw_database_url())
    try:
        await conn.execute("DELETE FROM resume_versions WHERE student_id = $1", helpers.STUDENT_ID)
        await conn.execute(
            """
            INSERT INTO export_allowances (student_id, free_exports_remaining)
            VALUES ($1, 1)
            ON CONFLICT (student_id)
            DO UPDATE SET free_exports_remaining = 1, first_resume_id = NULL
            """,
            helpers.STUDENT_ID,
        )
        yield
    finally:
        await conn.close()


@pytest.fixture
async def other_student(database: str) -> AsyncIterator[UUID]:
    """A second student so ownership checks can be exercised for real."""
    conn = await asyncpg.connect(helpers.raw_database_url())
    try:
        await conn.execute(
            "INSERT INTO auth.users (id, email) VALUES ($1, $2) ON CONFLICT DO NOTHING",
            OTHER_STUDENT_ID,
            "other@rolefizz.local",
        )
        yield OTHER_STUDENT_ID
    finally:
        await conn.execute("DELETE FROM auth.users WHERE id = $1", OTHER_STUDENT_ID)
        await conn.close()


async def _scratch(client, text: str = helpers.RESUME_TEXT) -> dict:
    response = await client.post(
        "/api/v1/resumes/scratch",
        json={"extracted_text": text},
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_upload_requires_student_role(client) -> None:
    response = await client.post(
        "/api/v1/resumes",
        files={"file": ("resume.pdf", helpers.make_pdf(), "application/pdf")},
        headers=helpers.auth_header(helpers.INTERVIEWER_ID),
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


async def test_upload_extracts_text_from_pdf(client) -> None:
    response = await client.post(
        "/api/v1/resumes",
        files={"file": ("resume.pdf", helpers.make_pdf(), "application/pdf")},
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["source_type"] == "upload"
    assert body["has_pdf"] is True
    assert body["word_count"] > 20
    assert "FastAPI" in body["extracted_text"]


async def test_upload_rejects_non_pdf(client) -> None:
    response = await client.post(
        "/api/v1/resumes",
        files={"file": ("resume.txt", b"just plain text, not a pdf", "text/plain")},
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unreadable_pdf"


async def test_upload_rejects_pdf_without_text_layer(client) -> None:
    import io

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    page.rect(0, 0, 500, 700, fill=1)
    page.save()

    response = await client.post(
        "/api/v1/resumes",
        files={"file": ("scan.pdf", buffer.getvalue(), "application/pdf")},
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unreadable_pdf"


async def test_scratch_resume_roundtrip(client) -> None:
    created = await _scratch(client)

    listed = await client.get("/api/v1/resumes", headers=helpers.auth_header(helpers.STUDENT_ID))
    assert listed.status_code == 200
    assert created["id"] in [item["id"] for item in listed.json()]

    fetched = await client.get(
        f"/api/v1/resumes/{created['id']}",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert fetched.status_code == 200
    assert fetched.json()["extracted_text"] == helpers.RESUME_TEXT

    patched = await client.patch(
        f"/api/v1/resumes/{created['id']}",
        json={"extracted_text": helpers.RESUME_TEXT + "\n- Extra line."},
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert patched.status_code == 200
    assert patched.json()["extracted_text"].endswith("Extra line.")


async def test_scan_returns_readability_and_sections(client) -> None:
    resume = await _scratch(client)

    response = await client.post(
        f"/api/v1/resumes/{resume['id']}/scan",
        json={"jd_text": "We need a Python engineer with FastAPI and PostgreSQL experience."},
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["score_label"] == "estimate"
    assert 0 <= body["estimated_score"] <= 100
    assert body["readability"]["bullet_count"] >= 3
    assert body["sections"]["present"]["experience"] is True
    assert body["jd_match"]["provided"] is True
    assert body["jd_match"]["matched"]


async def test_scan_without_job_description(client) -> None:
    resume = await _scratch(client)

    response = await client.post(
        f"/api/v1/resumes/{resume['id']}/scan",
        json={},
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert response.status_code == 200
    assert response.json()["jd_match"]["provided"] is False
    assert response.json()["jd_match"]["score"] is None


async def test_latest_scan_returns_most_recent(client) -> None:
    resume = await _scratch(client)

    missing = await client.get(
        f"/api/v1/resumes/{resume['id']}/scans/latest",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert missing.status_code == 404

    await client.post(
        f"/api/v1/resumes/{resume['id']}/scan",
        json={"jd_text": "Python"},
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    await client.post(
        f"/api/v1/resumes/{resume['id']}/scan",
        json={"jd_text": "Python FastAPI PostgreSQL Redis"},
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    latest = await client.get(
        f"/api/v1/resumes/{resume['id']}/scans/latest",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert latest.status_code == 200
    assert latest.json()["jd_match"]["matched"]


async def test_scan_empty_resume_is_rejected(client) -> None:
    resume = await _scratch(client, text="   ")

    response = await client.post(
        f"/api/v1/resumes/{resume['id']}/scan",
        json={},
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "empty_resume"


async def test_export_spends_allowance_once_per_resume(client) -> None:
    first = await _scratch(client)
    second = await _scratch(client)

    expense = await client.post(
        f"/api/v1/resumes/{first['id']}/export",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert expense.status_code == 200, expense.text
    body = expense.json()
    assert body["status"] == "succeeded"
    assert body["charged"] is True
    assert body["allowance_remaining"] == 0

    # Re-downloading the same résumé never costs another credit.
    again = await client.post(
        f"/api/v1/resumes/{first['id']}/export",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert again.status_code == 200
    assert again.json()["charged"] is False
    assert again.json()["allowance_remaining"] == 0

    # A different résumé is blocked because the free export is gone.
    blocked = await client.post(
        f"/api/v1/resumes/{second['id']}/export",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert blocked.status_code == 409
    assert blocked.json()["error"]["code"] == "allowance_exhausted"


async def test_export_download_returns_pdf(client) -> None:
    resume = await _scratch(client)
    exported = await client.post(
        f"/api/v1/resumes/{resume['id']}/export",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    export_id = exported.json()["export_id"]

    download = await client.get(
        f"/api/v1/resumes/{resume['id']}/exports/{export_id}/download",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert download.status_code == 200
    assert download.headers["content-type"] == "application/pdf"
    assert download.content.startswith(b"%PDF-")

    # The exported PDF must stay machine-readable (that is the whole point).
    text = pdf.extract_text(download.content)
    assert "Priya Sharma" in text
    assert "FastAPI" in text

    conn = await asyncpg.connect(helpers.raw_database_url())
    try:
        audited = await conn.fetchval(
            "SELECT count(*) FROM audit_log WHERE entity_id = $1 AND action = $2",
            UUID(export_id),
            "resume.export.downloaded",
        )
        assert audited == 1
    finally:
        await conn.close()


async def test_export_download_rejects_other_students(client) -> None:
    resume = await _scratch(client)
    exported = await client.post(
        f"/api/v1/resumes/{resume['id']}/export",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    export_id = exported.json()["export_id"]

    response = await client.get(
        f"/api/v1/resumes/{resume['id']}/exports/{export_id}/download",
        headers=helpers.auth_header(helpers.INTERVIEWER_ID),
    )

    assert response.status_code == 403


async def test_export_rejects_empty_resume(client) -> None:
    resume = await _scratch(client, text="   ")

    response = await client.post(
        f"/api/v1/resumes/{resume['id']}/export",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "empty_resume"


async def test_other_students_resume_is_not_visible(client, other_student: UUID) -> None:
    foreign = await client.post(
        "/api/v1/resumes/scratch",
        json={"extracted_text": helpers.RESUME_TEXT},
        headers=helpers.auth_header(other_student),
    )
    assert foreign.status_code == 201
    foreign_id = foreign.json()["id"]

    for path in (
        f"/api/v1/resumes/{foreign_id}",
        f"/api/v1/resumes/{foreign_id}/scans/latest",
    ):
        response = await client.get(path, headers=helpers.auth_header(helpers.STUDENT_ID))
        assert response.status_code == 404

    export = await client.post(
        f"/api/v1/resumes/{foreign_id}/export",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert export.status_code == 404


async def test_unknown_resume_id_is_404(client) -> None:
    response = await client.get(
        f"/api/v1/resumes/{uuid4()}",
        headers=helpers.auth_header(helpers.STUDENT_ID),
    )
    assert response.status_code == 404


async def test_resume_routes_require_authentication(client) -> None:
    response = await client.get("/api/v1/resumes")
    assert response.status_code == 401
