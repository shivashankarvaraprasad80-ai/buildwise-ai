from datetime import date, datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field


class StageCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    order_index: int = Field(default=1, ge=1, le=50)
    planned_start_date: date | None = None
    planned_end_date: date | None = None


class StageUpdate(BaseModel):
    status: Literal["not_started", "in_progress", "completed"] | None = None
    completion_pct: float | None = Field(default=None, ge=0, le=100)
    planned_start_date: date | None = None
    planned_end_date: date | None = None


class StageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    order_index: int
    planned_start_date: date | None
    planned_end_date: date | None
    status: str
    completion_pct: float


class TaskCreate(BaseModel):
    stage_id: uuid.UUID
    title: str = Field(min_length=2, max_length=180)
    description: str = Field(default="", max_length=1000)
    is_milestone: bool = False
    due_date: date | None = None


class TaskUpdate(BaseModel):
    status: Literal["pending", "in_progress", "completed", "blocked"] | None = None
    is_milestone: bool | None = None
    due_date: date | None = None


class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    stage_id: uuid.UUID
    title: str
    description: str
    status: str
    is_milestone: bool
    due_date: date | None
    completed_at: datetime | None


class ExpenseCreate(BaseModel):
    stage_id: uuid.UUID | None = None
    category: Literal["materials", "labour", "permits", "equipment", "other"]
    vendor_name: str = Field(default="", max_length=140)
    description: str = Field(min_length=2, max_length=255)
    amount: float = Field(gt=0, le=1000000000)
    expense_date: date


class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    stage_id: uuid.UUID | None
    category: str
    vendor_name: str
    description: str
    amount: float
    expense_date: date


class ProgressCreate(BaseModel):
    stage_id: uuid.UUID | None = None
    completion_pct: float = Field(ge=0, le=100)
    summary: str = Field(min_length=2, max_length=2000)
    blockers: str = Field(default="", max_length=1000)


class ProgressResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    stage_id: uuid.UUID | None
    completion_pct: float
    summary: str
    blockers: str
    recorded_at: datetime


class PhotoAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    photograph_id: uuid.UUID
    suggested_stage_id: uuid.UUID | None
    suggested_stage_name: str
    model_name: str
    confidence_level: str
    is_image_unclear: bool
    uncertainty_note: str
    detected_activities_json: list[str]
    materials_equipment_json: list[str]
    visual_observations_json: list[str]
    concerns_json: list[str]
    suggested_next_actions_json: list[str]
    progress_summary: str
    analyzed_at: datetime
    approval_status: str
    approved_stage_id: uuid.UUID | None
    approved_completion_pct: float | None
    engineer_notes: str
    reviewed_at: datetime | None


class PhotoAnalysisReviewRequest(BaseModel):
    decision: Literal["approved", "rejected"]
    approved_stage_id: uuid.UUID | None = None
    approved_completion_pct: float | None = Field(default=None, ge=0, le=100)
    engineer_notes: str = Field(default="", max_length=2000)


class PhotoCompareRequest(BaseModel):
    earlier_photo_id: uuid.UUID
    recent_photo_id: uuid.UUID


class PhotoComparisonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    earlier_photo_id: uuid.UUID
    recent_photo_id: uuid.UUID
    model_name: str
    confidence_level: str
    visible_changes_json: list[str]
    unchanged_or_unclear_json: list[str]
    assumptions_limitations_json: list[str]
    potential_concerns_json: list[str]
    recommended_actions_json: list[str]
    comparison_summary: str
    compared_at: datetime


class PhotographResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    stage_id: uuid.UUID | None
    original_filename: str
    mime_type: str
    file_size_bytes: int
    caption: str
    location_note: str = ""
    taken_at: date | None
    created_at: datetime
    file_url: str = ""
    latest_analysis: PhotoAnalysisResponse | None = None
