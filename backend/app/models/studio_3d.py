from decimal import Decimal
import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin


class BuildingConfiguration(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "building_configurations"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), index=True, nullable=True
    )
    house_plan_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("house_plans.id", ondelete="SET NULL"), index=True, nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    unit_system: Mapped[str] = mapped_column(String(16), default="feet", nullable=False)
    config_json: Mapped[dict] = mapped_column(JSONBCompat, nullable=False)
    is_preliminary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    site_models = relationship("SiteModel", back_populates="configuration", cascade="all, delete-orphan")
    building_models = relationship("BuildingModel", back_populates="configuration", cascade="all, delete-orphan")
    versions = relationship("ModelVersion", back_populates="configuration", cascade="all, delete-orphan")


class SiteModel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "site_models"

    configuration_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("building_configurations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    plot_length_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    plot_width_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    plot_area_sqft: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    orientation: Mapped[str] = mapped_column(String(24), default="north", nullable=False)
    road_facing_direction: Mapped[str] = mapped_column(String(24), default="north", nullable=False)
    site_geometry_json: Mapped[dict] = mapped_column(JSONBCompat, nullable=False)

    configuration = relationship("BuildingConfiguration", back_populates="site_models")


class BuildingModel(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "building_models"

    configuration_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("building_configurations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    num_floors: Mapped[int] = mapped_column(Integer, nullable=False)
    building_width_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    building_length_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    roof_type: Mapped[str] = mapped_column(String(32), default="flat", nullable=False)
    exterior_style: Mapped[str] = mapped_column(String(48), default="modern", nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONBCompat, default=dict, nullable=False)

    configuration = relationship("BuildingConfiguration", back_populates="building_models")
    floors = relationship("BuildingFloor", back_populates="building_model", cascade="all, delete-orphan")
    components = relationship("BuildingComponent", back_populates="building_model", cascade="all, delete-orphan")
    simulation_stages = relationship(
        "ConstructionSimulationStage", back_populates="building_model", cascade="all, delete-orphan"
    )
    progress_records = relationship(
        "ConstructionProgress", back_populates="building_model", cascade="all, delete-orphan"
    )
    assets = relationship("ModelAsset", back_populates="building_model", cascade="all, delete-orphan")
    versions = relationship("ModelVersion", back_populates="building_model", cascade="all, delete-orphan")


class BuildingFloor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "building_floors"

    building_model_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("building_models.id", ondelete="CASCADE"), index=True, nullable=False
    )
    floor_number: Mapped[int] = mapped_column(Integer, nullable=False)
    label: Mapped[str] = mapped_column(String(64), nullable=False)
    elevation_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    floor_height_ft: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("10.00"), nullable=False)
    slab_area_sqft: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    building_model = relationship("BuildingModel", back_populates="floors")
    rooms = relationship("BuildingRoom", back_populates="floor", cascade="all, delete-orphan")


class BuildingRoom(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "building_rooms"

    floor_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("building_floors.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    room_type: Mapped[str] = mapped_column(String(40), nullable=False)
    width_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    length_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    height_ft: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("10.00"), nullable=False)
    position_x_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    position_y_ft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    room_metadata_json: Mapped[dict] = mapped_column(JSONBCompat, default=dict, nullable=False)

    floor = relationship("BuildingFloor", back_populates="rooms")


class BuildingComponent(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "building_components"

    building_model_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("building_models.id", ondelete="CASCADE"), index=True, nullable=False
    )
    floor_number: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    component_type: Mapped[str] = mapped_column(String(48), index=True, nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    material_key: Mapped[str] = mapped_column(String(48), nullable=False)
    stage_number: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    geometry_json: Mapped[dict] = mapped_column(JSONBCompat, nullable=False)

    building_model = relationship("BuildingModel", back_populates="components")


class ConstructionSimulationStage(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "construction_simulation_stages"

    building_model_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("building_models.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stage_number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    visual_state_json: Mapped[dict] = mapped_column(JSONBCompat, default=dict, nullable=False)

    building_model = relationship("BuildingModel", back_populates="simulation_stages")


class ConstructionProgress(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "construction_progress"

    building_model_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("building_models.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), index=True, nullable=True
    )
    current_stage_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    completed_stages_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    completion_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0.00"), nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    building_model = relationship("BuildingModel", back_populates="progress_records")


class ModelAsset(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "model_assets"

    building_model_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("building_models.id", ondelete="CASCADE"), index=True, nullable=False
    )
    asset_format: Mapped[str] = mapped_column(String(16), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONBCompat, default=dict, nullable=False)

    building_model = relationship("BuildingModel", back_populates="assets")


class ModelVersion(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "model_versions"

    configuration_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("building_configurations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    building_model_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("building_models.id", ondelete="CASCADE"), index=True, nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    change_summary: Mapped[str] = mapped_column(String(255), default="Initial model", nullable=False)
    snapshot_json: Mapped[dict] = mapped_column(JSONBCompat, nullable=False)

    configuration = relationship("BuildingConfiguration", back_populates="versions")
    building_model = relationship("BuildingModel", back_populates="versions")
