from decimal import Decimal
import uuid

from sqlalchemy import ForeignKey, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin


class CostEstimate(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "cost_estimates"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    plot_area_sqft: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    built_up_area_sqft: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    quality_tier: Mapped[str] = mapped_column(String(24), nullable=False)
    region_label: Mapped[str] = mapped_column(String(120), default="Baseline Reference", nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    unit_rates_json: Mapped[dict] = mapped_column(JSONBCompat, nullable=False)
    assumptions_json: Mapped[dict] = mapped_column(JSONBCompat, nullable=False)
    quantities_json: Mapped[dict] = mapped_column(JSONBCompat, nullable=False)
    material_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    labour_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    additional_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    breakdown_json: Mapped[dict] = mapped_column(JSONBCompat, nullable=False)

    user = relationship("User", back_populates="cost_estimates")
    project = relationship("Project", back_populates="cost_estimates")
    material_recommendations = relationship("MaterialRecommendation", back_populates="cost_estimate")
