"""Small Relate repository; each operation opens the same persistent local store."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from threading import RLock

import relate

from opentrace.instagram.models import InstagramRecord
from opentrace.instagram.synthetic_demo import THEME_ALIASES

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
                    self._tag_record_themes(connection, record.record_id, record.name)
                    written += 1
                connection.commit()
            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()
        return written

    @staticmethod
    def _tag_record_themes(connection, record_id: str, name: str | None) -> None:
        if not name:
            return
        normalized = name.casefold()
        for theme, aliases in THEME_ALIASES.items():
            if not any(alias in normalized for alias in aliases):
                continue
            connection.execute(
                "MATCH (n {id: $record_id}) "
                "MERGE (c:Concept {id: $concept_id}) "
                "SET c.name = $concept_name "
                "MERGE (n)-[r:EXPRESSES_THEME {concept_id: $concept_id}]->(c) "
                "SET r.origin = 'calculated', "
                "r.method = 'fixed_alias_lexicon_v1', "
                "r.confidence = 1.0, r.explanation = $explanation",
                {
                    "record_id": record_id,
                    "concept_id": theme,
                    "concept_name": theme.replace("_", " "),
                    "explanation": (
                        f"Record name contains a curated alias for {theme.replace('_', ' ')}."
                    ),
                },
            )

    def import_synthetic_records(self, records: Iterable[dict[str, object]]) -> int:
        """Idempotently add a built-in fictional cross-platform bundle to Relate."""
        written = 0
        with self._lock:
            connection = self._connect()
            connection.autocommit = False
            try:
                for record in records:
                    record_id = str(record["record_id"])
                    source_file = str(record["source_file"])
                    locator = str(record["source_locator"])
                    name = str(record["name"])
                    connection.execute(
                        "MERGE (u:User {id: $user_id}) "
                        "MERGE (s:SourceRecord {id: $source_id}) "
                        "SET s.source_file = $source_file, s.locator = $locator, "
                        "s.evidence_class = $evidence, s.synthetic = true "
                        "MERGE (n:DemoRecord {id: $record_id}) "
                        "SET n.name = $name, n.kind = $kind, n.platform = $platform, "
                        "n.occurred_at = $occurred_at, n.evidence_class = $evidence, "
                        "n.synthetic = true "
                        "MERGE (u)-[:HAS_DEMO_RECORD]->(n) "
                        "MERGE (n)-[:SUPPORTED_BY]->(s)",
                        {
                            "user_id": "local-user",
                            "source_id": f"source:{record_id}",
                            "source_file": source_file,
                            "locator": locator,
                            "evidence": str(record["evidence_class"]),
                            "record_id": record_id,
                            "name": name,
                            "kind": str(record["kind"]),
                            "platform": str(record["platform"]),
                            "occurred_at": record.get("occurred_at"),
                        },
                    )
                    self._tag_record_themes(connection, record_id, name)
                    written += 1
                connection.commit()
            except Exception:
                connection.rollback()
                raise
            finally:
                connection.close()
        return written

    def add_ai_suggestion(self, suggestion: dict[str, object]) -> None:
        """Persist a validated AI relationship without changing source records."""
        with self._lock:
            connection = self._connect()
            try:
                connection.execute(
                    "MATCH (a {id: $source_id}), (b {id: $target_id}) "
                    "MERGE (a)-[r:AI_SUGGESTED {id: $id}]->(b) "
                    "SET r.origin = 'ai_suggested', r.method = $method, "
                    "r.model = $model, r.confidence = $confidence, "
                    "r.explanation = $explanation, r.evidence_ids = $evidence_ids, "
                    "r.review_status = coalesce(r.review_status, 'pending')",
                    suggestion,
                )
            finally:
                connection.close()

    def review_ai_suggestion(self, suggestion_id: str, status: str) -> bool:
        if status not in {"accepted", "dismissed"}:
            raise ValueError("invalid_review_status")
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "MATCH ()-[r:AI_SUGGESTED {id: $id}]-() "
                    "SET r.review_status = $status RETURN r.id AS id",
                    {"id": suggestion_id, "status": status},
                ).fetchall()
            finally:
                connection.close()
        return bool(rows)

    def ai_suggestions(self) -> list[dict[str, object]]:
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "MATCH (a)-[r:AI_SUGGESTED]->(b) "
                    "OPTIONAL MATCH (a)-[:SUPPORTED_BY]->(sa:SourceRecord) "
                    "OPTIONAL MATCH (b)-[:SUPPORTED_BY]->(sb:SourceRecord) "
                    "RETURN r.id AS id, a.id AS source_id, a.name AS source_name, "
                    "a.kind AS source_kind, a.platform AS source_platform, "
                    "a.occurred_at AS source_date, a.evidence_class AS source_evidence, "
                    "sa.source_file AS source_file, sa.locator AS source_locator, "
                    "b.id AS target_id, b.name AS target_name, b.kind AS target_kind, "
                    "b.platform AS target_platform, b.occurred_at AS target_date, "
                    "b.evidence_class AS target_evidence, sb.source_file AS target_file, "
                    "sb.locator AS target_locator, r.method AS method, "
                    "r.model AS model, r.confidence AS confidence, "
                    "r.explanation AS explanation, r.evidence_ids AS evidence_ids, "
                    "r.review_status AS review_status ORDER BY r.id LIMIT 50"
                ).fetchall()
            finally:
                connection.close()
        return [dict(row) for row in rows]

    def suggestion_context(self) -> list[dict[str, object]]:
        """Return a bounded set of source-backed activity and ad-profile records."""
        queries = (
            "MATCH (n:DemoRecord)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "WHERE n.kind = 'saved_post' OR n.kind = 'watch_history' "
            "OR n.kind = 'public_activity' OR n.kind = 'product_view' "
            "RETURN n.id AS record_id, n.name AS name, n.kind AS kind, "
            "labels(n) AS labels, n.platform AS platform, "
            "n.occurred_at AS occurred_at, n.evidence_class AS evidence_class, "
            "s.source_file AS source_file, s.locator AS source_locator "
            "ORDER BY n.id LIMIT 20",
            "MATCH (n:SavedItem)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "RETURN n.id AS record_id, n.name AS name, 'saved_post' AS kind, "
            "labels(n) AS labels, 'instagram' AS platform, "
            "n.occurred_at AS occurred_at, n.evidence_class AS evidence_class, "
            "s.source_file AS source_file, s.locator AS source_locator "
            "ORDER BY n.id LIMIT 20",
            "MATCH (n:DemoRecord)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "WHERE n.kind = 'ad_category' OR n.kind = 'advertiser' "
            "RETURN n.id AS record_id, n.name AS name, n.kind AS kind, "
            "labels(n) AS labels, n.platform AS platform, "
            "n.occurred_at AS occurred_at, n.evidence_class AS evidence_class, "
            "s.source_file AS source_file, s.locator AS source_locator "
            "ORDER BY n.id LIMIT 20",
            "MATCH (n:AdInterest)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "RETURN n.id AS record_id, n.name AS name, 'ad_category' AS kind, "
            "labels(n) AS labels, 'instagram' AS platform, "
            "n.occurred_at AS occurred_at, n.evidence_class AS evidence_class, "
            "s.source_file AS source_file, s.locator AS source_locator "
            "ORDER BY n.id LIMIT 20",
            "MATCH (n:Advertiser)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "RETURN n.id AS record_id, n.name AS name, 'advertiser' AS kind, "
            "labels(n) AS labels, 'instagram' AS platform, "
            "n.occurred_at AS occurred_at, n.evidence_class AS evidence_class, "
            "s.source_file AS source_file, s.locator AS source_locator "
            "ORDER BY n.id LIMIT 20",
        )
        with self._lock:
            connection = self._connect()
            try:
                rows = [
                    dict(row)
                    for query in queries
                    for row in connection.execute(query).fetchall()
                    if row.get("name")
                ]
            finally:
                connection.close()
        return rows

    @staticmethod
    def _record_side(record: dict[str, object]) -> str | None:
        labels = record.get("labels", [])
        kind = record.get("kind")
        if (
            kind in {"saved_post", "watch_history", "public_activity", "product_view"}
            or "SavedItem" in labels
        ):
            return "activity"
        if (
            kind in {"ad_category", "advertiser"}
            or "AdInterest" in labels
            or "Advertiser" in labels
        ):
            return "profile"
        return None

    def calculated_connections(self) -> list[dict[str, object]]:
        """Traverse shared concept nodes and return source-cited activity/profile pairs."""
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "MATCH (a)-[:EXPRESSES_THEME]->(c:Concept)<-[:EXPRESSES_THEME]-(b) "
                    "MATCH (a)-[:SUPPORTED_BY]->(sa:SourceRecord) "
                    "MATCH (b)-[:SUPPORTED_BY]->(sb:SourceRecord) "
                    "WHERE a.id <> b.id "
                    "RETURN a.id AS a_id, a.name AS a_name, a.kind AS a_kind, "
                    "labels(a) AS a_labels, a.platform AS a_platform, "
                    "a.occurred_at AS a_date, a.evidence_class AS a_evidence, "
                    "sa.source_file AS a_file, sa.locator AS a_locator, "
                    "b.id AS b_id, b.name AS b_name, b.kind AS b_kind, "
                    "labels(b) AS b_labels, b.platform AS b_platform, "
                    "b.occurred_at AS b_date, b.evidence_class AS b_evidence, "
                    "sb.source_file AS b_file, sb.locator AS b_locator, "
                    "c.id AS concept_id ORDER BY c.id, a.id, b.id LIMIT 3000"
                ).fetchall()
                candidates: dict[str, dict[str, object]] = {}
                for row in rows:
                    left = {key[2:]: value for key, value in row.items() if key.startswith("a_")}
                    right = {key[2:]: value for key, value in row.items() if key.startswith("b_")}
                    left_side, right_side = self._record_side(left), self._record_side(right)
                    if {left_side, right_side} != {"activity", "profile"}:
                        continue
                    activity, profile = (left, right) if left_side == "activity" else (right, left)
                    concept_id = str(row["concept_id"])
                    connection_id = f"calc:{activity['id']}:{profile['id']}:{concept_id}"
                    connection.execute(
                        "MATCH (a {id: $activity_id}), (p {id: $profile_id}) "
                        "MERGE (a)-[r:CALCULATED_MATCH {id: $id}]->(p) "
                        "SET r.origin = 'calculated', r.method = $method, "
                        "r.concept_id = $concept_id, r.confidence = 'lexical_match', "
                        "r.evidence_ids = $evidence_ids, r.explanation = $explanation",
                        {
                            "activity_id": activity["id"],
                            "profile_id": profile["id"],
                            "id": connection_id,
                            "method": "fixed_alias_lexicon_v1",
                            "concept_id": concept_id,
                            "evidence_ids": [activity["id"], profile["id"]],
                            "explanation": (
                                "Both record names match curated aliases for "
                                f"{concept_id.replace('_', ' ')}."
                            ),
                        },
                    )
                    candidates[connection_id] = {
                        "id": connection_id,
                        "origin": "calculated",
                        "method": "fixed_alias_lexicon_v1",
                        "theme": concept_id.replace("_", " "),
                        "confidence": "lexical_match",
                        "explanation": (
                            "Both record names match curated aliases for "
                            f"{concept_id.replace('_', ' ')}."
                        ),
                        "activity": {
                            "record_id": activity["id"],
                            "name": activity["name"],
                            "kind": activity.get("kind") or "saved_post",
                            "platform": activity.get("platform") or "instagram",
                            "occurred_at": activity.get("date"),
                            "evidence_class": activity.get("evidence"),
                            "source_file": activity.get("file"),
                            "source_locator": activity.get("locator"),
                        },
                        "profile": {
                            "record_id": profile["id"],
                            "name": profile["name"],
                            "kind": profile.get("kind")
                            or (
                                "ad_category"
                                if "AdInterest" in profile.get("labels", [])
                                else "advertiser"
                            ),
                            "platform": profile.get("platform") or "instagram",
                            "occurred_at": profile.get("date"),
                            "evidence_class": profile.get("evidence"),
                            "source_file": profile.get("file"),
                            "source_locator": profile.get("locator"),
                        },
                        "evidence_ids": [activity["id"], profile["id"]],
                        "review_status": "calculated",
                    }
            finally:
                connection.close()
        grouped: dict[str, list[dict[str, object]]] = {}
        for candidate in candidates.values():
            grouped.setdefault(str(candidate["theme"]), []).append(candidate)
        balanced: list[dict[str, object]] = []
        themes = sorted(grouped)
        for index in range(max((len(items) for items in grouped.values()), default=0)):
            for theme in themes:
                if index < len(grouped[theme]):
                    balanced.append(grouped[theme][index])
                    if len(balanced) == 100:
                        return balanced
        return balanced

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

    def synthetic_record_count(self) -> int:
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "MATCH (n:DemoRecord) RETURN count(n) AS count"
                ).fetchall()
            finally:
                connection.close()
        return int(rows[0].get("count", 0)) if rows else 0

    def synthetic_activity(self) -> list[dict[str, object]]:
        with self._lock:
            connection = self._connect()
            try:
                rows = connection.execute(
                    "MATCH (n:DemoRecord)-[:SUPPORTED_BY]->(s:SourceRecord) "
                    "WHERE n.kind = 'saved_post' OR n.kind = 'watch_history' "
                    "OR n.kind = 'public_activity' OR n.kind = 'product_view' "
                    "RETURN n.id AS record_id, n.name AS name, n.kind AS kind, "
                    "n.platform AS platform, n.occurred_at AS occurred_at, "
                    "n.evidence_class AS evidence_class, s.source_file AS source_file, "
                    "s.locator AS source_locator ORDER BY n.occurred_at DESC LIMIT 50"
                ).fetchall()
            finally:
                connection.close()
        return [dict(row) for row in rows]

    def activity_records(self) -> list[dict[str, object]]:
        """Return a bounded, source-linked activity slice across selected graph data."""
        queries = (
            "MATCH (n:DemoRecord)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "WHERE n.kind = 'saved_post' OR n.kind = 'watch_history' "
            "OR n.kind = 'public_activity' OR n.kind = 'product_view' "
            "OR n.kind = 'purchase' "
            "RETURN n.id AS record_id, n.name AS name, n.kind AS kind, "
            "n.platform AS platform, n.occurred_at AS occurred_at, "
            "n.evidence_class AS evidence_class, s.source_file AS source_file, "
            "s.locator AS source_locator ORDER BY n.occurred_at DESC LIMIT 60",
            "MATCH (n:SavedItem)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "RETURN n.id AS record_id, n.name AS name, 'saved_post' AS kind, "
            "'instagram' AS platform, n.occurred_at AS occurred_at, "
            "n.evidence_class AS evidence_class, s.source_file AS source_file, "
            "s.locator AS source_locator ORDER BY n.occurred_at DESC LIMIT 40",
        )
        with self._lock:
            connection = self._connect()
            try:
                rows = [
                    dict(row) for query in queries for row in connection.execute(query).fetchall()
                ]
            finally:
                connection.close()
        rows.sort(key=lambda row: str(row.get("occurred_at") or ""), reverse=True)
        return rows[:80]

    def saved_post_summary(self) -> dict[str, object]:
        """Return an exact saved-post count and a bounded source-linked sample."""
        queries = (
            "MATCH (n:DemoRecord)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "WHERE n.kind = 'saved_post' "
            "RETURN n.id AS record_id, n.name AS name, 'saved_post' AS kind, "
            "n.platform AS platform, n.occurred_at AS occurred_at, "
            "n.evidence_class AS evidence_class, s.source_file AS source_file, "
            "s.locator AS source_locator",
            "MATCH (n:SavedItem)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "RETURN n.id AS record_id, n.name AS name, 'saved_post' AS kind, "
            "'instagram' AS platform, n.occurred_at AS occurred_at, "
            "n.evidence_class AS evidence_class, s.source_file AS source_file, "
            "s.locator AS source_locator",
        )
        with self._lock:
            connection = self._connect()
            try:
                records = [
                    dict(row) for query in queries for row in connection.execute(query).fetchall()
                ]
            finally:
                connection.close()
        records.sort(key=lambda row: str(row.get("occurred_at") or ""), reverse=True)
        return {"count": len(records), "records": records[:100]}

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
            "n.relationship AS relationship, false AS synthetic, "
            "n.evidence_class AS evidence_class, s.source_file AS source_file, "
            "s.locator AS source_locator LIMIT 100",
            "MATCH (:User)-[:HAS_ADVERTISER_RECORD]->(n:Advertiser) "
            "-[:SUPPORTED_BY]->(s:SourceRecord) "
            "RETURN 'advertiser' AS kind, n.id AS record_id, n.name AS name, "
            "n.relationship AS relationship, false AS synthetic, "
            "n.evidence_class AS evidence_class, s.source_file AS source_file, "
            "s.locator AS source_locator LIMIT 100",
            "MATCH (n:DemoRecord)-[:SUPPORTED_BY]->(s:SourceRecord) "
            "WHERE n.kind = 'ad_category' OR n.kind = 'advertiser' "
            "RETURN n.kind AS kind, n.id AS record_id, n.name AS name, "
            "null AS relationship, true AS synthetic, n.evidence_class AS evidence_class, "
            "s.source_file AS source_file, s.locator AS source_locator LIMIT 100",
        )
        with self._lock:
            connection = self._connect()
            try:
                for query in queries:
                    output.extend(dict(row) for row in connection.execute(query).fetchall())
            finally:
                connection.close()
        return output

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
        for item in self.calculated_connections():
            activity_id = str(item["activity"]["record_id"])
            profile_id = str(item["profile"]["record_id"])
            for side in ("activity", "profile"):
                record = item[side]
                record_id = str(record["record_id"])
                nodes.setdefault(
                    record_id,
                    {
                        "id": record_id,
                        "label": record.get("name") or "Record",
                        "kind": record.get("kind") or "Record",
                        "evidence_class": record.get("evidence_class"),
                    },
                )
                source_file = record.get("source_file")
                source_locator = record.get("source_locator")
                if not source_file or not source_locator:
                    continue
                source_id = f"source:{record_id}"
                nodes.setdefault(
                    source_id,
                    {
                        "id": source_id,
                        "label": f"{source_file} · {source_locator}",
                        "kind": "SourceRecord",
                        "evidence_class": "source_evidence",
                    },
                )
                if not any(
                    edge["source"] == record_id
                    and edge["target"] == source_id
                    and edge["label"] == "SUPPORTED_BY"
                    for edge in edges
                ):
                    edges.append(
                        {"source": record_id, "target": source_id, "label": "SUPPORTED_BY"}
                    )
            if activity_id in nodes and profile_id in nodes:
                edges.append(
                    {
                        "source": activity_id,
                        "target": profile_id,
                        "label": f"CALCULATED_MATCH · {item['theme']}",
                        "origin": "calculated",
                        "method": item["method"],
                        "confidence": item["confidence"],
                    }
                )
        for item in self.ai_suggestions():
            activity_id = str(item["source_id"])
            profile_id = str(item["target_id"])
            if activity_id in nodes and profile_id in nodes:
                edges.append(
                    {
                        "source": activity_id,
                        "target": profile_id,
                        "label": "AI_SUGGESTED",
                        "origin": "ai_suggested",
                        "method": item["method"],
                        "confidence": item["confidence"],
                        "review_status": item["review_status"],
                    }
                )
        return {"nodes": list(nodes.values()), "edges": edges}
