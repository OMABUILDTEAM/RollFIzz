from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, File, Request, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import SessionDep, require_roles
from app.core.config import Settings
from app.core.errors import AppError, not_found
from app.core.logging import get_logger
from app.core.security import CurrentUser
from app.db.models import AuditLog, ExportAllowance, ExportEvent, ResumeScan, ResumeVersion
from app.schemas.ats import JdMatch, Readability, Sections
from app.schemas.resume import (
    ExportResponse,
    ResumeDetail,
    ResumeSummary,
    ResumeUpdate,
    ScanRequest,
    ScanResponse,
    ScratchResumeRequest,
)
from app.services import ats, pdf
from app.services.export import build_resume_pdf
from app.services.storage import Storage, StorageError

router = APIRouter(prefix="/resumes", tags=["resumes"])
logger = get_logger(__name__)

StudentUser = Annotated[CurrentUser, Depends(require_roles("student"))]


def _settings(request: Request) -> Settings:
    return request.app.state.settings


def _storage(request: Request) -> Storage:
    return request.app.state.storage


def _iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def _word_count(text: str) -> int:
    return len(text.split())


def _summary(resume: ResumeVersion) -> ResumeSummary:
    return ResumeSummary(
        id=str(resume.id),
        source_type=resume.source_type,
        created_at=_iso(resume.created_at),
        updated_at=_iso(resume.updated_at),
        has_pdf=bool(resume.pdf_storage_path),
        word_count=_word_count(resume.extracted_text),
    )


def _detail(resume: ResumeVersion) -> ResumeDetail:
    return ResumeDetail(
        **_summary(resume).model_dump(),
        extracted_text=resume.extracted_text,
        structured_json=resume.structured_json or {},
    )


async def _get_owned_resume(
    session: AsyncSession, resume_id: uuid.UUID, user: CurrentUser
) -> ResumeVersion:
    resume = await session.get(ResumeVersion, resume_id)
    # Return 404 for other students' rows so IDs cannot be enumerated.
    if resume is None or resume.student_id != user.id:
        raise not_found("Résumé not found")
    return resume


@router.post("", status_code=201, response_model=ResumeDetail)
async def upload_resume(
    request: Request,
    session: SessionDep,
    user: StudentUser,
    file: Annotated[UploadFile, File()],
) -> ResumeDetail:
    settings = _settings(request)
    storage = _storage(request)
    data = await file.read()

    try:
        pdf.validate_pdf_bytes(data, max_bytes=settings.max_upload_bytes)
        extracted = await _run_extraction(data)
    except pdf.UnreadablePdfError as exc:
        raise AppError(
            "unreadable_pdf",
            "That PDF has no selectable text. Export a text-based PDF and retry.",
            422,
            {"reason": str(exc)},
        ) from exc

    resume = ResumeVersion(
        id=uuid.uuid4(),
        student_id=user.id,
        source_type="upload",
        extracted_text=extracted,
        structured_json={},
        pdf_storage_path=None,
    )
    path = f"{user.id}/{resume.id}/original.pdf"
    try:
        await storage.write(path, data, content_type="application/pdf")
    except StorageError as exc:
        raise AppError("storage_error", "Could not store the upload.", 502) from exc

    resume.pdf_storage_path = path
    session.add(resume)
    await _ensure_allowance(session, user.id)
    await session.commit()

    return _detail(resume)


async def _run_extraction(data: bytes) -> str:
    """PDF parsing is CPU-bound; keep it off the event loop."""
    return await asyncio.to_thread(pdf.extract_text, data)


async def _ensure_allowance(session: AsyncSession, student_id: uuid.UUID) -> None:
    existing = await session.get(ExportAllowance, student_id)
    if existing is None:
        session.add(ExportAllowance(student_id=student_id, free_exports_remaining=1))
        await session.flush()


@router.post("/scratch", status_code=201, response_model=ResumeDetail)
async def create_scratch_resume(
    session: SessionDep,
    user: StudentUser,
    payload: ScratchResumeRequest,
) -> ResumeDetail:
    resume = ResumeVersion(
        id=uuid.uuid4(),
        student_id=user.id,
        source_type="scratch",
        extracted_text=payload.extracted_text,
        structured_json=payload.structured_json,
        pdf_storage_path=None,
    )
    session.add(resume)
    await _ensure_allowance(session, user.id)
    await session.commit()
    return _detail(resume)


@router.get("", response_model=list[ResumeSummary])
async def list_resumes(session: SessionDep, user: StudentUser) -> list[ResumeSummary]:
    rows = (
        await session.execute(
            select(ResumeVersion)
            .where(ResumeVersion.student_id == user.id)
            .order_by(ResumeVersion.created_at.desc())
            .limit(50)
        )
    ).scalars()
    return [_summary(row) for row in rows]


@router.get("/{resume_id}", response_model=ResumeDetail)
async def get_resume(session: SessionDep, user: StudentUser, resume_id: uuid.UUID) -> ResumeDetail:
    return _detail(await _get_owned_resume(session, resume_id, user))


@router.patch("/{resume_id}", response_model=ResumeDetail)
async def update_resume(
    session: SessionDep,
    user: StudentUser,
    resume_id: uuid.UUID,
    payload: ResumeUpdate,
) -> ResumeDetail:
    resume = await _get_owned_resume(session, resume_id, user)
    if payload.extracted_text is not None:
        resume.extracted_text = payload.extracted_text
    if payload.structured_json is not None:
        resume.structured_json = payload.structured_json
    await session.commit()
    await session.refresh(resume)
    return _detail(resume)


@router.post("/{resume_id}/scan", response_model=ScanResponse)
async def scan_resume(
    session: SessionDep,
    user: StudentUser,
    resume_id: uuid.UUID,
    payload: ScanRequest,
) -> ScanResponse:
    resume = await _get_owned_resume(session, resume_id, user)
    if not resume.extracted_text.strip():
        raise AppError("empty_resume", "Add résumé content before scanning.", 422)

    result = ats.scan(resume.extracted_text, payload.jd_text)
    scan_row = ResumeScan(
        id=uuid.uuid4(),
        resume_id=resume.id,
        jd_text=payload.jd_text,
        jd_hash=ats.hash_jd(payload.jd_text),
        readability_json=result.readability,
        sections_json=result.sections,
        jd_match_json=result.jd_match,
        estimated_score=result.estimated_score,
        engine_version=result.engine_version,
    )
    session.add(scan_row)
    await session.commit()

    return _scan_response(scan_row)


def _scan_response(row: ResumeScan) -> ScanResponse:
    return ScanResponse(
        id=str(row.id),
        resume_id=str(row.resume_id),
        engine_version=row.engine_version,
        created_at=_iso(row.created_at),
        estimated_score=row.estimated_score or 0,
        readability=Readability.model_validate(row.readability_json),
        sections=Sections.model_validate(row.sections_json),
        jd_match=JdMatch.model_validate(row.jd_match_json),
    )


@router.get("/{resume_id}/scans/latest", response_model=ScanResponse)
async def latest_scan(session: SessionDep, user: StudentUser, resume_id: uuid.UUID) -> ScanResponse:
    await _get_owned_resume(session, resume_id, user)
    row = (
        await session.execute(
            select(ResumeScan)
            .where(ResumeScan.resume_id == resume_id)
            .order_by(ResumeScan.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    if row is None:
        raise not_found("No scan found for this résumé")
    return _scan_response(row)


@router.post("/{resume_id}/export", response_model=ExportResponse)
async def export_resume(
    request: Request,
    session: SessionDep,
    user: StudentUser,
    resume_id: uuid.UUID,
) -> ExportResponse:
    settings = _settings(request)
    storage = _storage(request)
    resume = await _get_owned_resume(session, resume_id, user)

    # Lock the allowance row so two concurrent exports cannot both spend the free credit.
    allowance = (
        await session.execute(
            select(ExportAllowance).where(ExportAllowance.student_id == user.id).with_for_update()
        )
    ).scalar_one_or_none()
    if allowance is None:
        allowance = ExportAllowance(student_id=user.id, free_exports_remaining=1)
        session.add(allowance)
        await session.flush()

    already_free = allowance.first_resume_id == resume.id
    if not already_free and allowance.free_exports_remaining <= 0:
        raise AppError(
            "allowance_exhausted",
            "The free export has been used. You can still re-download a previous export.",
            409,
        )

    try:
        pdf_bytes = await asyncio.to_thread(
            build_resume_pdf, resume.extracted_text, resume.structured_json
        )
    except ValueError as exc:
        raise AppError("empty_resume", "Add résumé content before exporting.", 422) from exc

    export_id = uuid.uuid4()
    path = f"{user.id}/{resume.id}/exports/{export_id}.pdf"
    try:
        await storage.write(path, pdf_bytes, content_type="application/pdf")
    except StorageError as exc:
        # Allowance is untouched because nothing was committed.
        session.add(
            ExportEvent(
                id=export_id,
                resume_id=resume.id,
                student_id=user.id,
                status="failed",
                error_code="storage_error",
            )
        )
        await session.commit()
        raise AppError(
            "storage_error", "Export failed. Your free export was not used.", 502
        ) from exc

    charged = False
    if not already_free:
        allowance.free_exports_remaining -= 1
        allowance.first_resume_id = resume.id
        charged = True

    session.add(
        ExportEvent(
            id=export_id,
            resume_id=resume.id,
            student_id=user.id,
            status="succeeded",
            storage_path=path,
            error_code=None,
        )
    )
    await session.commit()

    download_url = await storage.signed_url(path, ttl_seconds=settings.signed_url_ttl_seconds)
    if download_url is None:
        download_url = f"/api/v1/resumes/{resume.id}/exports/{export_id}/download"

    return ExportResponse(
        export_id=str(export_id),
        resume_id=str(resume.id),
        status="succeeded",
        download_url=download_url,
        allowance_remaining=allowance.free_exports_remaining,
        charged=charged,
    )


@router.get("/{resume_id}/exports/{export_id}/download")
async def download_export(
    request: Request,
    session: SessionDep,
    user: StudentUser,
    resume_id: uuid.UUID,
    export_id: uuid.UUID,
) -> Response:
    storage = _storage(request)
    event = await session.get(ExportEvent, export_id)
    if (
        event is None
        or event.resume_id != resume_id
        or event.student_id != user.id
        or not event.storage_path
    ):
        raise not_found("Export not found")

    try:
        data = await storage.read(event.storage_path)
    except StorageError as exc:
        raise not_found("Export file is no longer available") from exc

    await _record_download(session, user.id, resume_id, export_id, event.storage_path)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="rolefizz-resume-{resume_id}.pdf"',
            "Cache-Control": "private, no-store",
        },
    )


async def _record_download(
    session: AsyncSession,
    student_id: uuid.UUID,
    resume_id: uuid.UUID,
    export_id: uuid.UUID,
    storage_path: str,
) -> None:
    """Audit a re-download. It never spends an export credit (REQ-04)."""
    session.add(
        AuditLog(
            actor_id=student_id,
            action="resume.export.downloaded",
            entity="export_events",
            entity_id=export_id,
            after={"resume_id": str(resume_id), "storage_path": storage_path},
        )
    )
    await session.commit()
