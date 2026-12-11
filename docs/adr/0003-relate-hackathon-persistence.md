# ADR-0003: Persistent Relate graph for the hackathon track

- **Status:** Accepted for the time-boxed hackathon implementation
- **Date:** 2026-12-10
- **Deciders:** OpenTrace project

## Context

The hackathon requires Relate to materially power local product features. The verified Relate API supports a persistent directory-backed store. The existing SQLite decision remains the long-term OpenTrace baseline; this ADR is scoped to the hackathon track and does not supersede ADR-0001.

The first supported inputs are selected Instagram loose-JSON files. The graph must preserve record provenance, allow repeat imports without duplicate entities/edges, support useful evidence traversal, and reopen across app launches without requiring the source export to be re-uploaded.

## Decision

1. **Store location:** use one stable directory path from `OPENTRACE_RELATE_PATH`, defaulting to `<user-data-dir>/opentrace-relate`. Constructing settings alone does not create it; opening the repository creates its parent/store as needed. The store is local and is not encrypted by OpenTrace.
2. **Graph shape:** canonical source-derived nodes are `AdInterest`, `Advertiser`, or `SavedItem`, connected from the local `User` node with typed relationships. Each points to a `SourceRecord` node through `SUPPORTED_BY`. The `SourceRecord` carries source basename, locator, export fingerprint, payload digest, parser version, and evidence class. Raw JSON, captions, media, and URLs are not stored.
3. **Stable identity:** an adapter record ID is a deterministic hash of provider, canonical full-file fingerprint, safe source basename, record locator, and canonical record digest. Re-importing the same unchanged input produces the same IDs. A changed export fingerprint creates new record identities; this increment does not remove prior imports or offer reset/deletion.
4. **Idempotency and atomicity:** fixed, application-owned labels/relationship types use parameterized values and Cypher `MERGE`. One file's record set is written in one Relate transaction; errors roll back the file's graph changes. Repeating a file is safe but still performs the upsert statements; the API's processed-record count does not mean newly-created graph entities.
5. **Connection lifecycle:** each repository method opens the stable store path and closes its connection on the same calling thread. A process-local re-entrant lock serializes writable access. This avoids sharing a thread-affine Relate connection across FastAPI worker threads; it is a simple single-process strategy, not multi-process coordination.
6. **Queries:** overview, ad-profile, saved-item insight, graph, and evidence endpoints are backed by fixed read-only Cypher traversals with bounded result counts. The application does not accept or execute user-supplied Cypher.

## Consequences

- A completed import persists across app restarts; exploration does not need the original export file to be selected again.
- The user must retain and protect their local device/store. No encryption or backup guarantee is made.
- Re-importing the same bytes is idempotent. Importing a modified export can leave old and new records together because safe replacement/deletion is not implemented.
- Reopening the store for each operation is deliberately simple for the local demo. The lock protects only this process; running multiple application processes against the same writable directory is unsupported.
- This track uses Relate because the hackathon explicitly requires a graph source of truth. It does not revise the long-term SQLite baseline.

## Verification

Synthetic tests verify persistence after close/reopen, unchanged-input idempotency, graph-backed coverage, source-evidence traversal, deterministic saved-record counts, and platform-reported ad evidence. The Relate API and thread-affinity assumptions are documented by the official Python library reference and API specification linked from [Hackathon Phase 1](../hackathon-phase-1-relate.md).
