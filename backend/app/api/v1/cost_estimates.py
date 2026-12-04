import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.exceptions import AppException
from app.data.baseline_presets import BASELINE_REGIONAL_PRESETS
from app.db.session import get_db
from app.models.cost_estimate import CostEstimate
from app.models.user import User
from app.schemas.cost_estimate import CostEstimateCalculateRequest, CostEstimateResponse
from app.services.cost_engine import calculate_cost_estimate
from app.services.pdf_service import build_cost_estimate_pdf

router = APIRouter(prefix="/cost-estimates", tags=["Module 2: Cost Estimator"])


@router.get("/presets")
def get_regional_presets(_: User = Depends(get_current_user)) -> list[dict]:
    return BASELINE_REGIONAL_PRESETS


@router.post("/calculate", response_model=CostEstimateResponse)
def calculate_estimate(
    payload: CostEstimateCalculateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CostEstimateResponse:
    if payload.project_id:
        get_owned_project(payload.project_id, db, current_user)

    result = calculate_cost_estimate(payload)
    if not payload.save:
        return CostEstimateResponse(**result, project_id=payload.project_id)

    estimate = CostEstimate(
        user_id=current_user.id,
        project_id=payload.project_id,
        **result,
    )
    db.add(estimate)
    db.commit()
    db.refresh(estimate)
    return CostEstimateResponse.model_validate(estimate)


@router.get("", response_model=list[CostEstimateResponse])
def list_estimates(
    project_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CostEstimate]:
    if project_id:
        get_owned_project(project_id, db, current_user)
    stmt = select(CostEstimate).where(CostEstimate.user_id == current_user.id)
    if project_id:
        stmt = stmt.where(CostEstimate.project_id == project_id)
    return list(db.scalars(stmt.order_by(CostEstimate.created_at.desc())).all())


@router.get("/{estimate_id}/pdf")
def download_estimate_pdf(
    estimate_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    estimate = db.get(CostEstimate, estimate_id)
    if not estimate or estimate.user_id != current_user.id:
        raise AppException(status_code=404, detail="Cost estimate not found.", code="estimate_not_found")

    pdf_bytes = build_cost_estimate_pdf(estimate)
    filename = f"{estimate.title.replace(' ', '_')}_estimate.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/{estimate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_estimate(
    estimate_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    estimate = db.get(CostEstimate, estimate_id)
    if not estimate or estimate.user_id != current_user.id:
        raise AppException(status_code=404, detail="Cost estimate not found.", code="estimate_not_found")
    db.delete(estimate)
    db.commit()
