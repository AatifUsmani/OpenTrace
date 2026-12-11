"""Small canonical records for the first supported Instagram categories."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

EvidenceClass = Literal["platform_reported", "observed_activity"]


@dataclass(frozen=True, slots=True)
class InstagramRecord:
    """A minimal graph-ready record with source provenance and no raw payload."""

    record_id: str
    kind: Literal["ad_category", "advertiser", "saved_post"]
    evidence_class: EvidenceClass
    source_file: str
    source_locator: str
    export_fingerprint: str
    payload_digest: str
    parser_version: str
    occurred_at: int | None = None
    timestamp_precision: str | None = None
    timestamp_timezone: str | None = None
    name: str | None = None
    relationship: str | None = None


@dataclass(frozen=True, slots=True)
class ParseResult:
    """A safe preview of a single source file and the records it would import."""

    source_file: str
    format_id: str | None
    accepted: bool
    records: tuple[InstagramRecord, ...]
    seen: int
    skipped: int
    issues: tuple[str, ...] = ()

    @property
    def status(self) -> str:
        """Return an aggregate status without implying graph persistence."""
        if not self.accepted:
            return "rejected"
        if self.seen and not self.records:
            return "rejected"
        if self.skipped:
            return "partial"
        return "success"
