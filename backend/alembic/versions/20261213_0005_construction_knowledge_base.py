"""Add PostgreSQL construction knowledge base and retrieval log tables."""
from typing import Sequence, Union
import uuid

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from app.data.construction_knowledge_seed import CONSTRUCTION_KNOWLEDGE_SEED

revision: str = "20261213_0005"
down_revision: Union[str, None] = "20261204_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_COMPAT = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

FTS_EXPRESSION_SQL = (
    "to_tsvector('english', "
    "coalesce(category, '') || ' ' || "
    "coalesce(topic, '') || ' ' || "
    "coalesce(stage_name, '') || ' ' || "
    "coalesce(applicable_region, '') || ' ' || "
    "coalesce(summary, '') || ' ' || "
    "coalesce(detailed_guidance, ''))"
)


def upgrade() -> None:
    op.create_table(
        "construction_knowledge_entries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("topic", sa.String(length=180), nullable=False),
        sa.Column("stage_name", sa.String(length=120), server_default="", nullable=False),
        sa.Column(
            "applicable_region",
            sa.String(length=120),
            server_default="General Residential (Conceptual)",
            nullable=False,
        ),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("detailed_guidance", sa.Text(), nullable=False),
        sa.Column("checklist_items_json", JSON_COMPAT, nullable=False),
        sa.Column("keywords_json", JSON_COMPAT, nullable=False),
        sa.Column("assumptions_json", JSON_COMPAT, nullable=False),
        sa.Column("source_reference", sa.String(length=255), nullable=False),
        sa.Column(
            "verification_status",
            sa.String(length=48),
            server_default="conceptual_guidance",
            nullable=False,
        ),
        sa.Column("engineering_disclaimer", sa.Text(), nullable=False),
        sa.Column(
            "requires_professional_verification",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_construction_knowledge_entries_applicable_region"),
        "construction_knowledge_entries",
        ["applicable_region"],
        unique=False,
    )
    op.create_index(
        op.f("ix_construction_knowledge_entries_category"),
        "construction_knowledge_entries",
        ["category"],
        unique=False,
    )
    op.create_index(
        op.f("ix_construction_knowledge_entries_is_active"),
        "construction_knowledge_entries",
        ["is_active"],
        unique=False,
    )
    op.create_index(
        op.f("ix_construction_knowledge_entries_slug"),
        "construction_knowledge_entries",
        ["slug"],
        unique=True,
    )
    op.create_index(
        op.f("ix_construction_knowledge_entries_stage_name"),
        "construction_knowledge_entries",
        ["stage_name"],
        unique=False,
    )
    op.create_index(
        op.f("ix_construction_knowledge_entries_verification_status"),
        "construction_knowledge_entries",
        ["verification_status"],
        unique=False,
    )

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute(
            f"CREATE INDEX ix_construction_knowledge_entries_fts_gin "
            f"ON construction_knowledge_entries USING gin ({FTS_EXPRESSION_SQL})"
        )

    op.create_table(
        "knowledge_retrieval_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("query_text", sa.Text(), nullable=False),
        sa.Column("category_filter", sa.String(length=64), nullable=True),
        sa.Column("stage_filter", sa.String(length=120), nullable=True),
        sa.Column("matched_count", sa.Integer(), nullable=False),
        sa.Column("top_entry_slug", sa.String(length=120), nullable=True),
        sa.Column("retrieval_mode", sa.String(length=48), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_knowledge_retrieval_logs_project_id"),
        "knowledge_retrieval_logs",
        ["project_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_knowledge_retrieval_logs_user_id"),
        "knowledge_retrieval_logs",
        ["user_id"],
        unique=False,
    )

    knowledge_table = sa.table(
        "construction_knowledge_entries",
        sa.column("id", sa.Uuid()),
        sa.column("slug", sa.String()),
        sa.column("category", sa.String()),
        sa.column("topic", sa.String()),
        sa.column("stage_name", sa.String()),
        sa.column("applicable_region", sa.String()),
        sa.column("summary", sa.Text()),
        sa.column("detailed_guidance", sa.Text()),
        sa.column("checklist_items_json", JSON_COMPAT),
        sa.column("keywords_json", JSON_COMPAT),
        sa.column("assumptions_json", JSON_COMPAT),
        sa.column("source_reference", sa.String()),
        sa.column("verification_status", sa.String()),
        sa.column("engineering_disclaimer", sa.Text()),
        sa.column("requires_professional_verification", sa.Boolean()),
        sa.column("is_active", sa.Boolean()),
    )
    seed_rows = [
        {
            "id": uuid.uuid4(),
            "slug": entry["slug"],
            "category": entry["category"],
            "topic": entry["topic"],
            "stage_name": entry.get("stage_name", ""),
            "applicable_region": entry.get("applicable_region", "General Residential (Conceptual)"),
            "summary": entry["summary"],
            "detailed_guidance": entry["detailed_guidance"],
            "checklist_items_json": entry.get("checklist_items_json", []),
            "keywords_json": entry.get("keywords_json", []),
            "assumptions_json": entry.get("assumptions_json", []),
            "source_reference": entry["source_reference"],
            "verification_status": entry.get("verification_status", "conceptual_guidance"),
            "engineering_disclaimer": entry["engineering_disclaimer"],
            "requires_professional_verification": entry.get("requires_professional_verification", True),
            "is_active": True,
        }
        for entry in CONSTRUCTION_KNOWLEDGE_SEED
    ]
    op.bulk_insert(knowledge_table, seed_rows)


def downgrade() -> None:
    op.drop_index(op.f("ix_knowledge_retrieval_logs_user_id"), table_name="knowledge_retrieval_logs")
    op.drop_index(op.f("ix_knowledge_retrieval_logs_project_id"), table_name="knowledge_retrieval_logs")
    op.drop_table("knowledge_retrieval_logs")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("DROP INDEX IF EXISTS ix_construction_knowledge_entries_fts_gin")

    op.drop_index(
        op.f("ix_construction_knowledge_entries_verification_status"),
        table_name="construction_knowledge_entries",
    )
    op.drop_index(op.f("ix_construction_knowledge_entries_stage_name"), table_name="construction_knowledge_entries")
    op.drop_index(op.f("ix_construction_knowledge_entries_slug"), table_name="construction_knowledge_entries")
    op.drop_index(op.f("ix_construction_knowledge_entries_is_active"), table_name="construction_knowledge_entries")
    op.drop_index(op.f("ix_construction_knowledge_entries_category"), table_name="construction_knowledge_entries")
    op.drop_index(
        op.f("ix_construction_knowledge_entries_applicable_region"),
        table_name="construction_knowledge_entries",
    )
    op.drop_table("construction_knowledge_entries")
