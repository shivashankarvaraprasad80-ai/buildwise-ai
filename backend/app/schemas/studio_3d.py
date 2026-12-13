from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


Direction = Literal["north", "south", "east", "west"]
RoofType = Literal["flat", "gable", "hip"]
ExteriorStyle = Literal["modern", "classic", "minimal", "tropical"]
WindowDensity = Literal["low", "standard", "high"]
StaircaseLoc = Literal["center", "left", "right", "rear"]


class SiteConfigInput(BaseModel):
    plot_length_ft: float = Field(default=60.0, ge=20.0, le=400.0)
    plot_width_ft: float = Field(default=40.0, ge=15.0, le=400.0)
    orientation: Direction = "north"
    road_facing_direction: Direction = "south"
    boundary_wall_height_ft: float = Field(default=5.5, ge=0.0, le=12.0)
    building_offset_x_ft: float = Field(default=0.0, ge=-50.0, le=50.0)
    building_offset_z_ft: float = Field(default=0.0, ge=-50.0, le=50.0)
    parking_spaces: int = Field(default=1, ge=0, le=6)
    parking_width_ft: float = Field(default=11.0, ge=8.0, le=40.0)
    parking_length_ft: float = Field(default=18.0, ge=12.0, le=40.0)
    garden_area_sqft: float = Field(default=240.0, ge=0.0, le=20000.0)
    entrance_side: Direction = "south"


class BuildingConfigInput(BaseModel):
    title: str = Field(default="BuildWise 3D Residence Concept", min_length=2, max_length=160)
    project_id: uuid.UUID | None = None
    house_plan_id: uuid.UUID | None = None
    unit_system: Literal["feet", "meters"] = "feet"
    num_floors: int = Field(default=2, ge=1, le=5)
    floor_height_ft: float = Field(default=10.0, ge=8.5, le=14.0)
    building_width_ft: float | None = Field(default=None, ge=12.0, le=250.0)
    building_length_ft: float | None = Field(default=None, ge=14.0, le=250.0)
    bedrooms: int = Field(default=3, ge=1, le=12)
    bathrooms: int = Field(default=3, ge=1, le=12)
    kitchens: int = Field(default=1, ge=1, le=4)
    living_areas: int = Field(default=2, ge=1, le=4)
    bedroom_width_ft: float = Field(default=12.0, ge=8.0, le=30.0)
    bedroom_length_ft: float = Field(default=13.0, ge=8.0, le=30.0)
    living_width_ft: float = Field(default=16.0, ge=10.0, le=40.0)
    living_length_ft: float = Field(default=18.0, ge=10.0, le=40.0)
    kitchen_width_ft: float = Field(default=10.0, ge=7.0, le=25.0)
    kitchen_length_ft: float = Field(default=12.0, ge=7.0, le=25.0)
    bathroom_width_ft: float = Field(default=6.0, ge=4.0, le=16.0)
    bathroom_length_ft: float = Field(default=8.0, ge=5.0, le=16.0)
    staircase_location: StaircaseLoc = "center"
    door_side: Direction = "south"
    window_density: WindowDensity = "standard"
    has_balcony: bool = True
    balcony_depth_ft: float = Field(default=4.5, ge=3.0, le=10.0)
    roof_type: RoofType = "flat"
    exterior_style: ExteriorStyle = "modern"
    site: SiteConfigInput = Field(default_factory=SiteConfigInput)


class StudioGenerateRequest(BaseModel):
    config: BuildingConfigInput
    save: bool = True
    change_summary: str = Field(default="Generated 3D building configuration", max_length=255)


class StudioAIModifyRequest(BaseModel):
    config: BuildingConfigInput
    instruction: str = Field(min_length=3, max_length=1000)
    building_model_id: uuid.UUID | None = None
    save_version: bool = True


class AIDesignPatch(BaseModel):
    """Strict validated schema for AI-suggested preliminary 3D model edits."""

    add_bedrooms: int = Field(default=0, ge=-3, le=4)
    add_bathrooms: int = Field(default=0, ge=-3, le=4)
    num_floors_delta: int = Field(default=0, ge=-2, le=2)
    living_scale_pct: float = Field(default=100.0, ge=75.0, le=150.0)
    bedroom_scale_pct: float = Field(default=100.0, ge=80.0, le=140.0)
    has_balcony: bool | None = None
    roof_type: RoofType | None = None
    exterior_style: ExteriorStyle | None = None
    window_density: WindowDensity | None = None
    staircase_location: StaircaseLoc | None = None
    parking_spaces: int | None = Field(default=None, ge=0, le=6)
    summary: str = Field(default="Applied AI design adjustment", max_length=255)
    source_mode: str = Field(default="deterministic_rule", max_length=40)


class StudioProgressUpdateRequest(BaseModel):
    current_stage_number: int = Field(ge=1, le=12)
    completed_stages: list[int] = Field(default_factory=list)
    notes: str = Field(default="", max_length=1000)
    sync_project_monitoring: bool = True


class ModelAssetCreateRequest(BaseModel):
    asset_format: Literal["glb", "gltf", "png"]
    filename: str = Field(min_length=3, max_length=255)
    file_size_bytes: int = Field(ge=1, le=200_000_000)
    metadata_json: dict = Field(default_factory=dict)


class StudioModelListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    configuration_id: uuid.UUID
    project_id: uuid.UUID | None
    title: str
    num_floors: int
    building_width_ft: float
    building_length_ft: float
    roof_type: str
    exterior_style: str
    created_at: datetime
    updated_at: datetime
