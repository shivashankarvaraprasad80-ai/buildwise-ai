from datetime import date
from decimal import Decimal
import uuid

from sqlalchemy import Date, ForeignKey, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Project(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "projects"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    location: Mapped[str] = mapped_column(String(180), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="planning", index=True, nullable=False)
    plot_area_sqft: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    built_up_area_sqft: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"), nullable=False)
    quality_tier: Mapped[str] = mapped_column(String(24), default="standard", nullable=False)
    estimated_budget: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    target_end_date: Mapped[date | None] = mapped_column(Date, nullable=True)

    owner = relationship("User", back_populates="projects")
    house_plans = relationship("HousePlan", back_populates="project", cascade="all, delete-orphan")
    cost_estimates = relationship("CostEstimate", back_populates="project", cascade="all, delete-orphan")
    material_recommendations = relationship(
        "MaterialRecommendation", back_populates="project", cascade="all, delete-orphan"
    )
    stages = relationship(
        "ConstructionStage",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ConstructionStage.order_index",
    )
    tasks = relationship("ConstructionTask", back_populates="project", cascade="all, delete-orphan")
    expenses = relationship("Expense", back_populates="project", cascade="all, delete-orphan")
    progress_updates = relationship("ProgressUpdate", back_populates="project", cascade="all, delete-orphan")
    photographs = relationship("UploadedPhotograph", back_populates="project", cascade="all, delete-orphan")
    chat_messages = relationship("ChatHistory", back_populates="project", cascade="all, delete-orphan")
