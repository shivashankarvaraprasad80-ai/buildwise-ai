from fastapi.testclient import TestClient


def test_health_endpoint(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_auth_lifecycle_and_guards(client: TestClient):
    # Unauthenticated request must fail
    assert client.get("/api/v1/projects").status_code == 401

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@example.com",
            "full_name": "Alex Owner",
            "password": "Password123!",
            "role": "homeowner",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["email"] == "owner@example.com"

    # Duplicate email fails cleanly
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@example.com",
            "full_name": "Alex Owner",
            "password": "Password123!",
            "role": "homeowner",
        },
    )
    assert dup.status_code == 409

    # Login succeeds
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "owner@example.com", "password": "Password123!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["full_name"] == "Alex Owner"


def test_project_crud_and_dashboard_summary(client: TestClient, auth_headers: dict[str, str]):
    created = client.post(
        "/api/v1/projects",
        headers=auth_headers,
        json={
            "name": "Maple Villa",
            "location": "Austin, TX",
            "status": "in_progress",
            "plot_area_sqft": 2400,
            "built_up_area_sqft": 1800,
            "quality_tier": "standard",
            "estimated_budget": 3200000,
            "initialize_default_stages": True,
        },
    )
    assert created.status_code == 201
    project_id = created.json()["id"]

    listed = client.get("/api/v1/projects", headers=auth_headers)
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    dash = client.get("/api/v1/dashboard/summary", headers=auth_headers)
    assert dash.status_code == 200
    summary = dash.json()
    assert summary["active_projects_count"] == 1
    assert summary["total_estimated_budget"] == 3200000.0
    assert len(summary["budget_vs_expense"]) == 1

    deleted = client.delete(f"/api/v1/projects/{project_id}", headers=auth_headers)
    assert deleted.status_code == 204
