# Program Intelligence — Target Users and Enterprise Use Cases Specification

**Document Version:** 1.0  
**Project:** Jira Project Assistant (Program Intelligence)  
**Target Architecture:** FastAPI Monolith + PostgreSQL Analytical Store + Google Gemini Reasoning Engine + Vanilla JS Dashboard  
**Deployment Target:** Google Cloud Run (Containerized Monolith) + Google Cloud SQL  

---

## 1. Executive Summary & Context

**Program Intelligence** is an AI-powered delivery intelligence platform that bridges the gap between static program intent (stored in program charters, risk registers, and decision records) and dynamic Jira execution reality.

Traditional agile tools only report *what happened* (e.g., ticket status, raw burn-down, velocity numbers). **Program Intelligence** evaluates *what it means*:
- Are strategic delivery milestones on track?
- What cross-team dependencies are blocking critical paths?
- Is scope creep secretly jeopardizing launch commitments?
- Which specific, high-priority interventions should leaders take today?

This document defines the 8 enterprise user personas interacting with the system and specifies 22 actionable, end-to-end use cases detailing user goals, system touchpoints, AI skills, and business value.

---

## 2. System Architecture & Feature Ecosystem

```
+-----------------------------------------------------------------------------------+
|                                 Client Layer                                      |
|   Vanilla HTML/JS/CSS (Dashboard Views, Interactive SVG/Chart.js Visualizations)   |
+-----------------------------------------+-----------------------------------------+
                                          | HTTP Basic Auth (demo:Dem06435)
                                          v
+-----------------------------------------------------------------------------------+
|                             FastAPI Monolith Backend                              |
|  /api/v1/stats        /api/v1/assess       /api/v1/ask        /api/v1/assistant   |
|  (Deterministic SQL)  (AI Assessment)      (NL-to-Safe-SQL)   (Conversational)    |
|  /api/v1/skills       /api/v1/projects     /api/v1/reports    /api/v1/settings    |
+-------------------+--------------------+--------------------+---------------------+
                    |                    |                    |
                    v                    v                    v
+-----------------------+ +-------------------------+ +-----------------------------+
| PostgreSQL Analytics  | |  Intent Knowledge Base  | |    Gemini Reasoning Engine  |
| - Issues & Sprints    | |  - charter.md (Milestones)| |  - 18+ Domain AI Skills    |
| - Epics & FixVersions | |  - risks.md (Triggers)  | |  - Role-specific personas   |
| - Issue Links (Graph) | |  - decisions.md (Trades)| |  - Anti-hallucination rules |
+-----------------------+ +-------------------------+ +-----------------------------+
```

### Core UI Views & Corresponding AI Skills

| UI View Identifier | Route / Module | Primary AI Skills Utilized | Purpose |
| :--- | :--- | :--- | :--- |
| **Main View** | `main_view.js` | `analyze-status`, `compute-metrics` | High-level executive RAG verdict, overall sprint pacing, delivery summary. |
| **Status View** | `status.js` | `analyze-status`, `sprint-planning` | Sprint health, burndown pacing, milestone progress, team workload. |
| **Delivery View** | `delivery.js` | `forecast-delivery`, `critical-path-analyzer` | Probabilistic Monte Carlo completion (P50/P85/P95), multi-hop dependency chains. |
| **Assessment View** | `assessment.js` | `assess-risks`, `scope-creep-detector`, `retrospective-insights`, `work-distribution-tracker` | Deep risk registers (Cause -> Event -> Impact), mid-sprint scope injection, retrospective bottleneck discovery. |
| **Quality View** | `quality.js` | `compliance-checker`, `okr-alignment`, `release-notes-generator` | Definition of Ready/Done audits, strategic OKR alignment, automated multi-audience release notes. |
| **Portfolio View** | `projects.js` | `portfolio-overview`, `ingest-jira`, `seed-jira` | Cross-project comparisons, Jira synchronization, synthetic test data generation. |
| **Assistant View** | `assistant.js` | `chat-assistant`, `answer-question`, `propose-next-steps` | Conversational TPM assistant, natural language query handling, P1/P2/P3 action planning. |
| **Stakeholder Settings** | `stakeholders.js`| `ai-settings-update`, `stakeholder-expectations` | Persona switching (`executive`, `program_manager`, `engineer`, `scrum_master`, `challenger`), scope filtering. |

---

## 3. Target User Personas Directory

### Persona 1: Executive Leader (VP of Engineering / CTO / Head of Product)
- **Profile Code:** `executive`
- **Core Responsibilities:** Strategic milestone delivery, portfolio resource allocation, executive board reporting, and major launch risk governance.
- **Pain Points:** Information overload from ticket noise; inability to quickly tell whether Q4 release dates are at risk; unexpected blocker escalations at the eleventh hour.
- **System Focus:** High-level RAG status, Monte Carlo completion confidence (P85/P95), strategic trade-offs, and concise executive status summaries.

### Persona 2: Technical Program Manager (TPM) / Delivery Manager
- **Profile Code:** `program_manager` (Default)
- **Core Responsibilities:** Cross-team orchestrations, multi-hop dependency resolution, release cadence, milestone tracking, and stakeholder communication.
- **Pain Points:** Hidden circular blockers across squad backlogs; manual tracking of spreadsheet dependency matrices; tracking deviations against charter intent.
- **System Focus:** RAID registers, critical path bottleneck analysis, dependency conflict graphs, milestone pacing, and automated P1/P2/P3 prioritized interventions.

### Persona 3: Product Owner / Product Manager (PO / PM)
- **Profile Code:** `program_manager` / `engineer`
- **Core Responsibilities:** Backlog grooming, milestone scope control, OKR delivery, customer release communication, and feature prioritization.
- **Pain Points:** Unplanned scope creep diluting sprint commitments; lack of visibility into technical debt drag; manual, tedious drafting of customer-facing release notes.
- **System Focus:** Scope creep metrics, OKR alignment scoring, work distribution breakdown (Features vs. Bugs vs. Tech Debt), and multi-audience release notes generation.

### Persona 4: Scrum Master / Agile Coach
- **Profile Code:** `scrum_master`
- **Core Responsibilities:** Squad delivery facilitation, daily standup optimization, sprint burndown predictability, team capacity health, and retrospective facilitation.
- **Pain Points:** Stalled or zombie tickets slipping under the radar; unestimated tickets thrown into active sprints; difficulty identifying workflow stage cycle-time bottlenecks.
- **System Focus:** Sprint readiness checks, burndown pacing, Definition of Ready/Done hygiene compliance, WIP limits, and retrospective cycle/lead-time insights.

### Persona 5: Engineering Lead / Senior Developer
- **Profile Code:** `engineer`
- **Core Responsibilities:** Architecture execution, PR delivery, bug triage, technical debt remediation, and sprint ticket implementation.
- **Pain Points:** Blocker surprises in other teams' services; unclear ticket acceptance criteria; missing dependencies discovered during sprint execution.
- **System Focus:** Specific ticket keys and defect ratios, upstream/downstream dependency blockers, technical debt backlogs, and focused squad filters.

### Persona 6: QA Lead & Compliance / Governance Auditor
- **Profile Code:** `compliance_auditor` / `scrum_master`
- **Core Responsibilities:** Release quality verification, defect escape prevention, process compliance, audit trails, and Definition of Done enforcement.
- **Pain Points:** Tickets marked "Done" without test criteria or verified pull requests; defect spikes discovered too close to deployment cut-off.
- **System Focus:** Definition of Done / Definition of Ready compliance checker, defect injection ratios, acceptance criteria coverage audits, and audit trail validation.

### Persona 7: Jira Administrator & AI Operations (AI Ops)
- **Profile Code:** `system_admin`
- **Core Responsibilities:** Jira integration configuration, project data ingestion, PostgreSQL analytical sync, LLM prompt guardrails, and role profile management.
- **Pain Points:** Slow or rate-limited Jira REST APIs; database schema synchronization errors; LLM prompt injection and database leakage vulnerabilities.
- **System Focus:** Real-time Jira ingest triggers (`ingest-jira`), synthetic seeding (`seed-jira`), natural language read-only SQL safety, and AI settings configuration.

### Persona 8: Risk Challenger / Red Team Reviewer
- **Profile Code:** `challenger`
- **Core Responsibilities:** Critical evaluation of program assumptions, stress-testing optimistic forecasts, and uncovering systemic blind spots.
- **Pain Points:** Teams presenting overly optimistic green RAG statuses ("watermelon projects") while hiding major technical risks until launch week.
- **System Focus:** Devil's advocate prompts, blind-spot identification, stress-testing plan assumptions against historical velocity, and failure mode simulations.

---

## 4. Comprehensive Structured Use Cases

---

### Category A: Strategic Program Health & Executive Governance

#### Use Case UC-01: Executive Portfolio RAG & Milestone Confidence Briefing
- **Primary Actor:** Executive Leader (CTO / VP of Engineering)
- **Objective / Business Need:** Obtain an instant, unbiased assessment of overall program health and milestone delivery confidence without reading hundreds of Jira tickets.
- **Trigger & Cadence:** Weekly Executive Leadership sync or monthly board review.
- **Associated UI Views & AI Skills:**
  - UI View: `Main View` (`main_view.js`), `Stakeholder Settings` (`stakeholders.js`)
  - AI Skills: `analyze-status`, `stakeholder-expectations`, `generate-report`
- **Inputs & Prerequisites:**
  - Active stakeholder profile set to `executive` with summary verbosity `brief`.
  - Up-to-date Jira issue sync and milestone target dates in `charter.md`.
- **Step-by-Step Flow:**
  1. Executive navigates to the dashboard and selects the `executive` stakeholder profile.
  2. The system filters metrics, prioritizing high-level milestone RAG indicators and Q4 delivery variance.
  3. Executive reviews the high-level summary cards (Overall Program Status, Target Milestones On-Track Ratio, Critical Path Hazards).
  4. Executive clicks **"Generate Executive Status Report"** to export a concise, business-impact-focused markdown briefing.
- **Expected Deliverables & Value:**
  - Clear Red/Amber/Green program verdict with zero operational jargon.
  - Identification of budget/capacity drag and high-level launch risks.

#### Use Case UC-02: Executive Scenario Planning & Scope-vs-Schedule Trade-Off Analysis
- **Primary Actor:** Executive Leader / Head of Product
- **Objective / Business Need:** Determine the probabilistic impact of cutting scope or adding sprint capacity to rescue an endangered release date.
- **Trigger & Cadence:** Pre-milestone checkpoint when a target release date is under threat.
- **Associated UI Views & AI Skills:**
  - UI View: `Delivery View` (`delivery.js`), `Assistant View` (`assistant.js`)
  - AI Skills: `forecast-delivery`, `chat-assistant`
- **Inputs & Prerequisites:**
  - Historical sprint velocity data across active teams; target milestone date in `charter.md`.
- **Step-by-Step Flow:**
  1. Executive navigates to `Delivery View` and reviews Monte Carlo simulation curves (P50 vs. P85 vs. P95).
  2. Notices that P85 completion date exceeds the planned launch by 3 weeks.
  3. Executive opens the `Assistant View` and asks: *"If we descope Epic PROJ-EPIC-3, what is our new P85 completion date?"*
  4. The assistant executes Monte Carlo simulations without the specified epic and returns updated probability dates and trade-off considerations.
- **Expected Deliverables & Value:**
  - Mathematically grounded trade-off decisions replacing emotional guessing.
  - Clear stakeholder alignment on scope reductions.

---

### Category B: Technical Program Management & Dependency Orchestration

#### Use Case UC-03: Multi-Hop Critical Path & Dependency Chain Analysis
- **Primary Actor:** Technical Program Manager (TPM)
- **Objective / Business Need:** Uncover hidden multi-team blocker chains, circular dependencies, and single points of failure across squad backlogs.
- **Trigger & Cadence:** Bi-weekly program sync or major release planning.
- **Associated UI Views & AI Skills:**
  - UI View: `Delivery View` (`delivery.js`)
  - AI Skills: `critical-path-analyzer`, `assess-risks`
- **Inputs & Prerequisites:**
  - Jira issue links populated with "blocks" / "is blocked by" relationships.
- **Step-by-Step Flow:**
  1. TPM navigates to `Delivery View` and selects the Critical Path tab.
  2. The system executes `critical-path-analyzer`, building a directed acyclic graph (DAG) of all open blockers.
  3. TPM inspects the visual dependency chain highlighting the longest path (e.g., Team Alpha Ticket #102 -> Team Beta Ticket #204 -> Team Gamma Ticket #301).
  4. System highlights any circular dependencies or single individuals blocking multiple critical paths.
- **Expected Deliverables & Value:**
  - Instant visibility into cross-team delivery dependencies.
  - Elimination of eleventh-hour blocker surprises.

#### Use Case UC-04: Automated Program RAID Log & Risk Register Synthesis
- **Primary Actor:** Technical Program Manager (TPM)
- **Objective / Business Need:** Automatically synthesize operational signals into a structured RAID log (Risks, Assumptions, Issues, Dependencies) mapped to `risks.md` triggers.
- **Trigger & Cadence:** Weekly delivery status cycle.
- **Associated UI Views & AI Skills:**
  - UI View: `Assessment View` (`assessment.js`)
  - AI Skills: `assess-risks`, `compute-metrics`
- **Inputs & Prerequisites:**
  - `project_data/risks.md` defining risk categories and trigger thresholds.
  - Active sprint data in PostgreSQL.
- **Step-by-Step Flow:**
  1. TPM opens `Assessment View` and clicks **"Run AI Risk Assessment"**.
  2. The engine evaluates active Jira metrics against codified triggers in `risks.md` (e.g., velocity drop > 20%, blocker age > 5 days).
  3. Generates a structured Risk Register formatted as `[Cause -> Event -> Impact]` with severity ratings (`High`, `Medium`, `Low`).
  4. TPM reviews concrete mitigation proposals recommended by the AI.
- **Expected Deliverables & Value:**
  - Objective, auditable risk documentation saved directly to project history.
  - Proactive escalation of blockers before they cause delivery slippage.

#### Use Case UC-05: Dynamic Prioritized P1/P2/P3 Action Planning
- **Primary Actor:** Technical Program Manager (TPM)
- **Objective / Business Need:** Generate a clear, prioritized list of operational actions for the upcoming week based on current sprint risks and velocity gaps.
- **Trigger & Cadence:** Monday morning delivery kickoff.
- **Associated UI Views & AI Skills:**
  - UI View: `Assistant View` (`assistant.js`), `Main View` (`main_view.js`)
  - AI Skills: `propose-next-steps`, `chat-assistant`
- **Inputs & Prerequisites:**
  - Current sprint progress metrics and active dependency blockers.
- **Step-by-Step Flow:**
  1. TPM clicks **"Propose Next Steps"** or types `@chat what should we prioritize this week?`.
  2. System evaluates blockers, team load, and milestone deadlines using `propose-next-steps`.
  3. Returns a structured action plan:
     - **P1 (Immediate / Critical):** Unblock cross-team dependency on API schema.
     - **P2 (This Sprint):** Reallocate 15 story points from overloaded frontend squad.
     - **P3 (Continuous):** Groom unestimated stories for milestone M2.
- **Expected Deliverables & Value:**
  - Clear execution focus for TPMs and engineering managers.
  - Actionable mitigation recommendations tied directly to issue keys.

---

### Category C: Product Scope, Strategy & Release Communication

#### Use Case UC-06: Mid-Sprint Scope Creep Detection & Impact Assessment
- **Primary Actor:** Product Owner / Product Manager
- **Objective / Business Need:** Detect and quantify unplanned tickets injected into active sprints and assess their impact on planned milestone delivery.
- **Trigger & Cadence:** Mid-sprint review (Day 5 of a 10-day sprint).
- **Associated UI Views & AI Skills:**
  - UI View: `Assessment View` (`assessment.js`)
  - AI Skills: `scope-creep-detector`, `analyze-status`
- **Inputs & Prerequisites:**
  - Initial sprint commitment snapshots stored in PostgreSQL analytical tables.
- **Step-by-Step Flow:**
  1. Product Owner opens `Assessment View` and selects the **Scope Creep** tab.
  2. System compares current active sprint tickets against the baseline snapshot taken at sprint start.
  3. Identifies newly injected issues, story point adjustments, and removed scope.
  4. Displays a Scope Churn percentage and alerts the PO if churn exceeds the 15% safety threshold.
- **Expected Deliverables & Value:**
  - Transparent documentation of scope additions to protect sprint integrity.
  - Quantitative justification when negotiating trade-offs with business stakeholders.

#### Use Case UC-07: Strategic OKR Alignment & Orphan Work Discovery
- **Primary Actor:** Product Manager / Head of Product
- **Objective / Business Need:** Audit the entire backlog to ensure that every active epic and story directly advances a strategic company objective (OKR), identifying orphan or misaligned effort.
- **Trigger & Cadence:** Quarterly OKR planning or mid-quarter audit.
- **Associated UI Views & AI Skills:**
  - UI View: `Quality View` (`quality.js`)
  - AI Skills: `okr-alignment`
- **Inputs & Prerequisites:**
  - Company OKRs specified in `project_data/charter.md`.
  - Active epics and tickets in PostgreSQL.
- **Step-by-Step Flow:**
  1. Product Manager navigates to `Quality View` and opens the **OKR Alignment** tab.
  2. The system triggers `okr-alignment`, inspecting epic titles, descriptions, and parent-child links.
  3. Generates an alignment score (0–100%) and categorizes work into Strategic Objectives (e.g., "OKR 1: 45% capacity", "OKR 2: 35% capacity").
  4. Flags "Orphan Work": tickets and maintenance tasks consuming points without direct linkage to any approved OKR.
- **Expected Deliverables & Value:**
  - Elimination of rogue, unapproved engineering pet projects.
  - Clear reporting for executive leaders on engineering resource alignment.

#### Use Case UC-08: Automated Multi-Audience Release Notes Generation
- **Primary Actor:** Product Owner / Technical Writer
- **Objective / Business Need:** Generate three distinct, tailored tiers of release notes (Executive, Customer-Facing, and Engineering) from completed fix versions.
- **Trigger & Cadence:** Fix-version release cut-off or customer deployment announcement.
- **Associated UI Views & AI Skills:**
  - UI View: `Quality View` (`quality.js`)
  - AI Skills: `release-notes-generator`
- **Inputs & Prerequisites:**
  - Jira issues marked `Resolved` or `Closed` tagged with the target `FixVersion`.
- **Step-by-Step Flow:**
  1. User selects the `Quality View` -> **Release Notes** tab.
  2. Chooses the target release version (e.g., `v2.4.0`) from the dropdown.
  3. System parses all completed issues, stripping internal technical jargon for business tiers while preserving architectural details for technical tiers.
  4. Outputs three formatted sections:
     - **Executive Summary:** High-level strategic benefits and business impact.
     - **Customer / Product Tier:** Feature enhancements, usability fixes, and user benefits.
     - **Engineering Tier:** API contract updates, dependency upgrades, bug fix keys, and migration notes.
- **Expected Deliverables & Value:**
  - Saves hours of manual copy-pasting and technical translation.
  - Ensures accurate, professional release documentation across audiences.

#### Use Case UC-09: Work Distribution & Capacity Allocation Tracking
- **Primary Actor:** Product Owner & Engineering Manager
- **Objective / Business Need:** Analyze team capacity balance across New Features, Technical Debt, Bug Fixes, and Maintenance to ensure long-term codebase health.
- **Trigger & Cadence:** End-of-sprint grooming or quarterly capacity reviews.
- **Associated UI Views & AI Skills:**
  - UI View: `Assessment View` (`assessment.js`)
  - AI Skills: `work-distribution-tracker`, `compute-metrics`
- **Inputs & Prerequisites:**
  - Issue categorization by type (`Story`, `Bug`, `TechDebt`, `Task`) in PostgreSQL.
- **Step-by-Step Flow:**
  1. PO navigates to `Assessment View` -> **Work Distribution**.
  2. System calculates points and ticket counts allocated to each work category over the last 3 sprints.
  3. Renders visual distribution donuts and highlights imbalances (e.g., "Bug fixes consume 42% of sprint capacity — defect drag warning").
- **Expected Deliverables & Value:**
  - Defensible data to justify allocating dedicated time to technical debt remediation.
  - Prevention of team burnout and maintenance backlog explosion.

---

### Category D: Agile Facilitation, Sprint Planning & Team Health

#### Use Case UC-10: Sprint Readiness & Backlog Hygiene Audit
- **Primary Actor:** Scrum Master / Agile Coach
- **Objective / Business Need:** Audit the upcoming sprint backlog prior to commitment to ensure all tickets meet the Definition of Ready (DoR).
- **Trigger & Cadence:** Day before Sprint Planning ceremony.
- **Associated UI Views & AI Skills:**
  - UI View: `Status View` (`status.js`), `Quality View` (`quality.js`)
  - AI Skills: `sprint-planning`, `compliance-checker`
- **Inputs & Prerequisites:**
  - Draft sprint backlog with candidate issues selected.
- **Step-by-Step Flow:**
  1. Scrum Master opens `Status View` and runs the **Sprint Planning Readiness Audit**.
  2. The system checks:
     - Tickets without story point estimates.
     - Tickets lacking explicit acceptance criteria.
     - Unassigned tickets or single-assignee overload (> 60% of sprint capacity).
     - Missing epic linkages.
  3. Displays a checklist of hygiene violations with direct links to the offending Jira tickets.
- **Expected Deliverables & Value:**
  - High-efficiency sprint planning sessions without stalling on unrefined work.
  - Higher sprint delivery predictability and fewer mid-sprint blockers.

#### Use Case UC-11: Mid-Sprint Burndown & Velocity Pacing Intervention
- **Primary Actor:** Scrum Master
- **Objective / Business Need:** Detect mid-sprint velocity pacing stalls early enough to facilitate re-scoping or blocker swarming.
- **Trigger & Cadence:** Daily Standup.
- **Associated UI Views & AI Skills:**
  - UI View: `Status View` (`status.js`), `Main View` (`main_view.js`)
  - AI Skills: `analyze-status`, `compute-metrics`
- **Inputs & Prerequisites:**
  - Live daily sprint burndown snapshots.
- **Step-by-Step Flow:**
  1. Scrum Master opens the `Status View` during daily standup preparation.
  2. Inspects the Burndown Velocity chart comparing actual progress against the ideal guideline.
  3. System flags issues stalled in `In Progress` or `In Review` for more than 4 working days without status transitions.
  4. Scrum Master brings the flagged issues to the standup to coordinate peer pairing or unblocking.
- **Expected Deliverables & Value:**
  - Immediate identification of stuck engineers without micromanagement.
  - Active sprint recovery before the sprint end.

#### Use Case UC-12: Retrospective Cycle & Lead Time Bottleneck Analysis
- **Primary Actor:** Scrum Master & Agile Coach
- **Objective / Business Need:** Analyze workflow stage transitions to pinpoint where work spends the most inactive wait time (e.g., Code Review queue or QA staging).
- **Trigger & Cadence:** Bi-weekly Sprint Retrospective.
- **Associated UI Views & AI Skills:**
  - UI View: `Assessment View` (`assessment.js`)
  - AI Skills: `retrospective-insights`, `compute-metrics`
- **Inputs & Prerequisites:**
  - Historical changelog and state transition timestamps in PostgreSQL.
- **Step-by-Step Flow:**
  1. Scrum Master navigates to `Assessment View` -> **Retrospective Insights**.
  2. System analyzes historical cycle times across workflow phases (`To Do` -> `In Progress` -> `Code Review` -> `QA` -> `Done`).
  3. Highlights process bottlenecks (e.g., "Tickets spend an average of 3.8 days in 'Code Review' compared to 1.2 days in development").
  4. Generates data-driven discussion prompts and continuous improvement action items for the retrospective.
- **Expected Deliverables & Value:**
  - Continuous engineering workflow optimization backed by empirical data.
  - Elimination of speculative blame during retrospective discussions.

---

### Category E: Engineering Execution & Technical Delivery

#### Use Case UC-13: Upstream & Downstream Dependency Blocker Triage
- **Primary Actor:** Engineering Lead / Senior Developer
- **Objective / Business Need:** Verify that all upstream technical prerequisites (e.g., API contracts, database migrations) are completed before commencing sprint work.
- **Trigger & Cadence:** Sprint start or before picking up a major user story.
- **Associated UI Views & AI Skills:**
  - UI View: `Delivery View` (`delivery.js`), `Assistant View` (`assistant.js`)
  - AI Skills: `critical-path-analyzer`, `answer-question`
- **Inputs & Prerequisites:**
  - Ticket dependency links in Jira.
- **Step-by-Step Flow:**
  1. Developer selects the `engineer` persona in `Stakeholder Settings`.
  2. Opens `Delivery View` or asks the AI Assistant: *"What upstream dependencies block ticket PROJ-314?"*
  3. System inspects the dependency graph and returns the status of preceding tickets:
     - Shows whether upstream PRs have merged or are still in progress.
     - Flags if an upstream dependency is assigned to another squad that hasn't scheduled it yet.
- **Expected Deliverables & Value:**
  - Prevents developers from starting work that will immediately be blocked.
  - Facilitates direct engineer-to-engineer cross-team coordination.

#### Use Case UC-14: Defect Spike & Technical Debt Drag Identification
- **Primary Actor:** Engineering Lead / Tech Lead
- **Objective / Business Need:** Measure the impact of defect spikes and architectural tech debt on team velocity.
- **Trigger & Cadence:** Sprint review or tech debt planning session.
- **Associated UI Views & AI Skills:**
  - UI View: `Assessment View` (`assessment.js`), `Quality View` (`quality.js`)
  - AI Skills: `assess-risks`, `work-distribution-tracker`
- **Inputs & Prerequisites:**
  - Jira tickets tagged as `Bug` and `Technical Debt`.
- **Step-by-Step Flow:**
  1. Engineering Lead filters views by their specific engineering squad (`focus_teams`).
  2. Reviews the Defect Density and Rework Ratio calculated by `compute-metrics`.
  3. System alerts if bug remediation exceeds 30% of total team capacity for two consecutive sprints.
  4. Generates an evidence-backed report to present to Product Management for a dedicated refactoring sprint.
- **Expected Deliverables & Value:**
  - Objective engineering justification for architectural refactoring.
  - Decreased customer defect escape rates.

---

### Category F: Quality Assurance, Governance & Compliance

#### Use Case UC-15: Definition of Done (DoD) & Definition of Ready (DoR) Governance Audit
- **Primary Actor:** QA Lead & Compliance Auditor
- **Objective / Business Need:** Ensure strict adherence to engineering standards, test coverage requirements, and release governance before signing off on releases.
- **Trigger & Cadence:** Pre-release governance gate or sprint closure.
- **Associated UI Views & AI Skills:**
  - UI View: `Quality View` (`quality.js`)
  - AI Skills: `compliance-checker`
- **Inputs & Prerequisites:**
  - Definition of Done criteria defined in `project_data/charter.md` or system rules.
- **Step-by-Step Flow:**
  1. QA Lead opens `Quality View` -> **Compliance Checker**.
  2. Audits all tickets moved to `Done` during the sprint.
  3. Flags non-compliant items:
     - Tickets closed without attached test executions or acceptance criteria sign-off.
     - Missing security review tags for endpoints touching authentication or user data.
     - Zombie tickets closed without any git commits or PR linkages.
  4. Produces a Compliance Hygiene Scorecard.
- **Expected Deliverables & Value:**
  - Audit-ready compliance records for enterprise regulatory environments (SOC2, ISO, HIPAA).
  - High confidence in deployment quality.

---

### Category G: System Administration, Data Ingestion & AI Operations

#### Use Case UC-16: Live Jira Ingestion & Schema Synchronization
- **Primary Actor:** Jira Administrator / AI Ops Engineer
- **Objective / Business Need:** Synchronize tickets, epics, sprints, and dependency links from live Jira Cloud/Server into PostgreSQL analytical tables with idempotency and zero duplicates.
- **Trigger & Cadence:** Scheduled hourly cron job or manual trigger on demand.
- **Associated UI Views & AI Skills:**
  - UI View: `Portfolio View` (`projects.js`)
  - AI Skills: `ingest-jira`
- **Inputs & Prerequisites:**
  - Valid Jira API Token, Base URL, and Project Key configured in `.env` / Cloud Run secret manager.
- **Step-by-Step Flow:**
  1. Admin opens `Portfolio View` and navigates to the **Jira Ingestion** management panel.
  2. Admin enters target JQL (e.g., `project = 'PROJ' AND updated >= -7d`) or clicks **"Sync Now"**.
  3. Backend calls `ingest-jira` service, fetching batches via Jira REST API with pagination.
  4. Executes PostgreSQL idempotent upsert (`INSERT ... ON CONFLICT DO UPDATE`), refreshing local cache and flushing stale AI assessment caches.
- **Expected Deliverables & Value:**
  - Up-to-the-minute analytical data warehouse for the entire organization.
  - Zero disruption to live Jira performance (low-overhead batch queries).

#### Use Case UC-17: Deterministic Synthetic Dataset Generation for Safe Testing
- **Primary Actor:** System Administrator / Developer / QA
- **Objective / Business Need:** Generate realistic, deterministic synthetic Jira delivery datasets (milestones, multi-team dependencies, velocity variations, defect spikes) for offline demos and staging tests without exposing customer data.
- **Trigger & Cadence:** Onboarding, staging environment resets, or test suite execution.
- **Associated UI Views & AI Skills:**
  - UI View: `Portfolio View` (`projects.js`)
  - AI Skills: `seed-jira`
- **Inputs & Prerequisites:**
  - Clean or isolated database schema.
- **Step-by-Step Flow:**
  1. Admin clicks **"Seed Synthetic Project"** in `Portfolio View`.
  2. Selects scenario parameters (e.g., "Multi-Team Enterprise Delivery with Milestone M1 Blocked").
  3. Backend executes `seed-jira` script, inserting 50+ interconnected issues, sprints, and links with realistic timestamps.
  4. System immediately displays the populated project in all dashboard views.
- **Expected Deliverables & Value:**
  - 100% reproducible staging and demonstration environment.
  - Safe training ground for new managers without risking live Jira production data.

#### Use Case UC-18: AI Settings, Stakeholder Profile & Persona Customization
- **Primary Actor:** System Administrator / Program Lead
- **Objective / Business Need:** Tailor AI reasoning depth, tone, verbosity, and focus scopes across teams, ensuring different leadership personas receive personalized outputs.
- **Trigger & Cadence:** Initial setup or role onboarding.
- **Associated UI Views & AI Skills:**
  - UI View: `Stakeholder Settings` (`stakeholders.js`)
  - AI Skills: `ai-settings-update`, `stakeholder-expectations`
- **Inputs & Prerequisites:**
  - Write access to `.agents/settings/ai_settings.json` or database settings table.
- **Step-by-Step Flow:**
  1. User opens `Stakeholder Settings` view.
  2. Selects active profile (e.g., `program_manager`, `executive`, `engineer`, `scrum_master`, `challenger`).
  3. Configures custom filters:
     - `focus_teams`: Limit analysis to specified squads (e.g., `["Backend", "Core Infra"]`).
     - `focus_epics`: Isolate key strategic initiatives.
     - `min_risk_severity`: Filter out low-severity alerts to reduce noise.
  4. Saves preferences; all subsequent AI evaluations dynamically adapt their prompts and output formats.
- **Expected Deliverables & Value:**
  - Elimination of alert fatigue by filtering noise for executives while preserving granular detail for engineers.

---

### Category H: Risk Challenging & Natural Language Inquiries

#### Use Case UC-19: Devil's Advocate Blind-Spot & Assumption Stress-Testing
- **Primary Actor:** Risk Challenger / Red Team Reviewer / Program Director
- **Objective / Business Need:** Pressure-test an apparently "green" project plan by challenging underlying assumptions, historical velocity optimism, and unstated risks.
- **Trigger & Cadence:** Milestone readiness gate or pre-launch risk review.
- **Associated UI Views & AI Skills:**
  - UI View: `Assessment View` (`assessment.js`), `Stakeholder Settings` (`stakeholders.js`)
  - AI Skills: `ai-settings-update` (Challenger Persona), `assess-risks`
- **Inputs & Prerequisites:**
  - Active profile set to `challenger`.
- **Step-by-Step Flow:**
  1. User selects the `challenger` persona in `Stakeholder Settings`.
  2. Navigates to `Assessment View` and requests a Program Risk Evaluation.
  3. The system explicitly adopts a skeptical, adversarial posture:
     - Prompts: *"What are we missing?"*, *"Where does reality contradict the charter?"*
     - Highlights that Team Beta's planned velocity is 40% higher than their trailing 4-sprint average.
     - Flags that 3 critical path stories have no QA estimates.
  4. Generates an "Unstated Assumptions & Failure Modes" report.
- **Expected Deliverables & Value:**
  - Prevents "watermelon projects" (green on the outside, red on the inside).
  - Forces teams to address uncomfortable realities before launch failure.

#### Use Case UC-20: Conversational Ad-Hoc Program Inquiries via Chat Assistant
- **Primary Actor:** Any User (TPM, PO, Scrum Master, Lead Developer)
- **Objective / Business Need:** Ask arbitrary natural language questions about sprints, milestones, blockers, and team metrics and receive grounded, hallucination-free answers.
- **Trigger & Cadence:** Ad-hoc throughout the working day.
- **Associated UI Views & AI Skills:**
  - UI View: `Assistant View` (`assistant.js`)
  - AI Skills: `chat-assistant`, `answer-question`
- **Inputs & Prerequisites:**
  - Active conversation session in the dashboard.
- **Step-by-Step Flow:**
  1. User types a query into the chat assistant: *"Which squad has the highest defect ratio over the last 2 sprints?"*
  2. System verifies intent, routes to `chat-assistant` / `answer-question`.
  3. Queries PostgreSQL analytical store for verified metrics.
  4. Synthesizes a factual response citing specific numbers, team names, and issue keys, adhering to the "Flag, Don't Fill" rule (no made-up statistics).
- **Expected Deliverables & Value:**
  - Eliminates the need to construct complex Jira JQL queries or manual spreadsheets.
  - Instant answers to operational questions in seconds.

#### Use Case UC-21: Natural Language-to-Safe-SQL Backlog Exploration
- **Primary Actor:** Technical Program Manager / Business Analyst
- **Objective / Business Need:** Query the analytical database using plain English queries that are automatically translated into safe, read-only SQL queries.
- **Trigger & Cadence:** Deep-dive operational investigations.
- **Associated UI Views & AI Skills:**
  - UI View: `Assistant View` (`assistant.js`) / `/api/v1/ask` endpoint
  - AI Skills: `answer-question`, SQL generation service
- **Inputs & Prerequisites:**
  - Read-only database connection with strict query timeout and schema whitelisting.
- **Step-by-Step Flow:**
  1. User submits an analytical question: *"Show me all unassigned stories in active sprints that have more than 5 story points."*
  2. Backend translates the question into a parameterized `SELECT` SQL query against the `issues` table.
  3. Query validator checks that query is strictly `SELECT` (rejects `DROP`, `DELETE`, `UPDATE`, `INSERT`).
  4. Executes query and returns both the SQL executed (for full transparency) and the resulting tabular data.
- **Expected Deliverables & Value:**
  - Democratizes database analytics for non-technical managers.
  - 100% safe, read-only execution guaranteed by backend AST validation.

#### Use Case UC-22: Cross-Project Portfolio Health Comparison
- **Primary Actor:** Portfolio Director / PMO Lead
- **Objective / Business Need:** Compare multiple active projects side-by-side to identify organizational bottlenecks and reallocate delivery capacity.
- **Trigger & Cadence:** Monthly PMO portfolio review.
- **Associated UI Views & AI Skills:**
  - UI View: `Portfolio View` (`projects.js`)
  - AI Skills: `portfolio-overview`, `compute-metrics`
- **Inputs & Prerequisites:**
  - Multiple projects synchronized into the PostgreSQL database.
- **Step-by-Step Flow:**
  1. User opens `Portfolio View` -> **Portfolio Overview**.
  2. System aggregates metrics across all projects:
     - Average sprint predictability per project.
     - Critical blocker count comparison.
     - Release milestone target date variance.
  3. Renders a unified portfolio comparison matrix highlighting high-risk projects requiring executive intervention.
- **Expected Deliverables & Value:**
  - Enterprise-wide delivery visibility across disconnected departments.
  - Strategic capacity balancing across business initiatives.

---

## 5. Persona-to-Skill & UI View Cross-Reference Matrix

| User Persona | Primary Views | Secondary Views | Primary AI Skills Utilized | Core Value Delivered |
| :--- | :--- | :--- | :--- | :--- |
| **Executive Leader** | `Main View`, `Delivery View` | `Portfolio View` | `analyze-status`, `forecast-delivery`, `generate-report` | High-level RAG verdict, P85 delivery forecast, board-ready briefings. |
| **Technical Program Manager** | `Delivery View`, `Assessment View` | `Assistant View`, `Status View` | `critical-path-analyzer`, `assess-risks`, `propose-next-steps` | Multi-hop dependency resolution, automated RAID logs, P1/P2/P3 planning. |
| **Product Owner / PM** | `Assessment View`, `Quality View` | `Status View` | `scope-creep-detector`, `okr-alignment`, `release-notes-generator` | Scope creep control, OKR alignment, automated 3-tier release notes. |
| **Scrum Master** | `Status View`, `Assessment View` | `Quality View` | `sprint-planning`, `retrospective-insights`, `compliance-checker` | Sprint readiness hygiene, burndown pacing, cycle/lead-time retrospectives. |
| **Engineering Lead** | `Delivery View`, `Status View` | `Assessment View` | `critical-path-analyzer`, `work-distribution-tracker` | Upstream dependency unblocking, defect drag and tech debt tracking. |
| **QA & Compliance Auditor**| `Quality View` | `Status View` | `compliance-checker`, `release-notes-generator` | Definition of Ready/Done enforcement, audit trail compliance. |
| **Jira Admin & AI Ops** | `Portfolio View`, `Stakeholders` | All Views | `ingest-jira`, `seed-jira`, `ai-settings-update` | Live data synchronization, test seeding, LLM prompt guardrails. |
| **Risk Challenger** | `Assessment View`, `Assistant View` | `Delivery View` | `ai-settings-update` (Challenger), `assess-risks` | Blind-spot detection, stress-testing optimistic assumptions. |

---

## 6. Architectural Guardrails, Anti-Hallucination & Security Data Flows

To guarantee enterprise compliance and reliability, all user personas and use cases operate under the following strict system guardrails:

1. **The "Flag, Don't Fill" Anti-Hallucination Directive:**
   - AI models (Gemini) are strictly instructed never to fabricate missing metrics, dates, or ticket statuses. If data is absent, the system flags the gap (e.g., *"Missing story point estimates for 4 critical path issues"*) rather than guessing numbers.

2. **Grounding in Deterministic Analytical Store:**
   - Calculations (velocity, burndown, defect density, Monte Carlo percentiles) are computed deterministically via PostgreSQL SQL queries and Python math models (`compute-metrics`). The LLM acts solely as an interpretive and reasoning layer, not an arithmetic engine.

3. **Read-Only NL-to-SQL Safety:**
   - All natural-language queries executed through `/api/v1/ask` pass through an abstract syntax tree (AST) validator that rejects non-`SELECT` statements, disallows multiple semicolons, and enforces query execution timeouts.

4. **Monolithic Cloud Run Deployment & HTTP Basic Auth:**
   - The entire application runs as a cohesive, single-container FastAPI server serving static frontend files.
   - Every client-side API call from `frontend/js/api.js` explicitly passes the standard Basic Authorization header (`Authorization: Basic ...`) via `btoa('demo:Dem06435')`, preventing unauthorized exposure on GCP Cloud Run.
