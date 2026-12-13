from datetime import date, datetime
from decimal import Decimal
import uuid

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class ConstructionStage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "construction_stages"

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    planned_start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    planned_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="not_started", nullable=False)
    completion_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)

    project = relationship("Project", back_populates="stages")
    tasks = relationship("ConstructionTask", back_populates="stage", cascade="all, delete-orphan")
    expenses = relationship("Expense", back_populates="stage")
    progress_updates = relationship("ProgressUpdate", back_populates="stage")
    photographs = relationship("UploadedPhotograph", back_populates="stage")


class ConstructionTask(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "construction_tasks"

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stage_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("construction_stages.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True, nullable=False)
    is_milestone: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    project = relationship("Project", back_populates="tasks")
    stage = relationship("ConstructionStage", back_populates="tasks")


class Expense(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "expenses"

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("construction_stages.id", ondelete="SET NULL"), index=True, nullable=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    vendor_name: Mapped[str] = mapped_column(String(140), default="", nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)

    project = relationship("Project", back_populates="expenses")
    stage = relationship("ConstructionStage", back_populates="expenses")


class ProgressUpdate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "progress_updates"

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("construction_stages.id", ondelete="SET NULL"), index=True, nullable=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    completion_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    blockers: Mapped[str] = mapped_column(Text, default="", nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("Project", back_populates="progress_updates")
    stage = relationship("ConstructionStage", back_populates="progress_updates")
    photographs = relationship("UploadedPhotograph", back_populates="progress_update")


class UploadedPhotograph(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "uploaded_photographs"

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("construction_stages.id", ondelete="SET NULL"), index=True, nullable=True
    )
    progress_update_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("progress_updates.id", ondelete="SET NULL"), nullable=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    storage_path: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(80), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    caption: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    location_note: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    taken_at: Mapped[date | None] = mapped_column(Date, nullable=True)

    project = relationship("Project", back_populates="photographs")
    stage = relationship("ConstructionStage", back_populates="photographs")
    progress_update = relationship("ProgressUpdate", back_populates="photographs")
    ai_analyses = relationship(
        "PhotoAIAnalysis",
        back_populates="photograph",
        cascade="all, delete-orphan",
        order_by="PhotoAIAnalysis.analyzed_at.desc()",
    )


class PhotoAIAnalysis(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "photo_ai_analyses"

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    photograph_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("uploaded_photographs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    suggested_stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("construction_stages.id", ondelete="SET NULL"), nullable=True
    )
    suggested_stage_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    model_name: Mapped[str] = mapped_column(String(80), default="buildwise-cv-kb-v1", nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(32), default="low", nullable=False)
    is_image_unclear: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uncertainty_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    detected_activities_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    materials_equipment_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    visual_observations_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    concerns_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    suggested_next_actions_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    progress_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    analyzed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    approval_status: Mapped[str] = mapped_column(String(24), default="pending", index=True, nullable=False)
    approved_stage_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("construction_stages.id", ondelete="SET NULL"), nullable=True
    )
    approved_completion_pct: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    engineer_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    approved_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    photograph = relationship("UploadedPhotograph", back_populates="ai_analyses")
    suggested_stage = relationship("ConstructionStage", foreign_keys=[suggested_stage_id])
    approved_stage = relationship("ConstructionStage", foreign_keys=[approved_stage_id])


class PhotoComparison(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "photo_comparisons"

    project_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    earlier_photo_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("uploaded_photographs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    recent_photo_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("uploaded_photographs.id", ondelete="CASCADE"), index=True, nullable=False
    )
    model_name: Mapped[str] = mapped_column(String(80), default="buildwise-cv-kb-v1", nullable=False)
    confidence_level: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    visible_changes_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    unchanged_or_unclear_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    assumptions_limitations_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    potential_concerns_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    recommended_actions_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    comparison_summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    compared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    earlier_photo = relationship("UploadedPhotograph", foreign_keys=[earlier_photo_id])
    recent_photo = relationship("UploadedPhotograph", foreign_keys=[recent_photo_id])
