"""test_auth.py — Session-cookie authentication, RBAC policy and auth configuration."""

import json

import pytest
from fastapi.testclient import TestClient

from src.jira_ai.api.main import app
from src.jira_ai.api.services import auth
from src.jira_ai.config import get_settings

FAST = 1000  # PBKDF2 iterations: fast enough for tests


def _users():
    return {
        "vera": auth.User("vera", "viewer", auth.hash_password("viewer-pw", FAST)),
        "mona": auth.User("mona", "manager", auth.hash_password("manager-pw", FAST)),
        "adam": auth.User("adam", "admin", auth.hash_password("admin-pw", FAST)),
    }


@pytest.fixture(autouse=True)
def multi_user_store(monkeypatch):
    users = _users()
    monkeypatch.setattr(auth, "get_users", lambda: users)
    auth.clear_login_throttle()
    yield users
    auth.clear_login_throttle()


def _login(username, password):
    client = TestClient(app)
    resp = client.post("/auth/login", json={"username": username, "password": password})
    return client, resp


def _client_for(role):
    name, pw = {"viewer": ("vera", "viewer-pw"), "manager": ("mona", "manager-pw"), "admin": ("adam", "admin-pw")}[role]
    client, resp = _login(name, pw)
    assert resp.status_code == 200
    return client


# ---------------------------------------------------------------- unauthenticated access


def test_api_requires_login_and_does_not_trigger_browser_prompt():
    resp = TestClient(app).get("/projects")
    assert resp.status_code == 401
    assert "www-authenticate" not in resp.headers  # would pop the native Basic dialog


def test_html_navigation_redirects_to_login():
    resp = TestClient(app).get("/", headers={"accept": "text/html"}, follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"].startswith("/login?next=")


def test_open_paths_need_no_session():
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert "text/html" in login_page.headers["content-type"]


def test_basic_auth_header_no_longer_accepted():
    resp = TestClient(app).get("/projects", headers={"Authorization": "Basic ZGVtbzpEZW0wNjQzNQ=="})
    assert resp.status_code == 401


# ---------------------------------------------------------------- login / logout / session


def test_login_success_sets_hardened_cookie():
    client, resp = _login("vera", "viewer-pw")
    assert resp.status_code == 200
    assert resp.json() == {"username": "vera", "role": "viewer"}
    cookie = resp.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie and "secure" not in cookie
    assert client.get("/me").json() == {"username": "vera", "role": "viewer"}


def test_cookie_is_secure_behind_https_proxy():
    client = TestClient(app)
    resp = client.post(
        "/auth/login",
        json={"username": "vera", "password": "viewer-pw"},
        headers={"x-forwarded-proto": "https"},
    )
    assert "secure" in resp.headers["set-cookie"].lower()


@pytest.mark.parametrize("username,password", [("vera", "wrong"), ("nobody", "viewer-pw"), ("", "")])
def test_login_rejects_bad_credentials(username, password):
    _, resp = _login(username, password)
    assert resp.status_code == 401
    assert "set-cookie" not in resp.headers


def test_login_is_throttled():
    codes = [_login("vera", "bad")[1].status_code for _ in range(11)]
    assert codes[:10] == [401] * 10
    assert codes[10] == 429


def test_logout_clears_session():
    client = _client_for("viewer")
    assert client.get("/projects").status_code == 200
    client.post("/auth/logout")
    assert client.get("/projects").status_code == 401


def test_tampered_cookie_rejected():
    client = _client_for("viewer")
    client.cookies.set(auth.SESSION_COOKIE, client.cookies.get(auth.SESSION_COOKIE) + "x")
    assert client.get("/projects").status_code == 401


def test_expired_session_rejected(monkeypatch):
    client = _client_for("viewer")
    monkeypatch.setattr(auth, "session_max_age_s", lambda: -1)
    assert client.get("/projects").status_code == 401


def test_removed_user_loses_access_immediately(monkeypatch):
    client = _client_for("viewer")
    monkeypatch.setattr(auth, "get_users", lambda: {})
    assert client.get("/projects").status_code == 401


def test_session_cookie_never_contains_role_or_password():
    client = _client_for("admin")
    token = client.cookies.get(auth.SESSION_COOKIE)
    payload = auth._serializer().loads(token)
    assert payload == {"u": "adam"}


# ---------------------------------------------------------------- CSRF


def test_cross_origin_state_change_blocked():
    client = _client_for("manager")
    resp = client.post("/projects", json={}, headers={"origin": "http://evil.example"})
    assert resp.status_code == 403
    assert "Cross-origin" in resp.json()["detail"]


def test_same_origin_state_change_allowed_through_csrf_check():
    client = _client_for("manager")
    resp = client.post("/projects", json={}, headers={"origin": "http://testserver"})
    assert resp.status_code not in (401, 403)  # 422 validation error, not an auth failure


# ---------------------------------------------------------------- RBAC through the API


def test_viewer_can_read_and_analyse_but_not_modify():
    client = _client_for("viewer")
    assert client.get("/projects").status_code == 200
    assert client.post("/ask", json={"question": "hello"}).status_code not in (401, 403)
    assert client.post("/projects", json={}).status_code == 403
    assert client.put("/settings", json={}).status_code in (403, 405)
    assert client.post("/settings", json={}).status_code == 403
    assert client.post("/stakeholders", json={}).status_code == 403


def test_manager_can_modify_but_not_destroy():
    client = _client_for("manager")
    assert client.post("/projects", json={}).status_code == 422  # allowed; body invalid
    assert client.delete("/projects/NOPE").status_code == 403
    assert client.post("/projects/reset").status_code == 403
    assert client.post("/reports/reset").status_code == 403
    assert client.post("/stakeholders/reset").status_code == 403


def test_admin_passes_authorization_for_destructive_routes():
    client = _client_for("admin")
    # A missing key is used so nothing is actually deleted.
    resp = client.delete("/projects/NOPE-DOES-NOT-EXIST")
    assert resp.status_code not in (401, 403)


# ---------------------------------------------------------------- policy invariants


def _api_routes():
    for route in app.routes:
        methods = getattr(route, "methods", None)
        if methods:
            for method in methods - {"HEAD", "OPTIONS"}:
                yield method, route.path


def test_every_route_resolves_to_a_valid_role():
    for method, path in _api_routes():
        assert auth.required_role(method, path) in auth.ROLES, (method, path)


def test_mutating_routes_require_manager_unless_analysis():
    analysis = ("/ask", "/assistant", "/skills", "/auth")
    for method, path in _api_routes():
        if method in {"POST", "PUT", "PATCH", "DELETE"} and not path.startswith(analysis):
            assert auth.has_role(auth.User("x", "manager", ""), auth.required_role(method, path)), (method, path)
            assert auth.required_role(method, path) != "viewer", (method, path)


def test_all_reset_and_project_delete_routes_are_admin_only():
    for method, path in _api_routes():
        if path.endswith("/reset") or (method == "DELETE" and path.startswith("/projects")):
            assert auth.required_role(method, path) == "admin", (method, path)


# ---------------------------------------------------------------- passwords & config


def test_password_hash_roundtrip_and_salting():
    h1, h2 = auth.hash_password("s3cret", FAST), auth.hash_password("s3cret", FAST)
    assert h1 != h2
    assert auth.verify_password("s3cret", h1)
    assert not auth.verify_password("S3cret", h1)
    assert not auth.verify_password("s3cret", "garbage")


def test_parse_users_accepts_valid_config():
    raw = json.dumps([{"username": "a", "role": "Admin", "password_hash": auth.hash_password("x", FAST)}])
    assert auth.parse_users(raw)["a"].role == "admin"


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        "[]",
        '{"username": "a"}',
        '[{"username": "a", "role": "root", "password_hash": "pbkdf2_sha256$1$a$b"}]',
        '[{"username": "a", "role": "admin", "password_hash": "plaintext"}]',
        '[{"role": "admin", "password_hash": "pbkdf2_sha256$1$a$b"}]',
    ],
)
def test_parse_users_rejects_bad_config(raw):
    with pytest.raises(ValueError):
        auth.parse_users(raw)


def test_parse_users_rejects_duplicates():
    entry = {"username": "a", "role": "admin", "password_hash": "pbkdf2_sha256$1$a$b"}
    with pytest.raises(ValueError):
        auth.parse_users(json.dumps([entry, entry]))


def test_startup_requires_session_secret_with_auth_users(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "auth_users", "[]")
    monkeypatch.setattr(settings, "session_secret", "")
    monkeypatch.setattr(settings, "testing", False)
    with pytest.raises(RuntimeError):
        auth.validate_auth_config()
