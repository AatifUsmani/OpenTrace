# ADR-0001: Use SQLite for Initial Local Storage

- **Status:** Accepted for the initial implementation
- **Date:** 2026-12-04
- **Decision owners:** OpenTrace Core maintainers

> **Scope note:** This ADR records the original long-term OpenTrace Core storage decision. The separate, time-boxed Relate hackathon track intentionally uses embedded Relate as its graph source of truth; see [Hackathon Phase 1](../hackathon-phase-1-relate.md). That experiment does not amend this ADR for the long-term project.

## Context

OpenTrace Core is initially a local-first, single-user data portability tool. It needs durable records, migrations, provenance, and relationships that can support timeline/search features and later graph visualization. The project is early, the data volume and query patterns are not yet measured, and operational simplicity matters.

## Decision

SQLite as the initial relational store, accessed through SQLAlchemy, with Alembic-managed schema migrations. Represent records, provenance, and explicit relationships relationally. Build graph visualization data from those records and relationships rather than requiring a graph database at the outset.

SQLite does not automatically encrypt database contents. The project will not claim at-rest encryption from this choice; local data protection depends on OS/device controls unless a separate encryption design is adopted.

## Alternatives considered

### Neo4j from the start

- **Benefit:** Native graph data modeling and graph query language.
- **Why not now:** The first importer and graph queries are not yet demonstrated; this adds a separate service/runtime and operational burden before a need is measured.
- **Reconsider if:** Real supported queries become awkward or too slow in the relational model, and a measured graph workload justifies the additional dependency.

### PostgreSQL

- **Benefit:** Mature concurrent server database, broad querying and operational ecosystem.
- **Why not now:** A server database is unnecessary for the initial local, single-user workflow and increases setup and deployment complexity.
- **Reconsider if:** Multi-user/server deployment becomes an explicit, approved product direction.

### Plain JSON/files only

- **Benefit:** Minimal setup and human-readable storage.
- **Why not now:** Relationships, migrations, transactional idempotent imports, and provenance queries would become harder to maintain consistently.
- **Reconsider if:** A narrow immutable archive/export format is needed alongside the database, not as the primary query store.

## Consequences

- Simple local setup and backups; no separate database server.
- SQLAlchemy and Alembic add abstractions and migration responsibilities that must be tested.
- SQLite concurrency and write throughput may constrain future workloads; measure before changing stores.
- Relational modeling requires deliberate tables/keys for relationships; graph views are derived rather than native.
- Encryption, OS-level access control, and backup handling remain separate security concerns.

## Verification

- Automated tests create a temporary SQLite database, apply migrations, persist representative synthetic records and provenance, and read them after reconnecting.
- Re-import tests verify idempotency under the chosen source-identity strategy.
- Migration tests verify a clean database can reach the current schema and upgrades preserve expected data.
- Performance and concurrency claims are not made until representative workloads are measured.
