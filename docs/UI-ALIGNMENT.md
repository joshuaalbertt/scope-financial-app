# Phase 3C: PRD / TDD Alignment

**Date:** 31 December 2026 (WIB)
**Status:** Phase 3C design revisions accepted by the product owner on 31 December 2026; PRD and TDD reflect the approved policy. Three UI conflicts have been addressed in the Android and iOS prototype. The Phase 4C transfer decision supersedes the earlier Phase 4B transfer scope. Prototype coverage, implementation and device validation are tracked separately.
**Sources:** Approved Scope Android and iOS Figma, tester feedback and approved refinements, [PRD](PRD.md), [TDD](TDD.md), [Glossary](../GLOSSARY.md), baseline ab72586882354674519a9bc7a0f5994c076580ab. Android node IDs locate evidence; corresponding iOS frames were present. Demo data is not a production fixture.

## 1. Alignment matrix

| Area | Requirement | Design evidence | Outcome |
|---|---|---|---|
| Authentication | FR-01; TDD 4–5 | Welcome, registration token, login, recovery and Account | Consistent intent; real tokens, sessions, recovery and validation require backend tests. |
| Home/navigation | PRD 4, 8 | Home, Switch workspace, Edit Home, Budget left, five tabs | Document approved navigation and scoped values. |
| Transactions | FR-03/04; TDD 3–4 | New transaction, review, split, cancellation/refund, failed save/retry | Keypad/backspace and safe retry explicit; server owns rights and arithmetic. |
| Debts | FR-12; TDD 3.3 | Balances (227:104), items (227:116), partial/full review and rejection | Separate directed obligations; confirmed-only reduction. |
| Goals | FR-06; TDD 2.4, 3.2 | Goal Form (240:231), icon/color, Allocate (20:2215) | Date and presentation metadata; allocation distinct from cash. |
| Budget | FR-07; TDD 2.4, 3.5 | Budget Form (240:84), name/category/period, icon/color | Title separate from category; scope discrepancy below. |
| Reports/export | FR-08/09 | Annual/month picker (109:474), prior year, Expenses, Compare balances, Export preview | Valid periods and preview; coverage below. |
| Settings | FR-01/09/11 | Personal settings (20:3332), Profile, Account, Privacy (285:84), Language, Dark mode | Separate routes in one card; safe privacy choices and editable profile. |
| Agents | FR-11; TDD 7 | API key, Chat history, Work details, Agent preview | Chat/Works/history documented; persistence contract pending. |

## 2. Decision and coverage register

| ID | Priority | Gap or conflict | Recommended resolution / acceptance |
|---|---|---|---|
| A-01 | Resolved in design; backend tests pending | Delete workspace (89:285-286) previously promised permanent removal. | Approved 31 Dec: Owner-only soft deletion after all cash/ownership balances and debt/payment claims settle and goal allocations are released; revoke invites, hide workspace and deny normal access. All records/history retained. Confirmation copy and demo interactions revised on Android and iOS. Test blocked unsettled closure, non-Owner denial, retained history and linked records. |
| A-02 | Resolved in design; backend tests pending | Delete/Move category formerly offered Move & delete for linked records. | Android and iOS now route linked categories to Archive and retain prior transactions; permanently delete only unused/unreferenced categories after confirmation. Any future reclassification requires separate authorized audited correction, never silent bulk history edits. |
| A-03 | 4C aligned | Manual opening amount on Android 302:87 and iOS 302:262. | Confirm currency and timezone. Assign opening shares once to eligible initial members. Joining grants zero. No standalone deposit action. |
| A-04 | Deferred by product owner | Workspace/member Budget selector. | Keep the current form and Budget left behavior. Existing budget domain rules in the PRD/TDD remain applicable. |
| A-05 | Deferred by product owner | Additional Review correction route from Compare balances (109:488). | Keep the current prototype. Existing attributable correction and authorization rules remain applicable. |
| A-06 | 4C revised | Transfer, dispute, refund impact and debt reminders. | Workspaces is the only financial transfer entry. Both accounts must use the same currency. New transaction offers Expense and Income. Ownership balances remains informational. Transaction details provides disputes and refund review. Debt details provides immediate or scheduled reminders. See [flow coverage](FIGMA-FLOW-COVERAGE.md). |
| A-07 | 4B approved | Profile and account lifecycle. | Instance-wide case-insensitive unique username, optional bio/photo and private data removal with shared history retained and anonymized where applicable. |
| A-08 | 4B approved | Export preview and access. | Separate report view and export permissions, preview the requested selection and redact inaccessible data. |
| A-09 | 4B approved | Agents history lifecycle. | Private per user and workspace, deletable, unavailable after workspace access revocation, with separate financial audit history and no keys. |
| A-10 | 4B approved | Goal dates and slot count. | Optional target date, workspace-local date validation, overdue allocation allowed and no demo slot cap. |
| A-11 | 4B approved | Period and limit states. | Use workspace history and timezone, distinguish empty from failures and zero from unset, and omit percentage for zero/unset limits. |
| A-12 | 4C handoff prepared | SQLite ADR and developer handoff. | See [ADR-001](adr/0001-retain-sqlite.md), [handoff](DEVELOPER-HANDOFF.md), [backlog](IMPLEMENTATION-BACKLOG.md) and [agent guidance](../AGENTS.md). Implementation and device validation are pending. |

## 3. Implementation gate

Visual acceptance is not backend validation. Figma variables, example account/token/key, static periods and demo delete are not production behavior. This register records the Phase 4B decisions as revised in Phase 4C and the explicit deferrals for Budget and reconciliation. The PRD and TDD define behavior and acceptance. Any new prototype coverage must be tracked against the approved flows before handoff. Phase 4A established Activity / Aktivitas as the visible label for the Transactions module and added Border Strong and Focus tokens (see [Design System](DESIGN-SYSTEM.md)). Physical device re-test, exact accounting, authorization/isolation, idempotency, secure backup/restore, export, accessibility and performance remain necessary. Android first; independently verify iOS private install. No implementation, deployment, secret or real financial data changes are made by this review.
