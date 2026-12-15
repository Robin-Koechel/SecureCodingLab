# GroupPay Threat Model

Companion to [`SECURITY.md`](../SECURITY.md), which defines the roles, assets
(A-x) and requirements (R-xx) referenced here.

- **Method:** data-flow diagram plus STRIDE per boundary crossing
- **System version:** starter code on `main` (intentionally vulnerable)
- **Last reviewed:** 2026-12-14

Code locations are given as `file::function`, which survives refactoring
better than line numbers.

## 1. Data-flow diagram

```mermaid
flowchart LR
    %% ---------- Untrusted zone ----------
    subgraph Z0["Zone 0: Internet (untrusted)"]
        C["Browser / API client<br/>(anonymous or token holder)"]
    end

    %% ---------- Application zone ----------
    subgraph Z1["Zone 1: GroupPay host (trusted)"]
        API["GroupPay API<br/>FastAPI · app/"]
        ENV[("Config & secrets<br/>env / .env")]
        DB[("SQLite DB<br/>grouppay.db<br/>users · groups · memberships ·<br/>expenses · settlements · audit")]
        FS[("Receipt storage<br/>uploads/")]
        LOG[("Application &<br/>audit logs")]
    end

    %% ---------- External services ----------
    subgraph Z2["Zone 2: External services (semi-trusted)"]
        FX["FX currency service<br/>FX_API_BASE (HTTPS)"]
    end

    subgraph Z3["Removed: caller-chosen hosts"]
        WH["Settlement webhook target<br/>(any URL, removed, see T-29)"]
    end

    C -- "TB1 · HTTPS request: credentials, JWT,<br/>amounts, names, files, JSON import" --> API
    API -- "TB1 · JSON responses, receipt downloads, tokens" --> C

    API -- "TB2 · parameterized SQL" --> DB
    DB -- "TB2 · rows" --> API

    API -- "TB3 · write receipt (server-chosen name)" --> FS
    FS -- "TB3 · read receipt" --> API

    API -- "TB4 · GET /convert?to=EUR|USD|GBP" --> FX
    FX -- "TB4 · rate (untrusted input)" --> API

    API -. "TB5 · POST settlement JSON (REMOVED)" .-> WH

    ENV -- "TB6 · JWT secret, FX URL" --> API
    API -- "TB7 · structured events (no secrets)" --> LOG

    classDef untrusted fill:#fde2e2,stroke:#c0392b,color:#000;
    classDef external fill:#fff4d6,stroke:#b9770e,color:#000;
    classDef removed fill:#eeeeee,stroke:#888,stroke-dasharray:5 5,color:#555;
    class C untrusted;
    class FX external;
    class WH removed;
```

### Trust boundaries

| ID | Boundary | What crosses it | Untrusted data entering the trusted side |
|---|---|---|---|
| TB1 | Client ↔ API | Every HTTP request and response | Everything: headers, JWT, query and form parameters, path IDs, upload bytes and filename, JSON import body |
| TB2 | API ↔ Database | SQL statements and rows | Values that originated at TB1 (email, payer, description, group name) end up in SQL |
| TB3 | API ↔ Filesystem | Receipt bytes, file paths | Upload content; previously also the client filename as a path (T-20) and tar member names (T-21) |
| TB4 | API → FX service (outbound) | Currency code out, exchange rate back | The rate in the response; the currency in the URL if it is not constrained (T-26) |
| TB5 | API → webhook target (outbound) | **Removed.** Settlement details to a caller-chosen URL | The URL itself (SSRF, T-29) |
| TB6 | Environment → API | Secrets and configuration at startup | Trusted, but must not live in git (T-30) |
| TB7 | API → Logs | Events and errors | User-controlled text written into log lines (T-33) |

### Endpoint inventory (what crosses TB1)

| Endpoint | Intended access | Untrusted inputs | Sinks reached |
|---|---|---|---|
| `GET /health` | anonymous | — | — |
| `POST /api/register` | anonymous | email, password | DB, logs |
| `POST /api/login` | anonymous | email, password | DB |
| `POST /api/groups` | user | name | DB |
| `GET /api/groups` | user (own groups) | — | DB |
| `GET /api/groups/{id}` | member | group_id | DB |
| `POST /api/groups/{id}/expenses` | member | amount, payer, description, currency | FX, DB |
| `GET /api/groups/{id}/expenses` | member | group_id | DB |
| `POST /api/groups/{id}/receipt` | member | file bytes, filename | Filesystem |
| `GET /api/receipts/{name}` | member of the receipt's group | name | Filesystem → client |
| `POST /api/groups/{id}/settle` | member (as payer) | to_user, amount (`from_user`, `webhook_url` removed) | DB |
| `GET /api/groups/{id}/balances` | member | group_id | DB |
| `POST /api/reports/import` | member | serialized report | Parser, DB |
| `GET /api/groups/{id}/report` | member | group_id | DB (not implemented yet) |
| `POST /admin/refund` | platform admin | user_email, amount | DB, audit log |

## 2. Threats

Responses: **Mitigate** (reduce likelihood or impact with a control),
**Eliminate** (remove the feature or code path), **Transfer** (make someone
else responsible), **Accept** (a written, reasoned decision to live with it).

Status: **Open** means the starter code is vulnerable today. **Fixed** means
the control and its test are merged.

### 2.1 Client ↔ API (TB1): authentication and sessions

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-01 | S, E | **Forged token via `alg=none`.** An attacker sends `{"alg":"none"}` with `{"uid":1}` and is accepted as user 1. | `app/config.py` (`JWT_ALG_ACCEPTED` includes `"none"`), `app/security.py::decode_token` turns verification off | Mitigate | Allowlist only `HS256` and always verify the signature. This is a one-line fix with no legitimate use case lost. | R-02 | Open |
| T-02 | S, E | **Forged token via known secret.** `JWT_SECRET = "secret"` is in git, so anyone can sign tokens for any uid. | `app/config.py` | Mitigate | Load a ≥32-byte random secret from the environment and rotate it, since the old value is compromised forever through git history. | R-03 | Open |
| T-03 | S | **Tokens never expire.** A leaked token works forever. | `app/security.py::create_token` (no `exp`) | Mitigate | Add `exp` (≤15 min), `iat`, `iss` and `aud`, and validate them. | R-02 | Open |
| T-04 | S | **Stolen token usable until expiry after logout.** There is no server-side denylist. | Design decision (stateless JWT) | **Accept** | A denylist would make the JWT stateful, which is exactly what we chose against. The window is bounded to ≤15 min by T-03. Membership is checked live (R-12), so removal from a group takes effect immediately even if the token is still valid. Re-evaluate if a browser frontend with long sessions is added. | R-02, R-12 | Accepted |
| T-05 | I | **Offline password cracking.** Unsalted MD5 hashes fall to rainbow tables after any DB leak. | `app/security.py::hash_password` | Mitigate | Argon2id (`argon2-cffi`), with a documented one-time reset or rehash on login. | R-04 | Open |
| T-06 | I | **Account enumeration.** Login answers 404 "user not found" vs 401 "bad password", and register says "user X already exists". | `app/routers/auth.py::login`, `::register` | Mitigate | Same 401 body for both login failures, with a dummy hash check against timing differences. Register returns a generic answer. | R-05 | Partially fixed (Task 6: both login failures return the same 401; the timing difference and the register message are still open) |
| T-07 | S, D | **Online brute force / credential stuffing** against `/api/login`. | `app/routers/auth.py::login` (no throttle) | Mitigate | Two DB-backed counters: per email+IP (5 failures / 15 min) against brute force, and per IP across all emails (20 failures / 15 min) against password spraying. Both return 429. Implemented in the app so they are testable, with no proxy dependency (SDR F-04). | R-06 | Open |
| T-08 | I, E | **Unauthenticated access to protected routes.** Several handlers call `current_user()` and ignore the result, or call nothing at all. | `expenses.py::add_expense`, `::upload_receipt`, `settlements.py::settle`, `::balances`, `reporting.py::import_report`, `::get_receipt`, `main.py::admin_refund` | Mitigate | Central `require_user` dependency. A route-inventory test fails if a new route is anonymous by accident. | R-01 | Open |

### 2.2 Client ↔ API (TB1): authorization

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-09 | I | **IDOR on group reads.** Any logged-in user reads any group's expenses, balances and details by changing `group_id`. | `expenses.py::list_expenses`, `groups.py::get_group`, `settlements.py::balances` | Mitigate | `require_member(group_id, uid)` on every group-scoped route, checked against the DB on every request. | R-07, R-12 | Open |
| T-10 | T | **IDOR on group writes.** A non-member adds expenses to, uploads receipts to, or settles in someone else's group. | `expenses.py::add_expense`, `::upload_receipt`, `settlements.py::settle` | Mitigate | Same `require_member` dependency on writes, plus sibling-group tests. | R-08 | Open |
| T-11 | I | **Group enumeration.** `GET /api/groups` lists every group name to anyone. | `groups.py::list_groups` | Mitigate | Return only the caller's groups. | R-11 | Open |
| T-12 | E | **Privilege escalation via admin console.** `POST /admin/refund` is anonymous. | `main.py::admin_refund` | Mitigate | Kept as a feature but gated by an admin flag in the DB (not a token claim), with an audit record per call. | R-10 | Open |
| T-13 | E | **Member performs owner-only actions** (membership changes, delete group) once those routes exist. | Future routes | Mitigate | `require_owner` dependency, with the 403 for ordinary members tested. | R-09 | Open (future) |

### 2.3 Client ↔ API (TB1): input and business logic

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-14 | T | **Money tampering with invalid amounts.** A negative amount (`-500`) reverses debts. `NaN`/`inf` poisons balances. Float rounding creates or destroys cents. | `expenses.py::add_expense`, `settlements.py::settle`, `main.py::admin_refund` (`amount: float`) | Mitigate | A `Money` type: Decimal, >0, ≤10000.00, at most 2 decimals, frozen. Integer cents for storage and arithmetic. | R-14, R-16 | Partially fixed (Task 5: `Money` validation; integer-cent arithmetic follows in Task 8) |
| T-15 | T | **Expense in an empty group silently disappears.** With 0 members, `share = 0` and the response looks like success. | `expenses.py::add_expense` | Mitigate | Raise a business error (409) and store nothing. | R-16 | Open |
| T-16 | S, T | **Settlement on behalf of someone else.** `from_user` is a free parameter, so any caller can debit any user, including non-members and nonexistent emails. | `settlements.py::settle` | Mitigate | `from_user` comes from the token, `to_user` must be a member of the group, and the settlement is one ledger row written in a single transaction. | R-18 | Open |
| T-17 | T, R | **Payer spoofing and homoglyph identities.** `payer` and `payer_email` are free text, so expenses can be attributed to people outside the group or to look-alike names (`аlice` with Cyrillic `а`). | `expenses.py::add_expense` | Mitigate | The payer must be a current member, identifiers follow an allowlist, and `payer_email` is dropped from the request. | R-17 | Partially fixed (Task 5: ASCII allowlist rejects homoglyphs; membership check and dropping `payer_email` follow) |
| T-40 | I, T | **Global balances leak across groups and mix debts** (SDR F-01). `users.balance_cents` is one number per user, so `/groups/{id}/balances` shows money owed in other groups, and a settlement in G can cancel a debt from H. | `app/db.py` (users table), `settlements.py::settle`, `::balances` | Mitigate | Drop the global column. Balances are derived per group from that group's expenses and settlements, so there is no second copy of state that can drift. | R-28, R-07 | Open |
| T-41 | T, R | **A member invents debts** (SDR F-02). Mallory records "Mallory paid 10000", every other member now owes her, and nobody can prove who entered it. | `expenses.py::add_expense` | Mitigate (trace) + **Accept** (residual) | `created_by` is stored from the token and every expense writes an audit record. A group is a circle of people who know each other. Requiring the payer to confirm would need a pending/confirmed state machine for little gain. The residual risk is accepted: disputes are resolved socially using the audit trail. | R-17 | Open |
| T-42 | T | **Report import bypasses business rules** (SDR F-03). Removing pickle alone leaves a JSON path that writes expenses without the `Money`, empty-group and payer checks. | `reporting.py::import_report` | Mitigate | Every row goes through the same domain types and membership checks as `POST /expenses`, with at most 500 rows, all-or-nothing in one transaction. | R-22, R-14 – R-17 | Partially fixed (Task 7: every row passes the `POST /expenses` input checks; rows are not stored yet) |

### 2.4 API ↔ Database (TB2)

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-18 | T, I, E | **SQL injection.** f-string SQL with user values allows login bypass (`' OR 1=1 --`), UNION-based auth bypass, and data modification. | `auth.py::register`, `::login`; `groups.py::create_group`, `::get_group`; `expenses.py::add_expense`, `::list_expenses` | Mitigate | Parameter binding everywhere, plus a Semgrep rule in CI so the pattern cannot come back. A regression test replays the Lab 6 payload. | R-13 | Fixed (Task 6) |
| T-19 | I | **Theft of the SQLite file** by someone with host or backup access exposes all expenses, emails and hashes. | `grouppay.db` on disk | **Accept** (partially mitigated) | Whole-database encryption (SQLCipher) is out of scope for a course project with no deployment. The impact is reduced because hashes are Argon2 (T-05) and one sensitive field gets Fernet encryption with the key outside the DB (Task 13). Re-evaluate before any real deployment. | R-04 | Accepted |

### 2.5 API ↔ Filesystem (TB3)

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-20 | T, E | **Path traversal on upload.** The filename `../../../../tmp/x` writes outside `uploads/` (can overwrite code or config). | `expenses.py::upload_receipt` (`os.path.join(UPLOAD_DIR, file.filename)`) | Mitigate | Server-generated name (UUID + allowlisted extension). The client filename is never used as a path. | R-20 | Fixed (Task 7: server-generated name) |
| T-21 | T, E | **Tar slip.** A `.tar` with `../` or absolute member names is unpacked anywhere via `extractall`. | `expenses.py::upload_receipt` | **Eliminate** | Archives are rejected outright. A receipt is a single image or PDF, so there is no user need for archives. Confined extraction would add member-name, symlink, size and count checks for zero benefit. | R-20 | Fixed (Task 7: extraction code removed, tars disguised as PDFs rejected) |
| T-22 | D | **Disk or memory exhaustion via huge uploads.** `file.file.read()` reads the whole body into memory. | `expenses.py::upload_receipt` | Mitigate | 5 MB cap enforced while streaming, returning 413. | R-20 | Fixed (Task 5: 5 MB cap on bytes actually read, 413) |
| T-23 | I | **Path traversal on download.** `GET /api/receipts/../../app/config.py` reads arbitrary files, anonymously. | `reporting.py::get_receipt` | Mitigate | Look receipts up by DB id (not name), check membership, and resolve the path with a confinement check. Unknown receipts return 404. | R-21 | Open |
| T-24 | T, I | **Stored XSS via receipts.** Any non-PNG receipt is served as `text/html`, so an uploaded HTML file runs script in the API's origin. | `reporting.py::get_receipt` | Mitigate | Upload allowlist (magic bytes), and download as `application/octet-stream` with `Content-Disposition: attachment` and `nosniff`. | R-20, R-21, R-26 | Partially fixed (Task 5: magic-byte upload allowlist; safe download headers follow in Task 11) |

### 2.6 Deserialization (TB1 → interpreter)

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-25 | E | **Remote code execution via pickle.** `pickle.loads` on request data runs `__reduce__` payloads (proven in `docs/lab7.md`). | `reporting.py::import_report` | **Eliminate** (pickle) + Mitigate (import) | Pickle is removed. The import is kept as JSON validated against a Pydantic schema, with a 1 MB cap, members only. JSON parsing cannot instantiate classes. | R-22, R-08 | Fixed (Task 7: JSON only; the members-only check follows with R-08) |

### 2.7 API → FX service (TB4)

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-26 | T | **Outbound URL manipulation.** `currency` is pasted into the URL (`?to={currency}`), so `USD&to=...` or other values change the request the server makes. | `expenses.py::add_expense` | Mitigate | `currency` is a closed `Literal["EUR","USD","GBP"]` (422 otherwise), and the URL is built with `params=`, not string formatting. | R-15, R-23 | Partially fixed (Task 5: `currency` is a closed `Literal`; URL still built by string formatting) |
| T-27 | T, D | **Malicious or failing FX response.** A compromised or broken service returns `rate: -3`, `1e9` or garbage, or hangs. Today a missing rate silently becomes `1.0`, and there is no timeout. | `expenses.py::add_expense` | Mitigate | The service is treated as semi-trusted. Validate the rate (positive Decimal within a sanity bound), use a 3 s timeout, and return 503 with nothing stored on any failure. | R-23 | Open |
| T-28 | I, S | **FX traffic intercepted or spoofed** in transit. | `FX_API_BASE` | Mitigate | HTTPS only with certificate verification (the `requests` default; never `verify=False`). | R-23 | Open |

### 2.8 API → webhook targets (TB5, removed)

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-29 | I, E, T | **SSRF via settlement webhook.** The caller chooses `webhook_url`, and the server POSTs to it. This allows targeting `127.0.0.1` (the anonymous `/admin/refund`), cloud metadata (`169.254.169.254`) and internal hosts, port scanning by timing, and leaking settlement data to attacker hosts. | `settlements.py::settle` | **Eliminate** | No current user story needs it. Keeping it safely means a host allowlist, DNS-rebinding-resistant IP checks, no redirects, payload signing and retries. That is a high risk and ongoing maintenance for a convenience feature. | R-19 | Open |

**Conditions for re-introducing webhooks** (design-review gate, see Task 17):

1. Only a group **owner** registers one webhook URL per group, stored in the DB.
   It is never a per-request parameter.
2. HTTPS only, and the host is on a configured allowlist. Resolved IPs in
   private, loopback, link-local or metadata ranges are rejected *after* DNS
   resolution, and redirects are not followed.
3. Payloads are signed (HMAC with a per-group secret) and contain no emails,
   only member IDs.
4. Delivery runs asynchronously with a short timeout, so a slow target cannot
   block settlements.
5. Each of the above is covered by a test before merge.

### 2.9 Errors, logs and configuration (TB6, TB7)

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-30 | I | **Hard-coded secrets in git.** JWT secret, DB password, AWS keys and `RECEIPT_BACKUP_API_KEY` are in the repo and its history. | `app/config.py` | Mitigate | Move them to env / GitHub Actions secrets, rotate everything ever committed, and run Gitleaks in pre-commit and CI. The unused AWS and backup credentials are deleted, not moved. | R-03, R-27 | Open |
| T-31 | I | **Information disclosure in errors.** The global handler returns `str(exc)`, and `debug=True` exposes tracebacks, SQL and paths. | `main.py::on_error`, `FastAPI(debug=True)` | Mitigate | Generic 500 with a `request_id`; details go to the log only, and debug is off by default. | R-24 | Open |
| T-32 | I | **Passwords in logs.** Registration logs the plaintext password. | `auth.py::register` | Mitigate | Structured logging with an explicit field allowlist, enforced by a `caplog` test. | R-25 | Open |
| T-33 | R, T | **Log injection.** User text with `\n` forges extra log entries and corrupts the audit trail. | Any log call with user input | Mitigate | JSON-structured logs (newlines get escaped), and reject control characters in identifiers. | R-25, R-17 | Partially fixed (Task 5: control characters rejected in names, descriptions and passwords; structured logging follows in Task 9) |
| T-34 | R | **Repudiation of money movements.** There is no audit record of who added an expense, settled or refunded what. | `expenses.py::add_expense`, `settlements.py::settle`, `main.py::admin_refund` | Mitigate | Audit event with actor, group, operation, amount, result and request_id. | R-10, R-17, R-24 | Open |

### 2.10 Browser-facing surface (TB1)

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-35 | S, I | **Cross-origin abuse via CORS.** `allow_origins=["*"]` with `allow_credentials=True` lets any website call the API with the victim's credentials. | `main.py` CORS middleware | Mitigate | An explicit origin list, and only the methods and headers that are needed. | R-26 | Open |
| T-36 | T | **Clickjacking, MIME sniffing and missing CSP** on HTML-producing responses (`/docs`, receipts). | No security-header middleware | Mitigate | Security-header middleware, with the headers asserted in a test. | R-26 | Open |

### 2.11 Availability

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-37 | D | **Request flooding / oversized bodies** on import and other endpoints. | `reporting.py::import_report`, global | Mitigate | Body caps (1 MB import, 5 MB receipt), login throttle (T-07), and timeouts on all outbound calls. A general per-IP limiter for all endpoints is not part of this decision (see open questions). | R-06, R-20, R-22, R-23 | Partially fixed (receipt cap in Task 5, import cap in Task 7) |

### 2.12 Supply chain and CI

| ID | STRIDE | Threat | Where (today) | Response | Reason | Req | Status |
|---|---|---|---|---|---|---|---|
| T-38 | T, E | **Compromised dependency or GitHub Action** (tag moved, malicious release, known CVE). | `pyproject.toml`, `.github/workflows/` | Mitigate | SHA-pinned actions, a hash-locked lockfile, pip-audit, Dependabot, zizmor and CODEOWNERS on workflows. | R-27 | Partially fixed (actions SHA-pinned, `contents: read`) |
| T-39 | E | **Script injection in workflows** via PR titles or branch names interpolated into `run:`. | `.github/workflows/ci.yml` | Mitigate | Untrusted values only through `env:` and quoted. The greeting interpolation was removed in Task 2. | R-27 | Fixed |

## 3. Accepted risks (summary)

| Threat | Decision | Bound / compensating control | Revisit when |
|---|---|---|---|
| T-04 Token valid until expiry after logout | Accepted | `exp` ≤ 15 min; membership checked live per request | A browser frontend with long sessions is added |
| T-19 Unencrypted SQLite file | Accepted | Argon2 hashes; one field Fernet-encrypted with the key outside the DB; no public deployment | Before any real deployment |
| T-41 A member invents debts (residual) | Accepted | `created_by` + audit record per expense; amount cap 10000.00 | Groups of strangers become a use case, or disputes are reported |

Everything else is mitigated or eliminated. If a control turns out to be
infeasible, it has to be moved into this table with a reason. It must not just
silently drop out of the plan.

## 4. Open questions

- Should `GET /api/groups/{id}/report` (Task 12) expose member emails, or only
  display names? (affects A-4)
- Membership management routes (invite/remove) do not exist yet. Owner-only
  rules (R-09) are specified ahead of time for Task 17.
- Availability of the single host (backups, the receipt backup job whose AWS
  keys are being removed) has not been decided yet: mitigate or accept?
- Generic per-IP rate limiting beyond the login throttle (T-37): add it in the
  app, or transfer it to a reverse proxy once there is a deployment?
