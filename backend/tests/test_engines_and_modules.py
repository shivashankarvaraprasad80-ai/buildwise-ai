from io import BytesIO
from fastapi.testclient import TestClient

from app.core.config import get_settings


def _create_sample_project(client: TestClient, auth_headers: dict[str, str]) -> str:
    res = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "name": "Sunrise Residence",
            "location": "Pune",
            "status": "in_progress",
            "plot_area_sqft": 1800,
            "built_up_area_sqft": 1500,
            "quality_tier": "standard",
            "estimated_budget": 2800000,
            "initialize_default_stages": True,
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_module1_house_planning(client: TestClient, auth_headers: dict[str, str]):
    project_id = _create_sample_project(client, auth_headers)
    res = client.post(
        "/api/v1/house-plans/generate",
        headers=auth_headers,
        json={
            "title": "3BHK Duplex Concept",
            "project_id": project_id,
            "plot_width_ft": 30,
            "plot_length_ft": 60,
            "num_floors": 2,
            "bedrooms": 3,
            "bathrooms": 3,
            "kitchens": 1,
            "living_areas": 2,
            "orientation": "north",
            "save": True,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["is_preliminary"] is True
    assert "architect" in data["disclaimer"].lower()
    assert len(data["layout_json"]["floors"]) == 2
    assert data["id"] is not None

    plans = client.get("/api/v1/house-plans", headers=auth_headers)
    assert plans.status_code == 200
    assert len(plans.json()) == 1


def test_module2_cost_estimator_and_pdf(client: TestClient, auth_headers: dict[str, str]):
    project_id = _create_sample_project(client, auth_headers)
    presets = client.get("/api/v1/cost-estimates/presets", headers=auth_headers)
    assert presets.status_code == 200
    unit_rates = presets.json()[0]["unit_rates"]

    est = client.post(
        "/api/v1/cost-estimates/calculate",
        headers=auth_headers,
        json={
            "title": "Main Build BOQ",
            "project_id": project_id,
            "plot_area_sqft": 1800,
            "built_up_area_sqft": 1500,
            "quality_tier": "standard",
            "region_label": "Hyderabad, Telangana (Editable Indicative Reference)",
            "currency": "INR",
            "target_budget": 2500000,
            "unit_rates": unit_rates,
            "quantity_overrides": {"cement_bags": 650},
            "phase_overrides": [{"phase": "Excavation", "labour_cost": 42000}],
            "save": True,
        },
    )
    assert est.status_code == 200
    body = est.json()
    assert body["quantities_json"]["cement_bags"] == 650
    assert "other_materials" in body["quantities_json"]
    assert len(body["breakdown_json"]["phase_boq"]) == 10
    assert body["breakdown_json"]["budget_comparison"]["target_budget"] == 2500000.0
    assert body["total_cost"] == round(
        body["material_cost"] + body["labour_cost"] + body["additional_cost"], 2
    )

    pdf = client.get(f"/api/v1/cost-estimates/{body['id']}/pdf", headers=auth_headers)
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")

    # Verify finishing cost stays independent when labour_per_sqft=0
    zero_labour_rates = {**unit_rates, "labour_per_sqft": 0}
    zero_lab = client.post(
        "/api/v1/cost-estimates/calculate",
        headers=auth_headers,
        json={
            "title": "Owner-Built Estimate",
            "plot_area_sqft": 1800,
            "built_up_area_sqft": 1500,
            "quality_tier": "standard",
            "region_label": "Zero Labour Check",
            "currency": "INR",
            "unit_rates": zero_labour_rates,
            "save": False,
        },
    )
    assert zero_lab.status_code == 200
    assert zero_lab.json()["labour_cost"] == 0.0
    assert zero_lab.json()["material_cost"] > 0.0
    assert zero_lab.json()["assumptions_json"]["finishing_rate_per_sqft"] > 0.0


def test_module3_materials_recommend_and_compare(client: TestClient, auth_headers: dict[str, str]):
    project_id = _create_sample_project(client, auth_headers)
    rec = client.post(
        "/api/v1/materials/recommend",
        headers=auth_headers,
        json={
            "project_id": project_id,
            "budget_tier": "standard",
            "built_up_area_sqft": 1500,
            "climate_zone": "coastal_humid",
            "priority": "durability",
            "save": True,
        },
    )
    assert rec.status_code == 200
    items = rec.json()["items"]
    assert len(items) == 6
    first_id = items[0]["id"]

    sel = client.patch(
        f"/api/v1/materials/{first_id}/select",
        headers=auth_headers,
        json={"is_selected": True},
    )
    assert sel.status_code == 200
    assert sel.json()["is_selected"] is True

    cmp_res = client.post(
        "/api/v1/materials/compare",
        headers=auth_headers,
        json={"category": "steel", "built_up_area_sqft": 1500},
    )
    assert cmp_res.status_code == 200
    assert [t["budget_tier"] for t in cmp_res.json()["tiers"]] == ["basic", "standard", "premium"]

    del_mat = client.delete(f"/api/v1/materials/{first_id}", headers=auth_headers)
    assert del_mat.status_code == 204


def test_module4_ai_assistant_knowledge_base_and_deterministic(
    client: TestClient, auth_headers: dict[str, str]
):
    project_id = _create_sample_project(client, auth_headers)

    # Strictly LLM-free assistant runs via Knowledge Base & Rule Engine without API keys
    status_off = client.get("/api/v1/assistant/status", headers=auth_headers)
    assert status_off.status_code == 200
    assert status_off.json()["configured"] is True
    assert status_off.json()["external_llm_configured"] is False
    assert status_off.json()["llm_free_mode"] is True
    assert status_off.json()["independent_mode_ready"] is True

    chat_res = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "How should I cure an RCC slab?", "project_id": project_id},
    )
    assert chat_res.status_code == 200
    assert chat_res.json()["assistant_message"]["metadata_json"]["source_mode"] in (
        "database_retrieval",
        "rag_internal",
    )
    assert "curing" in chat_res.json()["assistant_message"]["content"].lower()
    session_id = chat_res.json()["session_id"]

    hist = client.get(f"/api/v1/assistant/sessions/{session_id}", headers=auth_headers)
    assert hist.status_code == 200
    assert len(hist.json()) == 2

    sessions_before = client.get("/api/v1/assistant/sessions", headers=auth_headers)
    assert sessions_before.status_code == 200
    assert len(sessions_before.json()) == 1
    assert "cure an rcc slab" in sessions_before.json()[0]["last_message"].lower()

    # Delete a single conversation session
    del_single = client.delete(f"/api/v1/assistant/sessions/{session_id}", headers=auth_headers)
    assert del_single.status_code == 204
    assert client.delete(f"/api/v1/assistant/sessions/{session_id}", headers=auth_headers).status_code == 404
    assert client.get("/api/v1/assistant/sessions", headers=auth_headers).json() == []

    # Create two sessions and clear all
    s1 = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "What are construction stages?"},
    )
    assert s1.status_code == 200
    s2 = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "Compare AAC blocks vs bricks"},
    )
    assert s2.status_code == 200
    assert len(client.get("/api/v1/assistant/sessions", headers=auth_headers).json()) == 2

    clear_all = client.delete("/api/v1/assistant/sessions", headers=auth_headers)
    assert clear_all.status_code == 200
    assert clear_all.json()["deleted_sessions"] == 2
    assert clear_all.json()["deleted_messages"] == 4
    assert client.get("/api/v1/assistant/sessions", headers=auth_headers).json() == []


def test_module5_monitoring_and_photo_upload(client: TestClient, auth_headers: dict[str, str]):
    project_id = _create_sample_project(client, auth_headers)
    overview = client.get(f"/api/v1/projects/{project_id}/monitoring", headers=auth_headers)
    assert overview.status_code == 200
    stage_id = overview.json()["stages"][0]["id"]

    # Add custom stage
    custom_stage = client.post(
        f"/api/v1/projects/{project_id}/stages",
        headers=auth_headers,
        json={"name": "Solar & Rainwater Harvesting", "order_index": 8},
    )
    assert custom_stage.status_code == 201

    # Update stage progress
    st = client.patch(
        f"/api/v1/stages/{stage_id}",
        headers=auth_headers,
        json={"status": "in_progress", "completion_pct": 60},
    )
    assert st.status_code == 200

    # Add task & complete it
    task = client.post(
        f"/api/v1/projects/{project_id}/tasks",
        headers=auth_headers,
        json={"stage_id": stage_id, "title": "PCC Bed Pouring", "is_milestone": True},
    )
    assert task.status_code == 201
    task_id = task.json()["id"]
    done = client.patch(f"/api/v1/tasks/{task_id}", headers=auth_headers, json={"status": "completed"})
    assert done.status_code == 200
    assert done.json()["completed_at"] is not None

    # Record expense
    exp = client.post(
        f"/api/v1/projects/{project_id}/expenses",
        headers=auth_headers,
        json={
            "stage_id": stage_id,
            "category": "materials",
            "vendor_name": "Deccan Aggregates",
            "description": "Crushed aggregate delivery",
            "amount": 45000,
            "expense_date": "2026-11-28",
        },
    )
    assert exp.status_code == 201

    # Reject non-image upload
    bad_upload = client.post(
        f"/api/v1/projects/{project_id}/photos",
        headers=auth_headers,
        files={"file": ("notes.txt", BytesIO(b"hello"), "text/plain")},
    )
    assert bad_upload.status_code == 400

    # Reject non-existent / cross-project stage_id on photo upload
    bad_stage_upload = client.post(
        f"/api/v1/projects/{project_id}/photos",
        headers=auth_headers,
        data={"caption": "Invalid stage", "stage_id": "00000000-0000-0000-0000-000000000000"},
        files={"file": ("site.jpg", BytesIO(b"\xff\xd8\xff\xe0" + b"0" * 32), "image/jpeg")},
    )
    assert bad_stage_upload.status_code == 404

    # Valid JPEG upload & fetch
    jpg_bytes = b"\xff\xd8\xff\xe0" + b"0" * 32
    good_upload = client.post(
        f"/api/v1/projects/{project_id}/photos",
        headers=auth_headers,
        data={"caption": "Excavation check", "stage_id": stage_id},
        files={"file": ("site.jpg", BytesIO(jpg_bytes), "image/jpeg")},
    )
    assert good_upload.status_code == 201
    photo_data = good_upload.json()
    photo_id = photo_data["id"]
    assert photo_data["project_id"] == project_id
    assert photo_data["stage_id"] == stage_id
    assert photo_data["caption"] == "Excavation check"
    assert photo_data["file_url"] == f"/api/v1/photos/{photo_id}/file"

    fetched_file = client.get(photo_data["file_url"], headers=auth_headers)
    assert fetched_file.status_code == 200
    assert fetched_file.content == jpg_bytes

    # Photo appears in project monitoring overview
    refreshed_overview = client.get(f"/api/v1/projects/{project_id}/monitoring", headers=auth_headers)
    assert refreshed_overview.status_code == 200
    assert any(p["id"] == photo_id and p["caption"] == "Excavation check" for p in refreshed_overview.json()["photographs"])

    # Extension fallback when browser sends image/jpg or application/octet-stream
    alias_upload = client.post(
        f"/api/v1/projects/{project_id}/photos",
        headers=auth_headers,
        data={"caption": "Column check"},
        files={"file": ("column.jpg", BytesIO(jpg_bytes), "application/octet-stream")},
    )
    assert alias_upload.status_code == 201
    assert alias_upload.json()["mime_type"] == "image/jpeg"

    # Dashboard recent activities reflects uploaded photographs
    dash = client.get("/api/v1/dashboard/summary", headers=auth_headers)
    assert dash.status_code == 200
    assert any(item["kind"] == "site_photograph" for item in dash.json()["recent_activities"])

    # Progress report PDF
    report_pdf = client.get(f"/api/v1/projects/{project_id}/report/pdf", headers=auth_headers)
    assert report_pdf.status_code == 200
    assert report_pdf.content.startswith(b"%PDF")
