# ADR-0002: Safe ingestion and provider-adapter contracts

- **Status:** Accepted for the Phase 2 contract step; loose-JSON input and the first provider adapter remain pending. ZIP support is a later input-container step.
- **Date:** 2026-12-08
- **Deciders:** OpenTrace Core project

## Context

Phase 2 needs a boundary between untrusted local inputs, provider-specific parsing, later canonical normalization, and eventual persistence. The first target is one observed Instagram JSON category, `ads_viewed.json`. Its reviewed shape is useful evidence but is not a provider specification and cannot establish every future variant.

The first implementation slice will accept a selected loose JSON file. Folder selection can later be a convenience layer that discovers supported files and invokes the relevant adapter once per file. ZIP support is a separate, later input-container layer: an archive reader can inspect/select JSON members without extracting the archive or interpreting unrelated images, video, or audio. A ZIP is a container, not a content format. This ADR defines the adapter-facing contract and provenance/report semantics only. It does not claim file/archive security controls or an importer are implemented.

## Decisions

### 1. Separate safe input access from provider parsing

A loose-file input boundary is responsible for bounded reads, safe path handling, decoding, and JSON parsing. Later, a ZIP input boundary can provide the same decoded-JSON interface after safe member selection. Provider adapters receive a `SourceDescriptor` and decoded JSON values; they do not open paths, inspect ZIP members, or write to a database.

The adapter protocol defines four operations:

- `detect(source, prefix)` identifies a format using bounded content and safe metadata. A filename extension alone is insufficient.
- `validate(source, document)` checks the document-level structure and returns safe issues.
- `iter_records(source, document)` yields one record outcome at a time, allowing a malformed record to be skipped without materializing another whole list.
- `describe_coverage(stats)` explains emitted, skipped, and warning counts, including whether the source was empty.

A syntactically corrupt or structurally unsupported document is a source-level rejection. A record-local structural problem can be represented as a skipped outcome so later records can still be considered. Specific `ads_viewed.json` structural rules remain the adapter's responsibility and must be based on observed evidence plus synthetic tests.

### 2. Preserve source evidence and use explicit optionality

The envelope contains provider, export type, optional schema variant, relative source file, source locator, optional source record ID, raw timestamp plus a presence flag, payload digest, and parser version.

- `source_file` is a normalized relative POSIX-style path, never a host absolute path. The file/archive boundary must enforce containment; the descriptor is not itself a security validator.
- `source_locator` is a stable textual locator within the source. For a JSON array, the initial adapter should use a zero-based record index (for example, `record:0`), documented as an array position rather than a provider identity.
- `source_record_id` remains `None` unless the source format supplies a stable identifier. Do not synthesize a provider ID from a timestamp, URL, caption, or digest.
- `raw_timestamp` keeps the JSON value as observed, and `timestamp_present` distinguishes an absent key from an explicit JSON `null`. The adapter may separately validate whether a timestamp is usable; conversion to a canonical datetime belongs to a later normalization decision.
- Optional provider fields remain optional. Empty arrays/strings, missing keys, explicit nulls, and malformed values are distinct cases; only adapter rules decide whether a case warns, skips a record, or rejects a document. Unknown keys may be ignored for interpretation but must not be presented as understood.

### 3. Use a canonical JSON content digest, not a byte-for-byte source digest

`payload_digest` is SHA-256 over a deterministic UTF-8 JSON serialization of the parsed record: object keys sorted, compact separators, Unicode preserved, and non-finite numeric values disallowed. Therefore whitespace and object-key order do not change the digest, while changed parsed values do.

This digest is a content fingerprint, not a provider ID, proof of semantic equivalence, or complete idempotency strategy. It intentionally does not preserve the source file's exact bytes. If raw-byte forensic integrity becomes a demonstrated requirement, add a separate source-file or record-byte digest rather than silently changing this field's meaning. JSON objects containing duplicate keys must be rejected during decoding because parsers can otherwise disagree about which value the digest represents.

### 4. Keep reports actionable and payload-free

`ImportReport` contains source-level status (`success`, `partial`, or `rejected`), safe relative source name, detected format, records seen/emitted/skipped, safe warning/error issues, and an empty-source indicator. “Emitted” is deliberate: this adapter contract does not claim that records were persisted or imported into a database. Issues have stable reason codes, constrained severity, safe human-readable messages, source file, and optional record locator. They must never contain captions, URLs, full raw values, serialized records, or absolute local paths; messages should use fixed templates and safe metadata only.

Status semantics: `success` means the source was recognized and valid, with no records skipped (a valid empty array is still success); `partial` means at least one record was emitted but one or more records were skipped or a warning indicates incomplete interpretation; `rejected` means the source could not be recognized/read/validated or no usable records could be emitted from a non-empty source. Exact issue codes are adapter-specific and documented alongside the adapter.

An empty array is valid input with zero records and `empty_source=True`; it is not the same as a zero-byte file or malformed JSON. A zero-byte or undecodable document is rejected by the future input boundary and represented as a source error. An empty source is not itself an error; the report makes it visible.

### 5. Keep contracts separate from implementation status

These types are interfaces and value objects only. They do not implement folder discovery, ZIP inspection, path containment, encoding detection, JSON decoding, import orchestration, normalization, persistence, or a functioning CLI importer. The current slice targets loose JSON input; source support remains unclaimed until the adapter and its safe input path have synthetic tests and are deliberately marked supported.

## Consequences

- The adapter can be tested independently with synthetic JSON and does not depend on SQLite or filesystem layout.
- Per-record outcomes make partial imports explicit while preserving record indexes for traceability.
- Reports have a defined privacy boundary and can be tested to ensure payloads do not leak through representations or messages.
- Callers must still implement and test loose-file size limits, encoding behavior, duplicate-key rejection, and transactional/idempotent persistence. If ZIP input is added, its entry-path/symlink and archive resource-limit checks must be implemented and tested at that separate boundary.
- The canonical digest is reproducible across equivalent JSON formatting but cannot prove two records mean the same thing. Idempotency policy remains to be designed with the canonical model and storage in Phase 3.

## Verification

The contract step is verified with synthetic unit tests for the value-object invariants, deterministic payload digest, and hidden payload representation. The first loose-JSON source implementation needs tests for normal, empty, corrupt, malformed timestamp, duplicate data, misleading extension, and safe reporting. ZIP-specific traversal, symlink, and archive resource-limit tests apply when the ZIP input boundary is implemented.
