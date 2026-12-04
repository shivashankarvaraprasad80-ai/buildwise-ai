from decimal import Decimal
import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin


class HousePlan(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "house_plans"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    plot_width_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    plot_length_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    num_floors: Mapped[int] = mapped_column(Integer, nullable=False)
    bedrooms: Mapped[int] = mapped_column(Integer, nullable=False)
    bathrooms: Mapped[int] = mapped_column(Integer, nullable=False)
    kitchens: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    living_areas: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    orientation: Mapped[str] = mapped_column(String(24), default="north", nullable=False)
    total_built_up_sqft: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    layout_json: Mapped[dict] = mapped_column(JSONBCompat, nullable=False)
    assumptions_json: Mapped[dict] = mapped_column(JSONBCompat, default=dict, nullable=False)
    is_preliminary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    user = relationship("User", back_populates="house_plans")
    project = relationship("Project", back_populates="house_plans")
