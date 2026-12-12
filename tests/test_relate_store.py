"""Synthetic tests for the persistent Relate repository."""

import json
from dataclasses import replace
from pathlib import Path

from opentrace.instagram.adapters import parse_instagram_json
from opentrace.instagram.relate_store import RelateStore

FIXTURES = Path(__file__).parent / "fixtures" / "instagram"


def records_for(filename: str):
    document = json.loads((FIXTURES / filename).read_text(encoding="utf-8"))
    parsed = parse_instagram_json(filename, document)
    assert parsed.accepted
    return parsed.records


def test_repeated_import_and_reopen_preserve_graph_counts_and_provenance(tmp_path: Path) -> None:
    path = tmp_path / "app-data" / "opentrace-relate"
    records = records_for("saved_posts.json")
    first_store = RelateStore(path)

    assert first_store.import_records(records) == 4
    assert first_store.import_records(records) == 4
    assert first_store.summary() == {
        "ad_categories": 0,
        "advertisers": 0,
        "saved_posts": 4,
        "source_records": 4,
    }

    reopened = RelateStore(path)
    summary = reopened.summary()
    assert summary["saved_posts"] == 4
    assert summary["source_records"] == 4
    evidence = reopened.evidence_for(records[0].record_id)
    assert evidence is not None
    assert evidence["source_file"] == "saved_posts.json"
    assert evidence["source_locator"] == "record:0"
    assert evidence["evidence_class"] == "observed_activity"


def test_graph_traversal_and_calculated_insight_keep_source_references(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "graph")
    store.import_records(records_for("saved_posts.json"))

    graph = store.graph()
    insight = store.insights()[0]

    assert any(node["kind"] == "SavedItem" for node in graph["nodes"])
    assert any(node["kind"] == "SourceRecord" for node in graph["nodes"])
    assert any(edge["label"] == "SUPPORTED_BY" for edge in graph["edges"])
    assert insight["evidence_class"] == "calculated"
    assert insight["count"] == 4
    assert len(insight["evidence"]) == 4
    assert {item["name"] for item in insight["evidence"]} == {
        "Balcony gardening for beginners",
        "A guide to urban gardening",
        "Street photography at night",
        "Weekend landscape photography",
    }
    assert all(item["occurred_at"] for item in insight["evidence"])
    assert "not all posts viewed" in insight["limitation"]


def test_thematic_overlap_results_are_cached_as_defensive_copies(
    tmp_path: Path, monkeypatch
) -> None:
    store = RelateStore(tmp_path / "graph")
    store.import_records(records_for("saved_posts.json"))
    store.import_records(records_for("other_categories_used_to_reach_you.json"))
    store.import_records(records_for("advertisers_using_your_activity_or_information.json"))
    first = store.thematic_overlaps()
    first["candidates"].clear()

    monkeypatch.setattr(store, "_connect", lambda: (_ for _ in ()).throw(AssertionError()))
    second = store.thematic_overlaps()

    assert second["candidates"]


def test_thematic_overlap_cache_invalidates_after_new_import(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "graph")
    store.import_records(records_for("saved_posts.json"))
    assert store.thematic_overlaps()["candidates"] == []

    store.import_records(records_for("other_categories_used_to_reach_you.json"))
    store.import_records(records_for("advertisers_using_your_activity_or_information.json"))

    overlaps = store.thematic_overlaps()
    assert overlaps["candidates"]
    assert "gardening" in {
        term for candidate in overlaps["candidates"] for term in candidate["shared_terms"]
    }


def test_platform_reported_ad_records_traverse_to_source(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "graph")
    store.import_records(records_for("advertisers_using_your_activity_or_information.json"))
    store.import_records(records_for("other_categories_used_to_reach_you.json"))

    profile = store.ad_profile()

    assert len(profile) == 7
    assert {item["kind"] for item in profile} == {"advertiser", "ad_category"}
    assert all(item["evidence_class"] == "platform_reported" for item in profile)
    assert all(
        item["source_file"]
        in {
            "advertisers_using_your_activity_or_information.json",
            "other_categories_used_to_reach_you.json",
        }
        for item in profile
    )


def test_failed_file_transaction_rolls_back_prior_records(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "graph")
    records = list(records_for("saved_posts.json"))
    records[1] = replace(records[1], kind="unsupported")  # type: ignore[arg-type]

    try:
        store.import_records(records)
    except KeyError:
        pass
    else:
        raise AssertionError("an unsupported record kind should abort the file transaction")

    assert store.summary() == {
        "ad_categories": 0,
        "advertisers": 0,
        "saved_posts": 0,
        "source_records": 0,
    }


def test_large_graph_returns_bounded_records_with_only_connected_evidence(tmp_path: Path) -> None:
    store = RelateStore(tmp_path / "graph")
    base_record = records_for("saved_posts.json")[0]
    records = [replace(base_record, record_id=f"record-{index:03}") for index in range(125)]
    store.import_records(records)

    graph = store.graph()
    node_ids = {node["id"] for node in graph["nodes"]}
    record_nodes = [node for node in graph["nodes"] if node["kind"] == "SavedItem"]
    evidence_nodes = [node for node in graph["nodes"] if node["kind"] == "SourceRecord"]

    assert len(record_nodes) == 100
    assert len(evidence_nodes) == 100
    assert len([edge for edge in graph["edges"] if edge["label"] == "SUPPORTED_BY"]) == 100
    assert all(edge["source"] in node_ids and edge["target"] in node_ids for edge in graph["edges"])
