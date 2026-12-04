from io import BytesIO
import json

from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import get_settings


def _make_real_jpeg_bytes(color=(220, 110, 40)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (240, 180), color).save(buf, format="JPEG")
    return buf.getvalue()


def _create_project(client: TestClient, auth_headers: dict[str, str]) -> str:
    res = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "name": "AI Photo Villa",
            "location": "Hyderabad, India",
            "status": "in_progress",
            "plot_area_sqft": 1800,
            "built_up_area_sqft": 2200,
            "quality_tier": "standard",
            "estimated_budget": 3000000,
            "initialize_default_stages": True,
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_ai_photo_monitoring_full_workflow(client: TestClient, auth_headers: dict[str, str], monkeypatch):
    project_id = _create_project(client, auth_headers)
    overview = client.get(f"/api/v1/projects/{project_id}/monitoring", headers=auth_headers)
    assert overview.status_code == 200
    stages = overview.json()["stages"]
    masonry_stage = next(s for s in stages if "Brickwork" in s["name"])

    # 1. Batch multi-photo upload with metadata (date, location_note, caption, stage)
    jpg_1 = _make_real_jpeg_bytes((180, 90, 50))
    jpg_2 = _make_real_jpeg_bytes((60, 130, 200))
    batch = client.post(
        f"/api/v1/projects/{project_id}/photos/batch",
        headers=auth_headers,
        data={
            "caption": "External wall inspection",
            "location_note": "North Elevation",
            "stage_id": masonry_stage["id"],
            "taken_at": "2026-12-01",
        },
        files=[
            ("files", ("wall_early.jpg", BytesIO(jpg_1), "image/jpeg")),
            ("files", ("wall_recent.jpg", BytesIO(jpg_2), "image/jpeg")),
        ],
    )
    assert batch.status_code == 201
    uploaded = batch.json()
    assert len(uploaded) == 2
    p1_id = uploaded[0]["id"]
    p2_id = uploaded[1]["id"]
    assert uploaded[0]["location_note"] == "North Elevation"
    assert uploaded[0]["taken_at"] == "2026-12-01"

    # Timeline filter: awaiting analysis returns both
    awaiting = client.get(
        f"/api/v1/projects/{project_id}/photos?analysis_status=awaiting",
        headers=auth_headers,
    )
    assert awaiting.status_code == 200
    assert len(awaiting.json()) == 2

    # 2. Unconfigured Gemini returns 503 clearly (never fake results)
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GOOGLE_API_KEY", "")
    get_settings.cache_clear()
    unconf = client.post(f"/api/v1/photos/{p1_id}/analyse", headers=auth_headers)
    assert unconf.status_code == 503

    # 3. Quota error (429) handled gracefully
    monkeypatch.setenv("LLM_API_KEY", "test-vision-key")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash")
    get_settings.cache_clear()

    class FakeResponse:
        def __init__(self, status_code: int, body: dict):
            self.status_code = status_code
            self._body = body

        def json(self):
            return self._body

    class QuotaClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return FakeResponse(429, {"error": {"message": "Quota exceeded"}})

    monkeypatch.setattr("app.services.vision_monitoring_service.httpx.AsyncClient", QuotaClient)
    quota_res = client.post(f"/api/v1/photos/{p1_id}/analyse", headers=auth_headers)
    assert quota_res.status_code == 429

    # 4. Successful Gemini Vision analysis (single photo + comparison)
    captured_calls = []

    class VisionSuccessClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None, **kwargs):
            captured_calls.append({"url": url, "headers": headers, "json": json})
            inline_count = sum(
                1 for part in json["contents"][0]["parts"] if isinstance(part, dict) and "inline_data" in part
            )
            if inline_count == 2:
                payload = {
                    "visible_changes": ["Additional masonry courses appear visible on the north wall."],
                    "unchanged_or_unclear": ["Interior partitions remain unobservable from this exterior angle."],
                    "assumptions_limitations": ["Differences in camera framing prevent measuring exact area."],
                    "potential_concerns": ["Verify mortar joint curing on newly laid courses."],
                    "recommended_actions": ["Inspect alignment and plumb line on site."],
                    "comparison_summary": "Exterior brickwork shows visible vertical progression between inspections; exact completion cannot be determined from photos alone.",
                    "confidence_level": "medium",
                }
            else:
                payload = {
                    "detected_activities": ["Brick masonry wall laying", "Scaffolding erected along facade"],
                    "suggested_stage_name": "Brickwork & Masonry",
                    "materials_equipment": ["Clay bricks", "Steel tubular scaffolding"],
                    "visual_observations": ["Multiple courses visible along perimeter wall."],
                    "concerns": ["Check loose brick stacking near scaffold edge."],
                    "suggested_next_actions": ["Engineer check of mortar curing and plumb."],
                    "progress_summary": "Visible brickwork masonry activity in progress with scaffolding present; engineer inspection required to verify workmanship.",
                    "confidence_level": "high",
                    "is_image_unclear": False,
                    "uncertainty_note": "Cannot verify mortar mix ratio or internal wall ties from a photograph.",
                }
            import json as _json
            return FakeResponse(
                200,
                {"candidates": [{"content": {"parts": [{"text": _json.dumps(payload)}]}}]},
            )

    monkeypatch.setattr("app.services.vision_monitoring_service.httpx.AsyncClient", VisionSuccessClient)

    analysed = client.post(f"/api/v1/photos/{p1_id}/analyse", headers=auth_headers)
    assert analysed.status_code == 201
    analysis_data = analysed.json()
    analysis_id = analysis_data["id"]
    assert analysis_data["suggested_stage_id"] == masonry_stage["id"]
    assert analysis_data["approval_status"] == "pending"
    assert captured_calls[0]["headers"]["x-goog-api-key"] == "test-vision-key"

    # Official stage completion MUST still be 0% before engineer approval
    overview_before_approve = client.get(f"/api/v1/projects/{project_id}/monitoring", headers=auth_headers).json()
    stage_before = next(s for s in overview_before_approve["stages"] if s["id"] == masonry_stage["id"])
    assert stage_before["completion_pct"] == 0.0

    # 5. Engineer approves observation and supplies verified 55% completion
    reviewed = client.post(
        f"/api/v1/photo-analyses/{analysis_id}/review",
        headers=auth_headers,
        json={
            "decision": "approved",
            "approved_stage_id": masonry_stage["id"],
            "approved_completion_pct": 55,
            "engineer_notes": "Site inspection verified mortar joints and plumb.",
        },
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["approval_status"] == "approved"
    assert reviewed.json()["approved_completion_pct"] == 55.0

    # Verify official stage completion updated cleanly
    overview_after = client.get(f"/api/v1/projects/{project_id}/monitoring", headers=auth_headers).json()
    stage_after = next(s for s in overview_after["stages"] if s["id"] == masonry_stage["id"])
    assert stage_after["completion_pct"] == 55.0
    assert overview_after["photo_analytics"]["analysed_count"] == 1
    assert overview_after["photo_analytics"]["approved_observations_count"] == 1
    assert overview_after["photo_analytics"]["awaiting_analysis_count"] == 1

    # 6. Compare same photo rejected (400), two distinct photos succeeds (201)
    same_cmp = client.post(
        f"/api/v1/projects/{project_id}/photos/compare",
        headers=auth_headers,
        json={"earlier_photo_id": p1_id, "recent_photo_id": p1_id},
    )
    assert same_cmp.status_code == 400

    cmp_res = client.post(
        f"/api/v1/projects/{project_id}/photos/compare",
        headers=auth_headers,
        json={"earlier_photo_id": p1_id, "recent_photo_id": p2_id},
    )
    assert cmp_res.status_code == 201
    assert len(cmp_res.json()["visible_changes_json"]) == 1
    assert len(cmp_res.json()["assumptions_limitations_json"]) == 1

    # 7. Enhanced AI Progress Report PDF with embedded real JPEG thumbnails
    pdf_res = client.get(
        f"/api/v1/projects/{project_id}/report/pdf?date_from=2026-12-01",
        headers=auth_headers,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")
    assert len(pdf_res.content) > 2000

    # 8. Cross-user isolation on photo analysis
    other = client.post(
        "/api/v1/auth/register",
        json={
            "email": "intruder@buildwise.ai",
            "full_name": "Other User",
            "password": "OtherPassword123!",
            "role": "homeowner",
        },
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    assert client.post(f"/api/v1/photos/{p1_id}/analyse", headers=other_headers).status_code == 404
    assert (
        client.post(
            f"/api/v1/photo-analyses/{analysis_id}/review",
            headers=other_headers,
            json={"decision": "approved"},
        ).status_code
        == 404
    )
