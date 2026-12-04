import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.cost_estimate import CostEstimate
from app.models.material_recommendation import MaterialRecommendation
from app.models.user import User
from app.schemas.material import (
    MaterialCompareRequest,
    MaterialRecommendationResponse,
    MaterialRecommendRequest,
    MaterialSelectRequest,
)
from app.services.material_engine import compare_category_tiers, recommend_materials

router = APIRouter(prefix="/materials", tags=["Module 3: Material Recommendations"])


@router.post("/recommend")
def generate_recommendations(
    payload: MaterialRecommendRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if payload.project_id:
        get_owned_project(payload.project_id, db, current_user)
    if payload.cost_estimate_id:
        estimate = db.get(CostEstimate, payload.cost_estimate_id)
        if not estimate or estimate.user_id != current_user.id:
            raise AppException(status_code=404, detail="Cost estimate not found.", code="estimate_not_found")
        if payload.project_id and estimate.project_id and estimate.project_id != payload.project_id:
            raise AppException(
                status_code=404,
                detail="Cost estimate does not belong to the specified project.",
                code="estimate_not_found",
            )
    if payload.cost_estimate_id:
        estimate = db.get(CostEstimate, payload.cost_estimate_id)
        if not estimate or estimate.user_id != current_user.id:
            raise AppException(status_code=404, detail="Cost estimate not found.", code="estimate_not_found")
        if payload.project_id and estimate.project_id and estimate.project_id != payload.project_id:
            raise AppException(
                status_code=404,
                detail="Cost estimate does not belong to the specified project.",
                code="estimate_not_found",
            )

    result = recommend_materials(payload)
    if not payload.save:
        return result

    saved_items = []
    for item in result["items"]:
        rec = MaterialRecommendation(
            user_id=current_user.id,
            project_id=payload.project_id,
            cost_estimate_id=payload.cost_estimate_id,
            **item,
        )
        db.add(rec)
        saved_items.append(rec)

    db.commit()
    for rec in saved_items:
        db.refresh(rec)

    return {
        "items": [MaterialRecommendationResponse.model_validate(r) for r in saved_items],
        "comparison_summary": result["comparison_summary"],
    }


@router.post("/compare")
def compare_materials(
    payload: MaterialCompareRequest,
    _: User = Depends(get_current_user),
) -> dict:
    return compare_category_tiers(payload)


@router.get("", response_model=list[MaterialRecommendationResponse])
def list_recommendations(
    project_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MaterialRecommendation]:
    if project_id:
        get_owned_project(project_id, db, current_user)
    stmt = select(MaterialRecommendation).where(MaterialRecommendation.user_id == current_user.id)
    if project_id:
        stmt = stmt.where(MaterialRecommendation.project_id == project_id)
    return list(db.scalars(stmt.order_by(MaterialRecommendation.created_at.desc()).limit(40)).all())


@router.patch("/{recommendation_id}/select", response_model=MaterialRecommendationResponse)
def toggle_material_selection(
    recommendation_id: uuid.UUID,
    payload: MaterialSelectRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MaterialRecommendation:
    rec = db.get(MaterialRecommendation, recommendation_id)
    if not rec or rec.user_id != current_user.id:
        raise AppException(status_code=404, detail="Material recommendation not found.", code="material_not_found")
    rec.is_selected = payload.is_selected
    db.commit()
    db.refresh(rec)
    return rec


@router.delete("/{recommendation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recommendation(
    recommendation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    rec = db.get(MaterialRecommendation, recommendation_id)
    if not rec or rec.user_id != current_user.id:
        raise AppException(status_code=404, detail="Material recommendation not found.", code="material_not_found")
    db.delete(rec)
    db.commit()
