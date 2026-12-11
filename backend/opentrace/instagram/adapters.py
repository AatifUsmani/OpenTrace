"""Defensive adapters for two observed Instagram export families."""

from __future__ import annotations

import hashlib
import json
from pathlib import PurePosixPath
from typing import Any

from opentrace.instagram.models import InstagramRecord, ParseResult

PARSER_VERSION = "instagram-v1"
ADVERTISER_FILE = "advertisers_using_your_activity_or_information.json"
AD_CATEGORY_FILE = "other_categories_used_to_reach_you.json"
SAVED_POSTS_FILE = "saved_posts.json"
SUPPORTED_FILES = {ADVERTISER_FILE, AD_CATEGORY_FILE, SAVED_POSTS_FILE}
ADVERTISER_SECTIONS = {
    (
        "Advertisers that have uploaded an audience list containing entries that were matched "
        "to your Instagram profile"
    ),
    (
        "Advertisers who have uploaded an audience list that was matched to your profile based "
        "on interactions you may have had with the advertiser's website, app or store"
    ),
    "Advertisers whose store you visited",
}


def _digest(value: Any) -> str:
    canonical = json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _safe_name(source_file: str) -> str:
    """Accept only a supported basename; never retain an uploaded host path."""
    name = PurePosixPath(source_file.replace("\\", "/")).name
    if name not in SUPPORTED_FILES:
        raise ValueError("unsupported Instagram source file")
    return name


def _values_from_vectors(section: dict[str, Any]) -> list[str | None] | None:
    vectors = section.get("vec")
    if not isinstance(vectors, list):
        return None
    values: list[str | None] = []
    for item in vectors:
        if isinstance(item, dict) and isinstance(item.get("value"), str):
            value = item["value"].strip()
            values.append(value or None)
        else:
            values.append(None)
    return values


def parse_instagram_json(source_file: str, document: Any) -> ParseResult:
    """Detect, validate, and normalize one supported Instagram JSON file.

    This is deliberately not a generic JSON importer. Unknown fields and raw
    records are not copied into the canonical model or diagnostics.
    """
    try:
        name = _safe_name(source_file)
    except ValueError:
        return ParseResult("unsupported.json", None, False, (), 0, 0, ("unsupported_file",))

    if name == SAVED_POSTS_FILE:
        return _parse_saved_posts(name, document)
    if name == ADVERTISER_FILE:
        return _parse_advertisers(name, document)
    if name == AD_CATEGORY_FILE:
        return _parse_ad_categories(name, document)
    return ParseResult(name, None, False, (), 0, 0, ("unsupported_file",))


def _source_record(
    *,
    kind: str,
    evidence: str,
    source: str,
    locator: str,
    payload: Any,
    fingerprint: str,
    occurred_at: int | None = None,
    name: str | None = None,
    relationship: str | None = None,
) -> InstagramRecord:
    stable_input = f"instagram\0{fingerprint}\0{source}\0{locator}\0{_digest(payload)}"
    record_id = hashlib.sha256(stable_input.encode("utf-8")).hexdigest()
    return InstagramRecord(
        record_id=record_id,
        kind=kind,  # type: ignore[arg-type]
        evidence_class=evidence,  # type: ignore[arg-type]
        source_file=source,
        source_locator=locator,
        export_fingerprint=f"sha256:{fingerprint}",
        payload_digest=f"sha256:{_digest(payload)}",
        parser_version=PARSER_VERSION,
        occurred_at=occurred_at,
        timestamp_precision="unix_seconds" if occurred_at is not None else None,
        timestamp_timezone="UTC" if occurred_at is not None else None,
        name=name,
        relationship=relationship,
    )


def _parse_saved_posts(source: str, document: Any) -> ParseResult:
    format_id = "instagram.saved_posts.v1"
    if not isinstance(document, list):
        return ParseResult(source, format_id, False, (), 0, 0, ("unexpected_root",))

    fingerprint = _digest(document)
    records: list[InstagramRecord] = []
    skipped = 0
    for index, item in enumerate(document):
        locator = f"record:{index}"
        if not isinstance(item, dict) or not isinstance(item.get("label_values"), list):
            skipped += 1
            continue
        timestamp = item.get("timestamp")
        if isinstance(timestamp, bool) or not isinstance(timestamp, int) or timestamp < 0:
            timestamp = None
        title = None
        for field in item["label_values"]:
            if isinstance(field, dict) and field.get("label") == "Title":
                value = field.get("value")
                if isinstance(value, str) and value.strip():
                    title = value.strip()[:500]
                break
        records.append(
            _source_record(
                kind="saved_post",
                evidence="observed_activity",
                source=source,
                locator=locator,
                payload=item,
                fingerprint=fingerprint,
                occurred_at=timestamp,
                name=title,
            )
        )
    return ParseResult(source, format_id, True, tuple(records), len(document), skipped)


def _parse_advertisers(source: str, document: Any) -> ParseResult:
    format_id = "instagram.advertisers.v1"
    if not isinstance(document, dict) or not isinstance(document.get("label_values"), list):
        return ParseResult(source, format_id, False, (), 0, 0, ("unexpected_root",))

    fingerprint = _digest(document)
    records: list[InstagramRecord] = []
    seen = 0
    skipped = 0
    issues: list[str] = []
    for section_index, section in enumerate(document["label_values"]):
        if not isinstance(section, dict) or section.get("label") not in ADVERTISER_SECTIONS:
            continue
        values = _values_from_vectors(section)
        if values is None:
            seen += 1
            skipped += 1
            issues.append("malformed_vector")
            continue
        for value_index, name in enumerate(values):
            seen += 1
            if name is None:
                skipped += 1
                issues.append("malformed_vector_entry")
                continue
            locator = f"section:{section_index}/advertiser:{value_index}"
            records.append(
                _source_record(
                    kind="advertiser",
                    evidence="platform_reported",
                    source=source,
                    locator=locator,
                    payload={"section": section["label"], "value": name},
                    fingerprint=fingerprint,
                    name=name[:500],
                    relationship=section["label"],
                )
            )
    # Valid empty advertiser arrays are meaningful and are not an error.
    return ParseResult(source, format_id, True, tuple(records), seen, skipped, tuple(issues))


def _parse_ad_categories(source: str, document: Any) -> ParseResult:
    format_id = "instagram.ad_categories.v1"
    if not isinstance(document, dict) or not isinstance(document.get("label_values"), list):
        return ParseResult(source, format_id, False, (), 0, 0, ("unexpected_root",))

    fingerprint = _digest(document)
    records: list[InstagramRecord] = []
    seen = 0
    skipped = 0
    issues: list[str] = []
    for section_index, section in enumerate(document["label_values"]):
        if not isinstance(section, dict) or section.get("label") != "Name":
            continue
        values = _values_from_vectors(section)
        if values is None:
            seen += 1
            skipped += 1
            issues.append("malformed_vector")
            continue
        for value_index, category in enumerate(values):
            seen += 1
            if category is None:
                skipped += 1
                issues.append("malformed_vector_entry")
                continue
            locator = f"section:{section_index}/category:{value_index}"
            records.append(
                _source_record(
                    kind="ad_category",
                    evidence="platform_reported",
                    source=source,
                    locator=locator,
                    payload={"value": category},
                    fingerprint=fingerprint,
                    name=category[:500],
                    relationship="platform-reported category",
                )
            )
    return ParseResult(source, format_id, True, tuple(records), seen, skipped, tuple(issues))
