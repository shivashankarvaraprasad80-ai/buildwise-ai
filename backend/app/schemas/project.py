from datetime import date, datetime
from decimal import Decimal
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field

ProjectStatus = Literal["planning", "in_progress", "on_hold", "completed"]
QualityTier = Literal["basic", "standard", "premium"]


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    location: str = Field(default="", max_length=180)
    description: str = Field(default="", max_length=2000)
    status: ProjectStatus = "planning"
    plot_area_sqft: Decimal = Field(default=Decimal("0"), ge=0, le=1000000)
    built_up_area_sqft: Decimal = Field(default=Decimal("0"), ge=0, le=1000000)
    quality_tier: QualityTier = "standard"
    estimated_budget: Decimal = Field(default=Decimal("0"), ge=0, le=1000000000)
    start_date: date | None = None
    target_end_date: date | None = None
    initialize_default_stages: bool = True


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    location: str | None = Field(default=None, max_length=180)
    description: str | None = Field(default=None, max_length=2000)
    status: ProjectStatus | None = None
    plot_area_sqft: Decimal | None = Field(default=None, ge=0, le=1000000)
    built_up_area_sqft: Decimal | None = Field(default=None, ge=0, le=1000000)
    quality_tier: QualityTier | None = None
    estimated_budget: Decimal | None = Field(default=None, ge=0, le=1000000000)
    start_date: date | None = None
    target_end_date: date | None = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID
    name: str
    location: str
    description: str
    status: str
    plot_area_sqft: float
    built_up_area_sqft: float
    quality_tier: str
    estimated_budget: float
    start_date: date | None
    target_end_date: date | None
    created_at: datetime
    updated_at: datetime
