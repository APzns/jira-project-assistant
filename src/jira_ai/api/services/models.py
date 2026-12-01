"""models.py — Centralized Gemini model configuration, rate-limit-aware smart routing, and shared client.

Replaces the 3 separate CANDIDATE_MODELS lists and _get_client() singletons that were
scattered across llm.py, assessment/prompts.py, and routes/skills.py.

Distributes requests across all available models to maximize the combined daily
budget (~130 RPD across 5 models on the free tier) instead of hammering a single
model until it 429s.
"""

from __future__ import annotations

import logging
import os
import time
from collections import defaultdict

from google import genai

logger = logging.getLogger("jira_ai")

# ---------------------------------------------------------------------------
# Available models — ordered by preference for each use case
# ---------------------------------------------------------------------------

# All available Gemini models (from API dashboard)
ALL_MODELS = [
    {"name": "gemini-3.5-flash",       "rpm": 5,  "tpm": 250_000, "rpd": 20, "tier": "standard"},
    {"name": "gemini-3-flash-preview", "rpm": 5,  "tpm": 250_000, "rpd": 20, "tier": "standard"},
    {"name": "gemini-3.7-flash",       "rpm": 5,  "tpm": 250_000, "rpd": 20, "tier": "standard"},
    {"name": "gemini-3.8-flash",       "rpm": 5,  "tpm": 250_000, "rpd": 20, "tier": "standard"},
    {"name": "gemini-3.6-flash",       "rpm": 5,  "tpm": 250_000, "rpd": 20, "tier": "standard"},
    {"name": "gemini-3.5-flash-lite",  "rpm": 15, "tpm": 250_000, "rpd": 50, "tier": "lite"},
]

# For chat / tool-calling: try top standard models first, then fail over quickly to lite
# before trying remaining standard variants so transient 503/504 spikes on standard models
# do not stall requests past the frontend timeout.
CHAT_MODELS = [
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-3.5-flash-lite",
    "gemini-3.7-flash",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
]

# For assessments & skills (structured JSON — lite is sufficient and has higher RPM/RPD)
LITE_FIRST_MODELS = [m["name"] for m in ALL_MODELS if m["tier"] == "lite"] + \
                    [m["name"] for m in ALL_MODELS if m["tier"] == "standard"]

# Retry delay between model attempts (200ms instead of 500ms)
RETRY_DELAY_S = 0.2

# Cap per-request model failover attempts so transient outages/rate limits do not
# cascade across all 6 models and exhaust daily Free Tier quotas.
MAX_MODEL_ATTEMPTS = 2
MAX_DEGRADED_ATTEMPTS = 1

# How long to back off a model after an error (must exceed per-attempt HTTP timeout so
# a single timed-out attempt does not immediately reset backoff on earlier failed models).
ERROR_BACKOFF_S = 120

# Per-attempt Gemini HTTP timeout (ms). Kept well below the 90s/120s browser timeout so
# failover across multiple models completes before the client aborts.
DEFAULT_TIMEOUT_MS = 25_000

# Model rate-limit metadata lookup
_MODEL_LIMITS = {m["name"]: m for m in ALL_MODELS}

# ---------------------------------------------------------------------------
# Usage tracking — lightweight in-memory per-model budget awareness
# ---------------------------------------------------------------------------

_model_usage: dict[str, dict] = defaultdict(lambda: {
    "rpm_window": [],    # timestamps of requests in the last 60 seconds
    "rpd_count": 0,      # requests today
    "rpd_date": "",      # YYYY-MM-DD for daily reset
    "last_error": 0.0,   # timestamp of last error (for backoff)
})


def get_timeout_ms() -> int:
    """Return configured per-attempt Gemini HTTP timeout in milliseconds."""
    return int(os.environ.get("GEMINI_TIMEOUT_MS", str(DEFAULT_TIMEOUT_MS)))


def is_rate_limit_error(exc: Exception | str) -> bool:
    """Return True if an exception indicates a 429 / quota / rate-limit failure."""
    msg = str(exc).lower()
    return any(tok in msg for tok in ("429", "resource_exhausted", "quota", "rate limit", "rate-limit"))


def is_daily_quota_error(exc: Exception | str) -> bool:
    """Return True if a rate-limit error indicates daily (RPD) rather than per-minute exhaustion."""
    if not is_rate_limit_error(exc):
        return False
    msg = str(exc).lower()
    return any(tok in msg for tok in ("perday", "per_day", "per day", "requestsperday"))


def is_timeout_error(exc: Exception | str) -> bool:
    """Return True if an exception indicates an HTTP/read timeout."""
    if isinstance(exc, TimeoutError):
        return True
    msg = str(exc).lower()
    return "timed out" in msg or "timeout" in msg


def _is_model_eligible(model_name: str, now: float, today: str, backoff_s: float) -> bool:
    """Return True if model_name is within RPD/RPM budget and not in error backoff."""
    usage = _model_usage[model_name]
    limits = _MODEL_LIMITS.get(model_name)
    if not limits:
        return False

    if usage["rpd_date"] != today:
        usage["rpd_count"] = 0
        usage["rpd_date"] = today

    if usage["rpd_count"] >= limits["rpd"] - 1:
        return False

    usage["rpm_window"] = [t for t in usage["rpm_window"] if now - t < 60]
    if len(usage["rpm_window"]) >= limits["rpm"] - 1:
        return False

    if usage["last_error"] and (now - usage["last_error"]) < backoff_s:
        return False

    return True


def any_model_available(prefer_lite: bool = False, exclude: set[str] | None = None) -> bool:
    """Return True if at least one non-excluded model is within budget and not in backoff."""
    candidates = LITE_FIRST_MODELS if prefer_lite else CHAT_MODELS
    today = time.strftime("%Y-%m-%d")
    now = time.time()
    backoff_s = max(ERROR_BACKOFF_S, get_timeout_ms() / 1000.0 + 60.0)
    return any(
        (not exclude or m not in exclude) and _is_model_eligible(m, now, today, backoff_s)
        for m in candidates
    )


def pick_model(prefer_lite: bool = False, exclude: set[str] | None = None) -> str:
    """Pick the best available model based on current rate-limit budget.
    
    Args:
        prefer_lite: If True, prefer lite models first (for structured JSON tasks).
                     If False, prefer standard models first (for chat/tool-calling).
        exclude: Optional set of model names already attempted in the current request,
                 ensuring retries advance through distinct models instead of looping.
    
    Returns:
        Model name string suitable for client.models.generate_content(model=...).
    """
    candidates = LITE_FIRST_MODELS if prefer_lite else CHAT_MODELS
    today = time.strftime("%Y-%m-%d")
    now = time.time()

    backoff_s = max(ERROR_BACKOFF_S, get_timeout_ms() / 1000.0 + 60.0)

    for model_name in candidates:
        if exclude and model_name in exclude:
            continue
        if _is_model_eligible(model_name, now, today, backoff_s):
            return model_name

    # All non-excluded models are near rate limits or in backoff — pick the least-recently-failed one
    logger.warning("All Gemini models near rate limits or in backoff; using least-loaded model.")
    if not candidates:
        # Safety guard: if candidates list is somehow empty (e.g. bad model config), use the
        # first model in ALL_MODELS as an absolute last resort rather than crashing with ValueError.
        logger.error("pick_model: candidates list is empty — falling back to first model in ALL_MODELS.")
        return ALL_MODELS[0]["name"]
    pool = [m for m in candidates if not (exclude and m in exclude)] or list(candidates)
    best = min(pool, key=lambda m: (_model_usage[m]["last_error"], _model_usage[m]["rpd_count"]))
    return best


def record_usage(model_name: str) -> None:
    """Record that a successful request was made to this model."""
    usage = _model_usage[model_name]
    usage["rpm_window"].append(time.time())
    today = time.strftime("%Y-%m-%d")
    if usage["rpd_date"] != today:
        usage["rpd_count"] = 0
        usage["rpd_date"] = today
    usage["rpd_count"] += 1


def record_error(model_name: str, exc: Exception | None = None) -> None:
    """Record a model failure for temporary backoff, and mark daily quota exhaustion when reported."""
    usage = _model_usage[model_name]
    usage["last_error"] = time.time()
    if exc is not None and is_daily_quota_error(exc):
        limits = _MODEL_LIMITS.get(model_name)
        if limits:
            today = time.strftime("%Y-%m-%d")
            usage["rpd_date"] = today
            usage["rpd_count"] = max(usage["rpd_count"], limits["rpd"])


def should_continue_failover(
    exc: Exception,
    attempt_idx: int,
    max_attempts: int,
    rate_limit_hits: int,
    tried: set[str],
) -> tuple[bool, int]:
    """Decide whether another failover attempt is warranted after a model error.

    Returns (should_retry, updated_rate_limit_hits). Stops immediately when
    the attempt budget is exhausted, two 429s occur in one call, or no healthy
    models remain outside backoff/RPD exhaustion.
    """
    if is_rate_limit_error(exc):
        rate_limit_hits += 1
        if rate_limit_hits >= 2:
            return False, rate_limit_hits

    if attempt_idx + 1 >= max_attempts:
        return False, rate_limit_hits

    if not any_model_available(prefer_lite=True, exclude=tried):
        return False, rate_limit_hits

    return True, rate_limit_hits


def generate_with_failover(
    contents,
    config,
    prefer_lite: bool = False,
    context_label: str = "LLM",
    validator=None,
):
    """Execute generate_content with bounded, quota-aware failover across Gemini models."""
    client = get_client()
    if not client:
        return None

    max_attempts = MAX_MODEL_ATTEMPTS if any_model_available(prefer_lite=prefer_lite) else MAX_DEGRADED_ATTEMPTS
    tried: set[str] = set()
    rate_limit_hits = 0
    current_prefer_lite = prefer_lite

    for attempt_idx in range(max_attempts):
        model_name = pick_model(prefer_lite=current_prefer_lite, exclude=tried)
        if model_name in tried:
            break
        tried.add(model_name)
        try:
            resp = client.models.generate_content(
                model=model_name,
                contents=contents,
                config=config,
            )
            if validator is not None:
                if validator(resp):
                    record_usage(model_name)
                    return resp
                raise ValueError("Response failed validation.")
            if resp:
                record_usage(model_name)
                return resp
        except Exception as exc:
            logger.warning("%s failed (model=%s, attempt=%d/%d): %s", context_label, model_name, attempt_idx + 1, max_attempts, exc)
            record_error(model_name, exc)
            should_retry, rate_limit_hits = should_continue_failover(
                exc, attempt_idx, max_attempts, rate_limit_hits, tried
            )
            if not should_retry:
                break
            # Escalate failover to lite tier (higher RPM/RPD) instead of another preview/standard model
            current_prefer_lite = True
            time.sleep(RETRY_DELAY_S)

    return None


def get_usage_summary() -> dict:
    """Return a snapshot of per-model usage for debugging / monitoring."""
    today = time.strftime("%Y-%m-%d")
    now = time.time()
    summary = {}
    for m in ALL_MODELS:
        usage = _model_usage[m["name"]]
        rpm_active = len([t for t in usage.get("rpm_window", []) if now - t < 60])
        rpd = usage["rpd_count"] if usage.get("rpd_date") == today else 0
        summary[m["name"]] = {
            "rpm_used": rpm_active,
            "rpm_limit": m["rpm"],
            "rpd_used": rpd,
            "rpd_limit": m["rpd"],
        }
    return summary


# ---------------------------------------------------------------------------
# Shared Gemini client singleton
# ---------------------------------------------------------------------------

_client = None


def get_client() -> genai.Client | None:
    """Return a shared Gemini client singleton, or None if API key is missing or testing mode is active."""
    if os.environ.get("TESTING", "").lower() in ("true", "1") or os.environ.get("MOCK_LLM", "").lower() in ("true", "1"):
        return None
    global _client
    api_key = os.environ.get("GEMINI_API_KEY", "")
    if not api_key:
        try:
            from src.jira_ai.config import get_settings
            api_key = get_settings().gemini_api_key
        except Exception:
            pass
    if not api_key:
        return None
    if _client is None:
        try:
            timeout_ms = get_timeout_ms()
            _client = genai.Client(api_key=api_key, http_options={"timeout": timeout_ms})
        except Exception as exc:
            logger.warning("Failed to initialize genai.Client: %s", exc)
            return None
    return _client
