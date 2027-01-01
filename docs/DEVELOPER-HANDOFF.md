# Scope developer handoff

**Phase 4C, step 3** · Documentation baseline [b26adeb](https://github.com/joshuaalbertt/scope-financial-app/commit/b26adebc3139abe28a624288d4a6e450b78d8cac)

Scope records personal and shared finances in a private, self-hosted instance. The [Phase 5A–5C preview](REVIEW-5ABC.md) includes the application foundation, private accounts and workspace access. The [financial API](REVIEW-5DEFGH.md) and [operations checks](REVIEW-5I.md) cover S04–S09. Deployment and device acceptance are pending.

## Start here

1. Read [product behavior](PRD.md), [technical design](TDD.md), [financial vocabulary](../GLOSSARY.md) and [the SQLite decision](adr/0001-retain-sqlite.md).
2. Select the first eligible item in the [implementation backlog](IMPLEMENTATION-BACKLOG.md). Review [the API contract and recovery checks](REVIEW-5I.md) before connecting the S10 mobile screens. Defer live providers and deployment to their own items.
3. For UI work, consult the [design system](DESIGN-SYSTEM.md), [alignment register](UI-ALIGNMENT.md) and [flow evidence](FIGMA-FLOW-COVERAGE.md). The Phase 4C transfer decision takes precedence over the earlier two-route proposal.
4. Use the [issue template](../.github/ISSUE_TEMPLATE/implementation.md) to capture the work ID, dependencies, acceptance cases and evidence. Check for an existing issue with the same ID before opening one.

## First implementation review

From a clean checkout, a developer should be able to follow the setup written in S01, create an isolated database, migrate it to head, run the backend tests and launch the Flutter shell without provider credentials. Record tested versions and dependency locks. Include a clean migration run and a second run against the same disposable database. Verify that restarting the service retains the fixture and that independent test runs use separate databases.

Run the following checks from the indicated directories.

| Directory | Checks | Expected evidence |
| --- | --- | --- |
| backend/ | `alembic upgrade head`, `alembic current`, `python -m pytest -q --check-api-coverage` | Current revision matches head, isolated tests pass |
| frontend/ | `flutter pub get`, `flutter analyze`, `flutter test` | Dependencies resolve, analyzer succeeds and widget tests pass |
| Repository root | `git diff --check`, `git status --short` | Review all changed files and exclude local artifacts |

## Mobile retest

Open [Android Home](https://www.figma.com/proto/tFj93MN8epBb026ThaJc3q/Scope---UI---UX?page-id=0-1&node-id=17-2&scaling=scale-down) or [iOS Home](https://www.figma.com/proto/tFj93MN8epBb026ThaJc3q/Scope---UI---UX?page-id=17-4&node-id=18-28&scaling=scale-down) with authorized access. The [flow matrix](FIGMA-FLOW-COVERAGE.md) lists frame IDs. Record platform, viewport, language, theme, steps, expected and observed results, and a redacted capture for each failure.

| Entry | Expected outcome |
| --- | --- |
| Welcome → Get started → registration or login | Primary action remains reachable with the keyboard open. Verify recovery separately with a single-use code. |
| Home → Workspaces → Transfer between workspaces | Review → Back preserves the draft. Cancel returns to Workspaces. Confirm → Done returns there too. Active tab survives. Activity → + still offers only Expense and Income. |
| Activity → Expense | Per-digit backspace works. Failed save keeps input. Retrying an uncertain write creates one transaction. |
| Debts → Alex | Verify both directions, partial and full payment, rejection reason, and private reminders. The prototype lacks a settled-balance guard. Require it in implementation. |
| Settings → Profile, Account and Privacy | Verify save and return navigation, independent sections and deletion cancellation with synthetic data. |

Repeat in English and Indonesian, light and dark modes, and small-screen layouts. Check safe areas, screen reader labels, focus order and touch targets. Figma links and sampled renders have been inspected. Presentation clicks still require authenticated verification. Physical Android and iOS tests are separate.

## Release evidence

Use TDD §§6–9 and PRD acceptance cases. Record a private Android APK install, restart and synchronization checks, then independently verify iOS signing, installation and cross-device refresh. Restore an encrypted backup into an isolated instance and reconcile balances and history. Keep operating-system minimums, deployment provider, iOS signing route, push configuration and initial AI provider open until selected. No release or real-data test is implied by this handoff.
