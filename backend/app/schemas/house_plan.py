from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class HousePlanGenerateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    project_id: uuid.UUID | None = None
    plot_width_ft: float = Field(ge=15, le=300)
    plot_length_ft: float = Field(ge=20, le=300)
    num_floors: int = Field(ge=1, le=5)
    bedrooms: int = Field(ge=1, le=16)
    bathrooms: int = Field(ge=1, le=16)
    kitchens: int = Field(default=1, ge=1, le=5)
    living_areas: int = Field(default=1, ge=1, le=5)
    orientation: Literal["north", "south", "east", "west"] = "north"
    save: bool = False


class HousePlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    title: str
    plot_width_ft: float
    plot_length_ft: float
    plot_area_sqft: float
    num_floors: int
    bedrooms: int
    bathrooms: int
    kitchens: int
    living_areas: int
    orientation: str
    total_built_up_sqft: float
    is_preliminary: bool = True
    disclaimer: str
    layout_json: dict
    assumptions_json: dict
    created_at: datetime | None = None
