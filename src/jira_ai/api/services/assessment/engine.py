"""engine.py — Core assessment orchestrator and caching service."""

import json
from datetime import UTC, datetime

from src.jira_ai.api.services.assessment.context import (
    _compute_metrics,
    _synthetic_metrics,
    compact_metrics,
)
from src.jira_ai.api.services.assessment.evaluators import (
    _build_monte_carlo,
    _forecast_delay_days,
    _load_risk_lenses,
)
from src.jira_ai.api.services.assessment.prompts import (
    _build_fallback_assessment,
    _call_gemini_assessment,
)
from src.jira_ai.api.services.context import load_project_context
from src.jira_ai.ingestion.models import AssessmentCache

REAL_CACHE_ID = 1
SYNTHETIC_CACHE_ID = 2


def _get_cache_id(mode: str, project_key: str | None) -> int:
    """Return a deterministic cache ID for mode + project_key."""
    is_synth = (mode == "synthetic")
    if not project_key or project_key.upper() in ("ALL", "GLOBAL"):
        return SYNTHETIC_CACHE_ID if is_synth else REAL_CACHE_ID
    
    base = 20000 if is_synth else 10000
    key_hash = sum(ord(c) * (31 ** i) for i, c in enumerate(project_key.upper())) % 9000
    return base + key_hash


def _save_to_cache(db, assessment: dict, cache_id: int = REAL_CACHE_ID) -> None:
    """Write the latest assessment into the cache row for this mode & project."""
    row = db.get(AssessmentCache, cache_id)
    payload = json.dumps(assessment, default=str)
    if row is None:
        row = AssessmentCache(id=cache_id, payload=payload,
                              generated_at=datetime.now(UTC).replace(tzinfo=None))
        db.add(row)
    else:
        row.payload = payload
        row.generated_at = datetime.now(UTC).replace(tzinfo=None)
    db.commit()


ASSESSMENT_CACHE_TTL = 14400  # 4 hours


def get_cached_assessment(
    db,
    mode: str = "real",
    project_key: str | None = None,
    max_age_seconds: int | None = ASSESSMENT_CACHE_TTL,
) -> dict | None:
    """Return the last saved assessment for this mode & project, or None if none yet or expired."""
    cache_id = _get_cache_id(mode, project_key)
    row = db.get(AssessmentCache, cache_id)
    if row is None:
        return None

    if max_age_seconds is not None and row.generated_at:
        now = datetime.now(UTC).replace(tzinfo=None)
        age = (now - row.generated_at).total_seconds()
        if age > max_age_seconds or row.generated_at.date() < now.date():
            return None

    data = json.loads(row.payload)
    if isinstance(data, dict) and "metrics" in data:
        data["monte_carlo"] = _build_monte_carlo(data["metrics"])
    return data


def get_instant_assessment(db, mode: str = "real", project_key: str | None = None) -> dict:
    """Return cached assessment if available, or compute deterministic metrics & fallback without calling LLM."""
    cached = get_cached_assessment(db, mode=mode, project_key=project_key)
    if cached is not None:
        return cached

    return assess(db, mode=mode, project_key=project_key, use_llm=False)


def warmup_assessment_cache(db, mode: str = "real", force: bool = False) -> list[str]:
    """Pre-compute metrics & baseline assessments for all registered projects in one pass.
    Executed at the end of ingestion so subsequent UI dashboard navigation is 0ms."""
    from pathlib import Path
    project_keys = ["ALL", "HRZ", "CORE", "CHK", "MOB"]
    try:
        settings_file = Path(__file__).resolve().parents[4] / ".agents" / "settings" / "projects.json"
        if settings_file.exists():
            data = json.loads(settings_file.read_text(encoding="utf-8"))
            for p in data.get("projects", []):
                k = p.get("key")
                if k and k not in project_keys and not p.get("archived", False):
                    project_keys.append(k)
    except Exception:
        pass

    warmed = []
    for pkey in project_keys:
        try:
            if force:
                cache_id = _get_cache_id(mode, pkey)
                row = db.get(AssessmentCache, cache_id)
                if row:
                    db.delete(row)
                    db.commit()
            get_instant_assessment(db, mode=mode, project_key=pkey)
            warmed.append(pkey)
        except Exception:
            pass
    return warmed


def assess(db, mode: str = "real", project_key: str | None = None, use_llm: bool = True) -> dict:
    """Generate or refresh program-status assessment for a specific project or the global portfolio."""
    cache_id = _get_cache_id(mode, project_key)
    if mode == "synthetic":
        metrics = _synthetic_metrics()
        metrics["project_key"] = project_key or "ALL"
    else:
        metrics = _compute_metrics(db, project_key=project_key)

    assessment = None
    if use_llm:
        lenses = _load_risk_lenses(project_key)
        context = load_project_context(project_key)

        today_str = datetime.now(UTC).strftime('%Y-%m-%d')
        project_header = f"Project Scope: {project_key.upper()}" if project_key and project_key.upper() not in ("ALL", "GLOBAL") else "Project Scope: ALL (Global Portfolio / All Projects)"

        project_milestone = metrics.get('project_milestone')
        if project_milestone:
            milestone_instructions = f"""4. For the project-deadline lens, the final milestone is '{project_milestone}'
   (the one with the latest release date). Judge whether the project will ship
   on time based on its completion and everything feeding it.

For milestones: base each milestone's status on the MILESTONE COMPLETION data
(completion % plus days-to-release relative to today's date: {today_str}). Use the milestone names exactly as they
appear. Do not invent milestones absent from that data. The statuses must be 'on_track', 'at_risk', or 'delayed'.
CRITICAL DATE AWARENESS: Today is {today_str}. If a milestone's target date has already passed (days_to_release < 0) and unfinished items remain, it is 'delayed' (overdue by X days). NEVER say 'days remaining' for release dates that have already passed."""
        else:
            milestone_instructions = f"""4. For the project-deadline lens, there are no predefined milestones. Judge whether the project will ship
   on time based on overall completion and forecast metrics relative to today's date: {today_str}.

Note: There are no milestones defined for this project. Do not invent any milestones."""

        prompt = f"""You are an experienced Technical Program Manager writing a
status assessment for stakeholders.

Today's Date: {today_str}
{project_header}

All numbers below were computed by a script and are exact as of {today_str}. Your job is to
INTERPRET them and write the commentary — do not compute or invent any figures.

Reason in this order:
1. Review the fixed commitments and milestones in the project charter.
2. Examine the program through the RISK LENSES below. For each lens, decide
   whether there is a risk, how severe it is, and what it implies. Identifying
   and rating risks is YOUR judgment — there are no pre-set verdicts.
3. ALWAYS cross-check the DECISION LOG before flagging anything: if a data
   pattern is explained by a deliberate decision, do NOT call it a risk.
{milestone_instructions}
5. Every point must carry an implication and, where warranted, an action.

CRITICAL FORMATTING INSTRUCTIONS FOR ALL SUMMARIES:
- DO NOT write walls of text or long paragraphs.
- Use Markdown formatting extensively: use bullet points for lists, bold text for key metrics/terms, and keep sentences short, punchy, and highly readable.
- Use emojis (e.g., ⚠️, ✅, 🚨, 📉, 📈) where appropriate to highlight key statuses and metrics.
- Structure your output so it is easy to scan quickly.
- CRITICAL: DO NOT calculate averages or do math on your own. Only cite the exact percentages provided in the summary strings.

For 'ai_summary', write a structured executive summary using standard Markdown bullet points (e.g. starting with `* ` or `- ` on a new line for each item) covering: Overall Verdict, Biggest Risk, and Next Step.

For 'predictability_comment', write 1-2 punchy sentences interpreting the overall predictability percentage: are the teams consistently delivering what they commit to? Is the trend improving, flat, or declining?

For 'predictability_summary', write a structured, insightful analysis using bullet points (NOT paragraphs) evaluating delivery predictability:
- Overall Performance & Deadline Impact: Evaluate the predictability trend and how it impacts upcoming milestones.
- Team Comparison: Compare per-team predictability, explicitly highlighting top performers, struggling teams, and delivery volatility.
- Risks & Root Causes: Synthesize underlying risks—such as upcoming overcommitment, defect ratio drag, or cross-team dependency conflicts.

For 'quality_summary', write a structured, insightful analysis using bullet points (NOT paragraphs) evaluating software quality, defect capacity drag, and bug trends:
- Overall Defect Performance: Interpret the overall defect ratio percentage and capacity drag.
- Sprint & Team Hotspots: Identify specific teams or sprints with elevated defect SP ratios.
- Quality Impact: Evaluate how bug backlog and defect drag affect feature velocity.

For 'quality_actions', write 2-4 actionable next steps suggestions specifically targeting defect reduction, quality improvement, test automation, and bug remediation.

For 'telemetry_breakdown', provide an array of exactly 5 objects representing the high-level dashboard box metrics: "Overall Status", "Predictability", "Unresolved Defects", "Cross-Team Blockers", and "Scope Delivery". For each metric, provide its current 'value' (from the metrics snapshot) and an 'ai_comment' explaining exactly WHY that metric is what it is (e.g. why is predictability at 85%? why are there 2 blockers? why is scope delivery delayed?). Keep the ai_comment to 1-2 punchy sentences explaining the underlying data logic.

EXAMPLE tone and depth (do not copy verbatim — adapt to the actual data):
- headline: "M2 at risk — compliance work 38% complete with 14 days to release"
- ai_summary: "Project Horizon is at risk. M2 (Security & Compliance) is 38%
  complete with only 14 days until its release date, making on-time delivery
  unlikely without intervention. The single biggest threat is 4 cross-team
  blocking dependencies on the Platform Squad, which cannot clear until Sprint 5.
  The immediate next step is to swarm M2 blockers and reassess M2 scope with
  the Security Lead."
- risk finding: "M2 has 62% of its work items still in To Do or In Progress
  with 14 days to release. At the current velocity of 165 points/sprint, the
  remaining 47 points would take ~0.3 sprints, but 12 of those items are
  blocked by unresolved cross-team dependencies."

Return your assessment in the required structured format.

===== PROJECT CONTEXT =====
Today's Date: {datetime.now(UTC).strftime('%Y-%m-%d')}
{context}

===== RISK LENSES (what to examine — you write the findings) =====
{lenses}

===== METRICS SNAPSHOT (script-computed, exact) =====
{json.dumps(compact_metrics(metrics), default=str)}
"""

        assessment = _call_gemini_assessment(prompt)

    if assessment is None:
        if use_llm:
            cached = get_cached_assessment(db, mode=mode, project_key=project_key)
            if cached and isinstance(cached, dict) and "overall_status" in cached:
                assessment = cached
                assessment["notice"] = "Metrics updated. AI commentary preserved from cached report (LLM temporarily busy)."
        if assessment is None:
            assessment = _build_fallback_assessment(metrics, mode=mode)
            if use_llm:
                assessment["notice"] = "Metrics updated. AI commentary generated via deterministic fallback (LLM temporarily busy)."

    assessment.setdefault("predictability_comment", "")
    assessment.setdefault("predictability_summary", "")
    assessment["project_key"] = project_key or "ALL"
    assessment["metrics"] = metrics
    assessment["mode"] = mode
    assessment["generated_at"] = datetime.now(UTC).replace(tzinfo=None).isoformat()
    assessment["monte_carlo"] = _build_monte_carlo(metrics)
    metrics["forecast_delay_days"] = _forecast_delay_days(metrics)

    overdue_pct = metrics.get("overdue_points_pct", 0)
    milestones_data = metrics.get("milestone_completion", {})
    any_milestone_delayed = False
    for name, info in milestones_data.items():
        pct = info.get("percent_done", 0)
        days = info.get("days_to_release")
        if days is not None and days < 0 and pct < 100:
            any_milestone_delayed = True
            break

    progress_behind = (overdue_pct > 0) or any_milestone_delayed
    mc_behind = metrics.get("forecast_delay_days") is not None and metrics["forecast_delay_days"] > 0

    if mc_behind and progress_behind:
        calculated_status = "delayed"
    elif mc_behind or progress_behind:
        calculated_status = "at_risk"
    else:
        calculated_status = "on_track"

    assessment["overall_status"] = calculated_status

    ms_keys = list(milestones_data.keys())
    has_prior_behind = False
    for ms in assessment.get("milestones", []):
        if ms.get("status") == "off_track":
            ms["status"] = "delayed"
        name = ms.get("name", "")
        if name and ms_keys:
            prefix = name.split()[0].upper() if name.split() else ""
            for db_name in ms_keys:
                if db_name.upper().startswith(prefix):
                    ms["name"] = db_name
                    break

        info = milestones_data.get(ms.get("name"), {})
        pct = info.get("percent_done", 0)
        days = info.get("days_to_release")
        if (days is not None and days < 0 and pct < 100) or ms.get("status") in ("delayed", "at_risk"):
            has_prior_behind = True
        elif has_prior_behind and pct < 100:
            ms["status"] = "at_risk"

    _save_to_cache(db, assessment, cache_id=cache_id)
    return assessment

