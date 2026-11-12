# Portfolio Decisions & Trade-offs

## Strategic Trade-offs

1. **Compliance over Net-New Features (D1)**
   - **Decision:** All regulatory, compliance, and security milestones (e.g., PCI-DSS, SOC2) take absolute priority over new product features.
   - **Rationale:** Missing compliance audits poses existential risk to the enterprise.

2. **Global Feature Flags (D2)**
   - **Decision:** All teams must wrap new work in feature flags rather than maintaining long-lived feature branches.
   - **Rationale:** Enables continuous integration across the portfolio and decouples deployment from release.

3. **Hard Scope Freezes (D3)**
   - **Decision:** Scope is locked 2 sprints prior to any major global release milestone. Mid-sprint injections are automatically rejected.
   - **Rationale:** Essential for preserving team predictability and ensuring adequate hardening and UAT time.
