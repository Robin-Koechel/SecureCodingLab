# Security Policy — GroupPay

> The requirements below are the *target* state; the threat model
> ([docs/threat-model.md](docs/threat-model.md)) records which ones the current
> code still violates.

## Scope

GroupPay is a shared-expense HTTP API (a mini-Splitwise) built with FastAPI and
SQLite. This policy covers:

- the API process (`app/`) and every route under `/api`, `/admin` and `/health`;
- the SQLite database file (`grouppay.db`);
- receipt storage on the local filesystem (`uploads/`);
- outbound calls to the currency-conversion (FX) service;
- application logs, configuration and secrets;
- the CI pipeline (`.github/workflows/`).

Out of scope: a browser frontend (none exists yet), the host OS and network,
and third-party services beyond the interface GroupPay uses.

**Removed feature:** settlement webhooks (caller-supplied `webhook_url`) are
removed because the SSRF risk and maintenance cost outweigh their value. The
conditions for re-introducing them are recorded in the threat model (T-29).

## Intended users and roles

| Role | Who | May do |
|---|---|---|
| Anonymous | Any network caller (untrusted) | `GET /health`, `POST /api/register`, `POST /api/login`. Nothing else. |
| Authenticated user | Registered user with a valid token | Create groups, list *their own* groups. |
| Group member | User with a `memberships` row for group *G* | Read *G*'s expenses, balances, receipts and report; add expenses to *G*; upload receipts to *G*; settle their **own** debts in *G*; import a report into *G*. |
| Group owner | Member of *G* with role `owner` | Everything a member may do, plus membership management and renaming or deleting *G*. |
| Platform admin | User flagged as admin **in the database** | `POST /admin/refund`. Admin is not implied by group ownership. |

Roles are always taken from the database per request. A role claim inside a
token is never enough to grant access on its own.

## Assets

| ID | Asset | Why it matters | Property |
|---|---|---|---|
| A-1 | User credentials (passwords, password hashes) | Account takeover, reuse on other sites | Confidentiality |
| A-2 | JWT signing secret and issued tokens | Whoever holds the secret can impersonate anyone | Confidentiality, Integrity |
| A-3 | Balances and settlement ledger | This is the money: who owes whom | Integrity |
| A-4 | Expenses, descriptions, member emails | Personal and financial data of group members | Confidentiality, Integrity |
| A-5 | Receipt files | May contain names, addresses, card fragments | Confidentiality, Integrity |
| A-6 | Group membership and roles | The basis of every authorization decision | Integrity |
| A-7 | Server host and filesystem | RCE or arbitrary file writes compromise every other asset | Integrity |
| A-8 | Configuration secrets (DB password, cloud keys, API keys) | Pivot to other systems | Confidentiality |
| A-9 | Logs and audit records | Needed to investigate incidents; must not leak A-1/A-2 | Integrity, Confidentiality |
| A-10 | Service availability | Users must be able to log in and settle | Availability |

## Security requirements

Every requirement is written to be checked by an automated test or CI gate.
The **Test** column names the planned test location. Rows marked *(planned)*
do not exist yet.

### Authentication and sessions

```text
R-01 Only GET /health, POST /api/register and POST /api/login are reachable without a token
     (/docs and /openapi.json only when DEBUG is enabled). Every other route answers an
     anonymous request with 401.
R-02 Tokens are HS256-signed JWTs carrying iss, aud, iat and exp, with exp at most 15 minutes
     after iat. A token with alg=none, a wrong signature, a wrong iss or aud, or a past exp
     is rejected with 401.
R-03 The JWT secret is read from the environment, is at least 32 random bytes, and the app
     refuses to start if it is missing. No secret value appears in the repository
     (Gitleaks scan of the working tree is clean).
R-04 Passwords are stored as Argon2id hashes. Two users with the same password get different
     stored hashes, and both verify correctly. No MD5 or other unsalted hash remains in the
     users table.
R-05 A failed login for an unknown email and a failed login for a wrong password both return
     401 {"detail":"invalid email or password"} with identical bodies.
R-06 After 5 failed logins for the same email from the same client IP within 15 minutes,
     further attempts get 429 until the window passes, even with the correct password.
     Independently, after 20 failed logins from the same client IP within 15 minutes,
     across any emails (password spraying), further logins from that IP get 429. The
     counters live in the database, so a restart does not reset them.
```

### Authorization

```text
R-07 A caller who is not a member of group G must not be able to read any of G's data
     (group detail, expenses, balances, receipts, report). Anonymous: 401; authenticated
     non-member: 403; member: 200.
R-08 A caller who is not a member of group G must not be able to change G's data (add an
     expense, upload a receipt, settle, import a report). Anonymous: 401; non-member: 403.
     Using a valid ID from a sibling group the caller is not in is also 403.
R-09 Owner-only actions (membership management, renaming or deleting a group) return 403 for
     an ordinary member.
R-10 POST /admin/refund returns 401 for anonymous callers and 403 for authenticated non-admins.
     The admin flag is read from the database. Every call, allowed or denied, writes an
     audit record with actor, target, amount and result.
R-11 GET /api/groups returns only the groups the caller is a member of.
R-12 Membership is checked against the database on every request. After a user is removed
     from G, their still-valid token gets 403 on G.
```

### Input validation and business rules

```text
R-13 Every SQL statement uses parameter binding. The Semgrep rule local.python.sql.fstring
     fails CI when any part of the SQL passed to query(), execute() or a driver call is an
     f-string. The SQL-injection login bypass payloads from Lab 6 return 401.
R-14 Monetary amounts are Decimal, greater than 0, at most 10000.00, and have at most
     2 decimal places. NaN, Infinity, 0, negative and over-limit values return 422.
R-15 currency is one of EUR, USD, GBP. Any other value returns 422 and causes no outbound
     request.
R-16 Splitting an expense conserves money: the sum of the per-member shares in cents equals
     the expense in cents (property test with Hypothesis). Adding an expense to a group with
     zero members is rejected with 409, and nothing is stored.
R-17 The payer of an expense must be a current member of the group; otherwise 422. Names
     (payer, group name) are 1-40 ASCII characters from [A-Za-z0-9 ._-], starting and ending
     with a letter or digit. Descriptions are 0-200 characters from [A-Za-z0-9 .,_-]. Emails
     are valid addresses of at most 254 ASCII characters. Passwords are 8-128 characters
     of any kind except control characters. Anything else, including homoglyphs such as
     Cyrillic U+0430 and control characters, returns 422. Every stored expense
     records created_by (the uid from the token, never a parameter) separately from the
     payer, and writes an audit record with actor, group, payer, amount and request_id.
R-18 A settlement always comes from the authenticated caller (from_user is taken from the
     token, never from a parameter). to_user must be another member of the same group;
     otherwise 422. The settlement is stored as one row in G's ledger, in a single
     transaction. On any failure nothing is stored, the response is an error, and all
     balances are unchanged.
R-19 A settlement makes no outbound network request. The webhook_url parameter no longer
     exists (a test asserts no HTTP client call happens during settle).
R-28 Balances are group-scoped. The balances of group G are derived only from G's expenses
     and settlements; there is no global per-user balance. A debt recorded in group H
     never changes, or shows up in, the balances of group G.
```

### Files, imports and outbound calls

```text
R-20 Receipt uploads accept only single PNG, JPEG or PDF files, decided by their magic bytes
     (the client's filename and Content-Type are not trusted); anything else (including
     .tar, .zip, .html) returns 422. Files over 5 MB, counted on the bytes actually
     received, return 413. Files are stored under a server-generated name inside uploads/; the client
     filename never influences the path (an upload named ../../outside.txt does not create a
     file outside uploads/).
R-21 Receipt downloads require membership of the receipt's group (R-07). They are served as
     application/octet-stream with Content-Disposition: attachment and
     X-Content-Type-Options: nosniff. An unknown receipt returns 404 without a filesystem
     path in the body.
R-22 Report import accepts only JSON matching the report schema. Bodies over 1 MB return
     413; invalid JSON or schema violations return 422. A pickle payload returns 422 and
     executes nothing (the proof file from Lab 7 is not created). Imported rows are written
     as expenses of the target group, and each row passes the same checks as
     POST /expenses (R-14 – R-17). An import has at most 500 rows and is all-or-nothing: if
     any row is invalid, the response is 422 and no row is stored.
R-23 FX calls go only to the configured HTTPS base URL, with a timeout of at most 3 s. A
     rate that is missing, not a positive Decimal, or outside a sanity bound, as well as a
     timeout or a non-200 answer, makes the expense request fail with 503, and nothing is
     stored (no silent fallback to rate 1.0).
```

### Errors, logging and web surface

```text
R-24 Unhandled errors return 500 {"detail":"internal error","request_id":"<id>"}. The body
     never contains exception text, a traceback or a filesystem path. The same request_id
     appears in the server log entry for that error. DEBUG is off unless explicitly enabled.
R-29 A 422 validation response names the field and the reason, but never echoes the
     rejected input value (it may be a password, and NaN/Infinity cannot be serialized).
R-25 Logs never contain passwords, tokens or receipt contents (checked with caplog). A user
     value containing \n or \r cannot produce an additional log record.
R-26 CORS allows only explicitly configured origins, never "*" together with credentials.
     Responses carry Content-Security-Policy, X-Content-Type-Options: nosniff,
     Referrer-Policy, X-Frame-Options (or frame-ancestors) and Permissions-Policy.
```

### Pipeline

```text
R-27 CI runs with permissions: contents: read, every third-party action is pinned to a full
     commit SHA, and the pipeline runs ruff, ty, pytest, Semgrep, Bandit, Gitleaks and
     pip-audit. A failing check blocks merging into main.
```

### Requirement → test map

| Req | Test (planned unless stated) |
|---|---|
| R-01 | `tests/test_authn.py::test_only_public_routes_are_anonymous` (iterates `app.routes`) |
| R-02 | `tests/test_tokens.py` (alg none / wrong key / expired / wrong aud and iss) |
| R-03 | `tests/test_config.py`, Gitleaks CI job |
| R-04 | `tests/test_passwords.py` |
| R-05, R-06 | `tests/test_login.py` |
| R-07 – R-12 | `tests/test_authz.py` (anonymous / non-member / member / owner / sibling-group matrix) |
| R-13 | `tests/test_sqli.py`, Semgrep CI job |
| R-14 – R-17, R-20 (size/type) | `tests/test_validation.py` (exists since Task 5), `tests/test_money.py` (Hypothesis, planned) |
| R-18, R-19, R-28 | `tests/test_settlements.py`, `tests/test_balances.py` |
| R-20, R-21 | `tests/test_receipts.py` (R-20 exists since Task 7, R-21 planned) |
| R-22 | `tests/test_report_import.py` (format, size and row checks exist since Task 7; storing rows planned) |
| R-23 | `tests/test_fx.py` (FX client mocked) |
| R-24, R-25 | `tests/test_errors.py`, `tests/test_logging.py` |
| R-29 | `tests/test_validation.py::test_validation_error_does_not_echo_input` |
| R-26 | `tests/test_headers.py` |
| R-27 | CI workflow, branch protection, zizmor |
