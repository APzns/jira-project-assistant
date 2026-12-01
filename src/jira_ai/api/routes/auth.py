"""auth.py (routes) — login, logout and current-user endpoints for session-cookie auth."""

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from pathlib import Path

from src.jira_ai.api.services import auth
from src.jira_ai.api.services.security import log_security_event

router = APIRouter(tags=["auth"])

LOGIN_PAGE = Path(__file__).resolve().parents[4] / "frontend" / "login.html"


class LoginRequest(BaseModel):
    username: str
    password: str


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.get("/login", include_in_schema=False)
def login_page() -> FileResponse:
    return FileResponse(LOGIN_PAGE, headers={"Cache-Control": "no-store"})


@router.post("/auth/login")
def login(payload: LoginRequest, request: Request) -> Response:
    ip = _client_ip(request)
    if not auth.login_allowed(ip):
        log_security_event("LOGIN_THROTTLED", f"Too many login attempts for '{payload.username[:40]}'", ip)
        return JSONResponse(
            {"detail": "Too many login attempts. Try again in a minute."},
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    user = auth.authenticate(payload.username, payload.password)
    if user is None:
        log_security_event("LOGIN_FAILED", f"Invalid credentials for '{payload.username[:40]}'", ip)
        return JSONResponse(
            {"detail": "Invalid username or password."},
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    response = JSONResponse({"username": user.username, "role": user.role})
    response.set_cookie(
        auth.SESSION_COOKIE,
        auth.create_session_token(user),
        max_age=auth.session_max_age_s(),
        httponly=True,
        samesite="lax",
        secure=auth.is_secure_request(request),
        path="/",
    )
    log_security_event("LOGIN_OK", f"User '{user.username}' ({user.role}) signed in", ip)
    return response


@router.post("/auth/logout")
def logout() -> Response:
    response = JSONResponse({"status": "logged_out"})
    response.delete_cookie(auth.SESSION_COOKIE, path="/")
    return response


@router.get("/auth/me")
def me(request: Request) -> dict:
    user = getattr(request.state, "user", None)
    return {"username": user.username, "role": user.role}
