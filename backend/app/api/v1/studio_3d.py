import uuid

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.house_plan import HousePlan
from app.models.monitoring import ConstructionStage
from app.models.studio_3d import (
    BuildingComponent,
    BuildingConfiguration,
    BuildingFloor,
    BuildingModel,
    BuildingRoom,
    ConstructionProgress,
    ConstructionSimulationStage,
    ModelAsset,
    ModelVersion,
    SiteModel,
)
from app.models.user import User
from app.schemas.studio_3d import (
    BuildingConfigInput,
    ModelAssetCreateRequest,
    SiteConfigInput,
    StudioAIModifyRequest,
    StudioGenerateRequest,
    StudioModelListItem,
    StudioProgressUpdateRequest,
)
from app.services.pdf_service import build_3d_visualization_report_pdf
from app.services.studio_3d_engine import (
    MATERIAL_LIBRARY,
    SIMULATION_STAGES,
    STUDIO_DISCLAIMER,
    apply_ai_design_modification,
    generate_3d_studio_model,
)

router = APIRouter(prefix="/studio", tags=["3D Construction Studio"])


def _serialize_full_model(db: Session, model: BuildingModel) -> dict:
    config = db.get(BuildingConfiguration, model.configuration_id)
    site = db.scalar(select(SiteModel).where(SiteModel.configuration_id == model.configuration_id))
    floors = db.scalars(
        select(BuildingFloor)
        .where(BuildingFloor.building_model_id == model.id)
        .order_by(BuildingFloor.floor_number.asc())
    ).all()
    floor_ids = [f.id for f in floors]
    rooms = (
        db.scalars(select(BuildingRoom).where(BuildingRoom.floor_id.in_(floor_ids))).all()
        if floor_ids
        else []
    )
    rooms_by_floor: dict[uuid.UUID, list[dict]] = {}
    for rm in rooms:
        rooms_by_floor.setdefault(rm.floor_id, []).append(
            {
                "id": str(rm.id),
                "name": rm.name,
                "room_type": rm.room_type,
                "width_ft": float(rm.width_ft),
                "length_ft": float(rm.length_ft),
                "height_ft": float(rm.height_ft),
                "position_x_ft": float(rm.position_x_ft),
                "position_y_ft": float(rm.position_y_ft),
                **(rm.room_metadata_json or {}),
            }
        )

    components = db.scalars(
        select(BuildingComponent).where(BuildingComponent.building_model_id == model.id)
    ).all()
    sim_stages = db.scalars(
        select(ConstructionSimulationStage)
        .where(ConstructionSimulationStage.building_model_id == model.id)
        .order_by(ConstructionSimulationStage.stage_number.asc())
    ).all()
    progress = db.scalar(
        select(ConstructionProgress).where(ConstructionProgress.building_model_id == model.id)
    )
    assets = db.scalars(
        select(ModelAsset)
        .where(ModelAsset.building_model_id == model.id)
        .order_by(ModelAsset.created_at.desc())
    ).all()
    versions = db.scalars(
        select(ModelVersion)
        .where(ModelVersion.building_model_id == model.id)
        .order_by(ModelVersion.version_number.desc())
    ).all()

    monitoring_stages = []
    if model.project_id:
        m_rows = db.scalars(
            select(ConstructionStage)
            .where(ConstructionStage.project_id == model.project_id)
            .order_by(ConstructionStage.order_index.asc())
        ).all()
        monitoring_stages = [
            {
                "id": str(s.id),
                "name": s.name,
                "order_index": s.order_index,
                "status": s.status,
                "completion_pct": float(s.completion_pct),
            }
            for s in m_rows
        ]

    return {
        "id": str(model.id),
        "configuration_id": str(model.configuration_id),
        "project_id": str(model.project_id) if model.project_id else None,
        "title": model.title,
        "disclaimer": STUDIO_DISCLAIMER,
        "unit_system": config.unit_system if config else "feet",
        "config": config.config_json if config else {},
        "site_geometry_json": site.site_geometry_json if site else {},
        "building_metadata": model.metadata_json,
        "floors": [
            {
                "id": str(fl.id),
                "floor_number": fl.floor_number,
                "label": fl.label,
                "elevation_ft": float(fl.elevation_ft),
                "floor_height_ft": float(fl.floor_height_ft),
                "slab_area_sqft": float(fl.slab_area_sqft),
                "rooms": rooms_by_floor.get(fl.id, []),
            }
            for fl in floors
        ],
        "components": [
            {
                "id": str(c.id),
                "floor_number": c.floor_number,
                "component_type": c.component_type,
                "label": c.label,
                "material_key": c.material_key,
                "stage_number": c.stage_number,
                "geometry_json": c.geometry_json,
            }
            for c in components
        ],
        "simulation_stages": [
            {
                "stage_number": st.stage_number,
                "name": st.name,
                "description": st.description,
                "visual_state_json": st.visual_state_json,
            }
            for st in sim_stages
        ],
        "materials": MATERIAL_LIBRARY,
        "progress": {
            "current_stage_number": progress.current_stage_number if progress else 12,
            "completed_stages": progress.completed_stages_json if progress else [],
            "completion_pct": float(progress.completion_pct) if progress else 0.0,
            "notes": progress.notes if progress else "",
        },
        "monitoring_stages": monitoring_stages,
        "assets": [
            {
                "id": str(a.id),
                "asset_format": a.asset_format,
                "filename": a.filename,
                "file_size_bytes": a.file_size_bytes,
                "created_at": a.created_at.isoformat(),
            }
            for a in assets
        ],
        "versions": [
            {
                "id": str(v.id),
                "version_number": v.version_number,
                "change_summary": v.change_summary,
                "created_at": v.created_at.isoformat(),
            }
            for v in versions
        ],
    }


def _persist_generated_model(
    db: Session,
    user: User,
    cfg: BuildingConfigInput,
    scene: dict,
    change_summary: str,
) -> BuildingModel:
    site_geo = scene["site_geometry_json"]
    b_meta = scene["building_metadata"]

    config_row = BuildingConfiguration(
        user_id=user.id,
        project_id=cfg.project_id,
        house_plan_id=cfg.house_plan_id,
        name=cfg.title,
        unit_system=cfg.unit_system,
        config_json=cfg.model_dump(mode="json"),
        is_preliminary=True,
    )
    db.add(config_row)
    db.flush()

    site_row = SiteModel(
        configuration_id=config_row.id,
        plot_length_ft=cfg.site.plot_length_ft,
        plot_width_ft=cfg.site.plot_width_ft,
        plot_area_sqft=site_geo["plot_area_sqft"],
        orientation=cfg.site.orientation,
        road_facing_direction=cfg.site.road_facing_direction,
        site_geometry_json=site_geo,
    )
    db.add(site_row)

    model_row = BuildingModel(
        configuration_id=config_row.id,
        user_id=user.id,
        project_id=cfg.project_id,
        title=cfg.title,
        num_floors=cfg.num_floors,
        building_width_ft=b_meta["building_width_ft"],
        building_length_ft=b_meta["building_length_ft"],
        roof_type=cfg.roof_type,
        exterior_style=cfg.exterior_style,
        metadata_json=b_meta,
    )
    db.add(model_row)
    db.flush()

    for fl in scene["floors"]:
        floor_row = BuildingFloor(
            building_model_id=model_row.id,
            floor_number=fl["floor_number"],
            label=fl["label"],
            elevation_ft=fl["elevation_ft"],
            floor_height_ft=fl["floor_height_ft"],
            slab_area_sqft=fl["slab_area_sqft"],
        )
        db.add(floor_row)
        db.flush()
        for rm in fl["rooms"]:
            db.add(
                BuildingRoom(
                    floor_id=floor_row.id,
                    name=rm["name"],
                    room_type=rm["room_type"],
                    width_ft=rm["width_ft"],
                    length_ft=rm["length_ft"],
                    height_ft=rm["height_ft"],
                    position_x_ft=rm["position_x_ft"],
                    position_y_ft=rm["position_y_ft"],
                    room_metadata_json={"area_sqft": rm["area_sqft"], "floor_number": rm["floor_number"]},
                )
            )

    for comp in scene["components"]:
        db.add(BuildingComponent(building_model_id=model_row.id, **comp))

    for st in SIMULATION_STAGES:
        db.add(ConstructionSimulationStage(building_model_id=model_row.id, **st))

    initial_stage = 12
    initial_pct = 100.0
    completed = list(range(1, 13))
    if cfg.project_id:
        m_stages = db.scalars(
            select(ConstructionStage).where(ConstructionStage.project_id == cfg.project_id)
        ).all()
        if m_stages:
            avg_pct = sum(float(s.completion_pct) for s in m_stages) / len(m_stages)
            initial_pct = round(avg_pct, 1)
            initial_stage = max(1, min(12, int(round((avg_pct / 100.0) * 11)) + 1))
            completed = list(range(1, initial_stage))

    db.add(
        ConstructionProgress(
            building_model_id=model_row.id,
            project_id=cfg.project_id,
            current_stage_number=initial_stage,
            completed_stages_json=completed,
            completion_pct=initial_pct,
            notes="Initialized 3D studio simulation progress",
        )
    )
    db.add(
        ModelVersion(
            configuration_id=config_row.id,
            building_model_id=model_row.id,
            version_number=1,
            change_summary=change_summary,
            snapshot_json=cfg.model_dump(mode="json"),
        )
    )
    db.commit()
    db.refresh(model_row)
    return model_row


@router.get("/models", response_model=list[StudioModelListItem])
def list_studio_models(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[BuildingModel]:
    return list(
        db.scalars(
            select(BuildingModel)
            .where(BuildingModel.user_id == current_user.id)
            .order_by(BuildingModel.updated_at.desc())
        ).all()
    )


@router.get("/models/{model_id}")
def get_studio_model(
    model_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    model = db.get(BuildingModel, model_id)
    if not model or model.user_id != current_user.id:
        raise AppException(status_code=404, detail="3D building model not found.", code="model_not_found")
    return _serialize_full_model(db, model)


@router.post("/generate")
def generate_studio_model(
    payload: StudioGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    cfg = payload.config
    if cfg.project_id:
        get_owned_project(cfg.project_id, db, current_user)

    base_layout = None
    if cfg.house_plan_id:
        plan = db.get(HousePlan, cfg.house_plan_id)
        if not plan or plan.user_id != current_user.id:
            raise AppException(status_code=404, detail="Linked house plan not found.", code="house_plan_not_found")
        base_layout = plan.layout_json

    scene = generate_3d_studio_model(cfg, base_layout=base_layout)
    if not payload.save:
        return {
            "id": None,
            "project_id": str(cfg.project_id) if cfg.project_id else None,
            "title": cfg.title,
            "config": cfg.model_dump(mode="json"),
            "progress": {"current_stage_number": 12, "completed_stages": list(range(1, 13)), "completion_pct": 100.0, "notes": ""},
            "monitoring_stages": [],
            "assets": [],
            "versions": [],
            **scene,
        }

    model_row = _persist_generated_model(db, current_user, cfg, scene, payload.change_summary)
    return _serialize_full_model(db, model_row)


@router.post("/from-house-plan/{plan_id}")
def import_from_house_plan(
    plan_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    plan = db.get(HousePlan, plan_id)
    if not plan or plan.user_id != current_user.id:
        raise AppException(status_code=404, detail="House plan not found.", code="house_plan_not_found")

    cfg = BuildingConfigInput(
        title=f"{plan.title} — 3D Studio",
        project_id=plan.project_id,
        house_plan_id=plan.id,
        num_floors=plan.num_floors,
        bedrooms=plan.bedrooms,
        bathrooms=plan.bathrooms,
        kitchens=plan.kitchens,
        living_areas=plan.living_areas,
        site=SiteConfigInput(
            plot_width_ft=float(plan.plot_width_ft),
            plot_length_ft=float(plan.plot_length_ft),
            orientation=plan.orientation if plan.orientation in ("north", "south", "east", "west") else "north",
        ),
    )
    scene = generate_3d_studio_model(cfg, base_layout=plan.layout_json)
    model_row = _persist_generated_model(db, current_user, cfg, scene, f"Imported from House Plan '{plan.title}'")
    return _serialize_full_model(db, model_row)


@router.post("/ai-modify")
async def ai_modify_studio_model(
    payload: StudioAIModifyRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if payload.config.project_id:
        get_owned_project(payload.config.project_id, db, current_user)

    existing: BuildingModel | None = None
    if payload.building_model_id:
        existing = db.get(BuildingModel, payload.building_model_id)
        if not existing or existing.user_id != current_user.id:
            raise AppException(status_code=404, detail="3D building model not found.", code="model_not_found")

    updated_cfg, patch = await apply_ai_design_modification(payload.config, payload.instruction)
    base_layout = None
    if updated_cfg.house_plan_id:
        plan = db.get(HousePlan, updated_cfg.house_plan_id)
        if plan and plan.user_id == current_user.id:
            base_layout = plan.layout_json
    scene = generate_3d_studio_model(updated_cfg, base_layout=base_layout)

    saved_model = None
    if existing and payload.save_version:
        latest_ver = db.scalar(
            select(ModelVersion)
            .where(ModelVersion.building_model_id == existing.id)
            .order_by(ModelVersion.version_number.desc())
            .limit(1)
        )
        next_ver = (latest_ver.version_number + 1) if latest_ver else 2
        cfg_row = db.get(BuildingConfiguration, existing.configuration_id)
        if cfg_row:
            cfg_row.config_json = updated_cfg.model_dump(mode="json")

        site_geo = scene["site_geometry_json"]
        site_row = db.scalar(select(SiteModel).where(SiteModel.configuration_id == existing.configuration_id))
        if site_row:
            site_row.plot_length_ft = updated_cfg.site.plot_length_ft
            site_row.plot_width_ft = updated_cfg.site.plot_width_ft
            site_row.plot_area_sqft = site_geo["plot_area_sqft"]
            site_row.orientation = updated_cfg.site.orientation
            site_row.road_facing_direction = updated_cfg.site.road_facing_direction
            site_row.site_geometry_json = site_geo

        b_meta = scene["building_metadata"]
        existing.num_floors = updated_cfg.num_floors
        existing.building_width_ft = b_meta["building_width_ft"]
        existing.building_length_ft = b_meta["building_length_ft"]
        existing.roof_type = updated_cfg.roof_type
        existing.exterior_style = updated_cfg.exterior_style
        existing.metadata_json = b_meta

        old_floors = db.scalars(select(BuildingFloor).where(BuildingFloor.building_model_id == existing.id)).all()
        for old_fl in old_floors:
            db.delete(old_fl)
        old_comps = db.scalars(
            select(BuildingComponent).where(BuildingComponent.building_model_id == existing.id)
        ).all()
        for old_c in old_comps:
            db.delete(old_c)
        db.flush()

        for fl in scene["floors"]:
            floor_row = BuildingFloor(
                building_model_id=existing.id,
                floor_number=fl["floor_number"],
                label=fl["label"],
                elevation_ft=fl["elevation_ft"],
                floor_height_ft=fl["floor_height_ft"],
                slab_area_sqft=fl["slab_area_sqft"],
            )
            db.add(floor_row)
            db.flush()
            for rm in fl["rooms"]:
                db.add(
                    BuildingRoom(
                        floor_id=floor_row.id,
                        name=rm["name"],
                        room_type=rm["room_type"],
                        width_ft=rm["width_ft"],
                        length_ft=rm["length_ft"],
                        height_ft=rm["height_ft"],
                        position_x_ft=rm["position_x_ft"],
                        position_y_ft=rm["position_y_ft"],
                        room_metadata_json={"area_sqft": rm["area_sqft"], "floor_number": rm["floor_number"]},
                    )
                )

        for comp in scene["components"]:
            db.add(BuildingComponent(building_model_id=existing.id, **comp))

        db.add(
            ModelVersion(
                configuration_id=existing.configuration_id,
                building_model_id=existing.id,
                version_number=next_ver,
                change_summary=patch.summary,
                snapshot_json=updated_cfg.model_dump(mode="json"),
            )
        )
        db.commit()
        saved_model = existing

    return {
        "patch": patch.model_dump(),
        "config": updated_cfg.model_dump(mode="json"),
        "model_id": str(saved_model.id) if saved_model else None,
        **scene,
    }


@router.patch("/models/{model_id}/progress")
def update_studio_progress(
    model_id: uuid.UUID,
    payload: StudioProgressUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    model = db.get(BuildingModel, model_id)
    if not model or model.user_id != current_user.id:
        raise AppException(status_code=404, detail="3D building model not found.", code="model_not_found")

    progress = db.scalar(select(ConstructionProgress).where(ConstructionProgress.building_model_id == model.id))
    pct = round((len(set(payload.completed_stages)) / 12.0) * 100.0, 1)
    if not progress:
        progress = ConstructionProgress(
            building_model_id=model.id,
            project_id=model.project_id,
            current_stage_number=payload.current_stage_number,
            completed_stages_json=sorted(set(payload.completed_stages)),
            completion_pct=pct,
            notes=payload.notes,
        )
        db.add(progress)
    else:
        progress.current_stage_number = payload.current_stage_number
        progress.completed_stages_json = sorted(set(payload.completed_stages))
        progress.completion_pct = pct
        progress.notes = payload.notes

    if payload.sync_project_monitoring and model.project_id:
        m_stages = db.scalars(
            select(ConstructionStage)
            .where(ConstructionStage.project_id == model.project_id)
            .order_by(ConstructionStage.order_index.asc())
        ).all()
        if m_stages:
            for idx, st in enumerate(m_stages):
                mapped_sim_end = int(round(((idx + 1) / len(m_stages)) * 12))
                mapped_sim_start = int(round((idx / len(m_stages)) * 12)) + 1
                if mapped_sim_end in payload.completed_stages or payload.current_stage_number > mapped_sim_end:
                    st.completion_pct = 100
                    st.status = "completed"
                elif payload.current_stage_number >= mapped_sim_start:
                    st.completion_pct = 50
                    st.status = "in_progress"
                else:
                    st.completion_pct = 0
                    st.status = "not_started"

    db.commit()
    return _serialize_full_model(db, model)


@router.post("/models/{model_id}/assets", status_code=status.HTTP_201_CREATED)
def record_exported_asset(
    model_id: uuid.UUID,
    payload: ModelAssetCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    model = db.get(BuildingModel, model_id)
    if not model or model.user_id != current_user.id:
        raise AppException(status_code=404, detail="3D building model not found.", code="model_not_found")

    asset = ModelAsset(building_model_id=model.id, **payload.model_dump())
    db.add(asset)
    db.commit()
    db.refresh(asset)
    return {
        "id": str(asset.id),
        "asset_format": asset.asset_format,
        "filename": asset.filename,
        "file_size_bytes": asset.file_size_bytes,
        "created_at": asset.created_at.isoformat(),
    }


@router.get("/models/{model_id}/report/pdf")
def download_3d_report_pdf(
    model_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    model = db.get(BuildingModel, model_id)
    if not model or model.user_id != current_user.id:
        raise AppException(status_code=404, detail="3D building model not found.", code="model_not_found")
    site = db.scalar(select(SiteModel).where(SiteModel.configuration_id == model.configuration_id))
    stages = db.scalars(
        select(ConstructionSimulationStage)
        .where(ConstructionSimulationStage.building_model_id == model.id)
        .order_by(ConstructionSimulationStage.stage_number.asc())
    ).all()
    progress = db.scalar(select(ConstructionProgress).where(ConstructionProgress.building_model_id == model.id))

    pdf_bytes = build_3d_visualization_report_pdf(model, site, stages, progress)
    filename = f"{model.title.replace(' ', '_')}_3d_report.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/models/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_studio_model(
    model_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    model = db.get(BuildingModel, model_id)
    if not model or model.user_id != current_user.id:
        raise AppException(status_code=404, detail="3D building model not found.", code="model_not_found")
    cfg = db.get(BuildingConfiguration, model.configuration_id)
    db.delete(model)
    if cfg:
        db.delete(cfg)
    db.commit()
