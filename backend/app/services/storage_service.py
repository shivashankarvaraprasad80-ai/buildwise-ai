import logging
from pathlib import Path
import uuid

from app.core.config import get_settings
from app.core.exceptions import AppException

logger = logging.getLogger(__name__)


def _get_s3_client():
    settings = get_settings()
    if not settings.is_storage_configured:
        raise AppException(
            status_code=503,
            detail=(
                "Cloud object storage (STORAGE_BACKEND=s3) is not configured. "
                "Set S3_BUCKET, S3_ACCESS_KEY_ID, and S3_SECRET_ACCESS_KEY."
            ),
            code="storage_not_configured",
        )
    try:
        import boto3
    except ImportError as exc:
        raise AppException(
            status_code=500,
            detail="boto3 is required for S3-compatible object storage.",
            code="storage_dependency_missing",
        ) from exc

    kwargs: dict = {
        "aws_access_key_id": settings.S3_ACCESS_KEY_ID.strip(),
        "aws_secret_access_key": settings.S3_SECRET_ACCESS_KEY.strip(),
        "region_name": settings.S3_REGION.strip() or "auto",
    }
    if settings.S3_ENDPOINT_URL.strip():
        kwargs["endpoint_url"] = settings.S3_ENDPOINT_URL.strip()
    return boto3.client("s3", **kwargs)


def save_photo_bytes(
    *,
    project_id: uuid.UUID,
    ext: str,
    content: bytes,
    mime_type: str,
) -> str:
    """Persist photograph bytes to S3-compatible object storage or local disk."""
    settings = get_settings()
    filename = f"{project_id}_{uuid.uuid4().hex}{ext}"

    if settings.STORAGE_BACKEND.lower().strip() == "s3":
        prefix = settings.S3_KEY_PREFIX.strip().strip("/")
        key = f"{prefix}/{project_id}/{filename}" if prefix else f"{project_id}/{filename}"
        client = _get_s3_client()
        try:
            client.put_object(
                Bucket=settings.S3_BUCKET.strip(),
                Key=key,
                Body=content,
                ContentType=mime_type,
            )
            return f"s3:{key}"
        except Exception as exc:
            logger.error("S3 upload failed (%s)", exc.__class__.__name__)
            raise AppException(
                status_code=502,
                detail="Failed to upload site photograph to cloud object storage.",
                code="storage_upload_failed",
            ) from exc

    target_path = settings.upload_path / filename
    target_path.write_bytes(content)
    return filename


def read_photo_bytes(storage_path: str) -> bytes | None:
    """Retrieve photograph bytes from S3-compatible object storage or local disk."""
    if not storage_path:
        return None

    if storage_path.startswith("s3:"):
        key = storage_path[3:]
        settings = get_settings()
        client = _get_s3_client()
        try:
            obj = client.get_object(Bucket=settings.S3_BUCKET.strip(), Key=key)
            return obj["Body"].read()
        except Exception as exc:
            err_code = getattr(exc, "response", {}).get("Error", {}).get("Code", "")
            if err_code in ("NoSuchKey", "404", "NotFound"):
                return None
            logger.error("S3 read failed (%s)", exc.__class__.__name__)
            raise AppException(
                status_code=502,
                detail="Failed to retrieve site photograph from cloud object storage.",
                code="storage_read_failed",
            ) from exc

    file_path: Path = get_settings().upload_path / storage_path
    if not file_path.is_file():
        return None
    return file_path.read_bytes()


def delete_photo_object(storage_path: str) -> None:
    """Remove photograph bytes from S3-compatible object storage or local disk."""
    if not storage_path:
        return

    if storage_path.startswith("s3:"):
        key = storage_path[3:]
        settings = get_settings()
        try:
            client = _get_s3_client()
            client.delete_object(Bucket=settings.S3_BUCKET.strip(), Key=key)
        except Exception as exc:
            logger.warning("S3 delete skipped/failed (%s)", exc.__class__.__name__)
        return

    file_path = get_settings().upload_path / storage_path
    if file_path.exists():
        file_path.unlink(missing_ok=True)
