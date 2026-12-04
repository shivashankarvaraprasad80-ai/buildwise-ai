from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.config import get_settings
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.monitoring import (
    ConstructionStage,
    ConstructionTask,
    Expense,
    PhotoAIAnalysis,
    PhotoComparison,
    ProgressUpdate,
    UploadedPhotograph,
)
from app.models.user import User
from app.schemas.monitoring import (
    ExpenseCreate,
    ExpenseResponse,
    PhotoAnalysisResponse,
    PhotoAnalysisReviewRequest,
    PhotoCompareRequest,
    PhotoComparisonResponse,
    PhotographResponse,
    ProgressCreate,
    ProgressResponse,
    StageCreate,
    StageResponse,
    StageUpdate,
    TaskCreate,
    TaskResponse,
    TaskUpdate,
)
from app.schemas.project import ProjectResponse
from app.services.monitoring_service import compute_project_monitoring_overview
from app.services.pdf_service import build_progress_report_pdf
from app.services.storage_service import delete_photo_object, read_photo_bytes, save_photo_bytes
from app.services.vision_monitoring_service import (
    analyze_photograph_with_gemini,
    compare_photographs_with_gemini,
)

router = APIRouter(tags=["Module 5: Construction Monitoring"])

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

MIME_ALIASES = {
    "image/jpg": "image/jpeg",
    "image/pjpeg": "image/jpeg",
    "image/x-png": "image/png",
}

EXT_TO_MIME = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".jfif": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def _resolve_image_mime(content_type: str | None, filename: str | None) -> str | None:
    raw = (content_type or "").lower().strip()
    normalized = MIME_ALIASES.get(raw, raw)
    if normalized in ALLOWED_IMAGE_TYPES:
        return normalized
    if not normalized or normalized == "application/octet-stream":
        ext = Path(filename or "").suffix.lower()
        return EXT_TO_MIME.get(ext)
    return None


def _serialize_photo(
    photo: UploadedPhotograph,
    latest_analysis: PhotoAIAnalysis | None = None,
) -> PhotographResponse:
    item = PhotographResponse.model_validate(photo)
    item.file_url = f"/api/v1/photos/{photo.id}/file"
    if latest_analysis is not None:
        item.latest_analysis = PhotoAnalysisResponse.model_validate(latest_analysis)
    return item


@router.get("/projects/{project_id}/monitoring")
def get_monitoring_overview(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    project = get_owned_project(project_id, db, current_user)
    overview = compute_project_monitoring_overview(db, project)
    latest_by_photo = overview.get("latest_analysis_by_photo", {})
    photos = [_serialize_photo(photo, latest_by_photo.get(photo.id)) for photo in overview["photographs"]]

    return {
        "project": ProjectResponse.model_validate(project),
        "overall_completion_pct": overview["overall_completion_pct"],
        "total_expenses": overview["total_expenses"],
        "budget_utilization_pct": overview["budget_utilization_pct"],
        "completed_tasks_count": overview["completed_tasks_count"],
        "pending_tasks_count": overview["pending_tasks_count"],
        "stages": [StageResponse.model_validate(s) for s in overview["stages"]],
        "tasks": [TaskResponse.model_validate(t) for t in overview["tasks"]],
        "expenses": [ExpenseResponse.model_validate(e) for e in overview["expenses"]],
        "progress_updates": [ProgressResponse.model_validate(u) for u in overview["progress_updates"]],
        "photographs": photos,
        "photo_analyses": [
            PhotoAnalysisResponse.model_validate(a) for a in overview.get("photo_analyses", [])
        ],
        "photo_comparisons": [
            PhotoComparisonResponse.model_validate(c) for c in overview.get("photo_comparisons", [])
        ],
        "photo_analytics": overview.get("photo_analytics", {}),
    }


@router.post("/projects/{project_id}/stages", response_model=StageResponse, status_code=status.HTTP_201_CREATED)
def create_stage(
    project_id: uuid.UUID,
    payload: StageCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConstructionStage:
    get_owned_project(project_id, db, current_user)
    stage = ConstructionStage(project_id=project_id, **payload.model_dump())
    db.add(stage)
    db.commit()
    db.refresh(stage)
    return stage


@router.patch("/stages/{stage_id}", response_model=StageResponse)
def update_stage(
    stage_id: uuid.UUID,
    payload: StageUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConstructionStage:
    stage = db.get(ConstructionStage, stage_id)
    if not stage:
        raise AppException(status_code=404, detail="Stage not found.", code="stage_not_found")
    get_owned_project(stage.project_id, db, current_user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(stage, field, value)
    db.commit()
    db.refresh(stage)
    return stage


@router.post("/projects/{project_id}/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(
    project_id: uuid.UUID,
    payload: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConstructionTask:
    get_owned_project(project_id, db, current_user)
    stage = db.get(ConstructionStage, payload.stage_id)
    if not stage or stage.project_id != project_id:
        raise AppException(status_code=404, detail="Target stage not found in project.", code="stage_not_found")
    task = ConstructionTask(project_id=project_id, **payload.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


@router.patch("/tasks/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: uuid.UUID,
    payload: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ConstructionTask:
    task = db.get(ConstructionTask, task_id)
    if not task:
        raise AppException(status_code=404, detail="Task not found.", code="task_not_found")
    get_owned_project(task.project_id, db, current_user)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(task, field, value)
    if updates.get("status") == "completed":
        task.completed_at = datetime.now(timezone.utc)
    elif "status" in updates:
        task.completed_at = None
    db.commit()
    db.refresh(task)
    return task


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(
    task_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    task = db.get(ConstructionTask, task_id)
    if not task:
        raise AppException(status_code=404, detail="Task not found.", code="task_not_found")
    get_owned_project(task.project_id, db, current_user)
    db.delete(task)
    db.commit()


@router.post("/projects/{project_id}/expenses", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def create_expense(
    project_id: uuid.UUID,
    payload: ExpenseCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Expense:
    get_owned_project(project_id, db, current_user)
    if payload.stage_id:
        stage = db.get(ConstructionStage, payload.stage_id)
        if not stage or stage.project_id != project_id:
            raise AppException(status_code=404, detail="Stage not found in project.", code="stage_not_found")
    expense = Expense(project_id=project_id, user_id=current_user.id, **payload.model_dump())
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    expense = db.get(Expense, expense_id)
    if not expense or expense.user_id != current_user.id:
        raise AppException(status_code=404, detail="Expense record not found.", code="expense_not_found")
    db.delete(expense)
    db.commit()


@router.post("/projects/{project_id}/progress", response_model=ProgressResponse, status_code=status.HTTP_201_CREATED)
def log_progress(
    project_id: uuid.UUID,
    payload: ProgressCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProgressUpdate:
    get_owned_project(project_id, db, current_user)
    if payload.stage_id:
        stage = db.get(ConstructionStage, payload.stage_id)
        if not stage or stage.project_id != project_id:
            raise AppException(status_code=404, detail="Stage not found in project.", code="stage_not_found")
        stage.completion_pct = payload.completion_pct
        stage.status = (
            "completed" if payload.completion_pct >= 100 else "in_progress" if payload.completion_pct > 0 else "not_started"
        )

    update = ProgressUpdate(project_id=project_id, user_id=current_user.id, **payload.model_dump())
    db.add(update)
    db.commit()
    db.refresh(update)
    return update


def _parse_stage_id(db: Session, project_id: uuid.UUID, stage_id: str | None) -> uuid.UUID | None:
    if not stage_id or not stage_id.strip():
        return None
    try:
        parsed_stage_id = uuid.UUID(stage_id.strip())
    except ValueError:
        raise AppException(status_code=400, detail="Invalid stage_id format.", code="invalid_stage_id")
    stage = db.get(ConstructionStage, parsed_stage_id)
    if not stage or stage.project_id != project_id:
        raise AppException(
            status_code=404,
            detail="Target construction stage not found in this project.",
            code="stage_not_found",
        )
    return parsed_stage_id


def _parse_optional_date(raw_date: str | None) -> date | None:
    if not raw_date or not raw_date.strip():
        return None
    try:
        return date.fromisoformat(raw_date.strip())
    except ValueError as exc:
        raise AppException(
            status_code=400,
            detail="Invalid inspection date format. Use YYYY-MM-DD.",
            code="invalid_date",
        ) from exc


async def _persist_uploaded_photo(
    *,
    db: Session,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
    file: UploadFile,
    caption: str,
    location_note: str,
    stage_id: uuid.UUID | None,
    taken_at: date | None,
) -> UploadedPhotograph:
    resolved_mime = _resolve_image_mime(file.content_type, file.filename)
    if not resolved_mime:
        raise AppException(
            status_code=400,
            detail="Only JPEG, PNG, or WEBP site photographs are supported.",
            code="unsupported_image_type",
        )

    settings = get_settings()
    content = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(content) > max_bytes or len(content) == 0:
        raise AppException(
            status_code=400,
            detail=f"Image must be non-empty and under {settings.MAX_UPLOAD_SIZE_MB} MB.",
            code="invalid_file_size",
        )

    ext = ALLOWED_IMAGE_TYPES[resolved_mime]
    stored_ref = save_photo_bytes(
        project_id=project_id,
        ext=ext,
        content=content,
        mime_type=resolved_mime,
    )

    photo = UploadedPhotograph(
        project_id=project_id,
        stage_id=stage_id,
        user_id=user_id,
        storage_path=stored_ref,
        original_filename=Path(file.filename or stored_ref).name[:255],
        mime_type=resolved_mime,
        file_size_bytes=len(content),
        caption=caption.strip()[:255],
        location_note=location_note.strip()[:160],
        taken_at=taken_at,
    )
    db.add(photo)
    return photo


@router.get("/projects/{project_id}/photos", response_model=list[PhotographResponse])
def list_photographs(
    project_id: uuid.UUID,
    stage_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    analysis_status: Literal["awaiting", "analysed", "approved", "rejected"] | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PhotographResponse]:
    project = get_owned_project(project_id, db, current_user)
    overview = compute_project_monitoring_overview(db, project)
    latest_by_photo = overview.get("latest_analysis_by_photo", {})

    results: list[PhotographResponse] = []
    for photo in overview["photographs"]:
        if stage_id and photo.stage_id != stage_id:
            continue
        effective_date = photo.taken_at or photo.created_at.date()
        if date_from and effective_date < date_from:
            continue
        if date_to and effective_date > date_to:
            continue

        latest = latest_by_photo.get(photo.id)
        if analysis_status == "awaiting" and latest is not None:
            continue
        if analysis_status == "analysed" and latest is None:
            continue
        if analysis_status in ("approved", "rejected") and (latest is None or latest.approval_status != analysis_status):
            continue

        results.append(_serialize_photo(photo, latest))
    return results


@router.post("/projects/{project_id}/photos", response_model=PhotographResponse, status_code=status.HTTP_201_CREATED)
async def upload_photograph(
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    caption: str = Form(default=""),
    location_note: str = Form(default=""),
    stage_id: str | None = Form(default=None),
    taken_at: str | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PhotographResponse:
    get_owned_project(project_id, db, current_user)
    parsed_stage_id = _parse_stage_id(db, project_id, stage_id)
    parsed_date = _parse_optional_date(taken_at)

    photo = await _persist_uploaded_photo(
        db=db,
        project_id=project_id,
        user_id=current_user.id,
        file=file,
        caption=caption,
        location_note=location_note,
        stage_id=parsed_stage_id,
        taken_at=parsed_date,
    )
    db.commit()
    db.refresh(photo)
    return _serialize_photo(photo)


@router.post("/projects/{project_id}/photos/batch", response_model=list[PhotographResponse], status_code=status.HTTP_201_CREATED)
async def upload_photographs_batch(
    project_id: uuid.UUID,
    files: list[UploadFile] = File(...),
    caption: str = Form(default=""),
    location_note: str = Form(default=""),
    stage_id: str | None = Form(default=None),
    taken_at: str | None = Form(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PhotographResponse]:
    if not files:
        raise AppException(status_code=400, detail="Select at least one site photograph.", code="no_files")
    if len(files) > 10:
        raise AppException(status_code=400, detail="Maximum 10 photographs per batch upload.", code="too_many_files")

    get_owned_project(project_id, db, current_user)
    parsed_stage_id = _parse_stage_id(db, project_id, stage_id)
    parsed_date = _parse_optional_date(taken_at)

    saved_photos: list[UploadedPhotograph] = []
    written_refs: list[str] = []
    try:
        for upload_file in files:
            photo = await _persist_uploaded_photo(
                db=db,
                project_id=project_id,
                user_id=current_user.id,
                file=upload_file,
                caption=caption,
                location_note=location_note,
                stage_id=parsed_stage_id,
                taken_at=parsed_date,
            )
            written_refs.append(photo.storage_path)
            saved_photos.append(photo)
        db.commit()
        for p in saved_photos:
            db.refresh(p)
    except Exception:
        db.rollback()
        for ref in written_refs:
            delete_photo_object(ref)
        raise

    return [_serialize_photo(p) for p in saved_photos]


@router.get("/photos/{photo_id}/file")
def get_photograph_file(
    photo_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    photo = db.get(UploadedPhotograph, photo_id)
    if not photo or photo.user_id != current_user.id:
        raise AppException(status_code=404, detail="Photograph not found.", code="photo_not_found")

    content = read_photo_bytes(photo.storage_path)
    if content is None:
        raise AppException(status_code=404, detail="Stored image file missing.", code="file_missing")
    safe_name = photo.original_filename.replace('"', "")
    return Response(
        content=content,
        media_type=photo.mime_type,
        headers={
            "Content-Disposition": f'inline; filename="{safe_name}"',
            "Cache-Control": "private, max-age=3600",
        },
    )


@router.delete("/photos/{photo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_photograph(
    photo_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    photo = db.get(UploadedPhotograph, photo_id)
    if not photo or photo.user_id != current_user.id:
        raise AppException(status_code=404, detail="Photograph not found.", code="photo_not_found")

    delete_photo_object(photo.storage_path)
    db.delete(photo)
    db.commit()


@router.post("/photos/{photo_id}/analyse", response_model=PhotoAnalysisResponse, status_code=status.HTTP_201_CREATED)
async def analyse_photograph(
    photo_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PhotoAIAnalysis:
    photo = db.get(UploadedPhotograph, photo_id)
    if not photo or photo.user_id != current_user.id:
        raise AppException(status_code=404, detail="Photograph not found.", code="photo_not_found")

    project = get_owned_project(photo.project_id, db, current_user)
    stages = list(
        db.scalars(
            select(ConstructionStage)
            .where(ConstructionStage.project_id == project.id)
            .order_by(ConstructionStage.order_index.asc())
        ).all()
    )

    result = await analyze_photograph_with_gemini(project=project, photo=photo, stages=stages)
    analysis = PhotoAIAnalysis(
        project_id=project.id,
        photograph_id=photo.id,
        user_id=current_user.id,
        **result,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


@router.get("/photos/{photo_id}/analyses", response_model=list[PhotoAnalysisResponse])
def get_photo_analyses(
    photo_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PhotoAIAnalysis]:
    photo = db.get(UploadedPhotograph, photo_id)
    if not photo or photo.user_id != current_user.id:
        raise AppException(status_code=404, detail="Photograph not found.", code="photo_not_found")
    return list(
        db.scalars(
            select(PhotoAIAnalysis)
            .where(PhotoAIAnalysis.photograph_id == photo.id)
            .order_by(PhotoAIAnalysis.analyzed_at.desc())
        ).all()
    )


@router.get("/projects/{project_id}/photo-analyses", response_model=list[PhotoAnalysisResponse])
def get_project_photo_analyses(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PhotoAIAnalysis]:
    get_owned_project(project_id, db, current_user)
    return list(
        db.scalars(
            select(PhotoAIAnalysis)
            .where(PhotoAIAnalysis.project_id == project_id)
            .order_by(PhotoAIAnalysis.analyzed_at.desc())
        ).all()
    )


@router.post("/photo-analyses/{analysis_id}/review", response_model=PhotoAnalysisResponse)
def review_photo_analysis(
    analysis_id: uuid.UUID,
    payload: PhotoAnalysisReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PhotoAIAnalysis:
    analysis = db.get(PhotoAIAnalysis, analysis_id)
    if not analysis or analysis.user_id != current_user.id:
        raise AppException(status_code=404, detail="Photo AI analysis not found.", code="analysis_not_found")

    get_owned_project(analysis.project_id, db, current_user)
    target_stage: ConstructionStage | None = None
    if payload.approved_stage_id:
        target_stage = db.get(ConstructionStage, payload.approved_stage_id)
        if not target_stage or target_stage.project_id != analysis.project_id:
            raise AppException(status_code=404, detail="Target stage not found in project.", code="stage_not_found")
    elif analysis.suggested_stage_id:
        target_stage = db.get(ConstructionStage, analysis.suggested_stage_id)

    now = datetime.now(timezone.utc)
    analysis.approval_status = payload.decision
    analysis.approved_stage_id = target_stage.id if (payload.decision == "approved" and target_stage) else None
    analysis.approved_completion_pct = payload.approved_completion_pct if payload.decision == "approved" else None
    analysis.engineer_notes = payload.engineer_notes.strip()
    analysis.approved_by_user_id = current_user.id
    analysis.reviewed_at = now

    # Official stage completion is ONLY updated when the engineer explicitly approves AND supplies a %
    if payload.decision == "approved" and target_stage and payload.approved_completion_pct is not None:
        pct = payload.approved_completion_pct
        target_stage.completion_pct = pct
        target_stage.status = "completed" if pct >= 100 else "in_progress" if pct > 0 else "not_started"
        note_text = payload.engineer_notes.strip() or f"Engineer-approved photo inspection update for {target_stage.name}."
        db.add(
            ProgressUpdate(
                project_id=analysis.project_id,
                stage_id=target_stage.id,
                user_id=current_user.id,
                completion_pct=pct,
                summary=f"[Engineer Approved] {note_text}",
                blockers="",
            )
        )

    db.commit()
    db.refresh(analysis)
    return analysis


@router.post("/projects/{project_id}/photos/compare", response_model=PhotoComparisonResponse, status_code=status.HTTP_201_CREATED)
async def compare_project_photographs(
    project_id: uuid.UUID,
    payload: PhotoCompareRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PhotoComparison:
    project = get_owned_project(project_id, db, current_user)
    if payload.earlier_photo_id == payload.recent_photo_id:
        raise AppException(
            status_code=400,
            detail="Select two different photographs to compare.",
            code="same_photo_comparison",
        )

    earlier_photo = db.get(UploadedPhotograph, payload.earlier_photo_id)
    recent_photo = db.get(UploadedPhotograph, payload.recent_photo_id)
    if (
        not earlier_photo
        or not recent_photo
        or earlier_photo.project_id != project_id
        or recent_photo.project_id != project_id
        or earlier_photo.user_id != current_user.id
        or recent_photo.user_id != current_user.id
    ):
        raise AppException(
            status_code=404,
            detail="Both selected photographs must belong to this project.",
            code="photo_not_found",
        )

    stages = list(
        db.scalars(
            select(ConstructionStage)
            .where(ConstructionStage.project_id == project.id)
            .order_by(ConstructionStage.order_index.asc())
        ).all()
    )
    cmp_result = await compare_photographs_with_gemini(
        project=project,
        earlier_photo=earlier_photo,
        recent_photo=recent_photo,
        stages=stages,
    )
    comparison = PhotoComparison(
        project_id=project.id,
        user_id=current_user.id,
        earlier_photo_id=earlier_photo.id,
        recent_photo_id=recent_photo.id,
        **cmp_result,
    )
    db.add(comparison)
    db.commit()
    db.refresh(comparison)
    return comparison


@router.get("/projects/{project_id}/photo-comparisons", response_model=list[PhotoComparisonResponse])
def list_project_photo_comparisons(
    project_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PhotoComparison]:
    get_owned_project(project_id, db, current_user)
    return list(
        db.scalars(
            select(PhotoComparison)
            .where(PhotoComparison.project_id == project_id)
            .order_by(PhotoComparison.compared_at.desc())
        ).all()
    )


@router.get("/projects/{project_id}/report/pdf")
def download_progress_report_pdf(
    project_id: uuid.UUID,
    date_from: date | None = None,
    date_to: date | None = None,
    photo_ids: list[uuid.UUID] | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    project = get_owned_project(project_id, db, current_user)
    overview = compute_project_monitoring_overview(db, project)
    pdf_bytes = build_progress_report_pdf(
        overview,
        date_from=date_from,
        date_to=date_to,
        selected_photo_ids=set(photo_ids) if photo_ids else None,
        upload_dir=get_settings().upload_path,
    )
    filename = f"{project.name.replace(' ', '_')}_progress_report.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
