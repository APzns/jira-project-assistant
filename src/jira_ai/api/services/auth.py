"""auth.py — Session-cookie authentication with role-based access control (RBAC).

Design:
* Users come from the ``AUTH_USERS`` setting (JSON list) with PBKDF2-hashed passwords.
  If it is empty, the legacy ``BASIC_AUTH_USER`` / ``BASIC_AUTH_PASS`` pair becomes a single
  ``admin`` user so existing deployments keep working during migration.
* A successful login sets a signed, HttpOnly, SameSite=Lax cookie that holds ONLY the
  username. The role is looked up from the user store on every request, so removing a user
  or changing a role takes effect immediately.
* Authorization is a single auditable policy (``required_role``) enforced by middleware.

Generate a password hash with:  ``python -m src.jira_ai.api.services.auth``
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import secrets
import time
from dataclasses import dataclass
from functools import lru_cache

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from starlette.requests import Request

from src.jira_ai.config import get_settings

logger = logging.getLogger("jira_ai.auth")

ROLES = ("viewer", "manager", "admin")
_RANK = {role: idx for idx, role in enumerate(ROLES)}

SESSION_COOKIE = "jira_ai_session"
PBKDF2_ITERATIONS = 600_000
_ALGO = "pbkdf2_sha256"
# Hash used to equalize timing when the username does not exist.
_DUMMY_HASH = f"{_ALGO}$1000${base64.b64encode(b'0' * 16).decode()}${base64.b64encode(b'0' * 32).decode()}"

_LOGIN_WINDOW_S = 60
_LOGIN_MAX_ATTEMPTS = 10
_login_attempts: dict[str, list[float]] = {}


@dataclass(frozen=True)
class User:
    username: str
    role: str
    password_hash: str


# --------------------------------------------------------------------------- passwords


def hash_password(password: str, iterations: int = PBKDF2_ITERATIONS) -> str:
    """Return a self-describing PBKDF2-SHA256 hash string."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return (
        f"{_ALGO}${iterations}${base64.b64encode(salt).decode()}"
        f"${base64.b64encode(digest).decode()}"
    )


def verify_password(password: str, stored: str) -> bool:
    """Constant-time verification of a password against a stored hash string."""
    try:
        algo, iterations, salt_b64, digest_b64 = stored.split("$")
        if algo != _ALGO:
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(digest_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    except Exception:
        return False
    return hmac.compare_digest(actual, expected)


# --------------------------------------------------------------------------- user store


def parse_users(raw: str) -> dict[str, User]:
    """Parse and validate the AUTH_USERS JSON. Raises ValueError on any problem."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"AUTH_USERS is not valid JSON: {exc}") from exc
    if not isinstance(data, list) or not data:
        raise ValueError("AUTH_USERS must be a non-empty JSON list.")

    users: dict[str, User] = {}
    for entry in data:
        if not isinstance(entry, dict):
            raise ValueError("Each AUTH_USERS entry must be an object.")
        username = str(entry.get("username", "")).strip()
        role = str(entry.get("role", "")).strip().lower()
        pw_hash = str(entry.get("password_hash", "")).strip()
        if not username:
            raise ValueError("AUTH_USERS entry is missing 'username'.")
        if role not in _RANK:
            raise ValueError(f"User '{username}' has invalid role '{role}'. Valid: {', '.join(ROLES)}.")
        if not pw_hash.startswith(f"{_ALGO}$") or pw_hash.count("$") != 3:
            raise ValueError(f"User '{username}' has a malformed password_hash.")
        if username in users:
            raise ValueError(f"Duplicate username '{username}' in AUTH_USERS.")
        users[username] = User(username, role, pw_hash)
    return users


@lru_cache
def get_users() -> dict[str, User]:
    """Return the configured users (cached). Empty dict means nobody can log in (fail closed)."""
    settings = get_settings()
    if settings.auth_users.strip():
        return parse_users(settings.auth_users)

    if settings.basic_auth_pass:
        # Legacy single-user mode. The password already lives in plaintext config, so a cheap
        # in-memory hash is sufficient and keeps login fast.
        legacy = User(
            settings.basic_auth_user or "demo",
            "admin",
            hash_password(settings.basic_auth_pass, iterations=1000),
        )
        logger.warning(
            "AUTH_USERS is not set; using legacy BASIC_AUTH_USER/BASIC_AUTH_PASS as a single "
            "admin user. Configure AUTH_USERS for per-user roles."
        )
        return {legacy.username: legacy}

    logger.error("No users configured (AUTH_USERS / BASIC_AUTH_PASS empty): all logins will fail.")
    return {}


def reset_user_cache() -> None:
    """Clear cached users and signing key (used by tests after changing settings)."""
    get_users.cache_clear()
    _serializer.cache_clear()


def validate_auth_config() -> None:
    """Fail fast at startup on a malformed or unsafe configuration."""
    settings = get_settings()
    get_users()  # raises ValueError for malformed AUTH_USERS
    if settings.auth_users.strip() and not settings.session_secret and not settings.testing:
        raise RuntimeError("SESSION_SECRET is required when AUTH_USERS is configured.")


def authenticate(username: str, password: str) -> User | None:
    """Return the user if credentials are valid, else None (timing-equalized)."""
    user = get_users().get(username.strip())
    if user is None:
        verify_password(password, _DUMMY_HASH)
        return None
    return user if verify_password(password, user.password_hash) else None


# --------------------------------------------------------------------------- sessions


@lru_cache
def _serializer() -> URLSafeTimedSerializer:
    settings = get_settings()
    secret = settings.session_secret
    if not secret:
        # Legacy mode: derive a stable key from the configured password so that sessions work
        # across Cloud Run instances and restarts without an extra secret.
        secret = hashlib.sha256(f"jira-ai-session|{settings.basic_auth_pass}".encode()).hexdigest()
        if not settings.basic_auth_pass:
            secret = secrets.token_urlsafe(32)
    return URLSafeTimedSerializer(secret, salt="jira-ai-session")


def session_max_age_s() -> int:
    return int(get_settings().session_max_age_hours * 3600)


def create_session_token(user: User) -> str:
    return _serializer().dumps({"u": user.username})


def user_from_token(token: str | None) -> User | None:
    if not token:
        return None
    try:
        payload = _serializer().loads(token, max_age=session_max_age_s())
    except (BadSignature, SignatureExpired):
        return None
    return get_users().get(str(payload.get("u", "")))


def user_from_request(request: Request) -> User | None:
    return user_from_token(request.cookies.get(SESSION_COOKIE))


def current_username(request: Request) -> str:
    """Username of the authenticated user (set by the auth middleware)."""
    user = getattr(request.state, "user", None)
    return user.username if user else "demo"


def is_secure_request(request: Request) -> bool:
    """True when the client connection is HTTPS (directly or via a TLS-terminating proxy)."""
    forwarded = request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
    return forwarded == "https" or request.url.scheme == "https"


def login_allowed(client_ip: str) -> bool:
    """Brute-force throttle: max attempts per IP per minute (per instance)."""
    now = time.time()
    attempts = [t for t in _login_attempts.get(client_ip, []) if now - t < _LOGIN_WINDOW_S]
    if len(attempts) >= _LOGIN_MAX_ATTEMPTS:
        _login_attempts[client_ip] = attempts
        return False
    attempts.append(now)
    _login_attempts[client_ip] = attempts
    if len(_login_attempts) > 1000:
        for ip in [k for k, v in _login_attempts.items() if not v or now - v[-1] > _LOGIN_WINDOW_S]:
            del _login_attempts[ip]
    return True


def clear_login_throttle() -> None:
    _login_attempts.clear()


# --------------------------------------------------------------------------- authorization

_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
# POST endpoints that only compute/answer (no project data is modified): viewers may use them.
_ANALYSIS_PREFIXES = ("/ask", "/assistant", "/skills")


def required_role(method: str, path: str) -> str:
    """Minimum role needed for a request. Single source of truth for the RBAC policy.

    * viewer  — read dashboards, run analysis/chat
    * manager — create/update projects, stakeholders, report templates, AI settings
    * admin   — destructive operations (resets, project deletion)
    """
    verb = method.upper()
    norm = path.rstrip("/") or "/"
    if norm.endswith("/reset"):
        return "admin"
    if verb == "DELETE" and (norm == "/projects" or norm.startswith("/projects/")):
        return "admin"
    if verb in _SAFE_METHODS:
        return "viewer"
    if norm == "/ask" or any(norm == p or norm.startswith(p + "/") for p in _ANALYSIS_PREFIXES):
        return "viewer"
    return "manager"


def has_role(user: User, needed: str) -> bool:
    return _RANK[user.role] >= _RANK[needed]


if __name__ == "__main__":  # pragma: no cover - small CLI helper
    import getpass

    pw = getpass.getpass("Password: ")
    if pw != getpass.getpass("Repeat:   "):
        raise SystemExit("Passwords do not match.")
    print(hash_password(pw))
