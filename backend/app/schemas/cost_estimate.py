from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class UnitRatesInput(BaseModel):
    cement_per_bag: float = Field(gt=0, le=5000)
    steel_per_kg: float = Field(gt=0, le=1000)
    sand_per_cft: float = Field(gt=0, le=1000)
    aggregate_per_cft: float = Field(gt=0, le=1000)
    bricks_per_unit: float = Field(gt=0, le=200)
    labour_per_sqft: float = Field(ge=0, le=10000)
    finishing_per_sqft: float | None = Field(default=None, ge=0, le=20000)
    finishing_multiplier: float = Field(default=1.0, ge=0.5, le=3.0)


class QuantityOverridesInput(BaseModel):
    cement_bags: float | None = Field(default=None, ge=0, le=1000000)
    steel_kg: float | None = Field(default=None, ge=0, le=10000000)
    sand_cft: float | None = Field(default=None, ge=0, le=10000000)
    aggregate_cft: float | None = Field(default=None, ge=0, le=10000000)
    bricks_count: float | None = Field(default=None, ge=0, le=50000000)


class PhaseBoqOverrideInput(BaseModel):
    phase: str = Field(min_length=2, max_length=80)
    quantity: float | None = Field(default=None, ge=0, le=10000000)
    unit_rate: float | None = Field(default=None, ge=0, le=10000000)
    labour_cost: float | None = Field(default=None, ge=0, le=100000000)


class AdditionalExpensesInput(BaseModel):
    architectural_fees_pct: float = Field(default=4.0, ge=0, le=25)
    permits_and_approvals_pct: float = Field(default=2.0, ge=0, le=20)
    mep_and_utilities_pct: float = Field(default=8.0, ge=0, le=30)
    contingency_pct: float = Field(default=5.0, ge=0, le=25)


class CostEstimateCalculateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    project_id: uuid.UUID | None = None
    plot_area_sqft: float = Field(ge=200, le=200000)
    built_up_area_sqft: float = Field(ge=200, le=500000)
    quality_tier: Literal["basic", "standard", "premium"] = "standard"
    region_label: str = Field(default="Baseline Reference", min_length=2, max_length=120)
    currency: str = Field(default="INR", min_length=3, max_length=10)
    target_budget: float | None = Field(default=None, ge=0, le=1000000000)
    unit_rates: UnitRatesInput
    quantity_overrides: QuantityOverridesInput | None = None
    phase_overrides: list[PhaseBoqOverrideInput] | None = None
    additional_expenses: AdditionalExpensesInput = Field(default_factory=AdditionalExpensesInput)
    save: bool = False


class CostEstimateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None
    title: str
    plot_area_sqft: float
    built_up_area_sqft: float
    quality_tier: str
    region_label: str
    currency: str
    unit_rates_json: dict
    assumptions_json: dict
    quantities_json: dict
    material_cost: float
    labour_cost: float
    additional_cost: float
    total_cost: float
    breakdown_json: dict
    created_at: datetime | None = None
