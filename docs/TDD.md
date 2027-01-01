# Scope: Technical Design Document (TDD)

**Date:** 27 December 2026 (updated 31 December 2026)\
**Status:** Approved design baseline. Review [S01–S03](REVIEW-5ABC.md) and [S04–S08](REVIEW-5DEFGH.md).\
**Product:** Personal, self-hostable, MIT-licensed financial management application.  
**Related documents:** [PRD](PRD.md), [Domain Glossary](../GLOSSARY.md), [ADR-001: SQLite](adr/0001-retain-sqlite.md).

The technical decisions TD-01–TD-49 establish the implementation baseline. Scope targets private personal and small-group use, not public SaaS, app-store distribution, large-scale infrastructure, or a migration away from SQLite. Android is validated first; iOS compatibility is retained, with private installation and device testing evaluated at its build stage. All financial records are synthetic in tests. This document is a design, not evidence of an implemented or tested application.

## 1. System architecture (TD-01–08)

Scope is a modular monolith: one Flutter application, one Python FastAPI backend per self-hosted instance and one authoritative SQLite database on durable local filesystem storage. The mobile clients do not open the database. REST/JSON over HTTPS is the external interface. SQLAlchemy manages SQLite access; Alembic manages versioned SQLite schema changes, not migration to a different database technology.

```mermaid
flowchart TD
    F["Flutter Android / iOS"] -->|"HTTPS REST /api/v1"| API["FastAPI routes and request schemas"]
    API --> AUTH["Authentication and authorization"]
    AUTH --> S["Application and domain services"]
    S --> R["Repository / SQLAlchemy"]
    R --> DB[("SQLite: source of truth")]
    S --> N["In-app notifications and reminder scheduler"]
    A["Optional Agents, implemented last"] -->|"same scoped application operations"| AUTH
    A -->|"minimal authorized context"| P["User-selected AI provider"]
    DB --> B["Encrypted daily SQLite backup"]
```

**Layer responsibility**

| Layer | Responsibility | Must not do |
|---|---|---|
| Flutter View / ViewModel | Present state, capture input, preview splits, manage loading and errors | Authoritative financial calculation or permission enforcement |
| Flutter repositories / API services | Typed API calls, token transport, cached view state, retry and refresh | Direct SQLite access or authoritative offline writes |
| FastAPI route layer | Request parsing, identity, response mapping, API versions | Duplicate domain formulas across routes |
| Service layer | Permission checks, domain validation, financial rules, atomic operation boundaries | Accept arbitrary model-generated SQL |
| Repository layer | Scoped queries, transactions, persistence, schema evolution | Bypass domain authorization |
| SQLite | Durable records, integrity constraints, transactions, audit/history relations | Store editable independent balance totals |

Use lightweight Flutter MVVM with feature-level components; the ViewModel exposes explicit idle/loading/saving/success/error states. Cache displayed results in memory for V1; on app foreground, workspace switch, page refresh, or successful mutation, re-fetch relevant views. No WebSocket, real-time service or offline write queue is required. Preserve an uncertain in-flight operation's idempotency key and request locally across retry; use protected temporary storage only if needed to survive an app restart, never treat it as a committed transaction.

### 1.1 Repository layout (TD-01, TD-02, TD-03)

```text
scope-financial-app/
├── .github/workflows/        # CI, once implementation exists
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/
│   │   ├── auth/
│   │   ├── domain/           # financial rules, exact arithmetic
│   │   ├── services/         # use cases and permission boundaries
│   │   ├── repositories/    # data access
│   │   ├── db/              # SQLAlchemy models, connection setup
│   │   ├── notifications/
│   │   └── agents/          # implemented last
│   ├── alembic/
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── property/
├── frontend/
│   ├── lib/
│   │   ├── core/            # API, secure storage, routing
│   │   ├── features/        # home, transactions, planning, reports, settings, agents
│   │   └── shared/
│   ├── test/
│   └── integration_test/
├── docs/
│   ├── PRD.md
│   ├── TDD.md
│   └── adr/
├── GLOSSARY.md
├── README.md
└── LICENSE
```

Exact package versions and file naming are implementation choices; lock compatible dependencies, configure minimal privileges, and do not commit credentials, real databases or user data. Keep all feature logic within a single backend process rather than adding Redis, queues, microservices or a separate database server.

## 2. Database and entity relationships (TD-04, TD-09–24, TD-42)

### 2.1 Database conventions

- SQLite INTEGER primary keys are stable record identifiers; they are not secrets or proof of authorization. References to members use membership IDs scoped to the corresponding workspace, rather than bare user IDs.
- Enable and verify FOREIGN KEY enforcement on every connection. Add NOT NULL, CHECK, UNIQUE and foreign key constraints. Use composite workspace/member and workspace/transaction references where necessary to prevent inconsistent cross-workspace records; a globally valid ID alone is insufficient.
- Money is represented internally as signed INTEGER minor units at scale 100; e.g. Rp50,000.50 is 5,000,050. Validate the input as an exact decimal string, disallow more than two fractional digits and overflow, and never pass money through binary floating point. Store positive transaction magnitude and typed, signed financial deltas. Zero is permitted for manually entered opening balances and other explicitly supported zero-valued records; ordinary movement magnitudes must be positive.
- One workspace has one base currency; changing its base currency after financial records exist is forbidden. Transfers require identical base currencies.
- Store activity timestamps in UTC; business transaction dates are explicit local calendar dates under the workspace timezone. Report by these dates. Backdating is allowed; reject future dates for actual movements. Preserve historical business dates across timezone/filter changes.
- Use versioned Alembic schema migrations, including SQLite batch migrations when needed; backup and test migrations on synthetic data.
- Do not delete referenced financial records using cascading deletion. Archive categories, cancel transactions with audit records, preserve retired memberships, and anonymize deleted account identity as required by the PRD.
- SQLAlchemy sessions are scoped to operations. Use local durable storage, WAL with compatible filesystem, busy timeout and short transactions; perform balance-sensitive validation after acquiring the write transaction (e.g. BEGIN IMMEDIATE). On contention, retry safely with a bounded policy or return a retryable conflict; never assume a stale read is current.

### 2.2 Identity and authorization ERD

```mermaid
erDiagram
    USERS ||--o{ MEMBERSHIPS : belongs_to
    WORKSPACES ||--o{ MEMBERSHIPS : contains
    MEMBERSHIPS ||--o{ MEMBERSHIP_PERMISSIONS : grants
    USERS ||--o{ SESSIONS : authenticates
    USERS ||--o{ RECOVERY_CODES : owns
    WORKSPACES ||--o{ WORKSPACE_INVITATIONS : invites
    USERS ||--o{ REGISTRATION_INVITATIONS : issues
    WORKSPACES ||--o{ CATEGORIES : classifies
    WORKSPACES ||--o{ TRANSACTIONS : records
    MEMBERSHIPS ||--o{ TRANSACTIONS : creates
    TRANSACTIONS ||--o{ TRANSACTION_ALLOCATIONS : splits
    MEMBERSHIPS ||--o{ TRANSACTION_ALLOCATIONS : attributed_to
    TRANSACTIONS ||--o{ TRANSACTION_REVISIONS : has
    TRANSACTIONS ||--o{ TRANSACTION_DISPUTES : disputed
    MEMBERSHIPS ||--o{ TRANSACTION_DISPUTES : raises
```

### 2.3 Financial planning, transfers and debts ERD

```mermaid
erDiagram
    WORKSPACES ||--o{ SAVING_GOALS : contains
    SAVING_GOALS ||--o{ GOAL_CONTRIBUTIONS : tracks
    MEMBERSHIPS ||--o{ GOAL_CONTRIBUTIONS : contributes
    WORKSPACES ||--o{ BUDGETS : defines
    CATEGORIES ||--o{ BUDGETS : limits
    MEMBERSHIPS |o--o{ BUDGETS : member_scope
    TRANSACTIONS ||--o{ DEBTS : originates
    DEBTS ||--o{ DEBT_PAYMENTS : receives
    DEBTS ||--o{ DEBT_ADJUSTMENTS : adjusts
    DEBTS ||--o{ DEBT_REMINDERS : schedules
    MEMBERSHIPS ||--o{ DEBTS : creditor
    MEMBERSHIPS ||--o{ DEBTS : debtor
    WORKSPACES ||--o{ RECONCILIATIONS : compares
    RECONCILIATIONS |o--o| TRANSACTIONS : correction
    TRANSACTIONS ||--o{ TRANSACTIONS : relates_to
    TRANSFERS |o--|| TRANSACTIONS : source_leg
    TRANSFERS |o--|| TRANSACTIONS : destination_leg
    USERS ||--o{ NOTIFICATIONS : receives
    WORKSPACES ||--o{ AUDIT_EVENTS : records
```

Relationships are split across diagrams for legibility; field-level constraints below are authoritative. Multiple transactions may link to one original through refunds/corrections. A transfer links exactly two distinct principal legs, and may link a separate fee transaction.

### 2.4 Proposed physical schema

All IDs INTEGER PK unless specified; FK references are restricted to their workspace. Timestamps are UTC; dates are ISO 8601 calendar dates; fields marked optional are nullable. Transaction rows and all child rows are written atomically. SQL type/DDL and secondary indexes will be generated and verified as implementation artifacts; use the following entity-level contract.

| Table | Principal fields | Constraints and indexes |
|---|---|---|
| users | id, normalized_email, display_name, username, normalized_username, bio?, avatar_ref?, password_hash, is_instance_admin, status, created_at, deleted_at? | unique normalized_email and case-insensitive normalized_username per instance for active accounts; private deletion/anonymization keeps references |
| sessions | id, user_id FK, token_digest, expires_at, revoked_at?, created_at, last_seen_at | unique token_digest; index user/status; no plaintext bearer token |
| recovery_codes | id, user_id FK, code_digest, created_at, used_at?, revoked_at? | high entropy, single-use; no plaintext code |
| registration_invitations | id, creator_user_id FK, token_digest, expires_at, redeemed_at?, revoked_at? | separate high-entropy admin-authorized registration token; single use |
| workspaces | id, name, kind (private/shared), base_currency, timezone, created_at, status, closed_at?, closed_by_membership_id? | exact one real account/cash container; single base currency; status active/closed; closed records retained and excluded from normal workspace access |
| memberships | id, workspace_id FK, user_id FK, role, status, joined_at, closed_at? | unique workspace/user; one active Owner; private workspace only its owner; status active/left/revoked; preserve IDs and history |
| membership_permissions | membership_id FK, permission_code | composite PK; predefined functional allowlist; only Owner grants; viewer read-only |
| workspace_invitations | id, workspace_id FK, issuer_membership_id FK, code_digest, role, expires_at, redeemed_at?, revoked_at? | six digits, scoped, single use, 10-minute expiry; rate limits; do not store plaintext |
| categories | id, workspace_id FK, name, direction, archived_at? | unique active name by workspace/direction; archived categories remain historical |
| transactions | id, workspace_id FK, creator_membership_id FK, kind, funding_source, amount_minor, currency, business_date, category_id?, description?, related_transaction_id?, status, version, created_at, updated_at | active/cancelled; version increments; index workspace/date/id, kind, related transaction; category mandatory for expense/income as applicable; references same workspace except transfer link |
| transaction_allocations | id, workspace_id FK, transaction_id FK, membership_id FK, share_minor, ownership_delta_minor, expense_delta_minor, income_delta_minor | unique transaction/member; share nonnegative; signed deltas derived by service, not accepted from untrusted client; allocations and transaction checked together |
| transaction_revisions | id, transaction_id FK, editor_membership_id FK, version, before_snapshot, after_snapshot, reason?, created_at | append-only history with allocation snapshots; unique transaction/version; no raw credentials |
| transaction_disputes | id, workspace_id FK, transaction_id FK, raised_by_membership_id FK, reason, status, resolved_at?, resolution_transaction_id? | dispute does not itself change balances |
| transfers | id, initiator_user_id FK, source_transaction_id FK, destination_transaction_id FK, currency, principal_minor, fee_transaction_id?, created_at | distinct active workspaces at posting, unique linked legs with equal positive principal in one currency, separate fee, atomic write |
| reconciliations | id, workspace_id FK, observed_minor, recorded_minor, difference_minor, actor_membership_id FK, observed_date, correction_transaction_id? | no balance override; explicit attribution before correction; audit association |
| saving_goals | id, workspace_id FK, owner_membership_id?, scope, title, target_minor, target_date?, icon_key?, color_key?, status, created_at | positive target; scope personal/shared; owner required for personal goal; optional date assignment uses workspace-local today or later; allowlisted display metadata; archived/cancelled retains history |
| goal_contributions | id, goal_id FK, workspace_id FK, membership_id FK, delta_minor, actor_membership_id FK, created_at, reason | signed allocation/release records, cumulative per-member allocation nonnegative; cancel generates compensating releases, not deletes |
| budgets | id, workspace_id FK, category_id FK, scope, membership_id?, year, month, title, limit_minor, icon_key?, color_key?, status | unique workspace/category/month/scope/member (use conditional unique indexes for NULL workspace scope); month 1–12; limit >=0; title independent of category; allowlisted display metadata; no automatic carryover |
| debts | id, workspace_id FK, origin_transaction_id FK, creditor_membership_id FK, debtor_membership_id FK, original_minor, reversed_from_debt_id?, created_at | creditor != debtor; original positive; unique original active obligation per expense/creditor/debtor; reversed debt linked explicitly |
| debt_payments | id, debt_id FK, submitted_by_membership_id FK, amount_minor, status, payment_date, decided_by_membership_id?, decided_at?, rejection_reason? | amount >0; pending/confirmed/rejected; only creditor confirms/rejects; confirmed history immutable |
| debt_adjustments | id, debt_id FK, related_transaction_id FK, delta_minor, reason, created_at | auditable signed changes to obligation caused by corrections/refunds; never change confirmed repayments |
| debt_reminders | id, debt_id FK, sender_membership_id FK, due_at, status, schedule? | persisted schedule; pending/sent/cancelled; deduplicate attempts |
| notifications | id, recipient_user_id FK, workspace_id?, type, related_id?, created_at, read_at?, dedup_key | unique dedup key where applicable; visibility checked on fetch; generic push payload |
| audit_events | id, workspace_id?, actor_user_id FK, actor_membership_id?, event_type, entity_type, entity_id?, source, metadata, created_at | append-only; source manual/agent/system; redact secrets, private amounts outside authorized scopes |
| idempotency_records | id, actor_user_id FK, operation_scope, key, request_digest, resource_id?, response_status, response_payload, created_at | unique actor/scope/key; store committed result atomically with mutation; protect response data |

### 2.5 Derived financial values and cardinalities

A membership joins one user to one workspace; a user may have multiple memberships and a shared workspace has multiple members. A transaction has one creator and one workspace, and one or more member allocations when applicable. A workspace has one opening-balance record (plus linked corrections). A goal can have many contribution/release records, a debt many payments/adjustments, and a category many budgets or transactions. A member's balance and goal contribution are calculated, never independently set.

The transaction kind determines canonical financial effects:

| Kind | Workspace cash delta | Member ownership delta | Expense attribution | Income attribution |
|---|---:|---:|---:|---:|
| opening_balance | initial cash baseline | opening shares | 0 | 0 |
| income | +amount | positive allocations | 0 | positive allocations |
| shared_cash_expense | −amount | negative allocations | positive shares | 0 |
| privately_funded_shared_expense | 0 | 0 | positive shares | 0 |
| cash_refund | +amount | positive recipient shares | negative shares | 0 |
| private_refund | 0 | 0 | negative shares | 0 |
| inter_workspace_transfer_out/in | −principal / +principal | matching movement per leg | 0 | 0 |
| reconciliation_correction | signed observed difference | explicitly attributed | classified separately | classified separately |
| ownership_only_correction | 0 | balanced signed changes | 0 unless separate expense adjustment | 0 |
| linked_expense_correction | actual cash delta, if any | matching ownership delta | signed net correction | 0 |
| transfer_fee (expense) | −fee when paid from workspace | negative fee attribution | positive fee | 0 |

Private debt payment and adjustment records are not cash movements in the shared workspace. Derived allocation deltas are recalculated and validated within the atomic financial operation. Opening balance is included exactly once. For each transaction, sum of ownership deltas equals its workspace cash delta (opening included as baseline), and sum of attributable expense shares equals its net recorded expense. Corrections must not create unexplained money. No cross-currency sum is valid without a stated basis; V1 reports separately by workspace.

## 3. Financial algorithms (TD-05, TD-06, TD-11, TD-16–24, TD-33–38)

### 3.1 Exact split algorithm

Use integer minor units. For an equal or weighted split, let amount A be an integer magnitude, positive weights w_i and W = sum(w_i). For every member compute floor(A*w_i/W) and exact remainder (A*w_i) mod W. The remaining units are A minus sum of floor shares. Sort by descending remainder and ascending stable membership ID for ties, then assign one unit to the first remaining members. Validate that each share is nonnegative and the result sums exactly to A. Use integer or exact decimal arithmetic for percentages; require exact 100% total, or exact amount total for user-entered fixed shares. Server generates authoritative shares and returns them for review.

```text
A = 10000000 minor units (= Rp100,000.00)
equal split for membership IDs 11, 22, 33
floors: 3333333, 3333333, 3333333
remainder units: 1
result: 3333334, 3333333, 3333333
```

### 3.2 Centralized financial engine

Expose pure functions for split calculation, cash deltas, ownership changes, expense attribution, budgets, goal availability, transfers, refunds and debt settlement. Use one version of these rules in all Home, Reports, Goals, Budget and Agents reads/actions, including drill-down. Combine exact SQL aggregates and domain functions as necessary. No independent frontend financial formulas authoritatively change balances.

For workspace w and financial cutoff, cash = opening + net valid cash movement. Member balance = opening share + net valid ownership deltas. Sum of balances across all members, including revoked members with unsettled balances, equals cash. Negative member balance is allowed and does not create debt. Unallocated member balance = member balance minus net goal contributions; workspace unallocated = cash minus total contributions. Goal progress = contributions / positive target; do not divide by zero. Reject new allocations above available unallocated ownership; allow actual expenses that produce shortfalls, with warning. Cancellation of a group goal releases each member's allocation individually in one transaction.

### 3.3 Shared expense, debt and refund

For a privately funded shared expense, record positive expense shares for the group, zero cash/ownership in the shared workspace, and one debt per non-payer member owed to the payer. The payer's own share does not create a debt. Outstanding debt = adjusted principal minus confirmed repayments, never reduced by pending or rejected submissions. Prevent already-confirmed plus pending payment claims from exceeding the current obligation; confirm only by creditor, reject with reason, check outstanding value again atomically. Preserve confirmed payments; a rejected submission may be replaced by a new payment record.

When a refund is received, record the actual refund date, link it to the original, and validate cumulative active refunds do not exceed the original expense. Default allocation follows original proportions, with rounding reconciled, and permit an explicit valid allocation to actual entitled members. The refund reduces expense attribution in its own reporting period. A cash refund changes the account's cash and ownership; a private refund does not. A privately funded refund reduces the original debt obligations via linked adjustments. If confirmed payments exceed the revised obligation, preserve the confirmed payment and create a linked reverse debt for the excess. Review pending claims before confirmation if an adjustment changes the amount due.

Example: A pays Rp200,000 privately for A and B (equal split); B repays Rp100,000, then A receives Rp50,000 refund. Shared cash is unchanged. Net expense is Rp150,000, Rp75,000 each; A owes B Rp25,000 in a linked reverse obligation if not already returned.

### 3.4 Same-currency inter-workspace transfers (TD-24, TD-47)

Record only a completed movement. Resolve both workspaces server-side. At confirmation, recheck active membership and write permissions in both, distinct workspace IDs, matching base currencies, a positive exact principal, valid dates and authorized member allocations on each side. Reject any mismatch before posting. Apply the same checks to Agents. Exclude standalone deposits, voluntary member balance reassignment and currency conversion from write operations. Keep authorized corrections traceable to their original records.

Write both legs, any fee, the transfer link, audit events and idempotency result in one database transaction. Debit and credit equal principal. Validate ownership deltas against each leg separately. A fee paid from workspace cash is a separate expense attributed to its payer. Roll back all effects on failure. For an uncertain result, retry with the same idempotency key and unchanged payload. Never duplicate a leg or fee. Filter each read and export by current permissions. Hide inaccessible workspace IDs, names, private notes, account details and balances. Preserve historical records and authorized legs after closure or revocation.

In the Figma example, Personal records −Rp300,000 in principal and a separate −Rp2,500 fee. Total source outflow is Rp302,500. Together records +Rp300,000. Joshua is the attributed member on both sides. Combined cash falls by Rp2,500. Principal contributes zero to income and spending. Each workspace reports in its own currency.

### 3.5 Reconciliation, refunds and periods

Begin with observed account cash and computed recorded cash; difference = observed minus recorded. A proposed correction requires explicit member allocation and an auditable reason. Never auto-distribute a discrepancy or directly overwrite cash or ownership. An opening balance is established once; subsequent adjustments are corrections. Expense reports are based on business date, including backdated entries when allowed and refunds on actual refund dates. Net category expense is original attributable expense plus signed refunds/corrections in period; usage = net expense / positive budget limit, remaining = limit − net expense; zero/unset limits have no percentage division. Workspace and member budgets are separate, and unused limits do not roll over automatically.

### 3.6 Atomic writes and stale-state control

```mermaid
sequenceDiagram
    participant F as Flutter
    participant A as FastAPI
    participant S as Financial service
    participant D as SQLite
    F->>A: POST transaction (Idempotency-Key)
    A->>S: Authenticate and authorize scoped request
    S->>D: Begin write transaction
    S->>D: Check request key, latest data, membership
    S->>S: Validate amount, split, debt and constraints
    S->>D: Persist transaction, allocations, debts, audit, idempotency
    alt all succeeded
        D-->>S: Commit
        S-->>A: Stored response
        A-->>F: 201 Created
    else validation or database failure
        D-->>S: Rollback
        A-->>F: Structured error
    end
```

A write transaction reserves write access before any balance-sensitive read. All affected records, associated audit changes and successful idempotency record commit together. SQL rollback cancels every partial change. No external API or network requests inside the SQLite write transaction. Update rows using expected version; reject stale versions and return current state only when authorized. On a timeout, the client does not assume failure; retry the original request/key or fetch the confirmed result.

## 4. REST API contract (TD-07, TD-25–31)

Use versioned /api/v1 endpoints, HTTPS, JSON, authenticated opaque bearer sessions, server-validated types, and explicit resource scoping. FastAPI/Pydantic schemas validate requests and publish OpenAPI. API money fields are decimal strings with two decimal places at most (e.g. "100000.50"); convert exactly to minor units. Return canonical money amounts as strings and include currency. The client never sends trusted signed derived balance effects.

For the S09 implementation, see [response contracts](../backend/app/responses.py) and [verification steps](REVIEW-5I.md). The generated `/openapi.json` describes the running version. CI checks success coverage per method and path as well as the error responses exercised by the suite.

### 4.1 Endpoint surface

Paths below are relative to /api/v1. Route names constitute the baseline logical contract; implementation details may use equivalently scoped routes if OpenAPI and callers stay consistent. All reads and writes are subject to server authorization.

| Resource | Method and path | Purpose |
|---|---|---|
| Registration | POST /admin/registration-invitations | Instance admin creates account invite |
| Authentication | POST /auth/register, POST /auth/login | Redeem account invite and authenticate |
| Recovery | POST /auth/recover, POST /auth/recovery-code/rotate | Reset password with single-use recovery code or rotate while authenticated |
| Session | POST /auth/logout, GET /auth/sessions, POST /auth/sessions/{id}/revoke | Logout and revoke individual device sessions |
| User | GET /me, PATCH /me, POST /me/delete | Profile and controlled deletion/anonymization |
| Workspace | GET/POST /workspaces, GET/PATCH /workspaces/{w} | List/create/read/settings; initialize balances atomically; exclude closed workspaces from normal access |
| Workspace closure | POST /workspaces/{w}/close | Owner-only confirmed soft deletion; atomically check settled balances/debts/claims/allocations, revoke invitations, mark closed and append audit event; retain all records |
| Membership | GET /workspaces/{w}/memberships, PATCH /workspaces/{w}/memberships/{m}/permissions | List active/historical members as authorized; Owner configures exact grants |
| Membership lifecycle | POST /workspaces/{w}/memberships/{m}/leave, /revoke, /transfer-owner | Normal settlement, emergency revoke, or Owner transfer |
| Workspace invite | POST /workspaces/{w}/invitations, POST /workspace-invitations/redeem, POST /workspaces/{w}/invitations/{id}/revoke | Six-digit scoped invitation |
| Category | GET/POST /workspaces/{w}/categories, PATCH /workspaces/{w}/categories/{id}, POST .../{id}/archive | List, create, edit safe fields and archive |
| Transaction | GET/POST /workspaces/{w}/transactions, GET/PATCH /workspaces/{w}/transactions/{t}, POST .../{t}/cancel | List, create, detail, creator-only edit or auditable cancellation; not hard delete |
| Allocation preview | POST /workspaces/{w}/transactions/preview | Validate proposed split; no write |
| Corrections/refunds | POST /workspaces/{w}/transactions/{t}/corrections, POST .../{t}/refunds | Linked, authorized audited adjustments |
| Dispute | POST /workspaces/{w}/transactions/{t}/disputes, PATCH .../disputes/{id} | Objection state/resolution; no implicit balance movement |
| Inter-workspace transfer | POST /transfers, GET /workspaces/{w}/transfers | Two distinct authorized workspaces, one currency, equal principal and optional separate fee. Apply §3.4 and redact inaccessible details. |
| Balance | GET /workspaces/{w}/balances | Workspace, member and available/unallocated totals |
| Reconciliation | POST /workspaces/{w}/reconciliations, POST .../{id}/correct | Observe difference and explicitly attribute valid correction |
| Saving goals | GET/POST /workspaces/{w}/goals, GET/PATCH .../goals/{g}, POST .../{g}/contributions, /release, /cancel | Goal details, member allocations and release history |
| Budgets | GET/POST /workspaces/{w}/budgets, PATCH .../budgets/{b}, POST .../{b}/archive | Workspace or member monthly budgets, computed usage |
| Debts | GET /workspaces/{w}/debts, GET .../debts/{d}, POST .../{d}/payments | List obligations and submit private repayment claim |
| Payment decision | POST /workspaces/{w}/debts/{d}/payments/{p}/confirm, /reject | Creditor-only state transitions; auditable |
| Reminders | POST /workspaces/{w}/debts/{d}/reminders, GET .../reminders, POST .../{r}/cancel | Schedule/send/cancel authorized reminders |
| Notifications | GET /notifications, POST /notifications/{id}/read | Authorized notification inbox |
| Reports | GET /workspaces/{w}/reports/monthly, /annual, /breakdown | Same financial engine and filters as Home |
| Export | GET /workspaces/{w}/exports?format=csv/json | Authorized export with permission and sensitive-field filtering |
| Agents (last) | POST /workspaces/{w}/agents/query, /agents/proposals/{id}/confirm | Minimal relevant scoped reads and separately confirmed data changes |

### 4.2 Transaction example (illustrative)

```json
{
  "kind": "shared_cash_expense",
  "amount": "100000.00",
  "currency": "IDR",
  "business_date": "2026-12-27",
  "category_id": 10,
  "split": {"method": "equal", "membership_ids": [11, 22, 33]},
  "description": "Synthetic meal"
}
```

Authorization and Idempotency-Key headers are supplied by Flutter. Response after a successful commit (example):

```json
{
  "id": 1001,
  "version": 1,
  "status": "active",
  "amount": "100000.00",
  "currency": "IDR",
  "allocations": [
    {"membership_id": 11, "amount": "33333.34"},
    {"membership_id": 22, "amount": "33333.33"},
    {"membership_id": 33, "amount": "33333.33"}
  ]
}
```

The request body does not set creator identity; the backend obtains it from authenticated membership. Edit requests include expected version; the backend verifies the transaction's creator, current permissions, version and repayment constraints.

### 4.3 Idempotency and UI state

Generate a unique key once per intended mutation (e.g. random UUID, not reused for another action), disable duplicate Save presses while saving, and keep the same key for uncertain network results and identical retry. Scope it to actor and operation. Store canonical request digest and final response/resource reference in the same committed transaction as the business change. Same key + same request returns committed result after authorization; same key + different payload returns conflict. If rollback occurs before commit, the same key can be safely retried. If a mutation is confirmed, a new intended action receives a new key. Do not discard the key merely due to timeout; unknown outcome is not proven failure.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Saving: new intent / key
    Saving --> Success: confirmed commit
    Saving --> Unknown: timeout / dropped response
    Saving --> Error: confirmed rejection
    Unknown --> Saving: retry same key and payload
    Unknown --> Success: verified committed result
    Error --> Idle: revise after definite failure
    Success --> Idle: new transaction / new key
```

Pagination: default 50 records for history, stable descending (business_date, id) order and cursor/continuation where appropriate; allow bounded page sizes; filter by workspace, range, category and member. Frontend re-fetches views after mutations and refresh triggers.

### 4.4 Error response

Use stable structured error codes, field messages when relevant, and request ID. No sensitive stack traces, personal data or secrets in client errors/logs. HTTP examples: 400 malformed operation, 401 missing/expired authentication, 403 insufficient authority when safe to disclose, 404 absent or inaccessible resource to avoid enumeration, 409 stale version/key conflict/state conflict, 422 invalid amount/split/field, 429 throttled invitation or login, and retryable 503 database busy/service unavailable as appropriate. Do not return 2xx until persistence and required business state have committed.

### 4.5 Approved UI contract (Phase 3C)

- Map the Activity tab and page title (Aktivitas in Bahasa Indonesia) to the existing `transactions` feature. Use one route identity across locales. Keep domain terms and API paths unchanged.
- Bind editable field outlines to `Scope/UI/Border Strong` at rest and `Scope/UI/Focus` on focus. Follow the [design system](DESIGN-SYSTEM.md) for theme values. Drive native focus from the field focus state, including keyboard and assistive navigation. Do not replace validation messages or intercept input gestures.
- Implement with responsive shared Flutter components, not fixed frame sizes; preserve safe areas, scrolling, back, keypad and input/error states on Android/iOS, English/Indonesian and light/dark. UI layout, animation and example values never override domain rules.
- Authenticated user APIs support the approved profile (display name, username, bio, photo) plus account/privacy controls. Case-insensitive username uniqueness and account deletion behavior follow the Phase 4B contracts. Media storage, delivery and limits remain implementation details; profile data never grants access.
- Budget title, category, scope, month/year, limit and optional icon/color remain distinct. Goal has name, target, optional proposed target_date, ownership and optional presentation icon/color. Validate appearance identifiers without altering calculations or unique budget identity. Confirm the appearance-key catalogue; creation with no allocation does not debit cash.
- Workspace, budget scope and report period are explicit authorized inputs. Derive period choices from recorded dates, not example dates. Home, Planning, Reports and export reconcile. View and export permissions remain separate.
- Group directed debt totals by counterparty while retaining origin IDs. Do not net opposing obligations; only confirmed payments reduce debt. Rejection and retry retain history.
- Saving, confirmed success, definite rejection and uncertain outcome are distinct states; uncertain response preserves original key/payload. Motion must not imply a commit before confirmation.
- Privacy preview mode is generic reminder or app name only. No sensitive financial details in either lock-screen payload.
- Agents Chat and Works history follows the privacy and deletion rules in the Phase 4B contracts. Agents is implemented last.

See [Phase 3C alignment](UI-ALIGNMENT.md) for required decisions and coverage. A conflicting prototype screen does not authorize destructive or less secure behavior.

## 5. Security, permissions and account lifecycle (TD-22, TD-25–28, TD-32, TD-41–42)

- Before account deletion, check for another active instance administrator if the current user is an administrator. Reject deletion of the last administrator or any active Owner of an open shared workspace. Perform the checks and deletion in one serialized write transaction.
- On confirmed Owner transfer, promote an active member in the same shared workspace. Retain the old Owner as an active Viewer with no grants, invalidate pending invitations and preserve both membership keys and all financial records. The former Owner can leave through the normal settlement checks.
- On rejoining with a valid invitation, reactivate the original membership for that user and workspace. Clear all previous grants and apply only the invited role. Preserve historical balances and never issue an additional opening share. Audit rejoining separately from initial membership.
- Separate instance administration from workspace ownership. Only instance administrator may authorize registration via distinct high-entropy one-time registration token. Workspace invitation code is exactly six numeric digits, scoped to intended workspace, single use, revocable, with 10-minute validity and rate limits on guesses. Protect low-entropy codes against disclosure using a server-held key/digest; never log them. First-instance admin bootstrap mechanism is an implementation detail and must not enable open registration. No email verification or email-based recovery is required.
- Use Argon2id password hashing with library-generated salts and tested parameters. Do not store plaintext passwords. Apply login throttling and generic, non-enumerating error messages. Use cryptographically random opaque session tokens, hashed server-side, OS-protected device storage, expiration, and per-device revocation; after password recovery revoke prior sessions.
- Generate a high-entropy single-use recovery code shown once to its account holder and stored only as a secure digest. Redeem atomically with password update, invalidate consumed/old recovery code and all sessions, and issue a new code once. Protect attempts by rate limiting. If user loses both password and recovery code, any additional recovery process must be separately designed and authorized; never silently weaken identity checks.
- Every API call checks authenticated user, active workspace status, active workspace membership and required permission. The confirmed workspace closure operation requires an active Workspace Owner, a zero workspace cash balance and zero ownership balance for every member including retained former members, no unpaid debt or unresolved repayment claim, and no active goal allocation. Recheck atomically, mark closed, revoke outstanding invitations, and record the event without physical row deletion. Closed workspaces are omitted from active lists and denied by normal read/write, export and AI routes, even for former Owners. Preserve all workspace history and authorized linked records in other workspaces; normal access to closed records is not a V1 feature. No restore workflow is authorized by this decision. Use a fixed allowlist of granular Editor permissions; Owner grants and revokes them. Viewer can read authorized data and act on personal debts only. Verify the authenticated membership is the debtor for claims or the creditor for decisions and reminder management, including after Owner succession. These actions confer no additional workspace permissions. Owner administers workspace roles and owner transfer. Instance admin does not automatically receive access to another user's private workspace through normal API. The operator of a self-hosted server necessarily controls its infrastructure and backups; do not claim protection against a malicious infrastructure owner.
- Creator-only transaction changes/cancellation, authorization on both transfer legs, and settled-debt correction requirements are non-overridable invariants for all roles, including Owner and Agents. A normal membership departure requires settled balances and debts; emergency access revocation denies access immediately but preserves all financial references. Workspace goals visible to authorized members include personal goals in that shared workspace. Private workspaces remain owner-only.
- Use a permission matrix with named capabilities for transaction create/edit-own, goals, budgets, category management, reconciliation, reporting/export and other explicitly enabled functions. Owner retains permission administration and transfer of the Owner role; debt confirmations are creditor-only. Validate affected members and resource workspace, not only the actor's role. No privilege escalation via arbitrary client fields, IDs, owner role or AI.
- Server and client never expose API keys, recovery codes, session tokens or real financial data in public fixtures, error messages, notifications or logs. Audit sensitive operations with actor, action, entity, timestamp and manual/agent/system origin; keep necessary financial revisions but avoid credentials and unrelated private records.
- Use HTTPS for all deployed API calls. Test cross-workspace access, direct API requests, deleted/revoked identities and private transfer references. Account deletion removes private data and anonymizes necessary shared historical identity where possible without destroying balances or financial audit integrity. No data migration from old spreadsheets is included.

## 6. Reminder, backup and operation (TD-42–44)

See [the operator guide](REVIEW-5I.md) for key handling, storage assumptions, the UTC schedule and isolated restore tests. Migration 0010 protects `audit_events` against updates and deletes. The `audit_trail` view resolves entity type and actor membership using retained membership IDs.

Single SQLite authority is persistent, on the same host as the backend; keep database services private. Deploy configuration and provider are deferred, prioritizing free or inexpensive hosting that supports durable storage, HTTPS and backups. Backups are never public build artifacts.

- Use SQLite Online Backup API for a consistent database snapshot while running, not a naive copy of the active main file while WAL may be present.
- Run a daily backend-managed backup task; encrypt snapshots, protect the encryption key outside repository and backup data, store backup at a separate location, and retain seven daily backups by default. Record success/failure without sensitive details. Protect and document key recovery; verify database integrity and test restore on a separate database before real use.
- Store reminders and due times in SQLite, use a simple scheduler in the backend, and persist an idempotent sent/processed marker. On restart, process overdue pending tasks safely; avoid duplicate notifications. In-app notifications are baseline; push is optional and configuration deferred. Do not include money amounts or financial details in lock-screen payload by default. Confirm permissions at dispatch and on notification read.
- Use transactional logs, durable records, schema versioning and controlled restore; no automatic silent destructive migration or untested recovery procedure. Hosting selection, exact scheduler interval, backup destination and key provisioning are deployment details to confirm with the operator.

## 7. Optional Agents (TD-45–46; PRD FR-11)

Agents is implemented and tested last, only after all manual core operations pass. One provider initially, provider-agnostic adapter, no fine-tuning unless evaluation warrants it. Every request is initiated by the authenticated user and constrained to the selected workspace and same application permissions. Do not persist user provider keys in backend SQLite: store them per-device in OS secure storage, send when needed over HTTPS, hold only during the request, and never return or log them. Users must configure their key on a new device. Inform users before provider communication that relevant financial context may be sent to their chosen provider. No model API access is required for non-AI features.

```mermaid
sequenceDiagram
    participant U as Scope user
    participant A as Agents API
    participant S as Authorized application services
    participant P as AI provider
    U->>A: Natural-language request
    A->>S: Scoped read (same permissions as UI)
    S-->>A: Relevant authorized context
    A->>P: Minimal context plus permitted tool schemas
    P-->>A: Structured answer or action proposal
    A-->>U: Answer or preview of proposed mutation
    alt explicit user confirmation
        U->>A: Confirm proposal ID
        A->>S: Revalidate authorization, intent, versions and business rules
        S-->>A: Confirmed result or error
        A-->>U: Report actual outcome
    else no confirmation
        A-->>U: No change made
    end
```

The provider never receives database credentials, unrestricted SQL access, arbitrary execution tools, or unrelated workspace data. Available actions are typed allowlisted operations invoking the same authorization, validation, transaction boundaries and auditing as manual API requests. For multi-step requests show all proposed changes before user confirmation; confirmation binds to the reviewed proposal, actor, workspace, data revisions and one-time use, with expiry and no cached privilege escalation. Validate again at execution; stale or unauthorized proposals require a new preview or rejection. Never present a successful change before server commit. Minimize provider data and do not expose credentials. Provider failure and disabling Agents do not disable core finance functions.

## Phase 4B implementation contracts with Phase 4C revisions

| Area | Contract and acceptance |
| --- | --- |
| Transfers | Workspaces → Transfer between workspaces. Filter destinations by access and matching currency. Review amount, date, source, destination and separate fee before confirmation. Back restores the draft. Cancel posts nothing. Done returns to Workspaces. Preserve the active tab. |
| Disputes, refunds and reminders | Save reason and dispute status separately from ledger effects. Only the requester or Owner can resolve with a nonempty resolution note. Preview refund allocation and debt effects using authoritative calculation and revalidate at confirmation. A settled Rp200,000 expense with equal shares and a Rp50,000 refund creates a linked Rp25,000 reverse obligation and preserves confirmed repayments. Recheck reminder authorization at dispatch and read. Test safe lock-screen previews. |
| Profile and account | Normalize usernames consistently and enforce case-insensitive uniqueness among active accounts per instance. Sign-in uses email. Photo and bio are optional. Revoke sessions and remove private profile data upon deletion. Verify anonymized shared records remain linked and preserve balances. Avatar storage and media limits remain implementation details to specify. |
| Export | Enforce the separate export grant on the server. Use the same workspace, period, dataset and format in preview and file. Redact unauthorized linked records in CSV and JSON. Test a report-only viewer and transfers touching inaccessible workspaces. |
| Agents history | Scope Chat and Works history by user and workspace. Check current authorization on read, write and deletion. History is excluded from shared financial exports. Deleting it leaves confirmed financial records and their audit events intact. Verify isolation, denial after revocation and the absence of provider keys. Storage layout and any future automatic retention schedule remain implementation details. |
| Goals | Validate newly assigned dates in the workspace timezone. Preserve existing elapsed dates on unrelated edits. Test that overdue goals remain eligible for allocations and that the list handles more than the prototype slot cap. |
| Reporting and limit states | Generate periods from workspace history and stored business dates. Test prior years, empty periods and separate failure states. Distinguish no budget from an explicit zero limit. Omit percentage for both, and report positive net spend against zero as overspending. |
| Workspace setup | Store base currency and timezone at creation. Lock currency after financial records exist and keep historical business dates after timezone changes. Save opening cash and initial ownership shares atomically once. Membership activation creates no opening share. |
| Opening acceptance case | Opening Rp500,000 belongs to the sole Owner. Joining grants the new member Rp0. Verify cash stays Rp500,000 and no income is created. Changing the Owner role alone must preserve all balances. |

## 8. Testing and CI (TD-39–40, TD-48)

Use a test pyramid with pure unit tests at the base, integration tests with real isolated SQLite databases, property-based testing of mathematical invariants, and a small end-to-end suite. pytest is a natural baseline for Python; select compatible property-testing dependency (e.g. Hypothesis). Flutter unit/widget/integration tests cover UI state, API serialization, and navigation. These tools are implementation recommendations, not claims of an existing test suite.

| Test area | Required cases |
|---|---|
| Exact arithmetic | Integer minor units, decimal-string serialization, invalid precision, zero/negative restrictions, bounded integer overflow, largest remainder with tied membership IDs, equal/percentage/fixed splits |
| Properties | Random positive amounts and eligible member counts: nonnegative allocations sum to exact amount; member balances sum to workspace cash; linked principal legs sum to zero before fees; allocation/release affects available funds but not cash; private expenses and private debt repayments do not move shared cash; confirmed-only debt reduction, no duplicate commits |
| Opening and reconciliation | Opening amounts equal total; not counted as income; explicit attribution of observed difference; no balance overwrite |
| Transactions | Creator-only permission including Owner; revisions retained; cancel/update locking after confirmed debt; refunds within cumulative limit; refund in later period; disputed transaction does not change balance |
| Transfers | Verify §3.4 with and without fees. Reject same workspace, IDR to USD, unequal legs, invalid principal, closed workspace and revoked access. Inject failure after first leg and verify full rollback. Replay after lost response and verify one linked pair and at most one fee. Redact inaccessible data in UI, API, Agents and exports. |
| Goals and budgets | Personal goal only owner's available funds; shared attribution by contributor; over-allocation denied; real expenses show shortfall; cancel releases original contributions; member vs workspace budgets; no carryover; archived category retains history |
| Debts/refunds | Privately paid shared expense, per-member debt, partial payment, reject/confirm, pending overpayment and concurrent confirmation checks, linked correction after repayment, reverse obligation for over-repaid refund |
| Authentication | Admin-authorized registration separate from six-digit workspace invitation, expired/reused invite/recovery rejected, password hash/no plaintext, generic login errors, session revoke and recovery rotation |
| Authorization | Non-member, Viewer and ungranted Editor denied; strict workspace scoping, permission changes and immediate revoked access, Owner cannot edit other creator or transfer other's funds; private transfer links do not leak; only Owner may close after zero cash/ownership, settled debts and claims and released allocations; closed data retained, invitations revoked, normal access blocked including direct API/AI/export |
| Reliability | Atomic rollback injected between dependent writes, WAL and concurrent latest-balance checks, idempotency same-key retry after lost response, changed-payload conflict, stale version rejection; migrations and backups restore consistently |
| Dates/reports | UTC activity timestamp, workspace business date, backdated entries and no future actuals, net cash vs expense distinction, exact report drilldown, authorized CSV/JSON export |
| UI/device | Idle/saving/success/unknown/error, retry same key, refresh flows, pagination, workspace switch, accessible one-handed flows, physical Android installation and real usable private iOS build when its path is validated |
| Agents last | No key or provider failure leaves manual functions working; user-visible context only; no database direct/SQL; denied tool calls, unconfirmed and stale proposals do not write; confirmed changes audit origin and report actual server result |
| Operations | Scheduled reminders and restart deduplication, privacy of push text, daily encrypted snapshots and verified restore, no secrets or private data in fixtures or source |

Property-based checks examine many generated examples and retain reproducible failure inputs; they complement, but do not replace, explicit boundary tests or mathematical correctness reasoning. Acceptance is 100% passing core financial cases and no cross-workspace leaks in testing; don't claim that test success proves absolute security.

**CI:** Once real code and dependencies exist, add .github/workflows/tests.yml using GitHub Actions for pushes and pull requests. Use standard hosted runner, least-privilege workflow permissions, locked dependencies and pinned/reviewed Actions. Checkout code, install backend dependencies, run Python unit/integration/property tests on temporary SQLite; run Flutter analysis, unit/widget tests on compatible runner. Fail on test failure, retain non-sensitive logs, no production database/keys or automatic deployment. Physical-device tests remain separate. No workflow is added by this documentation commit because there is not yet implementation or a runnable test suite.

## 9. Implementation sequence and deferred details (TD-49)

1. Set up monorepo, backend skeleton and Flutter project; select compatible dependency versions, create initial SQLite/Alembic schema, seed synthetic fixtures and use CI when tests exist.
2. Implement private registration, authentication/recovery, workspace membership and configurable permissions. Verify negative authorization paths.
3. Build financial domain functions, transaction service and atomic database repositories with property and unit tests; integrate refunds, same-currency inter-workspace transfers, debt adjustments, goals and budgets.
4. Implement REST endpoints, Pydantic schemas, generated OpenAPI contract, integration tests, audit, reminder and backup/restore mechanisms.
5. Implement Flutter views and ViewModels from approved UI/UX design, bind APIs, refresh and idempotency states, settings, reports and export. Validate Android private APK on a physical device with synthetic and then authorized real-use data.
6. Build and test iOS compatibility and choose a feasible privately signed installation path before declaring iOS ready. Validate cross-device synchronization. Finalize private deployment, persistent storage and restore evidence.
7. Add optional Agents with same read/write policies and confirmation, then run final security, integrity, physical-device and acceptance tests.

Deferred: exact hosting provider and deployment configuration, operating-system minimums, iOS private signing/install route, implementation details for approved UI and design-system tokens, optional push service, actual scheduler intervals, session expiry/rate-limit configuration, initial AI provider, and fine-tuning only if warranted. Default implementation examples (e.g. package names, indexes, path spellings, field names) may be refined through design review if all approved behaviors and invariants are maintained. No public app-store release, web/desktop client, public SaaS, bank integrations, external currency-rate service, distributed architecture, or PostgreSQL migration.

## 10. Decision traceability

| Decisions | Recorded outcome | Section |
|---|---|---|
| TD-01–04 | Monorepo, layered FastAPI, lightweight Flutter MVVM, SQLAlchemy/Alembic | 1–2 |
| TD-05–08 | Atomic operation, derived balances, versioned REST/JSON, refresh/pull synchronization | 1, 3–4 |
| TD-09–16 | Integer PKs/FKs, scaled money, split tables, retained memberships/revisions, fixed base currency, opening record | 2–3 |
| TD-17–24 | Member goal contributions, monthly budgets, per-party debts/payments, reversed refund debt, granular permissions, equal principal across authorized same-currency workspaces | 2–3, 5 |
| TD-25–32 | Scoped endpoints, Argon2id, sessions, idempotency/versioning, exact decimal JSON, pagination, secure recovery | 4–5 |
| TD-33–38 | Largest remainder with ID tie-break, centralized engine, separate financial dimensions, refund date, atomic concurrency, workspace dates/UTC audit | 2–4 |
| TD-39–40 | Unit/integration/E2E and property-based testing | 8 |
| TD-41–44 | Private registration, SQLite constraints/WAL, daily encrypted backups, persistent reminder scheduling | 2, 5–6 |
| TD-45–47 | Optional confirmed AI via allowed actions, device-local API keys, native-currency reports | 3, 7 |
| TD-48–49 | GitHub Actions test CI, phased implementation | 8–9 |

### Technical references

- [FastAPI features and OpenAPI](https://fastapi.tiangolo.com/features/)
- [Flutter app architecture](https://docs.flutter.dev/app-architecture/guide)
- [SQLAlchemy Session basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html)
- [Alembic SQLite batch migrations](https://alembic.sqlalchemy.org/en/latest/batch.html)
- [SQLite foreign keys](https://www.sqlite.org/foreignkeys.html), [WAL](https://sqlite.org/wal.html), [transactions](https://www.sqlite.org/lang_transaction.html), [backup API](https://www.sqlite.org/backup.html)
- [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [forgot password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)
- [GitHub Actions: Python testing](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)
