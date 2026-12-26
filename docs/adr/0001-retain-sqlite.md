# Retain SQLite as the Primary Database

**Status:** Accepted — 26 December 2026

Scope will use SQLite as the single authoritative database of each self-hosted instance. Scope is a personal and small-group financial application under the MIT License, not a public SaaS product, so a database designed around larger-scale concurrent workloads would introduce deployment complexity and cost without addressing a stated need. We deliberately do not plan a PostgreSQL migration or a scale-out database architecture.

## Considered options

- **SQLite:** Keep a simple, self-contained persistence model that fits Scope's private-use requirements.

- **PostgreSQL or another client/server database:** Adds a separate database service and operational requirements; rejected because large-scale deployment is not a product goal.

## Consequences

Maintain SQLite schema migrations, transaction integrity, exact monetary arithmetic, persistent storage and a verified daily encrypted backup strategy. The backend owns database access; mobile clients and Agents use authorized application APIs. If an independent contributor wants a larger-scale deployment, they may change their own implementation without imposing that complexity on the core project.
