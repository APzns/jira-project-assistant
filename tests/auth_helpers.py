"""auth_helpers.py — Shared helpers for tests that need a signed-in client."""

import os

from fastapi.testclient import TestClient

from src.jira_ai.api.services import auth


def default_credentials() -> tuple[str, str]:
    """Legacy single-admin test credentials (from the environment, so CI and local agree)."""
    return os.environ.get("BASIC_AUTH_USER", "demo"), os.environ.get("BASIC_AUTH_PASS", "Dem06435")


def login(client: TestClient, username: str | None = None, password: str | None = None):
    """Sign in via /auth/login; the session cookie is kept on the client."""
    default_user, default_pass = default_credentials()
    auth.clear_login_throttle()
    response = client.post(
        "/auth/login",
        json={"username": username or default_user, "password": password or default_pass},
    )
    assert response.status_code == 200, response.text
    return response


def authed_client(app, username: str | None = None, password: str | None = None) -> TestClient:
    """Return a TestClient already signed in (defaults to the legacy admin test user)."""
    client = TestClient(app)
    login(client, username, password)
    return client
