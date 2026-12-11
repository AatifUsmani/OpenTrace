"""Synthetic integration test for Relate persistence and multi-hop Cypher."""

from pathlib import Path

from scripts.relate_persistence_spike import run_spike


def test_relate_graph_survives_reopen_and_answers_multihop_query(tmp_path: Path) -> None:
    """The synthetic graph remains queryable after its first connection closes."""
    rows = run_spike(tmp_path / "persistent-synthetic-store")

    assert rows == [
        {
            "person_id": "synthetic-user",
            "activity": "saved",
            "content_id": "synthetic-content",
            "topic": "Synthetic Topic",
        }
    ]
