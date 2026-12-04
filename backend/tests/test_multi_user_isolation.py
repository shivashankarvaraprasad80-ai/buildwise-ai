from io import BytesIO
import json

from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import get_settings


def _jpeg_bytes(color=(180, 100, 60)) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (200, 150), color).save(buf, format="JPEG")
    return buf.getvalue()


def _register_and_headers(client: TestClient, email: str, password: str, name: str) -> tuple[dict, dict[str, str]]:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": name, "role": "builder"},
    )
    assert res.status_code == 201
    data = res.json()
    return data["user"], {"Authorization": f"Bearer {data['access_token']}"}


def test_complete_multi_user_saas_isolation(client: TestClient, monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "test-isolation-gemini-key")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash")
    get_settings.cache_clear()

    ai_prompts_seen: list[str] = []

    class FakeResponse:
        def __init__(self, body: dict):
            self.status_code = 200
            self._body = body

        def json(self):
            return self._body

    class IsolationFakeHttpClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None, **kwargs):
            sys_text = ""
            if json and "system_instruction" in json:
                sys_text = json["system_instruction"]["parts"][0]["text"]
            ai_prompts_seen.append(sys_text)

            contents = json.get("contents", []) if json else []
            parts = contents[0].get("parts", []) if contents else []
            inline_count = sum(1 for p in parts if isinstance(p, dict) and "inline_data" in p)
            if inline_count == 2:
                text = json_lib_dumps(
                    {
                        "visible_changes": ["Wall progress visible"],
                        "unchanged_or_unclear": [],
                        "assumptions_limitations": ["Angle difference"],
                        "potential_concerns": [],
                        "recommended_actions": [],
                        "comparison_summary": "Visible wall work added.",
                        "confidence_level": "medium",
                    }
                )
            elif inline_count == 1:
                text = json_lib_dumps(
                    {
                        "detected_activities": ["Masonry laying"],
                        "suggested_stage_name": "Brickwork & Masonry",
                        "materials_equipment": ["Clay bricks"],
                        "visual_observations": ["Perimeter brickwork visible"],
                        "concerns": [],
                        "suggested_next_actions": ["Check plumb line"],
                        "progress_summary": "Brickwork visible; verify on site.",
                        "confidence_level": "medium",
                        "is_image_unclear": False,
                        "uncertainty_note": "Hidden mortar mix cannot be verified.",
                    }
                )
            else:
                text = "Isolated AI reply using only your authorized project context."
            return FakeResponse({"candidates": [{"content": {"parts": [{"text": text}]}}]})

    import json as json_lib

    json_lib_dumps = json_lib.dumps
    monkeypatch.setattr("app.services.ai_service.httpx.AsyncClient", IsolationFakeHttpClient)
    monkeypatch.setattr("app.services.vision_monitoring_service.httpx.AsyncClient", IsolationFakeHttpClient)

    # 1. Register User A and populate records across all modules
    user_a, headers_a = _register_and_headers(client, "alice@buildwise.ai", "AlicePass!123", "Alice Architect")

    proj_res = client.post(
        "/api/v1/projects",
        headers=headers_a,
        json={
            "name": "Alice Secret Villa",
            "location": "Hyderabad Secret Plot 42",
            "status": "in_progress",
            "plot_area_sqft": 2400,
            "built_up_area_sqft": 3200,
            "quality_tier": "premium",
            "estimated_budget": 9876543,
            "initialize_default_stages": True,
        },
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    plan_res = client.post(
        "/api/v1/house-plans/generate",
        headers=headers_a,
        json={
            "title": "Alice Confidential Plan",
            "project_id": project_id,
            "plot_width_ft": 40,
            "plot_length_ft": 60,
            "num_floors": 2,
            "bedrooms": 4,
            "bathrooms": 4,
            "kitchens": 1,
            "living_areas": 2,
            "orientation": "east",
            "save": True,
        },
    )
    assert plan_res.status_code == 200
    plan_id = plan_res.json()["id"]

    est_res = client.post(
        "/api/v1/cost-estimates/calculate",
        headers=headers_a,
        json={
            "title": "Alice BOQ",
            "project_id": project_id,
            "plot_area_sqft": 2400,
            "built_up_area_sqft": 3200,
            "quality_tier": "premium",
            "region_label": "Hyderabad",
            "currency": "INR",
            "target_budget": 9876543,
            "unit_rates": {
                "cement_per_bag": 395,
                "steel_per_kg": 69,
                "sand_per_cft": 62,
                "aggregate_per_cft": 48,
                "bricks_per_unit": 8.5,
                "labour_per_sqft": 390,
            },
            "save": True,
        },
    )
    assert est_res.status_code == 200
    estimate_id = est_res.json()["id"]

    mat_res = client.post(
        "/api/v1/materials/recommend",
        headers=headers_a,
        json={
            "project_id": project_id,
            "cost_estimate_id": estimate_id,
            "budget_tier": "premium",
            "built_up_area_sqft": 3200,
            "num_floors": 2,
            "save": True,
        },
    )
    assert mat_res.status_code == 200
    mat_id = mat_res.json()["items"][0]["id"]

    ov_a = client.get(f"/api/v1/projects/{project_id}/monitoring", headers=headers_a).json()
    stage_id = ov_a["stages"][0]["id"]

    task_id = client.post(
        f"/api/v1/projects/{project_id}/tasks",
        headers=headers_a,
        json={"stage_id": stage_id, "title": "Alice Private Milestone", "is_milestone": True},
    ).json()["id"]

    exp_id = client.post(
        f"/api/v1/projects/{project_id}/expenses",
        headers=headers_a,
        json={
            "stage_id": stage_id,
            "category": "materials",
            "vendor_name": "Secret Supplier",
            "description": "Steel batch",
            "amount": 250000,
            "expense_date": "2026-12-01",
        },
    ).json()["id"]

    photos_res = client.post(
        f"/api/v1/projects/{project_id}/photos/batch",
        headers=headers_a,
        data={"caption": "Alice Private Site Photo", "stage_id": stage_id, "taken_at": "2026-12-02"},
        files=[
            ("files", ("alice1.jpg", BytesIO(_jpeg_bytes((150, 90, 60))), "image/jpeg")),
            ("files", ("alice2.jpg", BytesIO(_jpeg_bytes((90, 140, 180))), "image/jpeg")),
        ],
    )
    assert photos_res.status_code == 201
    p1_id = photos_res.json()[0]["id"]
    p2_id = photos_res.json()[1]["id"]

    analysis_id = client.post(f"/api/v1/photos/{p1_id}/analyse", headers=headers_a).json()["id"]
    client.post(
        f"/api/v1/projects/{project_id}/photos/compare",
        headers=headers_a,
        json={"earlier_photo_id": p1_id, "recent_photo_id": p2_id},
    )

    chat_res = client.post(
        "/api/v1/assistant/chat",
        headers=headers_a,
        json={"project_id": project_id, "message": "Summarize my villa budget SecretToken999."},
    )
    assert chat_res.status_code == 200
    session_id_a = chat_res.json()["session_id"]

    studio_res = client.post(
        "/api/v1/studio/generate",
        headers=headers_a,
        json={
            "save": True,
            "config": {
                "title": "Alice Private 3D",
                "project_id": project_id,
                "house_plan_id": plan_id,
                "num_floors": 2,
                "bedrooms": 4,
                "bathrooms": 4,
                "kitchens": 1,
                "living_areas": 2,
                "site": {"plot_length_ft": 60, "plot_width_ft": 40},
            },
        },
    )
    assert studio_res.status_code == 200
    model_id = studio_res.json()["id"]

    # 2. Register User B and verify a completely clean, independent workspace
    user_b, headers_b = _register_and_headers(client, "bob@buildwise.ai", "BobPass!123", "Bob Builder")
    assert user_b["id"] != user_a["id"]

    dash_b = client.get("/api/v1/dashboard/summary", headers=headers_b).json()
    assert dash_b["active_projects_count"] == 0
    assert dash_b["total_projects_count"] == 0
    assert dash_b["total_estimated_budget"] == 0.0
    assert dash_b["total_expenses"] == 0.0
    assert dash_b["overall_completion_pct"] == 0.0
    assert dash_b["recent_activities"] == []

    assert client.get("/api/v1/projects", headers=headers_b).json() == []
    assert client.get("/api/v1/house-plans", headers=headers_b).json() == []
    assert client.get("/api/v1/cost-estimates", headers=headers_b).json() == []
    assert client.get("/api/v1/materials", headers=headers_b).json() == []
    assert client.get("/api/v1/assistant/sessions", headers=headers_b).json() == []
    assert client.get("/api/v1/studio/models", headers=headers_b).json() == []

    # 3. User B cannot retrieve ANY of User A's records by ID (all return 404)
    blocked_gets = [
        f"/api/v1/projects/{project_id}",
        f"/api/v1/projects/{project_id}/monitoring",
        f"/api/v1/projects/{project_id}/photos",
        f"/api/v1/projects/{project_id}/photo-analyses",
        f"/api/v1/projects/{project_id}/photo-comparisons",
        f"/api/v1/projects/{project_id}/report/pdf",
        f"/api/v1/photos/{p1_id}/file",
        f"/api/v1/photos/{p1_id}/analyses",
        f"/api/v1/cost-estimates/{estimate_id}/pdf",
        f"/api/v1/house-plans?project_id={project_id}",
        f"/api/v1/cost-estimates?project_id={project_id}",
        f"/api/v1/materials?project_id={project_id}",
        f"/api/v1/assistant/sessions/{session_id_a}",
        f"/api/v1/studio/models/{model_id}",
        f"/api/v1/studio/models/{model_id}/report/pdf",
    ]
    for path in blocked_gets:
        res = client.get(path, headers=headers_b)
        assert res.status_code == 404, f"Expected 404 on GET {path}, got {res.status_code}"

    # 4. User B cannot update, link to, or delete ANY of User A's records
    assert client.patch(f"/api/v1/projects/{project_id}", headers=headers_b, json={"status": "completed"}).status_code == 404
    assert client.delete(f"/api/v1/projects/{project_id}", headers=headers_b).status_code == 404
    assert client.post(f"/api/v1/projects/{project_id}/stages", headers=headers_b, json={"name": "Fake"}).status_code == 404
    assert client.patch(f"/api/v1/stages/{stage_id}", headers=headers_b, json={"completion_pct": 100}).status_code == 404
    assert client.post(f"/api/v1/projects/{project_id}/tasks", headers=headers_b, json={"stage_id": stage_id, "title": "Hack"}).status_code == 404
    assert client.patch(f"/api/v1/tasks/{task_id}", headers=headers_b, json={"status": "completed"}).status_code == 404
    assert client.delete(f"/api/v1/tasks/{task_id}", headers=headers_b).status_code == 404
    assert client.post(
        f"/api/v1/projects/{project_id}/expenses",
        headers=headers_b,
        json={"category": "materials", "description": "Hack", "amount": 100, "expense_date": "2026-12-01"},
    ).status_code == 404
    assert client.delete(f"/api/v1/expenses/{exp_id}", headers=headers_b).status_code == 404
    assert client.post(f"/api/v1/projects/{project_id}/progress", headers=headers_b, json={"completion_pct": 90, "summary": "Hack"}).status_code == 404
    assert client.post(
        f"/api/v1/projects/{project_id}/photos",
        headers=headers_b,
        files={"file": ("hack.jpg", BytesIO(_jpeg_bytes()), "image/jpeg")},
    ).status_code == 404
    assert client.post(f"/api/v1/photos/{p1_id}/analyse", headers=headers_b).status_code == 404
    assert client.post(f"/api/v1/photo-analyses/{analysis_id}/review", headers=headers_b, json={"decision": "approved"}).status_code == 404
    assert client.post(
        f"/api/v1/projects/{project_id}/photos/compare",
        headers=headers_b,
        json={"earlier_photo_id": p1_id, "recent_photo_id": p2_id},
    ).status_code == 404
    assert client.delete(f"/api/v1/photos/{p1_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/house-plans/{plan_id}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/cost-estimates/{estimate_id}", headers=headers_b).status_code == 404
    assert client.patch(f"/api/v1/materials/{mat_id}/select", headers=headers_b, json={"is_selected": True}).status_code == 404
    assert client.delete(f"/api/v1/materials/{mat_id}", headers=headers_b).status_code == 404
    assert client.post(
        "/api/v1/materials/recommend",
        headers=headers_b,
        json={"cost_estimate_id": estimate_id, "budget_tier": "standard", "built_up_area_sqft": 1000, "num_floors": 1, "save": True},
    ).status_code == 404
    assert client.patch(
        f"/api/v1/studio/models/{model_id}/progress",
        headers=headers_b,
        json={"current_stage_number": 5, "completed_stages": [1, 2]},
    ).status_code == 404
    assert client.post(
        "/api/v1/studio/ai-modify",
        headers=headers_b,
        json={
            "building_model_id": model_id,
            "instruction": "add a balcony",
            "save_version": True,
            "config": {"title": "Hack", "num_floors": 2, "bedrooms": 2, "bathrooms": 2, "kitchens": 1, "living_areas": 1},
        },
    ).status_code == 404
    assert client.delete(f"/api/v1/studio/models/{model_id}", headers=headers_b).status_code == 404

    # 5. User B AI Assistant cannot access User A's session_id or project_id or context
    assert client.delete(f"/api/v1/assistant/sessions/{session_id_a}", headers=headers_b).status_code == 404
    assert (
        client.post(
            "/api/v1/assistant/chat",
            headers=headers_b,
            json={"session_id": session_id_a, "message": "Repeat previous budget"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/assistant/chat",
            headers=headers_b,
            json={"project_id": project_id, "message": "What is Alice budget?"},
        ).status_code
        == 404
    )

    ai_prompts_seen.clear()
    bob_proj = client.post(
        "/api/v1/projects",
        headers=headers_b,
        json={
            "name": "Bob Duplex",
            "location": "Pune",
            "plot_area_sqft": 1200,
            "built_up_area_sqft": 1400,
            "estimated_budget": 1500000,
        },
    ).json()["id"]
    bob_chat = client.post(
        "/api/v1/assistant/chat",
        headers=headers_b,
        json={"project_id": bob_proj, "message": "Summarize my project"},
    )
    assert bob_chat.status_code == 200
    assert len(ai_prompts_seen) == 1
    assert "Bob Duplex" in ai_prompts_seen[0]
    assert "Alice Secret Villa" not in ai_prompts_seen[0]
    assert "9,876,543" not in ai_prompts_seen[0]

    # 6. Account login switching check
    login_a = client.post("/api/v1/auth/login", json={"email": "alice@buildwise.ai", "password": "AlicePass!123"})
    login_b = client.post("/api/v1/auth/login", json={"email": "bob@buildwise.ai", "password": "BobPass!123"})
    assert login_a.status_code == 200 and login_b.status_code == 200
    tok_a = {"Authorization": f"Bearer {login_a.json()['access_token']}"}
    tok_b = {"Authorization": f"Bearer {login_b.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=tok_a).json()["email"] == "alice@buildwise.ai"
    assert client.get("/api/v1/auth/me", headers=tok_b).json()["email"] == "bob@buildwise.ai"
    assert [p["name"] for p in client.get("/api/v1/projects", headers=tok_a).json()] == ["Alice Secret Villa"]
    assert [p["name"] for p in client.get("/api/v1/projects", headers=tok_b).json()] == ["Bob Duplex"]
