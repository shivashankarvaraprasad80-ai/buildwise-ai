from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    session_id: uuid.UUID | None = None
    project_id: uuid.UUID | None = None


class ChatMessageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    session_id: uuid.UUID
    project_id: uuid.UUID | None
    role: str
    content: str
    metadata_json: dict
    created_at: datetime


class ChatResponse(BaseModel):
    session_id: uuid.UUID
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse


class ChatSessionSummary(BaseModel):
    session_id: uuid.UUID
    project_id: uuid.UUID | None
    last_message: str
    message_count: int
    updated_at: datetime
