# Working on Scope

Start with [the handoff](docs/DEVELOPER-HANDOFF.md) and the selected [backlog item](docs/IMPLEMENTATION-BACKLOG.md). Check the working tree and preserve unrelated edits. Keep each change focused on one verifiable outcome. Record the work ID in the change description.

## Sources and decisions

- Use the [PRD](docs/PRD.md) for behavior, [TDD](docs/TDD.md) for technical contracts and [glossary](GLOSSARY.md) for financial terms. Read the relevant sections before choosing a schema or endpoint.
- Follow the [design system](docs/DESIGN-SYSTEM.md), [alignment decisions](docs/UI-ALIGNMENT.md) and [prototype coverage](docs/FIGMA-FLOW-COVERAGE.md). Demo amounts, years, keys and capacity limits are fixtures.
- If a business rule is unresolved, describe the affected action and ask Joshua before changing it. Keep the current Budget selector, Budget left and reconciliation navigation. Record approved changes in the relevant contract and tests.

## Boundaries

- Follow TDD §1.1 for backend/ and frontend/. Flutter uses the versioned API. FastAPI services validate identity, workspace membership, permissions and monetary effects for every operation. Keep SQLite on persistent local storage with SQLAlchemy and Alembic.
- Use exact money arithmetic. Persist linked records and their audit effects atomically. Derive balances from history. Preserve corrections, confirmed repayments and closed workspace records.
- Workspaces is the sole transfer entry. Record a completed movement between distinct authorized workspaces with matching currency. Keep the fee separate. Owner succession changes administrative authority only.
- Use synthetic data in tests, examples and screenshots. Keep secrets, recovery codes, provider keys, local databases and backups out of Git and logs. Manual flows must work with AI disabled. Agents use the same authorization and confirmation path as manual operations.

## Verification

Use the available toolchain and documented setup for the selected slice. Until the scaffold exists, the test commands in the handoff are prospective. Run applicable tests and inspect the final diff. For changes to money or permissions include negative cases and persisted-state assertions. Report the exact commands run, outcomes, skipped checks and outstanding decisions. Distinguish prototype inspection from physical-device results.
