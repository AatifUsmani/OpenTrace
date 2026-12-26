# OpenTrace Core Architecture (initial)

**Status:** Initial architecture baseline.

**Scope note:** This document preserves the long-term OpenTrace Core baseline and [ADR-0001](adr/0001-sqlite-initial-storage.md). The current Relate product demo has a different, explicit scope: the graph and bounded local AI are core parts of the user experience, not optional side experiments. See [Hackathon Phase 1](hackathon-phase-1-relate.md) and the root README for implemented behavior. Do not treat the initial SQLite baseline as a decision to remove graph-grounded AI from the product.

## Goals

- Process user-owned exports locally and support the core import workflow without outbound network access.
- Keep provider-specific parsing separate from the canonical model and storage layer.
- Make imported records reproducible, idempotent, inspectable, and traceable to source evidence.
- Keep the initial system understandable as a single-developer project that future contributors can extend.

## Initial shape

OpenTrace starts as a modular local application, not a distributed system:

1. A local user selects one loose JSON file from the Instagram advertising-information folders of an already unpacked export. Folder selection can later discover multiple supported JSON files and process each independently.
2. A JSON input boundary reads and decodes the selected file; a provider adapter recognizes that provider/category's structure and validates its records.
3. A normalization layer maps recognized values to a versioned canonical representation. Unknown or invalid fields are not silently assigned meanings.
4. **Long-term baseline:** persistence stores canonical records, import/run metadata, and source provenance in SQLite through SQLAlchemy; Alembic manages schema migrations. **Hackathon track:** Relate is the graph source of truth, stored under the local application data directory and reopened for later app launches. Its bounded persistence/idempotency decision is in [ADR-0003](adr/0003-relate-hackathon-persistence.md); do not build SQLite persistence in parallel for the hackathon without a demonstrated need.
5. A local API and UI can later expose user-controlled inspection. The API binds to loopback by default; it is not a security boundary against other software running as the same OS user.

The first-source scope is the Instagram advertising-information folder inventory. The user has inspected the files and reports recurring JSON fields with per-file variations. `ads_viewed.json` is the first candidate to implement; each file still needs its own canonical mapping and synthetic tests. Shared fields do not imply shared meaning. See [supported-sources.md](supported-sources.md).

## Module boundaries

- **Import orchestration:** input selection, import-run status, counts, and error reporting.
- **Safe input boundary:** for the original baseline, bounded loose-JSON reads, path/resource checks, decoding, and JSON parsing are the first step. The hackathon may add safe ZIP-member selection as a container concern; it does not imply parsing image, video, or audio formats.
- **Provider adapters:** source-specific discovery and parsing, with per-file field validation, canonical mapping, tests, and support status; no provider-specific assumptions in canonical storage.
- **Ingestion contracts:** adapter protocol, provenance envelope, record outcomes, and payload-free reports, defined in [ADR-0002](adr/0002-ingestion-contracts.md). Contracts do not imply that archive/file readers or an importer are implemented.
- **Canonical model:** versioned, provider-neutral types for supported records, with explicit optionality and timestamp semantics.
- **Provenance:** provider, source file, source location when available, parser/version, and import identity.
- **Persistence:** SQLite repositories and migrations for the long-term baseline; a stable-path Relate repository with source-evidence traversal for the hackathon graph. Keep provider parsing independent of either storage API.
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
- Treat bounded local AI as a first-class interpretation capability built on graph retrieval and provenance—not as a replacement for them. Evaluate it for defined tasks against transparent baselines. Every generated interpretation must cite validated source records, disclose uncertainty, remain inspectable and reviewable, and avoid causal claims. Hosted AI, when offered, must be a distinct explicit opt-in with a clear disclosure of the bounded evidence sent.

## Operational and privacy boundaries

- Core parsing, validation, normalization, and persistence must work offline and make no app-initiated outbound requests.
- The first importer accepts selected JSON files from the documented advertising-information inventory; archive extraction and files outside that inventory are deferred until archive policy and security limits are designed.
- SQLite, when used by the long-term baseline, is local storage and not automatic encryption. The hackathon's Relate store also requires an explicit local-data protection design; do not imply that embedding either database provides encryption.
- Do not log record payloads, captions, contact details, or other export values. Test/demo inputs are synthetic.

## Deliberately deferred

For the long-term baseline, cloud services, distributed queues, graph databases, vector databases, general-purpose agents, cross-provider identity resolution, and automatic archive extraction are excluded until a demonstrated requirement justifies them. The hackathon is an explicit, time-boxed exception for evaluating embedded Relate, not a general reversal of that baseline. Graph visualization in the original baseline can consume graph-shaped data derived from relational records; see [ADR-0001](adr/0001-sqlite-initial-storage.md).

## Verification expectations

Each adapter has synthetic unit fixtures for expected, missing, malformed, and variant fields. Persistence has migration and restart tests. Import integration tests cover valid, partial, rejected, and repeated imports. Security tests cover malformed JSON, oversized files, path handling at the file-selection boundary, and ensuring sensitive values do not appear in logs. No real personal export is required for CI.
