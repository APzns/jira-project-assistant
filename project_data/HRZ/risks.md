# Portfolio Risk Register

## Systemic Risks

1. **Cross-Team Dependency Deadlocks**
   - **Trigger:** Two or more projects block each other (e.g., Checkout waiting on Core, Core waiting on Mobile), creating a circular dependency.
   - **Mitigation:** Portfolio manager escalation; prioritize API contracts.

2. **Resource Constraint & Over-commitment**
   - **Trigger:** Multiple teams exceed their historical sprint velocity, leading to a predictable drop in quality or missed milestone dates.
   - **Mitigation:** Enforce strict WIP limits and re-balance scope across sprints globally.

3. **Global Release Train Delays**
   - **Trigger:** A critical compliance or platform foundational milestone slips, pushing all dependent product releases back.
   - **Mitigation:** Track critical path dependencies daily; isolate delayed components behind feature flags.

4. **Technical Debt Accumulation**
   - **Trigger:** High volume of urgent product features pushes platform stabilization efforts out of current sprints.
   - **Mitigation:** Ensure all teams dedicate at least 20% capacity to tech debt and infrastructure hardening.
