import uuid

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy.orm import Session

from app.core.exceptions import AppException
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.project import Project
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials:
        raise AppException(status_code=401, detail="Authentication credentials required.", code="unauthorized")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = uuid.UUID(str(payload.get("sub")))
    except (jwt.PyJWTError, ValueError):
        raise AppException(status_code=401, detail="Invalid or expired access token.", code="invalid_token")

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise AppException(status_code=401, detail="User account not found or inactive.", code="unauthorized")
    return user


def get_owned_project(
    project_id: uuid.UUID,
    db: Session,
    current_user: User,
) -> Project:
    project = db.get(Project, project_id)
    if not project or project.user_id != current_user.id:
        raise AppException(status_code=404, detail="Construction project not found.", code="project_not_found")
    return project
