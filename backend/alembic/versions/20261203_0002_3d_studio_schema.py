"""Add 3D Construction Studio tables."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261203_0002"
down_revision: Union[str, None] = "20261129_0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_COMPAT = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "building_configurations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("house_plan_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("unit_system", sa.String(length=16), nullable=False),
        sa.Column("config_json", JSON_COMPAT, nullable=False),
        sa.Column("is_preliminary", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["house_plan_id"], ["house_plans.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_building_configurations_house_plan_id"), "building_configurations", ["house_plan_id"], unique=False)
    op.create_index(op.f("ix_building_configurations_project_id"), "building_configurations", ["project_id"], unique=False)
    op.create_index(op.f("ix_building_configurations_user_id"), "building_configurations", ["user_id"], unique=False)

    op.create_table(
        "site_models",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("configuration_id", sa.Uuid(), nullable=False),
        sa.Column("plot_length_ft", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("plot_width_ft", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("plot_area_sqft", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("orientation", sa.String(length=24), nullable=False),
        sa.Column("road_facing_direction", sa.String(length=24), nullable=False),
        sa.Column("site_geometry_json", JSON_COMPAT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["configuration_id"], ["building_configurations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_site_models_configuration_id"), "site_models", ["configuration_id"], unique=False)

    op.create_table(
        "building_models",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("configuration_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("num_floors", sa.Integer(), nullable=False),
        sa.Column("building_width_ft", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("building_length_ft", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("roof_type", sa.String(length=32), nullable=False),
        sa.Column("exterior_style", sa.String(length=48), nullable=False),
        sa.Column("metadata_json", JSON_COMPAT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["configuration_id"], ["building_configurations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_building_models_configuration_id"), "building_models", ["configuration_id"], unique=False)
    op.create_index(op.f("ix_building_models_project_id"), "building_models", ["project_id"], unique=False)
    op.create_index(op.f("ix_building_models_user_id"), "building_models", ["user_id"], unique=False)

    op.create_table(
        "building_floors",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("building_model_id", sa.Uuid(), nullable=False),
        sa.Column("floor_number", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(length=64), nullable=False),
        sa.Column("elevation_ft", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("floor_height_ft", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("slab_area_sqft", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["building_model_id"], ["building_models.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_building_floors_building_model_id"), "building_floors", ["building_model_id"], unique=False)

    op.create_table(
        "building_rooms",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("floor_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("room_type", sa.String(length=40), nullable=False),
        sa.Column("width_ft", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("length_ft", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("height_ft", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("position_x_ft", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("position_y_ft", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("room_metadata_json", JSON_COMPAT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["floor_id"], ["building_floors.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_building_rooms_floor_id"), "building_rooms", ["floor_id"], unique=False)

    op.create_table(
        "building_components",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("building_model_id", sa.Uuid(), nullable=False),
        sa.Column("floor_number", sa.Integer(), nullable=False),
        sa.Column("component_type", sa.String(length=48), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("material_key", sa.String(length=48), nullable=False),
        sa.Column("stage_number", sa.Integer(), nullable=False),
        sa.Column("geometry_json", JSON_COMPAT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["building_model_id"], ["building_models.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_building_components_building_model_id"), "building_components", ["building_model_id"], unique=False)
    op.create_index(op.f("ix_building_components_component_type"), "building_components", ["component_type"], unique=False)
    op.create_index(op.f("ix_building_components_stage_number"), "building_components", ["stage_number"], unique=False)

    op.create_table(
        "construction_simulation_stages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("building_model_id", sa.Uuid(), nullable=False),
        sa.Column("stage_number", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("visual_state_json", JSON_COMPAT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["building_model_id"], ["building_models.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_construction_simulation_stages_building_model_id"), "construction_simulation_stages", ["building_model_id"], unique=False)

    op.create_table(
        "construction_progress",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("building_model_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("current_stage_number", sa.Integer(), nullable=False),
        sa.Column("completed_stages_json", JSON_COMPAT, nullable=False),
        sa.Column("completion_pct", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["building_model_id"], ["building_models.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_construction_progress_building_model_id"), "construction_progress", ["building_model_id"], unique=False)
    op.create_index(op.f("ix_construction_progress_project_id"), "construction_progress", ["project_id"], unique=False)

    op.create_table(
        "model_assets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("building_model_id", sa.Uuid(), nullable=False),
        sa.Column("asset_format", sa.String(length=16), nullable=False),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("metadata_json", JSON_COMPAT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["building_model_id"], ["building_models.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_model_assets_building_model_id"), "model_assets", ["building_model_id"], unique=False)

    op.create_table(
        "model_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("configuration_id", sa.Uuid(), nullable=False),
        sa.Column("building_model_id", sa.Uuid(), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("change_summary", sa.String(length=255), nullable=False),
        sa.Column("snapshot_json", JSON_COMPAT, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["building_model_id"], ["building_models.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["configuration_id"], ["building_configurations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_model_versions_building_model_id"), "model_versions", ["building_model_id"], unique=False)
    op.create_index(op.f("ix_model_versions_configuration_id"), "model_versions", ["configuration_id"], unique=False)


def downgrade() -> None:
    op.drop_table("model_versions")
    op.drop_table("model_assets")
    op.drop_table("construction_progress")
    op.drop_table("construction_simulation_stages")
    op.drop_table("building_components")
    op.drop_table("building_rooms")
    op.drop_table("building_floors")
    op.drop_table("building_models")
    op.drop_table("site_models")
    op.drop_table("building_configurations")
