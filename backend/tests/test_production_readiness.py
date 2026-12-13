from io import BytesIO
import json
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
import yaml

from app.core.config import Settings, get_settings


def _jpeg_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (180, 120), (190, 95, 50)).save(buf, format="JPEG")
    return buf.getvalue()


def test_production_database_url_and_cors_normalization():
    s = Settings(
        DATABASE_URL="postgres://user:pass@db.render.com:5432/buildwise_ai",
        FRONTEND_APP_URL="https://buildwise.vercel.app/",
        BACKEND_CORS_ORIGINS="https://custom.buildwise.com/ , http://localhost:5173",
    )
    assert s.DATABASE_URL == "postgresql+psycopg://user:pass@db.render.com:5432/buildwise_ai"
    assert s.cors_origins_list == [
        "https://custom.buildwise.com",
        "http://localhost:5173",
        "https://buildwise.vercel.app",
    ]
    assert s.is_smtp_configured is False

    s2 = Settings(DATABASE_URL="postgresql://user:pass@host:5432/db")
    assert s2.DATABASE_URL == "postgresql+psycopg://user:pass@host:5432/db"


def test_render_yaml_has_no_s3_or_r2_requirements_and_has_fastapi_and_postgres():
    render_path = Path(__file__).resolve().parents[2] / "render.yaml"
    data = yaml.safe_load(render_path.read_text(encoding="utf-8"))

    assert len(data["services"]) == 1
    svc = data["services"][0]
    assert svc["name"] == "buildwise-ai-api"
    assert svc["rootDir"] == "backend"
    assert "alembic upgrade head" in svc["startCommand"]
    assert "uvicorn app.main:app" in svc["startCommand"]
    assert svc["healthCheckPath"] == "/api/v1/health"

    env_keys = {item["key"] for item in svc["envVars"]}
    for forbidden in (
        "S3_BUCKET",
        "S3_ENDPOINT_URL",
        "S3_ACCESS_KEY_ID",
        "S3_SECRET_ACCESS_KEY",
        "STORAGE_BACKEND",
        "LLM_API_KEY",
        "LLM_PROVIDER",
        "LLM_MODEL",
        "GEMINI_API_KEY",
    ):
        assert forbidden not in env_keys
    for required in ("DATABASE_URL", "FRONTEND_APP_URL", "BACKEND_CORS_ORIGINS", "UPLOAD_DIR"):
        assert required in env_keys

    assert len(data["databases"]) == 1
    assert data["databases"][0]["name"] == "buildwise-ai-db"


def test_health_endpoint_exposes_readiness_without_secrets(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert body["intelligence_mode"] == "knowledge_base_deterministic_cv"
    assert body["knowledge_base_ready"] is True
    assert body["llm_free"] is True
    assert body["storage_backend"] == "local"
    assert body["storage_configured"] is True
    assert "environment" in body
    serialized = json.dumps(body)
    assert "postgres" not in serialized.lower()
    assert "aiza" not in serialized.lower()


def test_local_backend_photo_storage_and_missing_file_graceful_handling(
    client: TestClient, auth_headers: dict[str, str]
):

    proj = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "name": "Local Storage Test Project",
            "location": "Bengaluru",
            "status": "in_progress",
            "plot_area_sqft": 1500,
            "built_up_area_sqft": 1800,
            "quality_tier": "standard",
            "estimated_budget": 2500000,
            "initialize_default_stages": True,
        },
    )
    assert proj.status_code == 201
    project_id = proj.json()["id"]

    img_bytes = _jpeg_bytes()
    up = client.post(
        f"/api/v1/projects/{project_id}/photos",
        headers=auth_headers,
        data={"caption": "Local Footing Photo", "location_note": "West Grid"},
        files={"file": ("west_footing.jpg", BytesIO(img_bytes), "image/jpeg")},
    )
    assert up.status_code == 201
    photo_id = up.json()["id"]

    # Download via authenticated endpoint
    fetched = client.get(f"/api/v1/photos/{photo_id}/file", headers=auth_headers)
    assert fetched.status_code == 200
    assert fetched.content == img_bytes

    # Cross-user access blocked
    other = client.post(
        "/api/v1/auth/register",
        json={
            "email": "local_other@buildwise.ai",
            "full_name": "Other User",
            "password": "OtherPassword123!",
            "role": "homeowner",
        },
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    assert client.get(f"/api/v1/photos/{photo_id}/file", headers=other_headers).status_code == 404

    # Automated CV photo analysis reads directly from local upload directory (zero LLM)
    an = client.post(f"/api/v1/photos/{photo_id}/analyse", headers=auth_headers)
    assert an.status_code == 201
    assert an.json()["model_name"] == "buildwise-cv-kb-v1"

    # PDF generation embeds thumbnail cleanly
    pdf = client.get(f"/api/v1/projects/{project_id}/report/pdf", headers=auth_headers)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

    # Simulate ephemeral container file disappearance -> handles missing file gracefully (404 + PDF still succeeds)
    for f in get_settings().upload_path.iterdir():
        if f.is_file():
            f.unlink()

    missing_get = client.get(f"/api/v1/photos/{photo_id}/file", headers=auth_headers)
    assert missing_get.status_code == 404
    assert missing_get.json()["code"] == "file_missing"

    pdf_missing_thumb = client.get(f"/api/v1/projects/{project_id}/report/pdf", headers=auth_headers)
    assert pdf_missing_thumb.status_code == 200
    assert pdf_missing_thumb.content.startswith(b"%PDF")

    deleted = client.delete(f"/api/v1/photos/{photo_id}", headers=auth_headers)
    assert deleted.status_code == 204
