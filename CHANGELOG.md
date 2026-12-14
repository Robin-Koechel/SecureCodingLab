# Task 4
## Added
### Documentation
- SDR report (`docs/sdr-report.md`): security design review of `SECURITY.md` and the threat model, covering scope, participants, questions, four findings (F-01 – F-04), author response, alternatives and a follow-up table

### Changed
- `SECURITY.md`, applying the review findings:
  - New R-28: balances are scoped to a group and derived from that group's ledger; the global per-user balance is dropped (F-01)
  - R-06: an additional per-IP login throttle against password spraying, with counters stored in the DB (F-04)
  - R-17: expenses store `created_by` and write an audit record (F-02)
  - R-18: a settlement is one ledger row in a single transaction
  - R-22: imported rows pass the same checks as `POST /expenses`, max 500 rows, all-or-nothing (F-03)
- Threat model, applying the review findings:
  - New threats T-40 (global balances), T-41 (a member invents debts) and T-42 (import bypasses business rules)
  - T-07 and T-34 updated
  - T-41's residual risk added to the accepted risks

# Task 3
## Added
### Documentation
- `SECURITY.md`: scope, intended roles (anonymous, user, member, owner, platform admin), assets A-1 to A-10, testable security requirements R-01 to R-27 with a requirement → test map, and how to report a vulnerability
- Threat model (`docs/threat-model.md`): Mermaid data-flow diagram with trust boundaries TB1–TB7, an endpoint inventory, threats T-01 to T-39 grouped by boundary (each with a STRIDE category, code location, response, reason, linked requirement and status), accepted risks, and open questions

### Decisions
- Settlement webhooks are removed (SSRF risk, eliminate). Conditions for re-introducing them are recorded in the threat model
- Receipt archives (`.tar`) are rejected (eliminate tar slip)
- Pickle report import is to be replaced by schema-validated JSON
- Session design: short-lived HS256 JWT (≤15 min); membership and admin role are checked against the DB on every request
- Accepted risks: token stays valid until expiry after logout; unencrypted SQLite file

# Task 2
## Changed
### CI
- Pin Python to 3.15 in CI and `requires-python`
- Pin `actions/checkout` and `actions/setup-python` to full commit SHAs
- Restrict workflow token to `permissions: contents: read`
- Add `lint` (ruff check + ruff format --check) and `typecheck` (ty) jobs
    - And fix a few style errors
- Remove the PR title to the greeting step to fix script injection

### General
- Move dependencies from `requirements.txt` into `pyproject.toml` (dev tools in the `dev` dependency group)
 
# Task 1
## Added
### Documentation
- Assignment doc: Describes what to do
- repo-link: has a link to the github repo of this project


### General
- Changelog: Changes of this project
