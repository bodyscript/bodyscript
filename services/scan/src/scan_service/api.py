import json
import logging
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import func, select
from starlette.concurrency import run_in_threadpool

from bodyscript_contracts import ScanInput, ScanStatus, TaskQueue
from bodyscript_core.validation import clean_answers, clean_inbody, complete_manual, validate
from bodyscript_kit import ErrorOut
from bodyscript_kit.auth import CurrentUser, User, require_role
from bodyscript_kit.db import Session, utcnow
from bodyscript_kit.limits import limit

from . import deletion
from .config import ALLOWED_TYPES, ScanSettings
from .models import Scan
from .schemas import (
    MANUAL,
    AdminScanPage,
    ConfirmIn,
    ManualScanIn,
    ScanOut,
    ScanStats,
    ScanSummary,
    admin_view,
    summary,
)
from .workflow import ScanWorkflow

log = logging.getLogger(__name__)
router = APIRouter(prefix="/v1/scans", tags=["scans"])
admin = APIRouter(prefix="/v1/admin/scans", tags=["admin"])


WORKING = (
    ScanStatus.UPLOADED,
    ScanStatus.PREPROCESSING,
    ScanStatus.EXTRACTING,
    ScanStatus.CALCULATING,
    ScanStatus.PLANNING,
)
BUSY = "Many people are using BodyScript right now. Please try again in a few minutes."


async def check_capacity(request: Request, session, user: User) -> None:
    """Refuse an upload before any work is done for it: this account's share is used up, or everything is busy."""
    settings: ScanSettings = request.app.state.settings
    since = utcnow() - timedelta(hours=1)  # an old scan that got stuck must not count for ever
    working = await session.scalar(
        select(func.count()).select_from(Scan).where(Scan.status.in_(WORKING), Scan.updated_at >= since)
    )
    if working >= settings.max_scans_in_progress:
        log.warning("upload refused: %d scans in progress", working)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, BUSY, {"Retry-After": "120"})
    await limit(
        request,
        "uploads-10m",
        user.id,
        settings.uploads_per_10_minutes,
        600,
        "You've added several scans in a short time. Please wait a few minutes and try again.",
    )
    await limit(
        request,
        "uploads-day",
        user.id,
        settings.uploads_per_day,
        86_400,
        f"You can add {settings.uploads_per_day} scans a day. Please try again tomorrow.",
    )


def checked_answers(raw: Any) -> dict[str, Any]:
    clean, errors = clean_answers(raw if isinstance(raw, dict) else {})
    if errors:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, " ".join(errors))
    return clean


async def start_scan(request: Request, scan: Scan, *, ai_plan: bool, values: dict[str, Any] | None = None) -> None:
    temporal = await request.app.state.get_temporal()
    await temporal.start_workflow(
        ScanWorkflow.run,
        ScanInput(
            scan_id=scan.id,
            user_id=scan.user_id,
            object_key=scan.object_key,
            answers=scan.answers,
            always_confirm=request.app.state.settings.always_confirm,
            ai_plan=ai_plan,
            values=values,
        ),
        id=scan.workflow_id,
        task_queue=TaskQueue.SCAN,
    )


async def load_scan(session, scan_id: uuid.UUID, user: User) -> Scan:
    scan = await session.get(Scan, scan_id)
    if scan is None or (scan.user_id != user.id and not user.has_role("admin")):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scan not found.")
    return scan


@router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ScanOut,
    responses={
        413: {"model": ErrorOut, "description": "The file is too large"},
        415: {"model": ErrorOut, "description": "Not a PDF or a photo"},
        503: {"model": ErrorOut, "description": "Too many scans in progress; Retry-After says when to try again"},
    },
)
async def upload_scan(
    request: Request,
    session: Session,
    user: CurrentUser,
    file: Annotated[UploadFile, File(description="InBody 270 sheet: PDF, JPG, PNG or HEIC")],
    answers: Annotated[str, Form(description="Questionnaire answers as JSON")],
    # app versions before 1.0.0 (4) don't send it
    ai_plan: Annotated[bool, Form(description="False when the user did not allow AI plans: targets only")] = True,
) -> Scan:
    settings: ScanSettings = request.app.state.settings
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_TYPES:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Please upload a PDF or a photo (JPG, PNG or HEIC)."
        )
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"Files up to {settings.max_upload_mb} MB.")
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "The file is empty.")

    try:
        raw_answers: Any = json.loads(answers)
    except json.JSONDecodeError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "answers must be JSON.") from None
    clean = checked_answers(raw_answers)

    await check_capacity(request, session, user)

    scan_id = uuid.uuid4()
    key = f"uploads/{user.id}/{scan_id}/original{suffix}"
    await run_in_threadpool(request.app.state.store.put, key, data, ALLOWED_TYPES[suffix])

    scan = Scan(
        id=scan_id,
        user_id=user.id,
        status=ScanStatus.UPLOADED,
        filename=(file.filename or "sheet")[:255],
        content_type=ALLOWED_TYPES[suffix],
        object_key=key,
        answers=clean,
        flags=[],
    )
    session.add(scan)
    await session.commit()

    await start_scan(request, scan, ai_plan=ai_plan)
    log.info("scan %s uploaded (%s, %d bytes)", scan_id, suffix, len(data))
    return scan


@router.post(
    "/manual",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ScanOut,
    responses={
        503: {"model": ErrorOut, "description": "Too many scans in progress; Retry-After says when to try again"},
    },
)
async def enter_values(body: ManualScanIn, request: Request, session: Session, user: CurrentUser) -> Scan:
    """Start from values typed in by hand instead of a sheet."""
    answers = checked_answers(body.answers)
    values, flags = complete_manual(body.values)
    if flags:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            {"message": "Some values are missing or don't fit together. Please check them.", "flags": flags},
        )
    await check_capacity(request, session, user)

    scan_id = uuid.uuid4()
    scan = Scan(
        id=scan_id,
        user_id=user.id,
        status=ScanStatus.CALCULATING,
        filename=MANUAL,
        content_type=MANUAL,
        object_key=f"uploads/{user.id}/{scan_id}/{MANUAL}",  # nothing is stored there
        source=MANUAL,
        answers=answers,
        values=values,
        flags=[],
    )
    session.add(scan)
    await session.commit()
    await start_scan(request, scan, ai_plan=body.ai_plan, values=values)
    log.info("scan %s entered by hand", scan_id)
    return scan


@router.get("", response_model=list[ScanSummary])
async def my_scans(
    session: Session, user: CurrentUser, limit: Annotated[int, Query(ge=1, le=200)] = 50
) -> list[ScanSummary]:
    rows = await session.scalars(
        select(Scan).where(Scan.user_id == user.id).order_by(Scan.created_at.desc()).limit(limit)
    )
    return [summary(scan) for scan in rows]


@router.get("/{scan_id}", response_model=ScanOut)
async def get_scan(scan_id: uuid.UUID, session: Session, user: CurrentUser) -> Scan:
    return await load_scan(session, scan_id, user)


@router.post(
    "/{scan_id}/confirm",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=ScanOut,
    responses={
        409: {"model": ErrorOut, "description": "The scan is not waiting for confirmation"},
    },
)
async def confirm_values(
    scan_id: uuid.UUID, body: ConfirmIn, request: Request, session: Session, user: CurrentUser
) -> Scan:
    scan = await load_scan(session, scan_id, user)
    if scan.status != ScanStatus.NEEDS_CONFIRMATION:
        raise HTTPException(status.HTTP_409_CONFLICT, "This scan is not waiting for confirmation.")

    # keep what was read (e.g. segmental values) and apply the user's corrections on top
    values = clean_inbody({**(scan.values or {}), **body.values})
    flags = validate(values)
    if flags:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            {"message": "Some values still don't add up. Please check them against your sheet.", "flags": flags},
        )

    temporal = await request.app.state.get_temporal()
    await temporal.get_workflow_handle(scan.workflow_id).signal(ScanWorkflow.confirm_values, values)
    scan.values, scan.flags, scan.status = values, [], ScanStatus.CALCULATING
    await session.commit()
    return scan


@router.delete("/{scan_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scan(scan_id: uuid.UUID, request: Request, session: Session, user: CurrentUser) -> None:
    """Delete a scan, its file and its results for good (privacy by design, D31)."""
    scan = await load_scan(session, scan_id, user)
    state = request.app.state
    await deletion.delete_scan(session, scan, state.store, state.publisher, state.get_temporal)


@admin.get("/stats", response_model=ScanStats, dependencies=[require_role("admin")])
async def scan_stats(session: Session) -> ScanStats:
    counts = dict((await session.execute(select(Scan.status, func.count()).group_by(Scan.status))).all())
    now = utcnow()
    recent = await session.scalar(select(func.count()).where(Scan.created_at >= now - timedelta(days=7)))
    first_day = (now - timedelta(days=29)).date()
    daily = {(first_day + timedelta(days=n)).isoformat(): 0 for n in range(30)}
    since = datetime.combine(first_day, datetime.min.time(), tzinfo=now.tzinfo)
    for created in await session.scalars(select(Scan.created_at).where(Scan.created_at >= since)):
        day = created.date().isoformat()
        if day in daily:
            daily[day] += 1
    return ScanStats(total=sum(counts.values()), by_status=counts, last_7_days=recent or 0, daily=daily)


@admin.get("", response_model=AdminScanPage, dependencies=[require_role("admin")])
async def all_scans(
    session: Session,
    status_filter: Annotated[ScanStatus | None, Query(alias="status")] = None,
    user_id: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> AdminScanPage:
    conditions = []
    if status_filter is not None:
        conditions.append(Scan.status == status_filter)
    if user_id:
        conditions.append(Scan.user_id == user_id)
    total = await session.scalar(select(func.count()).select_from(Scan).where(*conditions)) or 0
    query = select(Scan).where(*conditions).order_by(Scan.created_at.desc()).offset(offset).limit(limit)
    return AdminScanPage(total=total, items=[admin_view(scan) for scan in await session.scalars(query)])
