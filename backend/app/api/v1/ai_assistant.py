import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.config import get_settings
from app.core.exceptions import AppException
from app.db.session import get_db
from app.models.chat import ChatHistory
from app.models.user import User
from app.schemas.chat import (
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ChatSessionSummary,
)
from app.services.ai_service import generate_assistant_reply

router = APIRouter(prefix="/assistant", tags=["Module 4: BuildWise AI Assistant"])


@router.get("/status")
def get_assistant_status(_: User = Depends(get_current_user)) -> dict:
    return {
        "configured": True,
        "external_llm_configured": False,
        "llm_free_mode": True,
        "independent_mode_ready": True,
        "knowledge_base_ready": True,
        "deterministic_engines_ready": True,
        "provider": "internal_rule_engine",
        "model": "pg-fts-deterministic-v1",
    }


def _assert_session_ownership(db: Session, session_id: uuid.UUID, user_id: uuid.UUID) -> None:
    foreign_row = db.scalar(
        select(ChatHistory.id)
        .where(ChatHistory.session_id == session_id, ChatHistory.user_id != user_id)
        .limit(1)
    )
    if foreign_row is not None:
        raise AppException(status_code=404, detail="Conversation session not found.", code="session_not_found")


@router.post("/chat", response_model=ChatResponse)
async def chat_with_assistant(
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ChatResponse:
    project = (
        get_owned_project(payload.project_id, db, current_user)
        if payload.project_id
        else None
    )
    session_id = payload.session_id or uuid.uuid4()
    if payload.session_id:
        _assert_session_ownership(db, session_id, current_user.id)

    reply_text, metadata = await generate_assistant_reply(
        db=db,
        user_id=current_user.id,
        session_id=session_id,
        user_message=payload.message.strip(),
        project=project,
    )

    user_msg = ChatHistory(
        user_id=current_user.id,
        project_id=project.id if project else None,
        session_id=session_id,
        role="user",
        content=payload.message.strip(),
        metadata_json={},
    )
    assistant_msg = ChatHistory(
        user_id=current_user.id,
        project_id=project.id if project else None,
        session_id=session_id,
        role="assistant",
        content=reply_text,
        metadata_json=metadata,
    )
    db.add(user_msg)
    db.add(assistant_msg)
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatResponse(
        session_id=session_id,
        user_message=ChatMessageResponse.model_validate(user_msg),
        assistant_message=ChatMessageResponse.model_validate(assistant_msg),
    )


@router.get("/sessions", response_model=list[ChatSessionSummary])
def list_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatSessionSummary]:
    rows = db.scalars(
        select(ChatHistory)
        .where(ChatHistory.user_id == current_user.id)
        .order_by(ChatHistory.created_at.desc())
    ).all()

    grouped: dict[uuid.UUID, dict] = {}
    for row in rows:
        if row.session_id not in grouped:
            grouped[row.session_id] = {
                "session_id": row.session_id,
                "project_id": row.project_id,
                "last_message": row.content[:100],
                "has_user_preview": row.role == "user",
                "message_count": 1,
                "updated_at": row.created_at,
            }
        else:
            grouped[row.session_id]["message_count"] += 1
            if row.role == "user" and not grouped[row.session_id]["has_user_preview"]:
                grouped[row.session_id]["last_message"] = row.content[:100]
                grouped[row.session_id]["has_user_preview"] = True

    return [
        ChatSessionSummary(
            session_id=val["session_id"],
            project_id=val["project_id"],
            last_message=val["last_message"],
            message_count=val["message_count"],
            updated_at=val["updated_at"],
        )
        for val in grouped.values()
    ]


@router.get("/sessions/{session_id}", response_model=list[ChatMessageResponse])
def get_session_messages(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ChatHistory]:
    _assert_session_ownership(db, session_id, current_user.id)
    return list(
        db.scalars(
            select(ChatHistory)
            .where(ChatHistory.user_id == current_user.id, ChatHistory.session_id == session_id)
            .order_by(ChatHistory.created_at.asc())
        ).all()
    )


@router.delete("/sessions")
def delete_all_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, int]:
    """Delete all AI Assistant conversation history belonging to the authenticated user."""
    session_ids = db.scalars(
        select(ChatHistory.session_id)
        .where(ChatHistory.user_id == current_user.id)
        .distinct()
    ).all()
    if not session_ids:
        return {"deleted_sessions": 0, "deleted_messages": 0}

    result = db.execute(
        delete(ChatHistory).where(ChatHistory.user_id == current_user.id)
    )
    db.commit()
    return {
        "deleted_sessions": len(session_ids),
        "deleted_messages": int(result.rowcount or 0),
    }


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(
    session_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    _assert_session_ownership(db, session_id, current_user.id)
    result = db.execute(
        delete(ChatHistory).where(
            ChatHistory.user_id == current_user.id, ChatHistory.session_id == session_id
        )
    )
    if (result.rowcount or 0) == 0:
        raise AppException(
            status_code=404,
            detail="Conversation session not found.",
            code="session_not_found",
        )
    db.commit()
