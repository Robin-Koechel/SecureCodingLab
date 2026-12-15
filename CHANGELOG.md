# Task 7
## Added
### CI
- `bandit` job with a pinned version: prints the full report and fails on findings that are not in `.bandit-baseline.json`. The baseline holds 5 open findings, triaged in `docs/lab7.md`

### Tests
- `tests/test_report_import.py`: pickle payloads are not executed; schema, row and size limits
- `tests/test_receipts.py`: archives are rejected, the client filename is never used

## Changed
### Security
- **API:** `POST /api/reports/import` accepts schema-checked JSON instead of pickle, at most 1 MB (413) and 500 rows (422). It still only counts the rows
- Receipt archives are no longer unpacked. Tar files disguised as PDFs passed the Task 5 type check and are now rejected (422)
- **API:** receipts are stored under a server-generated name, which the upload returns as `stored` (previously a path containing the client's filename)

### Documentation
- `docs/lab7.md`: rewritten with evidence from Python 3.9.6 and 3.15, the archive policy and the Bandit triage. Corrects the old claim that the pickle payload is sent in the URL
- Threat model: T-20, T-21 and T-25 marked as fixed, T-37 and T-42 as partially fixed

# Task 6
## Added
### Security
- Semgrep rule `local.python.sql.fstring` (`.semgrep/sql.yml`): fails when any part of the SQL passed to `query()`, `execute()` or a driver call is an f-string. The example rule from the assignment missed 2 of our 10 f-string queries, because their SQL is joined from several string pieces

### CI
- `semgrep` job with a pinned Semgrep version

### Tests
- `tests/test_sqli.py`: replays the login bypass payloads from `docs/lab6.md`

### Documentation
- `docs/lab6.md`: SQL injection evidence from the starter and from the Task 5 code
- `docs/API_request_collection`: Bruno requests for register and the login injection

## Changed
- All f-string SQL in `auth.py`, `groups.py` and `expenses.py` uses parameter binding (`settlements.py` already did)
- **API:** login returns the same 401 for an unknown email and a wrong password (previously 404 and 401)
- `SECURITY.md`: R-13 describes what the Semgrep rule matches
- Threat model: T-18 marked as fixed, T-06 as partially fixed

# Task 5
## Added
### Security
- Request models in `app/models.py` for every POST endpoint (expenses, settlements, groups, register/login, admin refund). Unknown fields are rejected and models are frozen
  - `Money`: `Decimal`, > 0, ≤ 10000.00, at most 2 decimal places; NaN and Infinity are rejected
  - `Currency`: closed `Literal["EUR", "USD", "GBP"]`, so only these values can reach the FX URL
  - Names and descriptions: ASCII allowlist, which blocks homoglyphs (Cyrillic `а`) and control characters by construction
  - Emails: `EmailStr`, ASCII only, at most 254 characters
  - Passwords: 8–128 characters with no control characters; other characters are deliberately not restricted
  - `GroupId` path parameter: positive 32-bit integer
- Receipt uploads: 5 MB cap on the bytes actually received (413); type decided by magic bytes, PNG/JPEG/PDF only (422)
- Validation errors (422) no longer echo the rejected input. Previously a NaN/Infinity amount caused a 500, and a rejected password was sent back in the response

### Tests
- `tests/test_validation.py`: parametrized boundary and abuse cases for amounts, names, descriptions, emails, currencies, group IDs, passwords, request shape and uploads
- `tests/conftest.py`: every test gets its own temporary database and upload directory

### Dependencies
- `pydantic[email]` (adds `email-validator`) for `EmailStr`

## Changed
- **API:** POST endpoints take a JSON body instead of query parameters
- `SECURITY.md`:
  - R-14 amount cap lowered to 10000.00
  - R-17 and R-20 state the concrete allowlists and the size limit
  - New R-29: 422 responses never echo the rejected input
- Threat model: T-14, T-17, T-22, T-24, T-26 and T-33 marked as (partially) fixed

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
