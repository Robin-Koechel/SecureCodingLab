# Security Design Review: GroupPay

- **Reviewed:** `SECURITY.md`, `docs/threat-model.md` (branch `docs/threat-model`)
- **Date:** 2026-12-14
- **Author:** robin (owns all changes)
- **Reviewer:** second-student role, played by Claude (AI assistant) at the
  author's request
- **Follow-up due:** 2026-12-21

## Scope

This review covers the design only: assets, roles, boundaries, requirements and
threat responses. I looked at the code only to check claims made in the
documents.

## Questions

- **Q-1:** Does `POST /api/reports/import` write expenses into a group, or does
  it only return a summary? The answer decides how serious F-03 is.
- **Q-2:** Is it intended that any member can create an expense that makes
  every other member owe money? The answer is related to F-02.

## Findings

### F-01 Balances are global but shown per group (High)

```text
Finding:         users.balance_cents is one value per user (app/db.py), but settlements
                 happen "in group G" and /groups/{id}/balances shows each member's global
                 balance.
Why it matters:  Members of G see money Bob owes in other groups (breaks R-07), and a
                 settlement in G can cancel a debt from another group. Affects A-3 and A-4
                 at TB2.
Proposed change: Per-group ledger (balance per group and user, or derive it from that
                 group's expenses and settlements). Add a threat and a requirement for it.
Verification:    Bob is in G and H; create a debt in H; GET /groups/G/balances is unaffected.
Owner / date:    Author, 2026-12-21
```

### F-02 Any member can create arbitrary debts without a trace (High)

```text
Finding:         R-17 lets any member add an expense up to 100000.00 with any member as
                 payer. created_by is not stored and expenses get no audit record (T-34
                 only covers settle and refund).
Why it matters:  Mallory records "Mallory paid 100000" and everyone owes her; nobody can
                 prove who entered it. Affects A-3 (integrity, repudiation).
Proposed change: Store created_by from the token and write an audit event per expense. Then
                 decide explicitly: mitigate (e.g. the payer confirms) or accept (members
                 trust each other, and the audit trail lets them resolve disputes).
Verification:    Mallory adds an expense with payer=Alice; the audit record shows
                 actor=Mallory and payer=Alice.
Owner / date:    Author, 2026-12-21
```

### F-03 Report import may skip the business rules (Medium)

```text
Finding:         R-22 validates only the JSON shape of an import, not the rows inside it.
Why it matters:  If import writes expenses (Q-1), it bypasses R-14 (amount), R-16 (empty
                 group) and R-17 (payer must be a member), so removing pickle only moves
                 the hole. TB1 → TB2, A-3.
Proposed change: Imported rows go through the same Money type and membership checks as
                 POST /expenses, with a row limit. Or state that import writes nothing.
Verification:    Import rows with amount=-500 and a non-member payer → 422, nothing stored.
Owner / date:    Author, 2026-12-21
```

### F-04 The login throttle does not stop password spraying (Medium)

```text
Finding:         R-06 counts failures per (email, IP). One password tried against 10,000
                 emails from one IP never hits the limit.
Why it matters:  T-07 claims to mitigate credential stuffing, which is exactly this "many
                 accounts, few attempts each" pattern. Affects A-1 at TB1.
Proposed change: Add a per-IP counter across all emails (e.g. 20 failures / 15 min → 429),
                 or narrow T-07's claim and list spraying as an open risk.
Verification:    21 failed logins against 21 different emails from one IP → the 21st gets 429.
Owner / date:    Author, 2026-12-21
```

## Author response

| Item | Decision (accept / modify / reject + reason) | Commit |
|---|---|---|
| Q-1 | Import **writes** expenses into the target group. | — |
| Q-2 | Yes, intended. Group members are assumed to know and trust each other (see F-02). | — |
| F-01 | **Accept.** Global `balance_cents` is dropped; balances are derived per group from that group's expenses and settlements. New R-28, new T-40. A per-group balance table was rejected because it duplicates state that can drift. | pending |
| F-02 | **Accept with modification.** `created_by` plus an audit record per expense (R-17, T-34). The residual risk is **accepted** in writing (T-41) rather than adding payer confirmation. | pending |
| F-03 | **Accept.** Imported rows pass the same checks as `POST /expenses`, max 500 rows, all-or-nothing (R-22, new T-42). | pending |
| F-04 | **Accept.** Second counter per IP across all emails (20 failures / 15 min → 429). Counters are DB-backed so a restart doesn't reset them (R-06, T-07). | pending |

## Alternatives considered

| Finding | Alternative | Why not preferred |
|---|---|---|
| F-01 | Hide global balances from group views | Fixes the leak, but not the integrity problem |
| F-02 | Payer must confirm every expense | Strong, but needs a pending/confirmed state; an audit trail is cheaper |
| F-04 | Rate limiting in a reverse proxy | Fine once deployed, but cannot be tested in pytest today |

