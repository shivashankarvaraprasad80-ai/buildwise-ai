import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.house_plan import HousePlan
from app.models.user import User
from app.schemas.house_plan import HousePlanGenerateRequest, HousePlanResponse
from app.services.planning_engine import PRELIMINARY_DISCLAIMER, generate_house_plan

router = APIRouter(prefix="/house-plans", tags=["Module 1: Smart House Planning"])


def _serialize_plan(plan: HousePlan) -> HousePlanResponse:
    plot_area = round(float(plan.plot_width_ft) * float(plan.plot_length_ft), 2)
    return HousePlanResponse(
        id=plan.id,
        project_id=plan.project_id,
        title=plan.title,
        plot_width_ft=float(plan.plot_width_ft),
        plot_length_ft=float(plan.plot_length_ft),
        plot_area_sqft=plot_area,
        num_floors=plan.num_floors,
        bedrooms=plan.bedrooms,
        bathrooms=plan.bathrooms,
        kitchens=plan.kitchens,
        living_areas=plan.living_areas,
        orientation=plan.orientation,
        total_built_up_sqft=float(plan.total_built_up_sqft),
        is_preliminary=plan.is_preliminary,
        disclaimer=PRELIMINARY_DISCLAIMER,
        layout_json=plan.layout_json,
        assumptions_json=plan.assumptions_json,
        created_at=plan.created_at,
    )


@router.post("/generate", response_model=HousePlanResponse)
def generate_plan(
    payload: HousePlanGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HousePlanResponse:
    if payload.project_id:
        get_owned_project(payload.project_id, db, current_user)

    generated = generate_house_plan(payload)
    if not payload.save:
        return HousePlanResponse(**generated, project_id=payload.project_id)

    plan = HousePlan(
        user_id=current_user.id,
        project_id=payload.project_id,
        title=generated["title"],
        plot_width_ft=generated["plot_width_ft"],
        plot_length_ft=generated["plot_length_ft"],
        num_floors=generated["num_floors"],
        bedrooms=generated["bedrooms"],
        bathrooms=generated["bathrooms"],
        kitchens=generated["kitchens"],
        living_areas=generated["living_areas"],
        orientation=generated["orientation"],
        total_built_up_sqft=generated["total_built_up_sqft"],
        layout_json=generated["layout_json"],
        assumptions_json=generated["assumptions_json"],
        is_preliminary=True,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return _serialize_plan(plan)


@router.get("", response_model=list[HousePlanResponse])
def list_plans(
    project_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[HousePlanResponse]:
    if project_id:
        get_owned_project(project_id, db, current_user)
    stmt = select(HousePlan).where(HousePlan.user_id == current_user.id)
    if project_id:
        stmt = stmt.where(HousePlan.project_id == project_id)
    plans = db.scalars(stmt.order_by(HousePlan.created_at.desc())).all()
    return [_serialize_plan(p) for p in plans]


@router.delete("/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(
    plan_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    plan = db.get(HousePlan, plan_id)
    if not plan or plan.user_id != current_user.id:
        raise AppException(status_code=404, detail="House plan not found.", code="house_plan_not_found")
    db.delete(plan)
    db.commit()
