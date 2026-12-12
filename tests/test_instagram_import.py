"""Synthetic tests for the first two Instagram source families and local graph."""

import json
from pathlib import Path

from opentrace.instagram.adapters import parse_instagram_json
from opentrace.instagram.input import InputRejected, decode_json

FIXTURES = Path(__file__).parent / "fixtures" / "instagram"


def load_fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def test_platform_reported_advertisers_and_categories_keep_evidence_classes() -> None:
    advertisers = parse_instagram_json(
        "advertisers_using_your_activity_or_information.json",
        json.loads(load_fixture("advertisers_using_your_activity_or_information.json")),
    )
    categories = parse_instagram_json(
        "other_categories_used_to_reach_you.json",
        json.loads(load_fixture("other_categories_used_to_reach_you.json")),
    )

    assert advertisers.status == "success"
    assert [record.kind for record in advertisers.records] == [
        "advertiser",
        "advertiser",
        "advertiser",
    ]
    assert all(record.evidence_class == "platform_reported" for record in advertisers.records)
    assert {record.name for record in categories.records} == {
        "Home gardening",
        "Photography",
        "Travel",
        "Home cooking",
    }
    assert all(record.evidence_class == "platform_reported" for record in categories.records)
    assert advertisers.records[0].source_locator == "section:0/advertiser:0"


def test_saved_posts_are_observed_activity_and_ignore_caption_and_url() -> None:
    parsed = parse_instagram_json("saved_posts.json", json.loads(load_fixture("saved_posts.json")))

    assert parsed.status == "success"
    assert parsed.seen == 4
    assert len(parsed.records) == 4
    assert all(record.kind == "saved_post" for record in parsed.records)
    assert all(record.evidence_class == "observed_activity" for record in parsed.records)
    assert {record.name for record in parsed.records} == {
        "Balcony gardening for beginners",
        "A guide to urban gardening",
        "Street photography at night",
        "Weekend landscape photography",
    }
    assert "Caption" not in repr(parsed.records)
    assert "example.invalid" not in repr(parsed.records)


def test_adapter_rejects_unsupported_filename_and_wrong_root() -> None:
    unsupported = parse_instagram_json("messages.json", [])
    wrong_root = parse_instagram_json("saved_posts.json", {"unexpected": []})

    assert not unsupported.accepted
    assert unsupported.issues == ("unsupported_file",)
    assert not wrong_root.accepted
    assert wrong_root.issues == ("unexpected_root",)


def test_record_ids_are_stable_for_same_export_and_record_order() -> None:
    first = parse_instagram_json("saved_posts.json", json.loads(load_fixture("saved_posts.json")))
    repeated = parse_instagram_json(
        "saved_posts.json", json.loads(load_fixture("saved_posts.json"))
    )

    assert [record.record_id for record in first.records] == [
        record.record_id for record in repeated.records
    ]
    assert all(record.timestamp_precision == "unix_seconds" for record in first.records)
    assert all(record.timestamp_timezone == "UTC" for record in first.records)


def test_malformed_saved_record_is_counted_as_partial_without_payload_diagnostics() -> None:
    parsed = parse_instagram_json(
        "saved_posts.json",
        [{"label_values": []}, "private raw string"],
    )

    assert parsed.status == "partial"
    assert parsed.seen == 2
    assert parsed.skipped == 1
    assert "private raw string" not in repr(parsed)


def test_malformed_platform_vector_entry_is_counted_as_partial() -> None:
    parsed = parse_instagram_json(
        "other_categories_used_to_reach_you.json",
        {"label_values": [{"label": "Name", "vec": [None]}]},
    )

    assert parsed.status == "rejected"
    assert parsed.seen == 1
    assert parsed.skipped == 1
    assert parsed.records == ()
    assert parsed.issues == ("malformed_vector_entry",)


def test_missing_or_non_list_platform_vectors_are_rejected_but_empty_vector_is_valid() -> None:
    filename = "other_categories_used_to_reach_you.json"
    missing = parse_instagram_json(filename, {"label_values": [{"label": "Name"}]})
    wrong_type = parse_instagram_json(
        filename, {"label_values": [{"label": "Name", "vec": "not-a-list"}]}
    )
    explicitly_empty = parse_instagram_json(
        filename, {"label_values": [{"label": "Name", "vec": []}]}
    )

    assert missing.status == "rejected"
    assert missing.issues == ("malformed_vector",)
    assert wrong_type.status == "rejected"
    assert wrong_type.issues == ("malformed_vector",)
    assert explicitly_empty.status == "success"
    assert explicitly_empty.records == ()
    assert explicitly_empty.issues == ()

    malformed_advertiser = parse_instagram_json(
        "advertisers_using_your_activity_or_information.json",
        {
            "label_values": [
                {
                    "label": (
                        "Advertisers that have uploaded an audience list containing entries "
                        "that were matched to your Instagram profile"
                    ),
                    "vec": None,
                }
            ]
        },
    )
    assert malformed_advertiser.status == "rejected"
    assert malformed_advertiser.issues == ("malformed_vector",)


def test_mixed_valid_and_malformed_platform_vector_is_partial() -> None:
    parsed = parse_instagram_json(
        "other_categories_used_to_reach_you.json",
        {"label_values": [{"label": "Name", "vec": [{"value": "Photography"}, None]}]},
    )

    assert parsed.status == "partial"
    assert [record.name for record in parsed.records] == ["Photography"]
    assert parsed.seen == 2
    assert parsed.skipped == 1
    assert parsed.issues == ("malformed_vector_entry",)


def test_decoder_rejects_duplicate_keys_and_invalid_documents() -> None:
    try:
        decode_json(b'{"key":1,"key":2}')
    except InputRejected as error:
        assert str(error) == "duplicate_json_key"
    else:
        raise AssertionError("duplicate keys must be rejected")

    try:
        decode_json(b"{broken")
    except InputRejected as error:
        assert str(error) == "invalid_json"
    else:
        raise AssertionError("invalid JSON must be rejected")
