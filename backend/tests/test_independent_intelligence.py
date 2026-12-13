"""Phase 1 verification suite: Independent Construction Intelligence without any external LLM."""

from fastapi.testclient import TestClient

from app.core.config import get_settings


def _register_headers(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": email.split("@")[0].title(),
            "password": "StrongPassword!123",
            "role": "builder",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def _create_project(client: TestClient, headers: dict[str, str], name: str = "GreenVise Villa") -> str:
    res = client.post(
        "/api/v1/projects",
        headers=headers,
        json={
            "name": name,
            "location": "Hyderabad, Telangana",
            "status": "in_progress",
            "plot_area_sqft": 1200,
            "built_up_area_sqft": 1800,
            "quality_tier": "standard",
            "estimated_budget": 2500000,
            "initialize_default_stages": True,
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_knowledge_search_categories_detail_and_isolation(client: TestClient, auth_headers: dict[str, str]):
    project_id = _create_project(client, auth_headers)

    cats = client.get("/api/v1/knowledge/categories", headers=auth_headers)
    assert cats.status_code == 200
    body = cats.json()
    assert len(body["categories"]) >= 5
    assert "Foundation & Plinth Beam" in body["stages"]

    # Search curing guidance
    search_res = client.get(
        "/api/v1/knowledge/search?q=slab+curing+hydration&project_id=" + project_id,
        headers=auth_headers,
    )
    assert search_res.status_code == 200
    data = search_res.json()
    assert data["sufficient"] is True
    assert data["total_matches"] >= 1
    top = data["results"][0]
    assert "source_reference" in top
    assert top["verification_status"] in (
        "application_baseline",
        "conceptual_guidance",
        "requires_engineer_verification",
    )

    # Fetch single entry by slug
    detail = client.get(f"/api/v1/knowledge/entries/{top['slug']}", headers=auth_headers)
    assert detail.status_code == 200
    assert detail.json()["slug"] == top["slug"]

    # Unrelated query yields sufficient=False without fabricating advice
    unrelated = client.get("/api/v1/knowledge/search?q=spacecraft+propulsion+rocket", headers=auth_headers)
    assert unrelated.status_code == 200
    assert unrelated.json()["sufficient"] is False
    assert unrelated.json()["missing_information_note"]

    # History isolation across users
    hist_a = client.get("/api/v1/knowledge/history", headers=auth_headers)
    assert hist_a.status_code == 200
    assert len(hist_a.json()) == 2

    other_headers = _register_headers(client, "other_kb@buildwise.ai")
    hist_b = client.get("/api/v1/knowledge/history", headers=other_headers)
    assert hist_b.status_code == 200
    assert len(hist_b.json()) == 0
    # Cross-tenant project filter blocked
    cross_proj = client.get(
        f"/api/v1/knowledge/search?q=curing&project_id={project_id}",
        headers=other_headers,
    )
    assert cross_proj.status_code == 404


def test_offline_assistant_calculations_retrieval_rag_and_missing_inputs(
    client: TestClient, auth_headers: dict[str, str]
):
    project_id = _create_project(client, auth_headers)

    # 1. Deterministic cost calculation without LLM key
    cost_res = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={
            "message": "Estimate cost for 1800 sq ft standard house in Hyderabad with 25 lakh budget",
            "project_id": project_id,
        },
    )
    assert cost_res.status_code == 200
    cost_msg = cost_res.json()["assistant_message"]
    assert cost_msg["metadata_json"]["source_mode"] == "deterministic_calculation"
    assert cost_msg["metadata_json"]["provider"] == "internal"
    assert "INR" in cost_msg["content"]
    assert "1,800" in cost_msg["content"]

    # 2. Cost intent missing built-up area with no linked project returns insufficient_data cleanly
    cost_missing = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "How much will my construction cost to build?"},
    )
    assert cost_missing.status_code == 200
    miss_msg = cost_missing.json()["assistant_message"]
    assert miss_msg["metadata_json"]["source_mode"] == "insufficient_data"
    assert "built_up_area_sqft" in miss_msg["metadata_json"]["missing_inputs"]

    # 3. Deterministic material comparison without LLM key
    mat_res = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "Compare cement options for 1800 sq ft"},
    )
    assert mat_res.status_code == 200
    assert mat_res.json()["assistant_message"]["metadata_json"]["source_mode"] == "deterministic_calculation"
    assert "PPC" in mat_res.json()["assistant_message"]["content"]

    # 4. Deterministic house plan without LLM key
    plan_res = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "Plan a 3 BHK G+1 house on a 30x40 plot facing north"},
    )
    assert plan_res.status_code == 200
    assert plan_res.json()["assistant_message"]["metadata_json"]["source_mode"] == "deterministic_calculation"
    assert "Buildable Footprint" in plan_res.json()["assistant_message"]["content"]

    # 5. Project analytics status query without LLM key
    proj_res = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "Show my project status and budget utilization", "project_id": project_id},
    )
    assert proj_res.status_code == 200
    proj_msg = proj_res.json()["assistant_message"]
    assert proj_msg["metadata_json"]["source_mode"] == "deterministic_calculation"
    assert "GreenVise Villa" in proj_msg["content"]

    # 6. PostgreSQL Knowledge Retrieval without project -> database_retrieval
    kb_res = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "What plumbing and electrical checks are needed before plastering MEP rough-ins?"},
    )
    assert kb_res.status_code == 200
    kb_msg = kb_res.json()["assistant_message"]
    assert kb_msg["metadata_json"]["source_mode"] == "database_retrieval"
    assert len(kb_msg["metadata_json"]["knowledge_sources"]) >= 1

    # 7. PostgreSQL Knowledge + active project -> rag_internal
    rag_res = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "What foundation checks should my engineer perform before concrete pour?", "project_id": project_id},
    )
    assert rag_res.status_code == 200
    rag_msg = rag_res.json()["assistant_message"]
    assert rag_msg["metadata_json"]["source_mode"] == "rag_internal"
    assert "GreenVise Villa" in rag_msg["content"]

    # 8. Out-of-scope query without LLM key -> honest insufficient_data (never fabricated)
    oob = client.post(
        "/api/v1/assistant/chat",
        headers=auth_headers,
        json={"message": "Write a poem about Mars rovers"},
    )
    assert oob.status_code == 200
    assert oob.json()["assistant_message"]["metadata_json"]["source_mode"] == "insufficient_data"

    # 9. Verify session isolation: other user cannot read User A's chat session
    session_id = cost_res.json()["session_id"]
    other_headers = _register_headers(client, "other_chat@buildwise.ai")
    assert client.get(f"/api/v1/assistant/sessions/{session_id}", headers=other_headers).status_code == 404


def test_offline_rule_based_3d_modification_and_persistence(
    client: TestClient, auth_headers: dict[str, str]
):
    project_id = _create_project(client, auth_headers)
    gen = client.post(
        "/api/v1/studio/generate",
        headers=auth_headers,
        json={
            "save": True,
            "config": {
                "title": "Offline 3D Concept",
                "project_id": project_id,
                "num_floors": 1,
                "bedrooms": 2,
                "bathrooms": 2,
                "roof_type": "flat",
                "exterior_style": "modern",
                "has_balcony": False,
                "site": {"plot_width_ft": 30, "plot_length_ft": 40, "parking_spaces": 1},
            },
        },
    )
    assert gen.status_code == 200
    model_id = gen.json()["id"]
    base_cfg = gen.json()["config"]

    mod = client.post(
        "/api/v1/studio/ai-modify",
        headers=auth_headers,
        json={
            "config": base_cfg,
            "instruction": "Add 1 bedroom, make it 2 floors, change roof to gable, include balcony, and add 2 parking spaces",
            "building_model_id": model_id,
            "save_version": True,
        },
    )
    assert mod.status_code == 200
    body = mod.json()
    assert body["patch"]["source_mode"] == "deterministic_rule"
    assert body["config"]["bedrooms"] == 3
    assert body["config"]["num_floors"] == 2
    assert body["config"]["roof_type"] == "gable"
    assert body["config"]["has_balcony"] is True
    assert body["config"]["site"]["parking_spaces"] == 2

    # Verify child tables (floors & components) in PostgreSQL/DB were ALSO persisted (regression fix)
    reloaded = client.get(f"/api/v1/studio/models/{model_id}", headers=auth_headers)
    assert reloaded.status_code == 200
    reloaded_data = reloaded.json()
    assert len(reloaded_data["floors"]) == 2
    assert reloaded_data["building_metadata"]["roof_type"] == "gable"
    assert len(reloaded_data["versions"]) == 2

    # Unrecognized freeform prompt without LLM key gives clear 422 guidance
    bad_mod = client.post(
        "/api/v1/studio/ai-modify",
        headers=auth_headers,
        json={
            "config": body["config"],
            "instruction": "Make the facade look futuristic cyberpunk neon",
            "building_model_id": model_id,
            "save_version": False,
        },
    )
    assert bad_mod.status_code == 422
    assert bad_mod.json()["code"] == "unrecognized_3d_instruction"
