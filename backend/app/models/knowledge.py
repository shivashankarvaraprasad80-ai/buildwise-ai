import uuid

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, JSONBCompat, TimestampMixin, UUIDPrimaryKeyMixin


class ConstructionKnowledgeEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Structured construction knowledge base record stored in PostgreSQL."""

    __tablename__ = "construction_knowledge_entries"

    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    topic: Mapped[str] = mapped_column(String(180), nullable=False)
    stage_name: Mapped[str] = mapped_column(String(120), default="", index=True, nullable=False)
    applicable_region: Mapped[str] = mapped_column(
        String(120), default="General Residential (Conceptual)", index=True, nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    detailed_guidance: Mapped[str] = mapped_column(Text, nullable=False)
    checklist_items_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    keywords_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    assumptions_json: Mapped[list] = mapped_column(JSONBCompat, default=list, nullable=False)
    source_reference: Mapped[str] = mapped_column(String(255), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(48), default="conceptual_guidance", index=True, nullable=False
    )
    engineering_disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    requires_professional_verification: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)


class KnowledgeRetrievalLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """User-scoped retrieval log for construction knowledge queries."""

    __tablename__ = "knowledge_retrieval_logs"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("projects.id", ondelete="SET NULL"), index=True, nullable=True
    )
    query_text: Mapped[str] = mapped_column(Text, nullable=False)
    category_filter: Mapped[str | None] = mapped_column(String(64), nullable=True)
    stage_filter: Mapped[str | None] = mapped_column(String(120), nullable=True)
    matched_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    top_entry_slug: Mapped[str | None] = mapped_column(String(120), nullable=True)
    retrieval_mode: Mapped[str] = mapped_column(String(48), default="database_retrieval", nullable=False)

    user = relationship("User")
    project = relationship("Project")
