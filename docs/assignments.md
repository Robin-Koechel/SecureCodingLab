# Secure Coding practical assignments

This document includes the assignments for the GroupPay project.

## How to submit work

All your work should go in your GroupPay GitHub repository, either individually or as a team. Make sure to clarify on the 
readme that it contains the code for a course. 

### Repository and branch hygiene

- Start each assignment from an up-to-date `main` branch.
- Give each assignment or feature its own short-lived branch, for example `parameterized-queries` or `feature/group-archive`.
- **Every assignment needs at least one meaningful commit.** 
- **Do not mix features.** Keep a PR to one coherent change: one bug class, one documented feature design, or one clearly scoped task. Do not combine unrelated application features, dependency upgrades, formatting, and security work in the same PR.
- Prefer a sequence of small commits over rewriting the same files until the last minute. The final PR and its tests should be easy for another student or reviewer to understand.
- Merge only after the relevant checks pass. Do not disable a security check simply because your code fails it.
- Use only the supplied test data and your own GroupPay instance. Never test exploits against someone else’s deployment.
- Never commit real passwords, real cloud keys, personal information, or third-party signing secrets. Do not publish JWTs or screenshots containing them. The code contains deliberately weak teaching credentials and public example values
- If you get stuck at any given point, ask your instructor.
- There might be unintended errors, if you find one fix it and document it on your repository.

### Review and CI expectations

- Keep one repository for the semester, rather than replacing it at each lecture.
- If there is any comment or explanation for the exercises that you want to leave use `docs\labX.md` where X refers to the task number. 
- An assignment is complete when the required commits/PR exist, the written evidence is present, and the requested tests/checks pass.
- A peer review is a technical conversation done on GitHub. The author must respond or explain why a proposed change is unnecessary.
- New tools stay in the pipeline once introduced: ruff and pytest, Pydantic, Semgrep, Bandit, structured-log checks, Gitleaks, pip-audit/SBOM...

---

## Topic A — Repository setup and first CI

### Task 1: import GroupPay and give your instructor read-only access

Before anything else, put the initial application into a public GitHub repository. The project is intentionally instructional, so no real secrets belong in it.

1. Unzip the supplied `project/` package at the root of your work directory. Keep its layout: `app/`, `tests/`, `docs/`, and `.github/workflows/`.
2. Initialize git and make one focused first commit:

   ```bash
   git init
   git add .
   git commit -m "Import the GroupPay starter application"
   ```

   Do not commit `.venv/`, `grouppay.db`, `.pytest_cache/`, `__pycache__/`, real `.env` files, or transient uploaded files. The supplied `.gitignore` should continue to cover the usual generated files.

3. Create your **public** GitHub repository and push it:

   ```bash
   git remote add origin git@github.com:YOUR-USERNAME/YOUR-REPOSITORY-NAME.git
   git branch -M main
   git push -u origin main
   ```

   If you work in a team, choose one owner for the initial repository and invite the other teammates. 
Do not create a separate repository for each person when working on the same GroupPay application.

4. In GitHub, open **Settings → Collaborators (or People) → Add people**, enter **`SamiraHKA`**, and select the privileges you would like your instructor to have.
5. Paste the repository URL in `docs/repo-link.md`. Commit that file as well: `docs: record the GroupPay repository link`.

**Completion:** the instructor can open your public repository, inspect commits and workflows, and access documentation without being able to push code or change settings. Your first meaningful commit exists.

---

### Task 2: protect `main` and run basic CI on every PR

**Goal:** a failing test cannot enter `main` unnoticed. Do this before you add more features.

Add `.github/workflows/ci.yml` (or extend the starter workflow carefully) with a job that:

- uses `permissions: contents: read`;
- checks out the repository on `push` and `pull_request`;
- sets up a current supported Python version;
- installs the requirements without printing environment secrets;
- runs `pytest`.

For workflow dependencies, use full commit SHAs, with the release version in a comment. For example, the format is:

```yaml
uses: actions/checkout@<40-character-commit-sha> # v4.2.2
```

Replace the placeholder by looking up the current SHA of the release you actually use. Do not paste the placeholder into the workflow. 
The same applies to `actions/setup-python`. Never use a moving tag, we have covered tag replacement in the lecture.

**Remember:** Do not interpolate PR titles, branch names, issue text, or other untrusted input directly into `run:` scripts.
If you need one in a shell command, assign it with `env:` and quote it as data:

```yaml
env:
  PR_TITLE: ${{ github.event.pull_request.title }}
run: printf '%s\n' "$PR_TITLE"
```

Decide if you drop the friendly PR greeting from the starter entirely. Document your decision. 

Then:

6. Open a PR containing the workflow and one test. Keep the provided health test, or use a small equivalent:

   ```python
   def test_health(client):
       response = client.get("/health")
       assert response.status_code == 200
   ```

7. On GitHub, go to **Settings → Branches → Add rule** for `main`. Require a pull request before merging and require your `ci` check to be green. 
Start the protection after the workflow has produced a named successful check at least once.
8. Merge the CI PR. 
9. Then open a deliberately failing test PR and verify that merging is blocked before you close it.

**Completion:** the working CI configuration and branch protection evidence. Do not just delete the failing evidence document the fix that explains the failure.

---

## Topic B — Security requirements, design, and review

### Task 3: document assets and threats (security design, GroupPay)

Write the following documents:

1. `SECURITY.md`: a short scope statement, intended users, assets, and **testable security requirements**.
2. `docs/threat-model.md`: a GroupPay data-flow diagram and a threat model with **concrete threats**, 
each with a response and, where appropriate, a related requirement.

Try to use Mermaid for the diagram so that it can evolve with your code. 
Include the actual application pieces: browser/untrusted caller, API, database, receipt storage, currency-service calls, 
and settlement webhooks if you plan to retain them.

Example trust-boundary names for your data flow diagram: client ↔ API, API ↔ database, API ↔ filesystem. Explicitly include external webhooks and API calls out to other services.

For each threat, choose **mitigate, eliminate, transfer, or accept**, with a reason. Accepted risk must be a written decision, not something you simply forgot to consider.

“keep data safe” is not a requirement, it should read like:

```text
R-01 A caller who is not a member of the requested group must not be able to read its expenses.
     An anonymous request gets 401; an authenticated non-member gets 403.
```
 
Try to connect the threats to code or tests you later implement. 

**Completion check:** someone unfamiliar with GroupPay can tell what needs protecting, where untrusted data crosses a boundary, 
and which requirements your tests should enforce.

---

### Task 4: Security Design Review of another group

Each student or team gives another group access to its threat model and `SECURITY.md` for a design review. Read the material.
If there is one student who cannot find another student for the review, let your instructor know, and self review your code. 
This is not desirable, so try to avoid it.

Follow the review process:

1. **Study:** understand stated assets, endpoints, boundaries, and current requirements.
2. **Inquire:** write questions about unclear assumptions before accusing anyone of making a mistake.
3. **Identify:** list **weaknesses or omissions**, tied to a boundary, an asset, or a security decision.
4. **Collaborate:** discuss viable mitigations with the authors. The authors own the changes, not you.
5. **Write:** create `docs/sdr-report.md` with scope, participants, findings, accepted mitigations, and rejected/alternative approaches.
6. **Follow up:** at the next change, verify what was fixed and what remains open.

You can use this compact format:

```text
Finding: A caller-controlled filename reaches filesystem storage.
Why it matters: a receipt can escape the receipt directory.
Proposed change: basename first, extension allowlist, server-generated destination.
Verification: attempt an upload named ../../outside.txt and assert rejection.
Owner and follow-up date: ...
```

**Completion check:** the reviewer leaves a useful written report, the author responds, and follow-up is recorded. 
Comments that do not relate to risk, authorization, information disclosure, or availability need to be deeper than format nitpicks.

---

## Topic C — Input validation and interpreter boundaries

### Task 5: validate inputs at the request boundary

Review the current GroupPay endpoints and introduce request models instead of scattering ad hoc checks. Amounts, names, identifiers, currencies, files, and webhook destinations need different treatment.

For example:

- `Money` or an equivalent request type: positive `Decimal`, at most 2 decimal places, and an upper reasonable bound.
- Reject `NaN`, infinity, zero, negative values, and oversized amounts.
- Payer identifiers and usernames: a documented length range, a restrictive allowlist, and rejection of non-printing/control characters and Unicode homoglyph tricks.
- Currency: a closed enum or `Literal` such as `["EUR", "USD", "GBP"]`, not arbitrary text that later becomes part of an outbound URL.
- Receipt uploads: an actual byte-size cap, text-independent of the client-provided 
filename where possible, and **HTTP 413** when the request is too large. Invalid values handled by the schema should return **HTTP 422**.

You are not expected to implement production-grade authN/authZ yet, we will make an attempt later. Keep this PR about input contracts.

Include these before/after checks (tests):

- An amount such as `-500` was initially accepted, then produces 422 after your model is introduced.
- A weird identifier containing Cyrillic `а` (U+0430) initially looks accepted, then fails the allowlist.
- A too-large or completely inappropriate upload produces 413 or 422 according to the layer that decided it.
- Boundary cases are added as parametrized pytest cases, not only tried once with the UI.

**Completion check:** every new abuse case that your old endpoint accepted now has a passing regression test.

---

### Task 6: reproduce and then eliminate SQL injection

This task has three deliberately separate pieces: evidence, a narrowly scoped code fix, and automation.

**A. Reproduce.** Starting with the current starter, register Alice and show the normal behavior: a wrong password fails. Then follow the lecture example (fixed slides) to trigger the vulnerable SQL flow. Include the original request used, response status, and any relevant data in `docs/lab6.md`.

A second check must distinguish UNION-based injection from an actual response-body table dump. 
The current login route does not reveal a debug result set. It must still be possible to show that 
an injected UNION causes authentication bypass even with an unknown email and wrong password. 
URL-encode spaces as `%20` (curl otherwise rejects some payloads before the server sees them).

**B. Fix with parameterized queries.** Do **not** place a regex replacement around f-string SQL and call that a defense. 
Replace every raw f-string query construction in `app/routers/auth.py`, `groups.py`, `expenses.py`, and `settlements.py` 
with parameter binding.

The pattern to retain is:

```python
cur.execute("SELECT id FROM users WHERE email = ?", (email,))
```

Do not just switch from one f-string interpolation style to another.

**C. Automate with Semgrep.** Add a project rule for your own discouraged pattern, for example:

```yaml
rules:
  - id: local.python.sql.fstring
    languages: [python]
    message: "Use parameter binding instead of interpolating values into SQL."
    severity: ERROR
    pattern-either:
      - pattern: $X.execute(f"...")
      - pattern: query(f"...")
      - pattern: execute(f"...")
```

The ID cannot contain `/`, and the rule needs to cover both the driver call and this project’s `query(f"...")` wrapper. 
If you write your own wrapper, add its name too. The equivalent `$X.execute(f"...")`-only rule misses several existing raw SQL calls in the starter.

Add a dedicated Semgrep job in CI. Use the old vulnerable file somewhere outside main for demonstration 
and verify that the job fails there but passes on your repaired source.

Write a regression test that proves the old login bypass no longer works. Include the link between raw evidence and new pytest assertions.

**Completion check:** the SQL is parameterized, the exact exploit no longer grants access, and CI provides a durable check.

---

### Task 7: deal with Python’s dangerous conveniences

Work through three unrelated small vulnerability classes in issues and short commits. Some of the vulnerabilities can be
tested with Runtime: Python 3.9.6, FastAPI 0.128.8, uvicorn 0.39.0. Use environments.

#### 1. Pickle

Craft an authorized, local-only test payload that proves your current `/api/reports/import` will 
execute code embedded in an imported pickle. Use a payload that also returns the dictionary shape 
your handler expects so the response can complete without a subsequent type error.

A suitable teaching payload makes `__reduce__` call a function that performs 
a local side effect such as writing `/tmp/grouppay-lab7-proof` and then 
returns `{"expenses": []}`. Document only the proof of execution in an issue, not credentials or unrelated system files.

**Fix:** accept JSON instead of `pickle.loads`. Parse JSON into a normal schema-checked 
data shape with a payload-size cap. `json.loads` produces data only, it does not construct classes or 
call arbitrary functions from payload content.

#### 2. Archive extraction

Build a tiny test archive using Python's `tarfile`, with one ordinary file and one malicious 
member whose name contains enough `../` segments to escape the target directory. 
Do not extract untrusted data into your real home directory. Current local demo 
path conventions used `../../../../../../tmp/...`. Adjust the depth to your location 
or choose a suitable authorized temporary target. The extraction demonstrations target the behavior 
of the course’s older demo Python version. On Python versions with safe extraction filters, test the 
lesson in the documented vulnerable demo configuration rather than assuming all defaults behave identically.

Verify something escaped `uploads/`. Then choose an explicit policy: reject archives by default, or 
normalize and confine extracted members inside a newly allocated server-side directory. 
Document why archive handling needs stricter conditions than a simple image upload and propose a fix.

#### 3. Filename traversal

Upload a small file with `filename=../../../../../../tmp/grouppay-traversal-proof` (adjust if necessary) 
and confirm it writes outside the receipt directory.

**Fix:** use basename, an extension allowlist, a server-generated filename,... Reject any still-untrusted archive format.

Finally run **Bandit** on the application:

```bash
bandit -r app/
```

**Deliverable:** put some evidence of the attacks inside `docs/lab7.md`, 
small focused fixes, regression assertions for all three attack classes, 
and a Bandit report with triage comments for each relevant finding. 
Do not suppress real findings just to obtain green CI.

---

## Topic D — Types, state integrity, and failure behavior

### Task 8: make business rules impossible to bypass by accident

Move business invariants out of arbitrary floats and repeated if-checks.

Implement a small set of domain types such as `Money`, `MemberName`, and `GroupID`. 
Constructors should accept only valid state. Frozen Pydantic models are appropriate when you do not need mutation.

For `Money`:

- `Decimal`, not float;
- positive and bounded;
- at most two decimal places;
- explicit currency allowlist;
- frozen, so later code cannot casually assign `amount = -1`.

For GroupPay computations, use integer cents or exact decimal arithmetic. A share split must conserve money, 
not merely produce nicely rounded individual rows.

Address the current empty-group case too: adding an expense to a group with no members is a domain failure, 
not something that may silently record `share_owed_per_member = 0`. 
Decide whether to reject it with a suitable business error or make a valid group require a member at construction time.

Record a one-page source-to-sink taint summary in `docs/lab8.md`. For example, trace `payer`, `filename`, `webhook_url`, 
and `amount` from origin to SQL, file operations, external calls, arithmetic, and logs. Name each gate that 
legitimately changes or constrains it.

**Completion check:** the exploit from the float-money sessions is rejected by construction, a zero-member expense can 
no longer disappear silently and the taint map shows exactly which boundaries every user-controlled field crosses.

---

### Task 9: make errors safe, recoverable, and auditable

Start with before evidence for:

- a full traceback from an unavailable receipt;
- the different 401/404 login answers;
- a plaintext password and a newline-injected entry in the application log;
- a settlement to a nonexistent recipient that still reports success after the debit.

Record it in `docs/lab9.md` Now make these repairs:

1. Information handling. Disable public debug output and return generic client errors with a server-generated request reference. Log detailed exceptions internally under that same reference. Do not copy `str(exc)` into the response body or reveal absolute paths.
2. Expected absence. Handle missing receipts with an intentional 404 response, not an unhandled exception served as an internal 500 page.
3. No account oracle. Both unknown-user and wrong-password login failures produce the same status and body: `401 {"detail":"invalid email or password"}`. Investigate timing as well; use dummy password verification if early returns reveal a significant difference.
4. Authorization on errors. There is no fallback to authenticated/admin after a token or permission evaluation fails. A failed security decision means deny, not continue.
5. Recover money state. Put settlement debit and credit inside a single transaction. A missing user or a zero-row update aborts and rolls back. The result must not claim the money moved.
6. Safe, structured records/logs. Use server-chosen events and keys such as timestamp, event type, request ID, actor ID, group ID, operation, and result. Exclude passwords, tokens, reset links, receipt bodies, and unnecessary personal data; sanitize or reject multiline user text. `structlog` or an equivalent JSON standard-library approach is acceptable.
7. **Optional: Audit planning.** Add a short `docs/audit-policy.md` explaining which are debug logs versus audit records, who reads each, who may alter retention/delete history, storage and forwarding choices, synchronization of clocks, and retention duration.

Tests should cover the full failure behavior: no traceback leaked, identical login failures (including a timing check if appropriate), absence of passwords in `caplog`, no forged extra log entries from user text, and unchanged balances after a failed settlement. Do not verify logging only by inspecting stdout.

**Completion check:** another reviewer can point to a request ID in a client response and find the right diagnostic 
and audit record on the server, without seeing a secret in the public output.

---

## Topic E — Identity and application sessions

### Task 10: authentication, authorization, and sessions

#### Passwords

Replace MD5 with `argon2-cffi` (`PasswordHasher`). Use its encoded value containing algorithm parameters and salt. 
Handle migration of existing users cleanly: a one-time database reset in this course is acceptable if documented, 
as is rehashing on the next verified login. Do not leave old fast hashes in the user list and call the migration complete.

Keep the original 401/404 oracle closed while changing the hash implementation.

#### Tokens

Use a strong secret from a trusted environment/secret source, not `"secret"` in code. A development 
example is `secrets.token_urlsafe(32)` kept outside git (a real deployment belongs in a managed secret store). 
That environment migration alone does not delete values already committed to git history.

In token creation add expiry and appropriate claims (`iat`, `exp`, `iss`, `aud`. During verification:

- use an explicit algorithm allowlist such as `["HS256"]`;
- validate expiration, audience, and issuer if applicable;
- reject unsigned tokens, wrongly signed tokens, unexpected issuer/audience, and expired tokens;
- never extract caller identity from an arbitrary query/form field.

Add `require_user` (returns the validated uid or denies), and `require_member(group_id, uid)` 
(validates that exact current relationship). Introduce `require_owner` for invitations and other 
role-sensitive operations. Protect reads **and writes**, including receipts, reports, and admin routes; 
membership alone is not permission to do everything.

Choose and document the session design your application will actually use: short-lived signed API tokens, 
or opaque server-managed sessions for a browser frontend. Cover expiry, rotation, logout/revocation, 
and what happens if membership changes during a live session. Do not confuse `groups:read` in an OAuth token 
with actual membership of the particular resource.

#### Required coverage

Your tests need answers to all of these:

- anonymous request → **401**;
- authenticated non-member → **403**;
- member → **200**;
- owner-only action by ordinary member → **403**;
- `alg=none`, wrong key, and expired token → denied;
- a sibling group's read/write IDOR → denied;
- standard-member request to the admin refund endpoint → **403**, not 200;
- two identical passwords have different Argon2 outputs, and both users’ real passwords verify correctly.

Capture audit failures with actor/group/result, never the credentials. Keep the prerequisite curl 
requests needed to construct Alice, Bob, and their groups in `docs/lab10.md` so reviewers can repeat 
your test condition.

---

### Task 11: HTTPS, browser-facing protections, and file downloads

#### Enable HTTPS for development

Create a self-signed local certificate using a command such as:

```bash
openssl req -x509 -newkey rsa:4096 -keyout certs/key.pem \
  -out certs/cert.pem -days 365 -nodes -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
```

Run uvicorn with both generated flags and port 8443. Swagger becomes `https://localhost:8443/docs`.

Do **not** commit private keys. A certificate warning for a self-signed local cert is a useful 
cue to explain chain-of-trust and why HTTPS changes more than locking an icon. Do not deploy this 
setup as a production certificate story.

There is a feature called Secret scanning with Push protection. In your repository, go to:

Settings → Code security and analysis

Check that these are enabled:

- Secret scanning: alerts you when GitHub finds secrets in your repository.
- Push protection: blocks a commit when you try to push a recognized secret.

For public repositories, secret scanning and push protection are enabled by default on GitHub.com. 
But verify them manually because your repository may be different. Check what happens when you 
try to push a secret.


#### Harden the web surface

- Set an appropriate `Secure` flag on cookies and `Strict-Transport-Security` over HTTPS. 
- Replace CORS `*` plus credentials with explicit origins and least-necessary methods and headers.
- Add security headers with a tiny middleware: CSP, X-Content-Type-Options, Referrer-Policy, 
- clickjacking protection/frame controls, and a minimal Permissions-Policy. Assert expected headers in a test.
- Fix receipt delivery. Use `application/octet-stream` plus `Content-Disposition: attachment; filename=...`
  so untrusted HTML is downloaded instead of rendered. Add `X-Content-Type-Options: nosniff` and keep the 
  upload type/extension restrictions.

---

## Topic F — New ways of producing and protecting code

### Task 12: use AI as untrusted implementation input, with review evidence

The target is the unfinished per-group report endpoint in `app/routers/reporting.py` (currently a stub).

Ask an AI tool to propose a first implementation with an explicit security contract. A useful specification includes:

- itemized per-member balances and total expenses;
- reuse of the application’s current `Money` and sharing implementation, not float arithmetic;
- use of existing identity and membership helpers, with group membership required on every call;
- parameterized queries or the project’s chosen ORM/query pattern;
- intended result codes and audit fields;
- no query-based shell calls, dynamic execution, or new unverified dependencies;
- tests including zero-member groups, exact cent rounding, non-member denial, and the desired report data contract.

Save the prompt in `docs/ai-review.md` together with:

- the raw AI answer and a short explanation of selected portions;
- Bandit/Semgrep output or explicit findings from the diff;
- issues you caught by human review (if any), including guesses that looked credible but invented APIs, configuration, or dependency names;
- what you changed before merging, remember the human is stil responsible for whatever AI produces.
- any dependency proposal the AI made that you rejected because you could not verify it on the registry.

**Completion check:** the feature is genuinely useful, its security assumptions are explicit, and another student can
trace how an assistant’s first proposal was challenged and improved. “The AI produced working code” alone earns 
little credit.

---

### Task 13: find secrets, move them, and repair history and data at rest

This assignment has a deliberate trap in the middle. Do not stop after moving secrets into a `.env` file.

1. Run **Gitleaks** on a fresh clone of the starter and put the initial findings in `docs/lab13.md`. 
Use the official Gitleaks release from https://github.com/gitleaks/gitleaks/releases (a Go binary), 
**not** `pip install gitleaks`. The starter’s synthetic `RECEIPT_BACKUP_API_KEY` is deliberately formatted 
to trigger a finding. If a scan reports no leaks, investigate that instead of assuming it means the values 
are safe.
2. Move legitimate secrets to `.env` for local development and GitHub Actions Secrets for CI. 
`.env` stays ignored; `.env.example` may contain placeholders only. Generate a strong random 
 JWT secret rather than moving the previous `"secret"` to another filename.
3. Commit those changes and re-run Gitleaks. Old committed values should still appear accessible in history. 
4. Rotate affected credentials and note why they should be considered compromised from their first commit. 
For this course, distinguish known public teaching example keys from anything real you generated yourself and must rotate.
6. Install a Gitleaks pre-commit check and a CI scan. Keep them enabled after this task.
7. Encrypt one sensitive field at rest using a maintained primitive such as `cryptography.fernet`, with the key in the environment/secret manager rather than the database next to the ciphertext. Describe what the encryption protects and its limitation if an attacker steals both the key and data.
8. If reset tokens are part of your authentication flow, generate them with the `secrets` module and store only their hashes and expiry in the database. Do not log the raw token or put it in application analytics records.

**Completion check:** you can show initial findings, the continued historical finding, the actual rotation/prevention decisions, a green current-source scan, and encrypted-at-rest implementation with a properly separated key.

---

### Task 14: secure dependencies and the CI/CD supply chain

Produce one pipeline-hardening PR wherever possible.

1. Run `pip-audit`, record findings, and upgrade/triage the relevant direct and transitive dependencies.
2. Explain the reason for a necessary version exception if one remains.
2. Move direct dependencies to `requirements.in` and produce a hash-bearing immutable lockfile:

   ```bash
   pip-compile --generate-hashes requirements.in --output-file requirements.txt
   ```

   A `uv` lockfile with equivalent hash-based installation guarantees is acceptable. Use that lockfile for local, CI, and image installation so a build is not a different environment tomorrow.

3. In `.github/dependabot.yml`, monitor both Python/`pip` and GitHub Actions dependencies. GitHub’s Dependabot can update SHA-pinned actions; tag volatility is not an excuse to stay vulnerable.
   Run `pip-audit` as part of this step too. It can query your manifest or inspect the installed tree. Depending on the package age/OSV feed, findings are expected: decide which ones need upgrade versus an owned, documented exception. Put standalone tools in isolated tool environments (for example, `pipx` in CI) rather than forcing scanner/tool dependencies into the application’s runtime environment.
4. Replace all action tags (`@v4`, `@v5`, and so on) with full, verified commit SHAs. Keep a human-readable version comment.
5. Add `.github/CODEOWNERS` protecting `.github/workflows/`, and ensure workflow edits need the owner/reviewer your team named. 
The owner should be a real student/team account.
6. Generate an SBOM for the current locked dependency set, for example with `cyclonedx-bom`. Emit/store the SBOM as a CI artifact so you can respond to a new CVE by searching materials.
7. Add a workflow-security scan such as `zizmor`. Treat findings during review the same as application findings, including workflow template injection, dangerous triggers, and excessive token permissions.

**Completion check:** dependency installation is reproducible, CVEs have an ownership path, workflow changes need review, artifacts are immutable, and the pipeline evaluates its own configuration as well as project code.

---

## Topic G — Final assurance and delivery

### Task 15: fuzzing, structured testing, deployment, and a complete green pipeline

This is a consolidation task. Earlier checks should remain green, not disappear to make the final workflow easier to present.

#### Property-based and parser tests

Use `hypothesis` on money-splitting logic. Assert conservation of total cents and valid share properties for a broad generated domain. 
Keep and explain any minimal failing example Hypothesis finds before fixing the implementation. A fixed set of five pretty amounts is not a substitute for this test.

**Optionally** use `atheris` to fuzz the JSON/schema parser. Expected domain exceptions such as JSON decode failures or `ValidationError` are allowed. 
Capture and minimize any unexpected exception, keeping the seed as a named regression case.

#### Black-box security verification

Add an OWASP ZAP baseline job that starts GroupPay inside the runner and scans it as a client would. Pin third-party actions by SHA as you did for the rest of the workflow. 
The official action accepts this input shape (replace the placeholder with the release SHA your team verified):

```yaml
- uses: zaproxy/action-baseline@<40-character-commit-sha>
  with:
    target: 'http://localhost:8000'
    fail_action: false
    artifact_name: 'zap_scan'
```

Start the API first with `uvicorn app.main:app --host 0.0.0.0 --port 8000 &`. Review the resulting report for missing headers, unsafe HTML delivery, exposed configuration, and information leaks.

#### Container delivery

Write a small Dockerfile with a slim Python base image, dependencies installed from the hash-bearing lockfile, 
and a non-root runtime user. Carry only the application and necessary runtime content into the image, 
not virtualenvs or notebooks. Check that `uvicorn` runs and `/health` responds inside the container.

Scan the image with Trivy and put results in CI artifacts, again with a verified releases SHA:

```yaml
- uses: aquasecurity/trivy-action@<40-character-commit-sha>
  with:
    image-ref: 'grouppay:ci'
    format: 'json'
    output: 'trivy-results.json'
    severity: 'HIGH,CRITICAL'
```

The image must be named `grouppay:ci` via the preceding `docker build -t grouppay:ci .` step. This action also 
accepts `exit-code` if you later want a hard merge gate after triage. Decide what vulnerability classes block merging. 
Do not turn off severity checks only to force a green final build.

#### Final verification demo

A single CI run should show the accumulated relevant jobs green: ruff, pytest/security regression tests, Semgrep, 
Bandit, Gitleaks, pip-audit or SCA findings handled and owned, SBOM, header/transport tests, DAST, and container/security 
tooling relevant to your release stage.

---

## Topic H — Peers, feature design, and presentation

### OPTIONAL Task 16: security review of a colleague's source-code PR

This is the code-review half of the peer-security-review activity, intended for after students have learned the code-level vulnerability families.

A colleague opens a small feature/fix PR in GitHub. Review the **actual diff**, using inline comments where appropriate and one overall summary.

Cover at least the following if they apply:

- Input validation is present for new values and happens at the earliest meaningful layer.
- SQL and every other interpreter keep code and untrusted data separate.
- Python-specific issues (unsafe deserialization, traversal, shell commands) are addressed, with Bandit/Semgrep evidence.
- Domain rules are enforced in types or invariants instead of being hoped for.
- Errors do not leak internals, security failures deny, and credentials/secrets never reach logs.
- AuthN/state decisions are checked centrally, while authorization applies to every route/action, not only the visible page.
- Dependency and workflow edits do not increase risk or weaken an earlier security control.
- The PR includes tests for both valid use and the most relevant negative case, and CI remains green.

Terms of engagement: aim to find weaknesses other people would miss in ordinary use; do not grade by volume of “nit” comments. For each confirmed finding, explain the possible attack or harm, its concrete location, a proposed mitigation, and a reasonable verification method. The author must respond and either fix it or give a technically credible rationale for declining.

An instructor may permit the author to seed one or two flaws as a mini-CTF, but such flaws must be from material already covered and disclosed to the instructor for assessment, not a brand-new remote exploit added to a public repository.

**Deliverable:** the GitHub review URL, the author’s response and any subsequent correction, and a short checklist showing what you deliberately examined. Review the technical content, not just whether CI goes green.

---

### Task 17: design a feature that GroupPay does not yet have

Choose **one** meaningful new capability that is not already in the starter and is not just a tiny flag. Examples:

- Invite an existing user by email into a group (including duplicate-invitation and enumeration concerns).
- Group archive: no new financial changes while archived, with an owner-controlled reopen path.
- Export a group’s ledger as CSV with authorization, injection-safe cells, and bounded export size.
- A group spending limit or alert, with amounts represented by a `Money` type and an obvious financial invariant.

Create a **design-only PR first**, not a feature implementation. Its single new document lives at `docs/features/<feature-slug>.md` and includes:

1. The user problem and why it belongs in GroupPay (not a generic wish list).
2. Intended actors and explicit non-goals.
3. Proposed endpoints/actions, request and response types, and expected status codes.
4. **AuthN/authZ rules per action** — who may perform this operation on which resource, including the anonymous/non-member/member/owner/admin cases. Do not stop at “only authorized users”.
5. Data flows, storage changes, trust boundaries, and at least **three concrete threats or abuse cases**, with intended responses/mitigations.
6. Failure behavior, audit fields, state/invariant and validation decisions, and privacy implications.
7. Proposed tests and CI/security gates (including specified negative and abuse scenarios).
8. Open questions requiring a team decision.

One branch and one focused commit for this design is enough for the first stage. Example: `feature/group-archive-design`.

For teams, another student or review partner examines the PR using GitHub comments and asks at least one question about a security decision. 
If you work alone, ask your instructor to perform the review role. The **author must refine or explicitly defend the design in a follow-up commit**, as appropriate.

**Completion check:** the submitted PR is understandable, it expresses an implementable feature but does not pretend to have implemented it. 
Security is present in the API and data design, not added as a sentence at the end saying the feature will be “secured later”.

---

### Task 18: capstone — your attack and the control that now catches it

Think about a **five-minute demonstration** of what you have done/learned so far.

Choose the vulnerability your team actually fixed that best shows what you learned and consider these deliberate parts:

1. **Attack:** the exact harmless request, input, or sequence that would have caused harm. Mention how a user or system asset would have been affected. Do not show real credentials or attack someone else’s system.
2. **Repair:** the relevant code or configuration change, including why the initial behavior looked reasonable to a developer.
3. **Persistent control:** the regression test, response-property check, SAST rule, secret scan, DAST step, dependency check, or workflow protection that now detects or rejects the situation.

The presentation may include one indispensable design/trade-off,for example, opaque sessions versus JWT, 
rejecting versus permitting archives, centralized audit collection versus the risk of a central secret store, 
or what to do when protecting the log service competes with app availability.

You do not need to write anything here, but you **will be asked** about this task in the exam.
