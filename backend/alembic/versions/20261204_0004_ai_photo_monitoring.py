"""Add AI photograph analyses, comparisons, and inspection location_note."""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261204_0004"
down_revision: Union[str, None] = "20261204_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_COMPAT = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.add_column(
        "uploaded_photographs",
        sa.Column("location_note", sa.String(length=160), server_default="", nullable=False),
    )

    op.create_table(
        "photo_ai_analyses",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("photograph_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("suggested_stage_id", sa.Uuid(), nullable=True),
        sa.Column("suggested_stage_name", sa.String(length=120), nullable=False),
        sa.Column("model_name", sa.String(length=80), nullable=False),
        sa.Column("confidence_level", sa.String(length=32), nullable=False),
        sa.Column("is_image_unclear", sa.Boolean(), nullable=False),
        sa.Column("uncertainty_note", sa.Text(), nullable=False),
        sa.Column("detected_activities_json", JSON_COMPAT, nullable=False),
        sa.Column("materials_equipment_json", JSON_COMPAT, nullable=False),
        sa.Column("visual_observations_json", JSON_COMPAT, nullable=False),
        sa.Column("concerns_json", JSON_COMPAT, nullable=False),
        sa.Column("suggested_next_actions_json", JSON_COMPAT, nullable=False),
        sa.Column("progress_summary", sa.Text(), nullable=False),
        sa.Column("analyzed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approval_status", sa.String(length=24), nullable=False),
        sa.Column("approved_stage_id", sa.Uuid(), nullable=True),
        sa.Column("approved_completion_pct", sa.Numeric(precision=5, scale=2), nullable=True),
        sa.Column("engineer_notes", sa.Text(), nullable=False),
        sa.Column("approved_by_user_id", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["approved_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["approved_stage_id"], ["construction_stages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["photograph_id"], ["uploaded_photographs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["suggested_stage_id"], ["construction_stages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_photo_ai_analyses_approval_status"), "photo_ai_analyses", ["approval_status"], unique=False)
    op.create_index(op.f("ix_photo_ai_analyses_photograph_id"), "photo_ai_analyses", ["photograph_id"], unique=False)
    op.create_index(op.f("ix_photo_ai_analyses_project_id"), "photo_ai_analyses", ["project_id"], unique=False)
    op.create_index(op.f("ix_photo_ai_analyses_user_id"), "photo_ai_analyses", ["user_id"], unique=False)

    op.create_table(
        "photo_comparisons",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("earlier_photo_id", sa.Uuid(), nullable=False),
        sa.Column("recent_photo_id", sa.Uuid(), nullable=False),
        sa.Column("model_name", sa.String(length=80), nullable=False),
        sa.Column("confidence_level", sa.String(length=32), nullable=False),
        sa.Column("visible_changes_json", JSON_COMPAT, nullable=False),
        sa.Column("unchanged_or_unclear_json", JSON_COMPAT, nullable=False),
        sa.Column("assumptions_limitations_json", JSON_COMPAT, nullable=False),
        sa.Column("potential_concerns_json", JSON_COMPAT, nullable=False),
        sa.Column("recommended_actions_json", JSON_COMPAT, nullable=False),
        sa.Column("comparison_summary", sa.Text(), nullable=False),
        sa.Column("compared_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["earlier_photo_id"], ["uploaded_photographs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["recent_photo_id"], ["uploaded_photographs.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_photo_comparisons_earlier_photo_id"), "photo_comparisons", ["earlier_photo_id"], unique=False)
    op.create_index(op.f("ix_photo_comparisons_project_id"), "photo_comparisons", ["project_id"], unique=False)
    op.create_index(op.f("ix_photo_comparisons_recent_photo_id"), "photo_comparisons", ["recent_photo_id"], unique=False)
    op.create_index(op.f("ix_photo_comparisons_user_id"), "photo_comparisons", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_photo_comparisons_user_id"), table_name="photo_comparisons")
    op.drop_index(op.f("ix_photo_comparisons_recent_photo_id"), table_name="photo_comparisons")
    op.drop_index(op.f("ix_photo_comparisons_project_id"), table_name="photo_comparisons")
    op.drop_index(op.f("ix_photo_comparisons_earlier_photo_id"), table_name="photo_comparisons")
    op.drop_table("photo_comparisons")

    op.drop_index(op.f("ix_photo_ai_analyses_user_id"), table_name="photo_ai_analyses")
    op.drop_index(op.f("ix_photo_ai_analyses_project_id"), table_name="photo_ai_analyses")
    op.drop_index(op.f("ix_photo_ai_analyses_photograph_id"), table_name="photo_ai_analyses")
    op.drop_index(op.f("ix_photo_ai_analyses_approval_status"), table_name="photo_ai_analyses")
    op.drop_table("photo_ai_analyses")

    op.drop_column("uploaded_photographs", "location_note")
