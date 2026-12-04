from decimal import Decimal
import uuid

from sqlalchemy import Boolean, ForeignKey, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin


class MaterialRecommendation(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "material_recommendations"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), index=True, nullable=True
    )
    cost_estimate_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("cost_estimates.id", ondelete="SET NULL"), nullable=True
    )
    budget_tier: Mapped[str] = mapped_column(String(24), nullable=False)
    category: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    material_name: Mapped[str] = mapped_column(String(140), nullable=False)
    grade_or_spec: Mapped[str] = mapped_column(String(140), nullable=False)
    estimated_quantity: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    unit: Mapped[str] = mapped_column(String(32), nullable=False)
    estimated_unit_cost: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    suitability_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    pros_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    cons_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    recommendation_reason: Mapped[str] = mapped_column(Text, nullable=False)
    is_selected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user = relationship("User", back_populates="material_recommendations")
    project = relationship("Project", back_populates="material_recommendations")
    cost_estimate = relationship("CostEstimate", back_populates="material_recommendations")
