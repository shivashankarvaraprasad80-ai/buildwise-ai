from collections import defaultdict
import logging
from threading import Lock
import time

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import register_exception_handlers

logger = logging.getLogger("buildwise")

_rate_lock = Lock()
_rate_buckets: dict[str, list[float]] = defaultdict(list)


def _check_rate_limit(bucket_key: str, limit: int, window_seconds: int = 60) -> bool:
    now = time.monotonic()
    with _rate_lock:
        recent = [ts for ts in _rate_buckets[bucket_key] if now - ts < window_seconds]
        if len(recent) >= limit:
            _rate_buckets[bucket_key] = recent
            return False
        recent.append(now)
        _rate_buckets[bucket_key] = recent
        return True


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(
        level=logging.INFO if settings.is_production else logging.DEBUG,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )

    if settings.is_production and not settings.has_secure_jwt_secret:
        logger.warning("Production environment detected without a strong JWT_SECRET_KEY.")

    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="BuildWise AI — Intelligent Construction Planning & Monitoring API",
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        cfg = get_settings()
        forwarded_for = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        client_ip = forwarded_for or (request.client.host if request.client else "unknown")
        if (
            cfg.RATE_LIMIT_ENABLED
            and client_ip != "testclient"
            and request.method in ("POST", "PATCH", "DELETE")
        ):
            path = request.url.path
            if path.startswith(f"{cfg.API_V1_PREFIX}/auth/"):
                if not _check_rate_limit(f"auth:{client_ip}", cfg.RATE_LIMIT_AUTH_PER_MIN):
                    return JSONResponse(
                        status_code=429,
                        content={
                            "detail": "Too many authentication requests. Please try again in a minute.",
                            "code": "rate_limit_exceeded",
                        },
                    )
            elif (
                path.startswith(f"{cfg.API_V1_PREFIX}/assistant/")
                or path.endswith("/analyse")
                or path.endswith("/photos/compare")
            ):
                if not _check_rate_limit(f"ai:{client_ip}", cfg.RATE_LIMIT_AI_PER_MIN):
                    return JSONResponse(
                        status_code=429,
                        content={
                            "detail": "Too many AI requests. Please wait briefly and try again.",
                            "code": "rate_limit_exceeded",
                        },
                    )
        return await call_next(request)

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
