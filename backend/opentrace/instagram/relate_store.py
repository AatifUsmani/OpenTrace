"""Small Relate repository; each operation opens the same persistent local store."""

from __future__ import annotations

from collections.abc import Iterable
from copy import deepcopy
from pathlib import Path
import re
from threading import RLock

import relate

from opentrace.instagram.models import InstagramRecord

LABELS = {"ad_category": "AdInterest", "advertiser": "Advertiser", "saved_post": "SavedItem"}
USER_EDGES = {
    "ad_category": "HAS_AD_INTEREST",
    "advertiser": "HAS_ADVERTISER_RECORD",
    "saved_post": "SAVED",
}


class RelateStore:
    """Use a stable directory-backed Relate path, not an in-memory connection."""

    def __init__(self, path: Path) -> None:
        self.path = path.expanduser().resolve()
        self._lock = RLock()
        self._data_revision = 0
        self._thematic_overlaps_cache: dict[str, object] | None = None

    def _connect(self):
        """Create the parent and open the persistent store at its configured path."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        return relate.connect(str(self.path))

    def import_records(self, records: Iterable[InstagramRecord]) -> int:
        """Idempotently upsert canonical nodes and their source evidence edges."""
        written = 0
        with self._lock:
            connection = self._connect()
            connection.autocommit = False
            try:
                for record in records:
                    label = LABELS[record.kind]
                    edge = USER_EDGES[record.kind]
                    connection.execute(
                        "MERGE (u:User {id: $user_id}) "
                        "MERGE (s:SourceRecord {id: $source_id}) "
                        "SET s.source_file = $source_file, s.locator = $locator, "
                        "s.evidence_class = $evidence, s.payload_digest = $digest, "
                        "s.export_fingerprint = $export_fingerprint, "
                        "s.parser_version = $parser_version "
                        f"MERGE (n:{label} {{id: $record_id}}) "
                        "SET n.name = $name, n.relationship = $relationship, "
                        "n.occurred_at = $occurred_at, "
                        "n.timestamp_precision = $timestamp_precision, "
                        "n.timestamp_timezone = $timestamp_timezone, "
                        "n.evidence_class = $evidence "
                        f"MERGE (u)-[:{edge}]->(n) "
                        "MERGE (n)-[:SUPPORTED_BY]->(s)",
                        {
                            "user_id": "local-user",
                            "source_id": f"source:{record.record_id}",
                            "source_file": record.source_file,
                            "locator": record.source_locator,
                            "evidence": record.evidence_class,
                            "digest": record.payload_digest,
                            "export_fingerprint": record.export_fingerprint,
                            "parser_version": record.parser_version,
                            "record_id": record.record_id,
                            "name": record.name,
                            "relationship": record.relationship,
                            "occurred_at": record.occurred_at,
                            "timestamp_precision": record.timestamp_precision,
                            "timestamp_timezone": record.timestamp_timezone,
                        },
                    )
                    written += 1
                connection.commit()
                self._data_revision += 1
                self._thematic_overlaps_cache = None
            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()
        return written

    def summary(self) -> dict[str, int]:
        """Return locally calculated graph counts without exposing record values."""
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "MATCH (n) RETURN labels(n) AS labels, count(n) AS count"
                ).fetchall()
            finally:
                connection.close()
        result = {"ad_categories": 0, "advertisers": 0, "saved_posts": 0, "source_records": 0}
        for row in rows:
            labels = row.get("labels", [])
            count = int(row.get("count", 0))
            if "AdInterest" in labels:
                result["ad_categories"] += count
            elif "Advertiser" in labels:
                result["advertisers"] += count
            elif "SavedItem" in labels:
                result["saved_posts"] += count
            elif "SourceRecord" in labels:
                result["source_records"] += count
        return result

    def evidence_for(self, record_id: str) -> dict[str, object] | None:
        """Traverse a canonical graph node to its source locator and evidence class."""
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "MATCH (n)-[:SUPPORTED_BY]->(s:SourceRecord) "
                    "WHERE n.id = $record_id "
                    "RETURN n.id AS record_id, labels(n) AS labels, n.name AS name, "
                    "n.evidence_class AS evidence_class, s.source_file AS source_file, "
                    "s.locator AS source_locator, s.payload_digest AS payload_digest",
                    {"record_id": record_id},
                ).fetchall()
            finally:
                connection.close()
        return dict(rows[0]) if rows else None

    def insights(self) -> list[dict[str, object]]:
        """Return a deterministic saved-item count and source-backed record samples."""
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "MATCH (u:User)-[:SAVED]->(n:SavedItem)-[:SUPPORTED_BY]->(s:SourceRecord) "
                    "RETURN n.id AS record_id, n.name AS name, "
                    "n.occurred_at AS occurred_at, "
                    "s.source_file AS source_file, s.locator AS source_locator, "
                    "s.payload_digest AS payload_digest "
                    "ORDER BY n.occurred_at DESC, n.id LIMIT 20"
                ).fetchall()
                count_rows = connection.execute(
                    "MATCH (:User)-[:SAVED]->(n:SavedItem) RETURN count(n) AS count"
                ).fetchall()
            finally:
                connection.close()
        count = int(count_rows[0].get("count", 0)) if count_rows else 0
        if count == 0:
            return []
        return [
            {
                "id": "saved-post-count",
                "title": "Saved posts in this import",
                "evidence_class": "calculated",
                "count": count,
                "method": (
                    "Count of distinct imported saved-post records in the local Relate graph."
                ),
                "evidence": [dict(row) for row in rows],
                "limitation": (
                    "This describes exported saved-post records, not all posts viewed or "
                    "Instagram activity."
                ),
            }
        ]

    def ad_profile(self) -> list[dict[str, object]]:
        """Traverse platform-reported ad records to their source evidence."""
        output: list[dict[str, object]] = []
        queries = (
            "MATCH (:User)-[:HAS_AD_INTEREST]->(n:AdInterest)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "RETURN 'ad_category' AS kind, n.id AS record_id, n.name AS name, "
            "n.relationship AS relationship, "
            "n.evidence_class AS evidence_class, s.source_file AS source_file, "
            "s.locator AS source_locator LIMIT 100",
            "MATCH (:User)-[:HAS_ADVERTISER_RECORD]->(n:Advertiser) "
            "-[:SUPPORTED_BY]->(s:SourceRecord) "
            "RETURN 'advertiser' AS kind, n.id AS record_id, n.name AS name, "
            "n.relationship AS relationship, "
            "n.evidence_class AS evidence_class, s.source_file AS source_file, "
            "s.locator AS source_locator LIMIT 100",
        )
        with self._lock:
            connection = self._connect()
            try:
                for query in queries:
                    output.extend(dict(row) for row in connection.execute(query).fetchall())
            finally:
                connection.close()
        return output

    def thematic_overlaps(self) -> dict[str, object]:
        """Calculate exact shared-word candidates between saved posts and ad records."""
        with self._lock:
            if self._thematic_overlaps_cache is not None:
                return deepcopy(self._thematic_overlaps_cache)
            revision = self._data_revision
        queries = (
            (
                "ad_category",
                "MATCH (n:AdInterest)-[:SUPPORTED_BY]->(s:SourceRecord) "
                "RETURN 'ad_category' AS kind, n.id AS record_id, n.name AS name, "
                "n.evidence_class AS evidence_class, s.source_file AS source_file, "
                "s.locator AS source_locator LIMIT 100",
            ),
            (
                "advertiser",
                "MATCH (n:Advertiser)-[:SUPPORTED_BY]->(s:SourceRecord) "
                "RETURN 'advertiser' AS kind, n.id AS record_id, n.name AS name, "
                "n.evidence_class AS evidence_class, s.source_file AS source_file, "
                "s.locator AS source_locator LIMIT 100",
            ),
            (
                "saved_post",
                "MATCH (n:SavedItem)-[:SUPPORTED_BY]->(s:SourceRecord) "
                "RETURN 'saved_post' AS kind, n.id AS record_id, n.name AS name, "
                "n.evidence_class AS evidence_class, s.source_file AS source_file, "
                "s.locator AS source_locator LIMIT 100",
            ),
        )
        with self._lock:
            connection = self._connect()
            try:
                grouped = {
                    kind: [dict(row) for row in connection.execute(query).fetchall()]
                    for kind, query in queries
                }
            finally:
                connection.close()

        def terms(name: object) -> set[str]:
            if not isinstance(name, str):
                return set()
            stop_words = {
                "about",
                "after",
                "also",
                "from",
                "have",
                "into",
                "that",
                "this",
                "with",
                "your",
            }
            return {
                word
                for word in re.findall(r"[a-z0-9]+", name.casefold())
                if len(word) >= 4 and word not in stop_words
            }

        candidates: list[dict[str, object]] = []
        supporting: dict[str, dict[str, object]] = {}
        for saved in grouped["saved_post"]:
            saved_terms = terms(saved.get("name"))
            if not saved_terms:
                continue
            for kind in ("ad_category", "advertiser"):
                for ad_record in grouped[kind]:
                    shared_terms = sorted(saved_terms & terms(ad_record.get("name")))
                    if not shared_terms:
                        continue
                    candidates.append(
                        {
                            "saved_post": saved["record_id"],
                            "ad_record": ad_record["record_id"],
                            "ad_record_kind": kind,
                            "shared_terms": shared_terms,
                        }
                    )
                    supporting[str(saved["record_id"])] = saved
                    supporting[str(ad_record["record_id"])] = ad_record
                    if len(candidates) >= 100:
                        break
                if len(candidates) >= 100:
                    break
            if len(candidates) >= 100:
                break

        result: dict[str, object] = {
            "evidence_class": "calculated",
            "method": (
                "Exact case-insensitive shared words (at least four characters) in record names."
            ),
            "limitation": (
                "A text overlap is only a candidate for exploration. It does not show that a saved "
                "post caused an ad category, that an advertiser used the post, or why an ad was "
                "delivered."
            ),
            "candidates": candidates,
            "records": list(supporting.values()),
        }
        with self._lock:
            if self._data_revision == revision:
                self._thematic_overlaps_cache = deepcopy(result)
        return result

    def graph(self) -> dict[str, list[dict[str, object]]]:
        """Return a bounded curated graph with one-hop evidence nodes."""
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "MATCH (u:User)-[r]->(n)-[:SUPPORTED_BY]->(s:SourceRecord) "
                    "RETURN u.id AS user_id, n.id AS record_id, labels(n) AS labels, "
                    "n.name AS name, type(r) AS relationship, "
                    "n.evidence_class AS evidence_class, s.id AS source_id, "
                    "s.source_file AS source_file, s.locator AS source_locator "
                    "ORDER BY n.id LIMIT 100"
                ).fetchall()
            finally:
                connection.close()
        nodes: dict[str, dict[str, object]] = {}
        edges: list[dict[str, object]] = []
        for row in rows:
            user_id = str(row["user_id"])
            record_id = str(row["record_id"])
            nodes[user_id] = {"id": user_id, "label": "Your data", "kind": "User"}
            labels = row["labels"]
            nodes[record_id] = {
                "id": record_id,
                "label": row.get("name") or (labels[0] if labels else "Record"),
                "kind": labels[0] if labels else "Record",
                "evidence_class": row.get("evidence_class"),
            }
            edges.append({"source": user_id, "target": record_id, "label": row["relationship"]})
            source_id = str(row["source_id"])
            nodes[source_id] = {
                "id": source_id,
                "label": f"{row['source_file']} · {row['source_locator']}",
                "kind": "SourceRecord",
                "evidence_class": "source_evidence",
            }
            edges.append(
                {
                    "source": record_id,
                    "target": source_id,
                    "label": "SUPPORTED_BY",
                }
            )
        return {"nodes": list(nodes.values()), "edges": edges}
