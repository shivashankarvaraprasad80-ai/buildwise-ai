from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class MaterialRecommendRequest(BaseModel):
    project_id: uuid.UUID | None = None
    cost_estimate_id: uuid.UUID | None = None
    budget_tier: Literal["basic", "standard", "premium"] = "standard"
    built_up_area_sqft: float = Field(ge=200, le=500000)
    climate_zone: Literal["moderate", "coastal_humid", "hot_dry", "heavy_rain"] = "moderate"
    priority: Literal["durability", "cost", "eco"] = "durability"
    categories: list[str] | None = None
    save: bool = True


class MaterialCompareRequest(BaseModel):
    category: Literal[
        "cement", "steel", "walling", "flooring", "roofing", "plumbing_electrical"
    ]
    built_up_area_sqft: float = Field(default=1500, ge=200, le=500000)


class MaterialSelectRequest(BaseModel):
    is_selected: bool


class MaterialRecommendationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    cost_estimate_id: uuid.UUID | None = None
    budget_tier: str
    category: str
    material_name: str
    grade_or_spec: str
    estimated_quantity: float
    unit: str
    estimated_unit_cost: float
    suitability_score: float
    pros_json: list[str]
    cons_json: list[str]
    recommendation_reason: str
    is_selected: bool = False
    created_at: datetime | None = None
