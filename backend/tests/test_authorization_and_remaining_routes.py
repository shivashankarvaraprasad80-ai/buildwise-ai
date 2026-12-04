from io import BytesIO
from fastapi.testclient import TestClient


def _register_user(client: TestClient, email: str) -> dict[str, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": email.split("@")[0],
            "password": "StrongPassword123",
            "role": "homeowner",
        },
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_cross_user_isolation_and_delete_endpoints(client: TestClient, auth_headers: dict[str, str]):
    # User A creates project, plan, estimate, material, progress, expense, task, photo
    proj_res = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "name": "Owner A Residence",
            "location": "Chennai",
            "status": "planning",
            "plot_area_sqft": 1200,
            "built_up_area_sqft": 1000,
            "quality_tier": "basic",
            "estimated_budget": 1800000,
            "initialize_default_stages": True,
        },
    )
    assert proj_res.status_code == 201
    project_id = proj_res.json()["id"]

    # Get & Patch project
    assert client.get(f"/api/v1/projects/{project_id}", headers=auth_headers).status_code == 200
    patch_res = client.patch(
        f"/api/v1/projects/{project_id}",
        headers=auth_headers,
        json={"status": "in_progress"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "in_progress"

    # Plan + delete
    plan_res = client.post(
        "/api/v1/house-plans/generate",
        headers=auth_headers,
        json={
            "title": "Compact 2BHK",
            "project_id": project_id,
            "plot_width_ft": 25,
            "plot_length_ft": 48,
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

    # Estimate + delete
    rates = client.get("/api/v1/cost-estimates/presets", headers=auth_headers).json()[0]["unit_rates"]
    est_res = client.post(
        "/api/v1/cost-estimates/calculate",
        headers=auth_headers,
        json={
            "title": "Owner A BOQ",
            "project_id": project_id,
            "plot_area_sqft": 1200,
            "built_up_area_sqft": 1000,
            "quality_tier": "basic",
            "region_label": "Baseline",
            "currency": "INR",
            "unit_rates": rates,
            "save": True,
        },
    )
    est_id = est_res.json()["id"]

    # Materials list
    client.post(
        "/api/v1/materials/recommend",
        headers=auth_headers,
        json={
            "project_id": project_id,
            "budget_tier": "basic",
            "built_up_area_sqft": 1000,
            "save": True,
        },
    )
    mat_list = client.get(f"/api/v1/materials?project_id={project_id}", headers=auth_headers)
    assert mat_list.status_code == 200
    assert len(mat_list.json()) == 6

    # Monitoring stage, task, expense, progress, photo
    overview = client.get(f"/api/v1/projects/{project_id}/monitoring", headers=auth_headers).json()
    stage_id = overview["stages"][0]["id"]

    task_id = client.post(
        f"/api/v1/projects/{project_id}/tasks",
        headers=auth_headers,
        json={"stage_id": stage_id, "title": "Site Fencing"},
    ).json()["id"]

    exp_id = client.post(
        f"/api/v1/projects/{project_id}/expenses",
        headers=auth_headers,
        json={
            "stage_id": stage_id,
            "category": "permits",
            "description": "Municipal fee",
            "amount": 12000,
            "expense_date": "2026-11-29",
        },
    ).json()["id"]

    prog_res = client.post(
        f"/api/v1/projects/{project_id}/progress",
        headers=auth_headers,
        json={"stage_id": stage_id, "completion_pct": 50, "summary": "Excavation halfway complete"},
    )
    assert prog_res.status_code == 201

    photo_id = client.post(
        f"/api/v1/projects/{project_id}/photos",
        headers=auth_headers,
        data={"caption": "Boundary", "stage_id": stage_id},
        files={"file": ("site.png", BytesIO(b"\x89PNG\r\n\x1a\n" + b"0" * 24), "image/png")},
    ).json()["id"]

    # User B must NOT access or delete any of User A's resources
    user_b_headers = _register_user(client, "other_user@buildwise.ai")
    assert client.get(f"/api/v1/projects/{project_id}", headers=user_b_headers).status_code == 404
    assert client.get(f"/api/v1/projects/{project_id}/monitoring", headers=user_b_headers).status_code == 404
    assert client.get(f"/api/v1/cost-estimates/{est_id}/pdf", headers=user_b_headers).status_code == 404
    assert client.get(f"/api/v1/photos/{photo_id}/file", headers=user_b_headers).status_code == 404
    assert client.delete(f"/api/v1/house-plans/{plan_id}", headers=user_b_headers).status_code == 404
    assert client.delete(f"/api/v1/tasks/{task_id}", headers=user_b_headers).status_code == 404
    assert client.delete(f"/api/v1/expenses/{exp_id}", headers=user_b_headers).status_code == 404

    # User A cleans up individual records
    assert client.delete(f"/api/v1/photos/{photo_id}", headers=auth_headers).status_code == 204
    assert client.delete(f"/api/v1/expenses/{exp_id}", headers=auth_headers).status_code == 204
    assert client.delete(f"/api/v1/tasks/{task_id}", headers=auth_headers).status_code == 204
    assert client.delete(f"/api/v1/cost-estimates/{est_id}", headers=auth_headers).status_code == 204
    assert client.delete(f"/api/v1/house-plans/{plan_id}", headers=auth_headers).status_code == 204
