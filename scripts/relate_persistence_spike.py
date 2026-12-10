"""Prove Relate can persist a small graph and answer a multi-hop query.

This spike uses invented values and a temporary directory. It does not read
Instagram exports or leave a database in the repository.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

import relate


def run_spike(store_path: Path) -> list[dict[str, object]]:
    """Create a synthetic graph, close/reopen it, and query a three-edge path."""
    with relate.connect(str(store_path)) as connection:
        connection.execute(
            "CREATE (:Person {id: $id, name: $name})",
            {"id": "synthetic-user", "name": "Synthetic User"},
        )
        connection.execute(
            "CREATE (:Activity {id: $id, kind: $kind})",
            {"id": "synthetic-activity", "kind": "saved"},
        )
        connection.execute(
            "CREATE (:Content {id: $id, title: $title})",
            {"id": "synthetic-content", "title": "Invented Example"},
        )
        connection.execute(
            "CREATE (:Topic {id: $id, label: $label})",
            {"id": "synthetic-topic", "label": "Synthetic Topic"},
        )
        connection.execute(
            "MATCH (p:Person {id: $person_id}), (a:Activity {id: $activity_id}), "
            "(c:Content {id: $content_id}), (t:Topic {id: $topic_id}) "
            "CREATE (p)-[:DID]->(a)-[:REFERENCES]->(c)-[:TAGGED_AS]->(t)",
            {
                "person_id": "synthetic-user",
                "activity_id": "synthetic-activity",
                "content_id": "synthetic-content",
                "topic_id": "synthetic-topic",
            },
        )

    # Closing above forces the next block to prove disk persistence, not just
    # connection-local or in-memory query behavior.
    with relate.connect(str(store_path)) as reopened:
        cursor = reopened.execute(
            "MATCH (p:Person {id: $person_id})-[:DID]->(a:Activity)"
            "-[:REFERENCES]->(c:Content)-[:TAGGED_AS]->(t:Topic) "
            "RETURN p.id AS person_id, a.kind AS activity, c.id AS content_id, "
            "t.label AS topic",
            {"person_id": "synthetic-user"},
        )
        return [dict(row) for row in cursor.fetchall()]


def main() -> int:
    """Run the persistence proof without leaving a store behind."""
    with tempfile.TemporaryDirectory(prefix="opentrace-relate-spike-") as temporary_dir:
        store_path = Path(temporary_dir) / "synthetic-graph"
        rows = run_spike(store_path)

    expected = [
        {
            "person_id": "synthetic-user",
            "activity": "saved",
            "content_id": "synthetic-content",
            "topic": "Synthetic Topic",
        }
    ]
    if rows != expected:
        raise SystemExit("Relate persistence/multi-hop spike returned an unexpected result")

    print("Relate persistence and multi-hop query: PASS")
    print(f"Synthetic result rows: {len(rows)}")
    print("Temporary graph store removed after verification.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
