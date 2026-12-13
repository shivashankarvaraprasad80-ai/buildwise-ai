from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1 import (
    ai_assistant,
    auth,
    cost_estimates,
    dashboard,
    house_plans,
    knowledge,
    materials,
    monitoring,
    projects,
    studio_3d,
)
from app.core.config import get_settings
from app.db.session import get_db

api_router = APIRouter()


@api_router.get("/health", tags=["Health"])
def health_check(response: Response, db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    db_connected = False
    db_error = None
    try:
        db.execute(text("SELECT 1"))
        db_connected = True
    except SQLAlchemyError as exc:
        response.status_code = 503
        db_error = str(exc.orig).splitlines()[0] if getattr(exc, "orig", None) else "Database connection failed"

    return {
        "status": "ok" if db_connected else "degraded",
        "environment": settings.APP_ENV,
        "database": "connected" if db_connected else "disconnected",
        "database_placeholder_password": settings.has_placeholder_db_password,
        "jwt_configured": settings.has_secure_jwt_secret,
        "intelligence_mode": "knowledge_base_deterministic_cv",
        "knowledge_base_ready": True,
        "llm_free": True,
        "storage_backend": "local",
        "storage_configured": settings.is_storage_configured,
        "smtp_configured": settings.is_smtp_configured,
        **({"database_error": db_error} if db_error else {}),
    }


api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(projects.router)
api_router.include_router(house_plans.router)
api_router.include_router(cost_estimates.router)
api_router.include_router(materials.router)
api_router.include_router(knowledge.router)
api_router.include_router(ai_assistant.router)
api_router.include_router(monitoring.router)
api_router.include_router(studio_3d.router)
