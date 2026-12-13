from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    category: str
    topic: str
    stage_name: str
    applicable_region: str
    summary: str
    detailed_guidance: str
    checklist_items_json: list[str]
    keywords_json: list[str]
    assumptions_json: list[str]
    source_reference: str
    verification_status: str
    engineering_disclaimer: str
    requires_professional_verification: bool
    relevance_score: float = 0.0


class KnowledgeCategorySummary(BaseModel):
    category: str
    entry_count: int
    sample_topics: list[str]


class KnowledgeSearchResponse(BaseModel):
    query: str
    retrieval_mode: str
    sufficient: bool
    total_matches: int
    missing_information_note: str | None = None
    disclaimer: str
    results: list[KnowledgeEntryResponse]


class KnowledgeCategoriesResponse(BaseModel):
    categories: list[KnowledgeCategorySummary]
    stages: list[str]
    regions: list[str]


class KnowledgeRetrievalLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID | None
    query_text: str
    category_filter: str | None
    stage_filter: str | None
    matched_count: int
    top_entry_slug: str | None
    retrieval_mode: str
    created_at: datetime
