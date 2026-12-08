# OpenTrace Core Architecture (initial)

**Status:** Initial architecture baseline.

## Goals

- Process user-owned exports locally and support the core import workflow without outbound network access.
- Keep provider-specific parsing separate from the canonical model and storage layer.
- Make imported records reproducible, idempotent, inspectable, and traceable to source evidence.
- Keep the initial system understandable as a single-developer project that future contributors can extend.

## Initial shape

OpenTrace starts as a modular local application, not a distributed system:

1. A local user selects supported JSON files from the Instagram advertising-information folders of an already unpacked export.
2. A provider adapter parses the source structure and validates recognized records.
3. A normalization layer maps recognized values to a versioned canonical representation. Unknown or invalid fields are not silently assigned meanings.
4. Persistence stores canonical records, import/run metadata, and source provenance in SQLite through SQLAlchemy; Alembic manages schema migrations.
5. A local API and UI can later expose user-controlled inspection. The API binds to loopback by default; it is not a security boundary against other software running as the same OS user.

The first-source scope is the Instagram advertising-information folder inventory. The user has inspected the files and reports recurring JSON fields with per-file variations. `ads_viewed.json` is the first candidate to implement; each file still needs its own canonical mapping and synthetic tests. Shared fields do not imply shared meaning. See [supported-sources.md](supported-sources.md).

## Module boundaries

- **Import orchestration:** input selection, import-run status, counts, and error reporting.
- **Provider adapters:** source-specific discovery and parsing, with per-file field validation, canonical mapping, tests, and support status; no provider-specific assumptions in canonical storage.
- **Canonical model:** versioned, provider-neutral types for supported records, with explicit optionality and timestamp semantics.
- **Provenance:** provider, source file, source location when available, parser/version, and import identity.
- **Persistence:** SQLite repositories and migrations; avoid coupling parser code to ORM models.
- **Presentation/API:** local inspection and understandable status/error messages. Do not expose raw private values in logs by default.

## Data and identity principles

- Preserve source values needed to substantiate an interpretation; do not claim a provider label is a verified fact about the user.
- Keep confirmed source relationships distinct from inferred or possible matches.
- Do not invent missing timestamps or identifiers.
- Define idempotency based on stable source identity when available; otherwise document and test a deterministic fallback before claiming duplicate prevention.
- Insights must link to the records and source provenance that support them.

## Question-driven exploration and interpretation

- Design the experience to help users move from a broad archive to a question, then to relevant records and an inspectable explanation—not merely expose raw records in a different view.
- Prefer transparent deterministic capabilities first: search, filtering, grouping, timelines, coverage summaries, and explicit relationships between records.
- Keep provider-reported labels, recorded events, computed aggregates, and inferred interpretations distinguishable in both storage and presentation. Do not equate an exported event with attention, preference, intent, or causation.
- Make gaps and uncertainty visible. An export may not contain the evidence needed to answer a question, and the system should be able to say so.
- Treat local AI as deferred research, not a foundational dependency. Evaluate it only for a defined task against a deterministic baseline after retrieval and provenance are reliable. Any generated interpretation must be grounded in retrieved local records, cite its evidence, disclose uncertainty, and remain inspectable; no export data is sent to a cloud AI service.

## Operational and privacy boundaries

- Core parsing, validation, normalization, and persistence must work offline and make no app-initiated outbound requests.
- The first importer accepts selected JSON files from the documented advertising-information inventory; archive extraction and files outside that inventory are deferred until archive policy and security limits are designed.
- SQLite is local storage, not automatic encryption. Data-at-rest protection depends on OS/device controls unless a future encryption design is separately reviewed.
- Do not log record payloads, captions, contact details, or other export values. Test/demo inputs are synthetic.

## Deliberately deferred

Cloud services, distributed queues, graph databases, vector databases, general-purpose agents, cross-provider identity resolution, and automatic archive extraction are excluded until a demonstrated requirement justifies them. Graph visualization can initially consume graph-shaped data derived from relational records; see [ADR-0001](adr/0001-sqlite-initial-storage.md).

## Verification expectations

Each adapter has synthetic unit fixtures for expected, missing, malformed, and variant fields. Persistence has migration and restart tests. Import integration tests cover valid, partial, rejected, and repeated imports. Security tests cover malformed JSON, oversized files, path handling at the file-selection boundary, and ensuring sensitive values do not appear in logs. No real personal export is required for CI.
