from pathlib import Path
import uuid

from app.core.config import get_settings


def save_photo_bytes(
    *,
    project_id: uuid.UUID,
    ext: str,
    content: bytes,
    mime_type: str,
) -> str:
    """Persist photograph bytes to the configured backend upload directory."""
    _ = mime_type
    settings = get_settings()
    filename = f"{project_id}_{uuid.uuid4().hex}{ext}"
    target_path = settings.upload_path / filename
    target_path.write_bytes(content)
    return filename


def read_photo_bytes(storage_path: str) -> bytes | None:
    """Retrieve photograph bytes from the backend upload directory, returning None if missing."""
    if not storage_path:
        return None
    file_path: Path = get_settings().upload_path / storage_path
    if not file_path.is_file():
        return None
    return file_path.read_bytes()


def delete_photo_object(storage_path: str) -> None:
    """Remove photograph file from the backend upload directory if present."""
    if not storage_path:
        return
    file_path = get_settings().upload_path / storage_path
    if file_path.exists():
        file_path.unlink(missing_ok=True)
