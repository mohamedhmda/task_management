"""Test suite for task endpoints — covers all 16 scenarios from the spec."""

from fastapi.testclient import TestClient


# ── Helpers ───────────────────────────────────────────────────────────────────


def _register_and_login(client: TestClient, email: str, password: str) -> dict[str, str]:
    """Register a second user and return their auth headers."""
    client.post("/auth/register", json={"email": email, "password": password})
    resp = client.post("/auth/login", data={"username": email, "password": password})
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_task(client: TestClient, headers: dict[str, str], **overrides) -> dict:
    """Create a task with sensible defaults, returning the response JSON."""
    payload = {"title": "Default task", "description": "desc", **overrides}
    resp = client.post("/tasks", json=payload, headers=headers)
    return resp.json()


# ── 1. Create task (authenticated, valid data) ───────────────────────────────


def test_create_task_success(client: TestClient, auth_headers: dict[str, str]) -> None:
    resp = client.post(
        "/tasks",
        json={
            "title": "Finish report",
            "description": "Q4 financial report",
            "due_date": "2025-12-31",
            "status": "incomplete",
        },
        headers=auth_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["title"] == "Finish report"
    assert data["status"] == "incomplete"
    assert "id" in data
    assert "owner_id" in data


# ── 2. Create task without auth token ────────────────────────────────────────


def test_create_task_no_auth(client: TestClient, registered_user: dict) -> None:
    resp = client.post("/tasks", json={"title": "No auth task"})
    assert resp.status_code == 401


# ── 3. Create task with missing title ────────────────────────────────────────


def test_create_task_missing_title(client: TestClient, auth_headers: dict[str, str]) -> None:
    resp = client.post("/tasks", json={"description": "no title"}, headers=auth_headers)
    assert resp.status_code == 422


# ── 4. Create task with title > 200 chars ────────────────────────────────────


def test_create_task_title_too_long(client: TestClient, auth_headers: dict[str, str]) -> None:
    resp = client.post(
        "/tasks",
        json={"title": "x" * 201},
        headers=auth_headers,
    )
    assert resp.status_code == 422


# ── 5. List tasks (authenticated) ───────────────────────────────────────────


def test_list_tasks_authenticated(client: TestClient, auth_headers: dict[str, str]) -> None:
    _create_task(client, auth_headers, title="Task A")
    _create_task(client, auth_headers, title="Task B")

    resp = client.get("/tasks", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 2
    assert len(data["tasks"]) == 2


# ── 6. List tasks without auth ──────────────────────────────────────────────


def test_list_tasks_no_auth(client: TestClient, registered_user: dict) -> None:
    resp = client.get("/tasks")
    assert resp.status_code == 401


# ── 7. List tasks with status filter ────────────────────────────────────────


def test_list_tasks_status_filter(client: TestClient, auth_headers: dict[str, str]) -> None:
    _create_task(client, auth_headers, title="Incomplete", status="incomplete")
    _create_task(client, auth_headers, title="Complete", status="complete")

    resp = client.get("/tasks", params={"status": "complete"}, headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["tasks"][0]["status"] == "complete"


# ── 8. List tasks with pagination ────────────────────────────────────────────


def test_list_tasks_pagination(client: TestClient, auth_headers: dict[str, str]) -> None:
    for i in range(5):
        _create_task(client, auth_headers, title=f"Task {i}")

    resp = client.get("/tasks", params={"skip": 2, "limit": 2}, headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 5  # total is unaffected by pagination
    assert len(data["tasks"]) == 2
    assert data["skip"] == 2
    assert data["limit"] == 2


# ── 9. Get task by ID (own task) ─────────────────────────────────────────────


def test_get_task_own(client: TestClient, auth_headers: dict[str, str]) -> None:
    task = _create_task(client, auth_headers, title="My task")
    resp = client.get(f"/tasks/{task['id']}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["title"] == "My task"


# ── 10. Get task by ID (another user's task) ─────────────────────────────────


def test_get_task_other_user(client: TestClient, auth_headers: dict[str, str]) -> None:
    task = _create_task(client, auth_headers, title="User A task")

    # Register and log in as a second user
    other_headers = _register_and_login(client, "other@example.com", "otherpassword")
    resp = client.get(f"/tasks/{task['id']}", headers=other_headers)
    assert resp.status_code == 404


# ── 11. Get task by non-existent ID ──────────────────────────────────────────


def test_get_task_nonexistent(client: TestClient, auth_headers: dict[str, str]) -> None:
    resp = client.get("/tasks/99999", headers=auth_headers)
    assert resp.status_code == 404


# ── 12. Update task (partial update) ─────────────────────────────────────────


def test_update_task_partial(client: TestClient, auth_headers: dict[str, str]) -> None:
    task = _create_task(client, auth_headers, title="Original", description="Old desc")

    resp = client.put(
        f"/tasks/{task['id']}",
        json={"title": "Updated"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["title"] == "Updated"
    # Description should remain unchanged
    assert data["description"] == "Old desc"


# ── 13. Update task not owned by user ────────────────────────────────────────


def test_update_task_other_user(client: TestClient, auth_headers: dict[str, str]) -> None:
    task = _create_task(client, auth_headers, title="User A task")

    other_headers = _register_and_login(client, "other2@example.com", "otherpassword")
    resp = client.put(
        f"/tasks/{task['id']}",
        json={"title": "Hacked"},
        headers=other_headers,
    )
    assert resp.status_code == 404


# ── 14. Delete task (own task) ───────────────────────────────────────────────


def test_delete_task_own(client: TestClient, auth_headers: dict[str, str]) -> None:
    task = _create_task(client, auth_headers, title="To delete")
    resp = client.delete(f"/tasks/{task['id']}", headers=auth_headers)
    assert resp.status_code == 204

    # Confirm it's gone
    resp = client.get(f"/tasks/{task['id']}", headers=auth_headers)
    assert resp.status_code == 404


# ── 15. Delete task not owned by user ────────────────────────────────────────


def test_delete_task_other_user(client: TestClient, auth_headers: dict[str, str]) -> None:
    task = _create_task(client, auth_headers, title="User A task")

    other_headers = _register_and_login(client, "other3@example.com", "otherpassword")
    resp = client.delete(f"/tasks/{task['id']}", headers=other_headers)
    assert resp.status_code == 404


# ── 16. Delete non-existent task ─────────────────────────────────────────────


def test_delete_task_nonexistent(client: TestClient, auth_headers: dict[str, str]) -> None:
    resp = client.delete("/tasks/99999", headers=auth_headers)
    assert resp.status_code == 404


# ── 17. Refresh token returns new token pair ─────────────────────────────────


def test_refresh_token_success(client: TestClient, registered_user: dict) -> None:
    login_resp = client.post(
        "/auth/login",
        data={"username": "test@example.com", "password": "strongpassword"},
    )
    refresh_token = login_resp.json()["refresh_token"]

    resp = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


# ── 18. Refresh with an access token (should fail) ──────────────────────────


def test_refresh_with_access_token(client: TestClient, registered_user: dict) -> None:
    login_resp = client.post(
        "/auth/login",
        data={"username": "test@example.com", "password": "strongpassword"},
    )
    access_token = login_resp.json()["access_token"]

    resp = client.post("/auth/refresh", json={"refresh_token": access_token})
    assert resp.status_code == 401


# ── 19. Refresh with invalid token ──────────────────────────────────────────


def test_refresh_with_invalid_token(client: TestClient) -> None:
    resp = client.post("/auth/refresh", json={"refresh_token": "not.a.real.token"})
    assert resp.status_code == 401


# ── 20. Using refresh token as access token (should fail) ────────────────────


def test_refresh_token_rejected_as_access(client: TestClient, registered_user: dict) -> None:
    login_resp = client.post(
        "/auth/login",
        data={"username": "test@example.com", "password": "strongpassword"},
    )
    refresh_token = login_resp.json()["refresh_token"]

    resp = client.get("/tasks", headers={"Authorization": f"Bearer {refresh_token}"})
    assert resp.status_code == 401

