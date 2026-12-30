# Phase 3C: PRD / TDD Alignment

**Date:** 31 December 2026 (WIB)
**Status:** Phase 3C design revisions accepted by the product owner on 31 December 2026; PRD and TDD reflect the approved policy. Three UI conflicts have been addressed in the Android and iOS prototype. Further contract and coverage decisions remain for Phase 4; no production or physical-device validation is claimed.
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
| A-03 | Manual entry approved; implementation contract pending | Create workspace (82:346) now provides manual opening balance entry, default Rp0, with numeric input on both platforms (Android 302:87, iOS 302:262). | Opening balance is not income. On creation with only the owner, assign initial cash to that owner; for multiple initial ownership amounts, their exact sum must equal cash. Currency/timezone or explicit defaults and subsequent accounting behavior must be specified and tested in Phase 4. Prototype input is not a real ledger. |
| A-04 | High | Shared Budget form has workspace/period but no visible member vs workspace scope selector. | Explicit scope/member before save; preserve separate unique limits and reporting. Do not add member/workspace budgets together. |
| A-05 | High | Compare balances (109:488) identifies discrepancy but no verified attributable correction form. | Review responsible member amounts, reason, exact difference and atomic confirm; no silent overwrite. |
| A-06 | High | No verified funds Ownership Transfer / Inter-workspace Transfer entry, dispute, reminder scheduler/inbox or reverse-refund-debt flow in inspected frame inventory. Workspace role transfer is not money transfer. All are P0. | Retain existing scope; define missing happy/denied/error/confirm paths as follow-up flow designs or explicit implementation criteria. Test actual cross-currency amounts and separate fees, disputes no balance change, generic reminders, refund reverse obligation. |
| A-07 | High | Profile adds username/photo/bio; TDD users schema only includes display_name. Demo Delete account must preserve shared history. | Decide handle uniqueness/validation and avatar storage/privacy/type/size/erasure. Delete private records and retain/anonymize necessary shared history without destroying financial references. |
| A-08 | High | Export preview (109:483–485) warns of private data; separate report-view/export permissions. | Show data/workspace/period/format, enforce export grant server-side despite permitted report view, redact inaccessible counterparts. |
| A-09 | High | Chat, Works and workspace history UI but no TDD persistence/lifecycle. | Decide storage, per-user/per-workspace authorization, retention/delete/export; revoke visibility after revoked access. No keys in history; AI last. |
| A-10 | Medium | Goal target date and demo Goal slots full frame; no approved slot limit. | Confirm date required/optional and past-date behavior; do not enforce demo cap. Appearance per item has no financial effect. |
| A-11 | Medium | 2025–2026 example periods, fixed example values, zero/unset limit and shortfall states. | Derive actual ranges from records/timezone; support empty periods and valid zero-limit/shortfall display. No hard-coded demo range. |
| A-12 | Medium | Referenced ADR-001 is effectively empty; issue tracker/agent setup absent. | Record approved SQLite decision and configure Ask Matt in next approved setup/handoff; no issues or repo settings modified yet. |

## 3. Implementation gate

Visual acceptance is not backend validation. Figma variables, example account/token/key, static periods and demo delete are not production behavior. A-01 through A-03 have approved design resolutions; remaining contract details and missing P0 flow coverage must be settled in Phase 4 before affected engineering tickets are implemented. Remaining decisions become proposed tickets after confirmation. Physical device re-test, exact accounting, authorization/isolation, idempotency, secure backup/restore, export, accessibility and performance remain necessary. Android first; independently verify iOS private install. No implementation, deployment, secret or real financial data changes are made by this review.
