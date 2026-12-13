import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.knowledge import KnowledgeRetrievalLog
from app.models.user import User
from app.schemas.knowledge import (
    KnowledgeCategoriesResponse,
    KnowledgeEntryResponse,
    KnowledgeRetrievalLogResponse,
    KnowledgeSearchResponse,
)
from app.services.knowledge_service import (
    get_knowledge_entry,
    list_knowledge_categories,
    search_construction_knowledge,
    serialize_knowledge_entry,
)

router = APIRouter(prefix="/knowledge", tags=["Construction Knowledge Base"])


@router.get("/categories", response_model=KnowledgeCategoriesResponse)
def get_knowledge_categories(
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return list_knowledge_categories(db)


@router.get("/search", response_model=KnowledgeSearchResponse)
def search_knowledge(
    q: str = Query(default="", max_length=500),
    category: str | None = Query(default=None, max_length=64),
    stage_name: str | None = Query(default=None, max_length=120),
    region: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=5, ge=1, le=20),
    project_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    if not q.strip() and not category and not stage_name and not region:
        raise AppException(
            status_code=400,
            detail="Provide a search query 'q' or at least one filter (category, stage_name, or region).",
            code="empty_knowledge_query",
        )
    if project_id:
        get_owned_project(project_id, db, current_user)

    return search_construction_knowledge(
        db,
        query=q,
        category=category,
        stage_name=stage_name,
        region=region,
        limit=limit,
        user_id=current_user.id,
        project_id=project_id,
    )


@router.get("/entries/{slug_or_id}", response_model=KnowledgeEntryResponse)
def get_knowledge_entry_detail(
    slug_or_id: str,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    entry = get_knowledge_entry(db, slug_or_id)
    if not entry:
        raise AppException(status_code=404, detail="Knowledge entry not found.", code="knowledge_not_found")
    return serialize_knowledge_entry(entry, relevance_score=1.0)


@router.get("/history", response_model=list[KnowledgeRetrievalLogResponse])
def list_knowledge_search_history(
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[KnowledgeRetrievalLog]:
    return list(
        db.scalars(
            select(KnowledgeRetrievalLog)
            .where(KnowledgeRetrievalLog.user_id == current_user.id)
            .order_by(KnowledgeRetrievalLog.created_at.desc())
            .limit(limit)
        ).all()
    )
