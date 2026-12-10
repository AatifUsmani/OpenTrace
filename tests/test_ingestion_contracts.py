"""Tests for the provider-neutral ingestion contracts."""

import pytest

from opentrace.ingestion.contracts import (
    CoverageDescription,
    DetectionResult,
    ImportIssue,
    IssueSeverity,
    ParsedSourceRecord,
    RecordOutcome,
    SourceEnvelope,
    canonical_payload_digest,
)


@pytest.mark.parametrize(
    ("supported", "format_id", "reason_code"),
    [
        (True, "instagram.ads_viewed", None),
        (False, None, "unsupported_format"),
    ],
)
def test_detection_result_accepts_consistent_states(
    supported: bool,
    format_id: str | None,
    reason_code: str | None,
) -> None:
    """A positive match and a negative match each have one clear shape."""
    result = DetectionResult(
        supported=supported,
        format_id=format_id,
        reason_code=reason_code,
    )

    assert result.supported is supported


@pytest.mark.parametrize(
    ("supported", "format_id", "reason_code"),
    [
        (True, None, None),
        (True, "instagram.ads_viewed", "ambiguous"),
        (False, "instagram.ads_viewed", None),
        (False, None, None),
    ],
)
def test_detection_result_rejects_inconsistent_states(
    supported: bool,
    format_id: str | None,
    reason_code: str | None,
) -> None:
    """Contradictory matches should fail when the result is constructed."""
    with pytest.raises(ValueError):
        DetectionResult(
            supported=supported,
            format_id=format_id,
            reason_code=reason_code,
        )


def test_record_outcome_requires_exactly_one_result() -> None:
    """Every record must be either emitted or skipped, never both/neither."""
    issue = ImportIssue(
        code="invalid_record_shape",
        message="Record was skipped because its shape was invalid.",
        source_file="ads_viewed.json",
        severity=IssueSeverity.WARNING,
        source_locator="record:0",
    )

    with pytest.raises(ValueError):
        RecordOutcome()

    with pytest.raises(ValueError):
        RecordOutcome(issue=issue, record=_synthetic_record())

    assert RecordOutcome(issue=issue).issue == issue
    assert RecordOutcome(record=_synthetic_record()).record is not None


def test_payload_digest_is_stable_across_key_order_and_json_whitespace() -> None:
    """Equivalent parsed JSON gets the same digest despite formatting order."""
    first = {"caption": "synthetic café", "timestamp": 123, "nested": {"b": 2, "a": 1}}
    reordered = {"nested": {"a": 1, "b": 2}, "timestamp": 123, "caption": "synthetic café"}

    assert canonical_payload_digest(first) == canonical_payload_digest(reordered)


def test_payload_digest_changes_when_payload_changes() -> None:
    """A changed source value changes the content fingerprint."""
    original = {"label": "Synthetic label", "timestamp": 123}
    changed = {"label": "Synthetic label", "timestamp": 124}

    assert canonical_payload_digest(original) != canonical_payload_digest(changed)


def test_payload_digest_rejects_non_finite_numbers() -> None:
    """NaN and infinities are outside interoperable JSON and must not hash."""
    with pytest.raises(ValueError):
        canonical_payload_digest({"value": float("nan")})


def test_parsed_record_repr_does_not_expose_payload() -> None:
    """Debug representations must not accidentally print the private payload."""
    record = _synthetic_record()
    rendered = repr(record)

    assert "synthetic-private-caption" not in rendered
    assert "payload=" not in rendered
    assert "SourceEnvelope" in rendered


def test_coverage_description_rejects_inconsistent_counts() -> None:
    """Coverage totals must account for every seen record exactly once."""
    with pytest.raises(ValueError, match="records_skipped"):
        CoverageDescription(
            records_seen=2,
            records_emitted=1,
            records_skipped=1,
            skipped_by_reason={"invalid_record_shape": 0},
            warning_codes={},
            empty_source=False,
        )

    with pytest.raises(ValueError, match="every seen record"):
        CoverageDescription(
            records_seen=2,
            records_emitted=2,
            records_skipped=1,
            skipped_by_reason={"invalid_record_shape": 1},
            warning_codes={},
            empty_source=False,
        )


def _synthetic_record() -> ParsedSourceRecord:
    """Build a synthetic envelope/payload pair without using private exports."""
    return ParsedSourceRecord(
        envelope=SourceEnvelope(
            provider="instagram",
            export_type="ads_viewed",
            schema_variant=None,
            source_file="ads_viewed.json",
            source_locator="record:0",
            source_record_id=None,
            raw_timestamp=123,
            timestamp_present=True,
            payload_digest="sha256:synthetic",
            parser_version="0.1.0",
        ),
        payload={"caption": "synthetic-private-caption", "timestamp": 123},
    )
