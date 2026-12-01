"""main.py — FastAPI application entry point for the Jira AI analytics API."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote, urlparse

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from src.jira_ai.api.routes import (
    ask,
    assess,
    assistant,
    docs,
    projects,
    reports,
    settings,
    skills,
    stakeholders,
    stats,
)
from src.jira_ai.api.routes import auth as auth_routes
from src.jira_ai.api.services import auth
from src.jira_ai.logging_config import setup_logging

logger = setup_logging()
logger.info("Jira AI API service initializing...")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: validate auth config (fail fast) and pre-warm caches."""
    auth.validate_auth_config()
    _logger = logging.getLogger("jira_ai")
    try:
        from src.jira_ai.api.db import get_db
        db = next(get_db())
        try:
            from src.jira_ai.api.services.llm import _distinct_values
            _distinct_values(db)
            _logger.info("Startup: distinct values cache warmed.")
        except Exception as exc:
            _logger.warning("Startup: distinct values warmup skipped: %s", exc)
        finally:
            db.close()
    except Exception as exc:
        _logger.warning("Startup: warmup skipped (DB unavailable): %s", exc)
    yield


app = FastAPI(title="Jira AI API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---- Session auth + RBAC (protects the whole app: pages, static files, API) ----
# Paths that must work WITHOUT a session (health check for Cloud Run, login page + endpoints).
_OPEN_PATHS = {"/health", "/login", "/auth/login", "/auth/logout"}
_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def _json_error(status_code: int, detail: str) -> Response:
    return JSONResponse({"detail": detail}, status_code=status_code)


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    path = request.url.path
    if path in _OPEN_PATHS:
        return await call_next(request)

    user = auth.user_from_request(request)
    if user is None:
        wants_html = request.method == "GET" and "text/html" in request.headers.get("accept", "")
        if wants_html:
            return RedirectResponse(f"/login?next={quote(path)}", status_code=302)
        return _json_error(401, "Authentication required.")

    # CSRF defence in depth (cookies are SameSite=Lax): reject cross-origin state changes.
    if request.method in _UNSAFE_METHODS:
        origin = request.headers.get("origin")
        if origin and urlparse(origin).netloc != request.headers.get("host", ""):
            return _json_error(403, "Cross-origin request blocked.")

    needed = auth.required_role(request.method, path)
    if not auth.has_role(user, needed):
        return _json_error(403, f"This action requires the '{needed}' role.")

    request.state.user = user
    response = await call_next(request)
    if path.endswith((".js", ".css", ".html")) or path == "/":
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


# ---- API routes (must be registered BEFORE the static mount below) ----
app.include_router(stats.router)
app.include_router(ask.router)
app.include_router(assess.router)
app.include_router(docs.router)
app.include_router(skills.router)
app.include_router(settings.router)
app.include_router(stakeholders.router)
app.include_router(reports.router)
app.include_router(projects.router)
app.include_router(assistant.router)
app.include_router(auth_routes.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "jira-ai-api"}

@app.get("/me")
def get_me(request: Request) -> dict:
    user = request.state.user
    return {"username": user.username, "role": user.role}


# ---- Frontend (served from the same app, so one URL / one password) ----
FRONTEND_DIR = Path(__file__).resolve().parents[3] / "frontend"


@app.get("/")
def serve_index():
    return FileResponse(FRONTEND_DIR / "index.html")


# Serves styles.css, app.js, and anything else in frontend/.
# This mount is last on purpose — it catches all remaining paths at "/".
app.mount("/", StaticFiles(directory=FRONTEND_DIR), name="static")
