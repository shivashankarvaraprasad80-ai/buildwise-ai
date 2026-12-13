"""BuildWise AI Assistant Orchestrator (Strictly LLM-Free).

All assistant responses are produced exclusively from:
- Rule-based NLP intent classification & parameter extraction (deterministic_assistant.py)
- PostgreSQL Construction Knowledge Base & Full-Text Search (knowledge_service.py)
- Deterministic Engineering & Cost Calculation Engines (cost_engine, material_engine, planning_engine)
- User-scoped PostgreSQL project analytics and template-based response generation
"""

import uuid

from sqlalchemy.orm import Session

from app.models.project import Project
from app.services.deterministic_assistant import (
    compose_knowledge_rag_reply,
    route_deterministic_intent,
)


async def generate_assistant_reply(
    db: Session,
    user_id: uuid.UUID,
    session_id: uuid.UUID,
    user_message: str,
    project: Project | None,
) -> tuple[str, dict]:
    """Generate a deterministic, knowledge-grounded reply with zero LLM calls."""
    _ = session_id
    deterministic_reply, deterministic_meta = route_deterministic_intent(
        db,
        user_id=user_id,
        user_message=user_message,
        project=project,
    )
    if deterministic_reply is not None:
        return deterministic_reply, deterministic_meta

    search_result = deterministic_meta.get("knowledge_search") or {}
    return compose_knowledge_rag_reply(search_result=search_result, project=project)
