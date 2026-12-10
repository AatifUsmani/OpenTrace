"""Provider-adapter contracts for safe, provenance-preserving ingestion.

These types define boundaries only. They do not read files, open ZIP entries,
parse JSON, normalize provider fields, or write to storage.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol

type JSONValue = None | bool | int | float | str | list["JSONValue"] | dict[str, "JSONValue"]


class SourceKind(StrEnum):
    """Describe how the selected JSON source reaches the input boundary.

    ``LOOSE_FILE`` is the first planned route. ``ZIP_ENTRY`` reserves the
    contract for a later container-input feature; it does not mean ZIP support
    exists now or that media files inside an archive will be parsed. Both
    values still represent untrusted input, and the enum itself performs no
    path, symlink, or size safety checks.
    """

    LOOSE_FILE = "loose_file"
    ZIP_ENTRY = "zip_entry"


class ImportStatus(StrEnum):
    """Summarize how one source-level ingestion attempt ended.

    ``SUCCESS`` can include an empty but valid JSON array. ``PARTIAL`` means
    some records were emitted while others were skipped or left uncertain.
    ``REJECTED`` means the source could not be accepted for record processing.
    """

    SUCCESS = "success"
    PARTIAL = "partial"
    REJECTED = "rejected"


class IssueSeverity(StrEnum):
    """Limit issue severity to the two report categories we currently need."""

    WARNING = "warning"
    ERROR = "error"


@dataclass(frozen=True, slots=True)
class SourceDescriptor:
    """Non-payload metadata supplied by the future input boundary.

    ``source_file`` is a normalized, relative POSIX-style path. It must not be
    an absolute host path. Validation of that invariant is the responsibility
    of the filesystem/archive boundary, not a provider adapter. ``size_bytes``
    describes the selected member/file after safety limits have been checked;
    the adapter should not use it as permission to read the source itself.
    """

    source_file: str
    source_kind: SourceKind
    size_bytes: int


@dataclass(frozen=True, slots=True)
class DetectionResult:
    """Return a consistent supported-format match or a rejection reason.

    Supported results carry a stable format ID and no rejection reason.
    Unsupported results carry a reason code and no format ID. Enforcing this
    here prevents callers from having to interpret contradictory states.
    """

    supported: bool
    format_id: str | None = None
    reason_code: str | None = None

    def __post_init__(self) -> None:
        """Reject contradictory combinations at construction time."""
        if self.supported and (self.format_id is None or self.reason_code is not None):
            raise ValueError("supported detection requires format_id and no reason_code")
        if not self.supported and (self.reason_code is None or self.format_id is not None):
            raise ValueError("unsupported detection requires reason_code and no format_id")


@dataclass(frozen=True, slots=True)
class ImportIssue:
    """Describe an issue without copying private values out of the source.

    ``code`` is intended for stable programmatic handling; ``message`` is for
    people. Messages should be assembled from fixed text and safe metadata,
    never by interpolating source values such as captions or URLs.
    """

    code: str
    message: str
    source_file: str
    severity: IssueSeverity
    source_locator: str | None = None


@dataclass(frozen=True, slots=True)
class ValidationResult:
    """Report whether the decoded document is structurally processable.

    Document-level rejection (for example, an unexpected JSON root type) is
    separate from record-local skips, which are yielded during iteration.
    """

    accepted: bool
    issues: tuple[ImportIssue, ...] = ()


@dataclass(frozen=True, slots=True)
class SourceEnvelope:
    """Carry enough provenance to locate and explain one parsed record.

    ``source_locator`` identifies a position in this particular source, not a
    provider identity. ``source_record_id`` is optional and must only be set
    when the provider actually supplies a stable ID. ``raw_timestamp`` keeps
    the original JSON value; the presence flag distinguishes a missing key
    from an explicit JSON null. Timestamp interpretation is a later step.
    """

    provider: str
    export_type: str
    schema_variant: str | None
    source_file: str
    source_locator: str
    source_record_id: str | None
    raw_timestamp: JSONValue
    timestamp_present: bool
    payload_digest: str
    parser_version: str


@dataclass(frozen=True, slots=True)
class ParsedSourceRecord:
    """One provider-shaped record plus its source envelope.

    The payload is hidden from ``repr`` so accidental logging does not dump
    private export values. It remains in memory for the downstream normalizer.
    This is still provider-shaped input, not a canonical domain record or a
    database row.
    """

    envelope: SourceEnvelope
    payload: dict[str, JSONValue] = field(repr=False)


@dataclass(frozen=True, slots=True)
class RecordOutcome:
    """Represent either a usable record or one record-local skip issue.

    The exclusive-or invariant means consumers can count each source record
    exactly once as emitted or skipped, which makes coverage totals auditable.
    """

    record: ParsedSourceRecord | None = None
    issue: ImportIssue | None = None

    def __post_init__(self) -> None:
        """Require exactly one branch so outcomes cannot be ambiguous."""
        if (self.record is None) == (self.issue is None):
            raise ValueError("record outcome must contain exactly one of record or issue")


@dataclass(frozen=True, slots=True)
class AdapterRunStats:
    """Aggregate adapter counts needed to describe source coverage.

    These counts intentionally omit record contents. ``skipped_by_reason``
    values must sum to the number of skipped records; emitted plus skipped
    must account for every record seen.
    """

    records_seen: int
    records_emitted: int
    skipped_by_reason: Mapping[str, int] = field(default_factory=dict)
    warning_codes: Mapping[str, int] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Validate the accounting invariant before exposing the statistics."""
        _validate_record_counts(
            self.records_seen, self.records_emitted, sum(self.skipped_by_reason.values())
        )


@dataclass(frozen=True, slots=True)
class CoverageDescription:
    """Explain what the adapter could process and what it could not.

    This is about coverage of the selected file, not completeness of the
    provider's data about a person. ``empty_source`` describes a valid source
    with zero top-level records, not a corrupt or zero-byte file.
    """

    records_seen: int
    records_emitted: int
    records_skipped: int
    skipped_by_reason: Mapping[str, int]
    warning_codes: Mapping[str, int]
    empty_source: bool

    def __post_init__(self) -> None:
        """Ensure counts, skip reasons, and the empty flag agree."""
        if self.records_skipped != sum(self.skipped_by_reason.values()):
            raise ValueError("records_skipped must equal the sum of skipped_by_reason")
        _validate_record_counts(self.records_seen, self.records_emitted, self.records_skipped)
        if self.empty_source != (self.records_seen == 0):
            raise ValueError("empty_source must match whether records_seen is zero")


@dataclass(frozen=True, slots=True)
class ImportReport:
    """Summarize one source attempt without carrying any record payloads.

    ``records_emitted`` means the adapter produced records for downstream
    normalization; it does not assert that anything was saved to a database.
    The report's issues must contain safe diagnostics only.
    """

    status: ImportStatus
    source_file: str
    detected_format: str | None
    records_seen: int
    records_emitted: int
    records_skipped: int
    warnings: tuple[ImportIssue, ...] = ()
    errors: tuple[ImportIssue, ...] = ()
    empty_source: bool = False

    def __post_init__(self) -> None:
        """Prevent a report from presenting internally inconsistent totals."""
        _validate_record_counts(self.records_seen, self.records_emitted, self.records_skipped)
        if self.empty_source != (self.records_seen == 0):
            raise ValueError("empty_source must match whether records_seen is zero")


def _validate_record_counts(records_seen: int, records_emitted: int, records_skipped: int) -> None:
    """Require non-negative totals where every record has one outcome.

    Keeping this invariant in one helper ensures run stats, coverage, and final
    reports all use the same accounting rule.
    """
    counts = (records_seen, records_emitted, records_skipped)
    if any(count < 0 for count in counts):
        raise ValueError("record counts must not be negative")
    if records_emitted + records_skipped != records_seen:
        raise ValueError("every seen record must be emitted or skipped")


def canonical_payload_digest(payload: JSONValue) -> str:
    """Return a stable digest of a parsed JSON value, independent of whitespace.

    This is a content fingerprint, not a provider record ID or a complete
    idempotency policy. Object-key order and source JSON whitespace do not
    affect the digest. Duplicate JSON object keys must be rejected by the
    decoder before calling this function because their meaning is ambiguous.
    """
    canonical_bytes = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return f"sha256:{hashlib.sha256(canonical_bytes).hexdigest()}"


class ProviderAdapter(Protocol):
    """Contract implemented by one provider-and-export-type adapter.

    A ``Protocol`` describes the methods an adapter must provide without
    forcing adapters to inherit from a base class. This keeps provider
    implementations independently testable and loosely coupled.

    Think of an adapter as a provider/category-specific translator. The input
    boundary handles reading bytes and decoding JSON; the adapter knows what
    this provider's JSON structures mean and turns matching records into
    provenance-bearing source records. A later normalizer maps those records
    into OpenTrace's provider-neutral model.

    The caller performs bounded, safe input access and JSON decoding. The
    adapter receives a bounded prefix for content-based detection, then the
    decoded document for structural validation and per-record iteration. It
    never opens files or ZIP members and never persists records. Folder and
    ZIP selection are orchestration/container concerns, not adapter duties.
    """

    provider: str
    export_type: str
    parser_version: str

    def detect(self, source: SourceDescriptor, prefix: bytes) -> DetectionResult:
        """Identify format from safe metadata/content, not extension alone.

        ``prefix`` is deliberately bounded by the caller so format detection
        cannot cause an adapter to read an arbitrarily large source.
        """
        ...

    def validate(self, source: SourceDescriptor, document: JSONValue) -> ValidationResult:
        """Check document-level shape and return payload-free diagnostics.

        This method does not normalize or persist records; those responsibilities
        belong to later pipeline stages.
        """
        ...

    def iter_records(
        self,
        source: SourceDescriptor,
        document: JSONValue,
    ) -> Iterator[RecordOutcome]:
        """Yield one outcome per input record in source order.

        An iterator avoids building a second full list of records. A malformed
        record can be represented as a skip while allowing later records to be
        considered; unrecoverable document errors belong in validation.
        """
        ...

    def describe_coverage(self, stats: AdapterRunStats) -> CoverageDescription:
        """Turn aggregate outcomes into an understandable coverage summary.

        The adapter explains its own record semantics; the caller remains
        responsible for assembling the overall import report.
        """
        ...
