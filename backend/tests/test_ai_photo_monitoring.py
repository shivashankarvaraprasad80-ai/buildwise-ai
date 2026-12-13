from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw


def _make_textured_masonry_jpeg(variant: int = 1) -> bytes:
    """Create a realistic structured JPEG with horizontal/vertical mortar grid lines and contrast."""
    img = Image.new("RGB", (320, 240), (175, 92, 68) if variant == 1 else (130, 134, 138))
    draw = ImageDraw.Draw(img)
    for y in range(20, 220, 24):
        draw.line([(16, y), (304, y)], fill=(215, 212, 205), width=3)
    offset = 0 if variant == 1 else 18
    for x in range(24 + offset, 300, 36):
        draw.line([(x, 20), (x, 220)], fill=(198, 195, 190), width=2)
    if variant == 2:
        draw.rectangle([(60, 40), (260, 180)], fill=(142, 145, 148), outline=(70, 75, 82), width=3)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def _make_dark_unclear_jpeg() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (200, 150), (12, 12, 12)).save(buf, format="JPEG")
    return buf.getvalue()


def _create_project(client: TestClient, auth_headers: dict[str, str]) -> str:
    res = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "name": "CV Photo Villa",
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


def test_cv_photo_monitoring_full_workflow(client: TestClient, auth_headers: dict[str, str]):
    project_id = _create_project(client, auth_headers)
    overview = client.get(f"/api/v1/projects/{project_id}/monitoring", headers=auth_headers)
    assert overview.status_code == 200
    stages = overview.json()["stages"]
    masonry_stage = next(s for s in stages if "Brickwork" in s["name"])

    # 1. Batch multi-photo upload with metadata (date, location_note, caption, stage)
    jpg_1 = _make_textured_masonry_jpeg(variant=1)
    jpg_2 = _make_textured_masonry_jpeg(variant=2)
    jpg_dark = _make_dark_unclear_jpeg()
    batch = client.post(
        f"/api/v1/projects/{project_id}/photos/batch",
        headers=auth_headers,
        data={
            "caption": "External wall brickwork inspection",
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

    # Upload dark unclear frame separately
    dark_up = client.post(
        f"/api/v1/projects/{project_id}/photos",
        headers=auth_headers,
        data={"caption": "Dark frame check"},
        files={"file": ("dark_unclear.jpg", BytesIO(jpg_dark), "image/jpeg")},
    )
    assert dark_up.status_code == 201
    p_dark_id = dark_up.json()["id"]

    # Timeline filter: awaiting analysis returns all 3
    awaiting = client.get(
        f"/api/v1/projects/{project_id}/photos?analysis_status=awaiting",
        headers=auth_headers,
    )
    assert awaiting.status_code == 200
    assert len(awaiting.json()) == 3

    # 2. Unclear dark photo flagged honestly by CV clarity gate
    unclear_res = client.post(f"/api/v1/photos/{p_dark_id}/analyse", headers=auth_headers)
    assert unclear_res.status_code == 201
    unclear_data = unclear_res.json()
    assert unclear_data["model_name"] == "buildwise-cv-kb-v1"
    assert unclear_data["is_image_unclear"] is True
    assert unclear_data["confidence_level"] == "unclear"

    # 3. Clear textured masonry photo analysed via Pillow/NumPy CV + Knowledge Base (zero LLMs)
    analysed = client.post(f"/api/v1/photos/{p1_id}/analyse", headers=auth_headers)
    assert analysed.status_code == 201
    analysis_data = analysed.json()
    analysis_id = analysis_data["id"]
    assert analysis_data["model_name"] == "buildwise-cv-kb-v1"
    assert analysis_data["is_image_unclear"] is False
    assert analysis_data["suggested_stage_id"] == masonry_stage["id"]
    assert analysis_data["approval_status"] == "pending"
    assert len(analysis_data["visual_observations_json"]) >= 3
    assert len(analysis_data["suggested_next_actions_json"]) >= 2

    # Official stage completion MUST still be 0% before engineer approval
    overview_before_approve = client.get(f"/api/v1/projects/{project_id}/monitoring", headers=auth_headers).json()
    stage_before = next(s for s in overview_before_approve["stages"] if s["id"] == masonry_stage["id"])
    assert stage_before["completion_pct"] == 0.0

    # 4. Engineer approves observation and supplies verified 55% completion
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

    overview_after = client.get(f"/api/v1/projects/{project_id}/monitoring", headers=auth_headers).json()
    stage_after = next(s for s in overview_after["stages"] if s["id"] == masonry_stage["id"])
    assert stage_after["completion_pct"] == 55.0
    assert overview_after["photo_analytics"]["analysed_count"] == 2
    assert overview_after["photo_analytics"]["approved_observations_count"] == 1
    assert overview_after["photo_analytics"]["awaiting_analysis_count"] == 1

    # 5. Compare same photo rejected (400), two distinct photos succeeds (201) via CV delta map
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
    assert cmp_res.json()["model_name"] == "buildwise-cv-kb-v1"
    assert len(cmp_res.json()["visible_changes_json"]) >= 2
    assert len(cmp_res.json()["assumptions_limitations_json"]) >= 2

    # 6. Progress Report PDF with embedded real JPEG thumbnails
    pdf_res = client.get(
        f"/api/v1/projects/{project_id}/report/pdf?date_from=2026-12-01",
        headers=auth_headers,
    )
    assert pdf_res.status_code == 200
    assert pdf_res.content.startswith(b"%PDF")
    assert len(pdf_res.content) > 2000

    # 7. Cross-user isolation on photo analysis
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
