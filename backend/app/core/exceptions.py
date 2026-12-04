import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

logger = logging.getLogger(__name__)


class AppException(Exception):
    """Domain-level error mapped to structured HTTP responses."""

    def __init__(self, status_code: int, detail: str, code: str = "app_error"):
        self.status_code = status_code
        self.detail = detail
        self.code = code
        super().__init__(detail)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppException)
    async def app_exception_handler(_: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "code": exc.code},
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        safe_errors = jsonable_encoder(exc.errors(), custom_encoder={Exception: str})
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Validation failed for request payload.",
                "code": "validation_error",
                "errors": safe_errors,
            },
        )

    @app.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(_: Request, exc: SQLAlchemyError) -> JSONResponse:
        orig = str(getattr(exc, "orig", exc)).splitlines()[0]
        if "password authentication failed" in orig.lower():
            detail = "PostgreSQL authentication failed. Update DATABASE_URL in backend/.env with your actual postgres password and restart the backend."
        elif "does not exist" in orig.lower() and "database" in orig.lower():
            detail = "PostgreSQL database 'buildwise_ai' does not exist yet. Create it and run 'python -m alembic upgrade head'."
        elif "does not exist" in orig.lower() and "relation" in orig.lower():
            detail = "Database tables are missing. Run 'python -m alembic upgrade head' in backend/."
        else:
            detail = f"Database error: {orig}"
        return JSONResponse(
            status_code=503,
            content={"detail": detail, "code": "database_unavailable"},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(_: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled backend exception (%s)", exc.__class__.__name__)
        return JSONResponse(
            status_code=500,
            content={
                "detail": "An internal server error occurred. Please try again later.",
                "code": "internal_server_error",
            },
        )
