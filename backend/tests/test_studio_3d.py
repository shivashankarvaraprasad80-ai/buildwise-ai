from fastapi.testclient import TestClient

from app.core.config import get_settings


def _create_project(client: TestClient, auth_headers: dict[str, str]) -> str:
    res = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "name": "3D Studio Test Project",
            "location": "Bengaluru",
            "status": "in_progress",
            "plot_area_sqft": 2400,
            "built_up_area_sqft": 1800,
            "quality_tier": "standard",
            "estimated_budget": 3200000,
            "initialize_default_stages": True,
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_3d_studio_generation_persistence_monitoring_sync_and_pdf(
    client: TestClient, auth_headers: dict[str, str]
):
    project_id = _create_project(client, auth_headers)

    # Preview without saving
    preview = client.post(
        "/api/v1/studio/generate",
        headers=auth_headers,
        json={
            "save": False,
            "config": {
                "title": "Preview 3D Home",
                "project_id": project_id,
                "num_floors": 2,
                "bedrooms": 3,
                "bathrooms": 3,
                "roof_type": "gable",
                "exterior_style": "modern",
                "site": {"plot_width_ft": 40, "plot_length_ft": 60, "parking_spaces": 2},
            },
        },
    )
    assert preview.status_code == 200
    body = preview.json()
    assert body["id"] is None
    assert len(body["simulation_stages"]) == 12
    assert len(body["floors"]) == 2
    assert len(body["components"]) > 20
    assert "preliminary" in body["disclaimer"].lower()

    # Save 3D model
    saved = client.post(
        "/api/v1/studio/generate",
        headers=auth_headers,
        json={
            "save": True,
            "change_summary": "Initial 3D saved model",
            "config": {
                "title": "Saved 3D Villa",
                "project_id": project_id,
                "num_floors": 2,
                "bedrooms": 3,
                "bathrooms": 3,
                "roof_type": "hip",
                "exterior_style": "tropical",
                "site": {"plot_width_ft": 40, "plot_length_ft": 60, "parking_spaces": 1},
            },
        },
    )
    assert saved.status_code == 200
    model_id = saved.json()["id"]
    assert model_id is not None
    assert len(saved.json()["versions"]) == 1

    # List & Get
    listed = client.get("/api/v1/studio/models", headers=auth_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = client.get(f"/api/v1/studio/models/{model_id}", headers=auth_headers)
    assert fetched.status_code == 200
    assert fetched.json()["building_metadata"]["roof_type"] == "hip"

    # Update progress & verify sync with Construction Monitoring stages
    prog = client.patch(
        f"/api/v1/studio/models/{model_id}/progress",
        headers=auth_headers,
        json={
            "current_stage_number": 6,
            "completed_stages": [1, 2, 3, 4, 5],
            "notes": "Ground brickwork active",
            "sync_project_monitoring": True,
        },
    )
    assert prog.status_code == 200
    assert prog.json()["progress"]["current_stage_number"] == 6
    assert any(st["status"] == "completed" for st in prog.json()["monitoring_stages"])

    # Record GLB asset export metadata
    asset = client.post(
        f"/api/v1/studio/models/{model_id}/assets",
        headers=auth_headers,
        json={
            "asset_format": "glb",
            "filename": "Saved_3D_Villa.glb",
            "file_size_bytes": 48120,
        },
    )
    assert asset.status_code == 201

    # Visualization Report PDF
    pdf = client.get(f"/api/v1/studio/models/{model_id}/report/pdf", headers=auth_headers)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


def test_3d_studio_import_house_plan_and_ai_modify(
    client: TestClient, auth_headers: dict[str, str], monkeypatch
):
    project_id = _create_project(client, auth_headers)

    plan_res = client.post(
        "/api/v1/house-plans/generate",
        headers=auth_headers,
        json={
            "title": "Planner Base 2BHK",
            "project_id": project_id,
            "plot_width_ft": 35,
            "plot_length_ft": 55,
            "num_floors": 1,
            "bedrooms": 2,
            "bathrooms": 2,
            "kitchens": 1,
            "living_areas": 1,
            "orientation": "east",
            "save": True,
        },
    )
    plan_id = plan_res.json()["id"]

    imported = client.post(f"/api/v1/studio/from-house-plan/{plan_id}", headers=auth_headers)
    assert imported.status_code == 200
    model_id = imported.json()["id"]
    assert imported.json()["config"]["bedrooms"] == 2

    # Mock LLM patch response for AI-assisted modification
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    get_settings.cache_clear()

    async def fake_gemini(*args, **kwargs):
        return (
            '{"add_bedrooms": 1, "num_floors_delta": 1, "roof_type": "gable", '
            '"has_balcony": true, "summary": "Added 1 bedroom, second floor, and gable roof"}'
        )

    monkeypatch.setattr("app.services.studio_3d_engine._call_gemini", fake_gemini)

    ai_res = client.post(
        "/api/v1/studio/ai-modify",
        headers=auth_headers,
        json={
            "config": imported.json()["config"],
            "instruction": "Add another bedroom, make it 2 floors with a gable roof",
            "building_model_id": model_id,
            "save_version": True,
        },
    )
    assert ai_res.status_code == 200
    assert ai_res.json()["config"]["bedrooms"] == 3
    assert ai_res.json()["config"]["num_floors"] == 2
    assert ai_res.json()["config"]["roof_type"] == "gable"

    # Verify ModelVersion incremented to v2
    updated_model = client.get(f"/api/v1/studio/models/{model_id}", headers=auth_headers).json()
    assert len(updated_model["versions"]) == 2
