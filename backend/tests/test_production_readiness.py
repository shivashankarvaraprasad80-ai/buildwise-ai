from io import BytesIO
import json
from types import SimpleNamespace

from fastapi.testclient import TestClient
from PIL import Image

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

    s2 = Settings(DATABASE_URL="postgresql://user:pass@host:5432/db")
    assert s2.DATABASE_URL == "postgresql+psycopg://user:pass@host:5432/db"


def test_health_endpoint_exposes_readiness_without_secrets(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["database"] == "connected"
    assert "storage_backend" in body
    assert "storage_configured" in body
    assert "environment" in body
    serialized = json.dumps(body)
    assert "postgres" not in serialized.lower()
    assert "aiza" not in serialized.lower()


def test_s3_object_storage_upload_read_analyse_pdf_and_delete(
    client: TestClient, auth_headers: dict[str, str], monkeypatch
):
    fake_bucket: dict[str, tuple[bytes, str]] = {}

    class FakeBody:
        def __init__(self, data: bytes):
            self._data = data

        def read(self) -> bytes:
            return self._data

    class FakeS3Client:
        def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str):
            assert Bucket == "buildwise-prod-photos"
            fake_bucket[Key] = (Body, ContentType)

        def get_object(self, *, Bucket: str, Key: str):
            assert Bucket == "buildwise-prod-photos"
            if Key not in fake_bucket:
                raise KeyError("NoSuchKey")
            return {"Body": FakeBody(fake_bucket[Key][0])}

        def delete_object(self, *, Bucket: str, Key: str):
            assert Bucket == "buildwise-prod-photos"
            fake_bucket.pop(Key, None)

    monkeypatch.setenv("STORAGE_BACKEND", "s3")
    monkeypatch.setenv("S3_BUCKET", "buildwise-prod-photos")
    monkeypatch.setenv("S3_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("S3_SECRET_ACCESS_KEY", "test-secret")
    monkeypatch.setenv("LLM_API_KEY", "test-vision-key")
    get_settings.cache_clear()

    monkeypatch.setattr("app.services.storage_service._get_s3_client", lambda: FakeS3Client())

    proj = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "name": "Cloud Storage Test Project",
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
        data={"caption": "S3 Footing Photo", "location_note": "West Grid"},
        files={"file": ("west_footing.jpg", BytesIO(img_bytes), "image/jpeg")},
    )
    assert up.status_code == 201
    photo_id = up.json()["id"]
    assert len(fake_bucket) == 1

    # Download via authenticated endpoint
    fetched = client.get(f"/api/v1/photos/{photo_id}/file", headers=auth_headers)
    assert fetched.status_code == 200
    assert fetched.content == img_bytes

    # Cross-user access blocked
    other = client.post(
        "/api/v1/auth/register",
        json={
            "email": "s3_other@buildwise.ai",
            "full_name": "Other User",
            "password": "OtherPassword123!",
            "role": "homeowner",
        },
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    assert client.get(f"/api/v1/photos/{photo_id}/file", headers=other_headers).status_code == 404

    # AI analysis reads directly from S3 object storage
    class FakeResponse:
        status_code = 200

        def json(self):
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "detected_activities": ["Footing shuttering visible"],
                                            "suggested_stage_name": "Foundation & Plinth Beam",
                                            "materials_equipment": ["Timber formwork"],
                                            "visual_observations": ["Clean excavation pit"],
                                            "concerns": [],
                                            "suggested_next_actions": ["Verify footing dimensions on site"],
                                            "progress_summary": "Footing formwork visible; requires engineer check.",
                                            "confidence_level": "medium",
                                            "is_image_unclear": False,
                                            "uncertainty_note": "Cannot verify rebar cover from photo.",
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            }

    class FakeAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr("app.services.vision_monitoring_service.httpx.AsyncClient", FakeAsyncClient)
    an = client.post(f"/api/v1/photos/{photo_id}/analyse", headers=auth_headers)
    assert an.status_code == 201

    # PDF generation embeds S3 thumbnail cleanly
    pdf = client.get(f"/api/v1/projects/{project_id}/report/pdf", headers=auth_headers)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")

    # Deleting photo removes object from S3 bucket
    deleted = client.delete(f"/api/v1/photos/{photo_id}", headers=auth_headers)
    assert deleted.status_code == 204
    assert len(fake_bucket) == 0
