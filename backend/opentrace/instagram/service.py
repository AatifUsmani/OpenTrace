"""Orchestrate bounded decoding, source adapters, persistence, and evidence queries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from opentrace.instagram.adapters import parse_instagram_json
from opentrace.instagram.input import InputRejected, decode_json
from opentrace.instagram.local_agent import RelateResearchAgent
from opentrace.instagram.models import ParseResult
from opentrace.instagram.relate_store import RelateStore
from opentrace.instagram.synthetic_demo import synthetic_demo_records


class InstagramService:
    """Use a persistent local Relate store for preview, import, and insights."""

    def __init__(
        self,
        store_path: Path,
        *,
        agent: RelateResearchAgent | None = None,
        ollama_url: str | None = None,
        ollama_model: str | None = None,
        cloud_api_key: str | None = None,
        cloud_model: str | None = None,
        cloud_base_url: str | None = None,
    ) -> None:
        self.store = RelateStore(store_path)
        self.agent = agent or RelateResearchAgent(
            self.store,
            ollama_url=ollama_url,
            model_name=ollama_model,
            cloud_api_key=cloud_api_key,
            cloud_model=cloud_model,
            cloud_base_url=cloud_base_url or "https://api.openai.com/v1",
        )

    @staticmethod
    def preview(filename: str, data: bytes) -> ParseResult:
        """Decode and normalize one selected supported file without writing it."""
        document = decode_json(data)
        return parse_instagram_json(filename, document)

    def import_file(self, filename: str, data: bytes) -> dict[str, Any]:
        """Parse and idempotently persist a supported file, then report coverage."""
        result = self.preview(filename, data)
        if result.status == "rejected":
            return {
                "status": "rejected",
                "source_file": result.source_file,
                "format_id": result.format_id,
                "records_seen": result.seen,
                "records_ready": len(result.records),
                "records_skipped": result.skipped,
                "issues": list(result.issues),
                "records_processed": 0,
                "coverage": self.store.summary(),
            }
        if not result.records:
            return {
                "status": "empty",
                "source_file": result.source_file,
                "format_id": result.format_id,
                "records_seen": result.seen,
                "records_ready": 0,
                "records_skipped": result.skipped,
                "issues": list(result.issues),
                "records_processed": 0,
                "coverage": self.store.summary(),
            }
        written = self.store.import_records(result.records)
        return {
            "status": "imported" if not result.skipped else "partial",
            "source_file": result.source_file,
            "format_id": result.format_id,
            "records_seen": result.seen,
            "records_ready": len(result.records),
            "records_skipped": result.skipped,
            "issues": list(result.issues),
            "records_processed": written,
            "coverage": self.store.summary(),
        }

    def safe_import_file(self, filename: str, data: bytes) -> dict[str, Any]:
        """Return payload-free input errors in the same response shape as imports."""
        try:
            return self.import_file(filename, data)
        except InputRejected as error:
            code = str(error)
            return {
                "status": "rejected",
                "source_file": "unsupported.json",
                "format_id": None,
                "records_seen": 0,
                "records_ready": 0,
                "records_skipped": 0,
                "issues": [code],
                "records_processed": 0,
                "coverage": self.store.summary(),
            }

    def overview(self) -> dict[str, Any]:
        """Return graph-backed coverage and one deterministic evidence-backed insight."""
        synthetic_count = self.store.synthetic_record_count()
        return {
            "coverage": self.store.summary(),
            "ad_profile": self.store.ad_profile(),
            "synthetic_activity": self.store.synthetic_activity(),
            "insights": self.store.insights(),
            "supported_files": [
                "advertisers_using_your_activity_or_information.json",
                "other_categories_used_to_reach_you.json",
                "saved_posts.json",
            ],
            "limitations": [
                "An export may omit information Instagram has about the account.",
                "Saved posts do not represent all posts viewed or feed impressions.",
                "Ad records do not establish why a specific ad was shown.",
            ],
            "synthetic_demo": {
                "loaded": synthetic_count > 0,
                "record_count": synthetic_count,
                "synthetic_only": True,
            },
        }

    def load_synthetic_demo(self) -> dict[str, object]:
        """Load the built-in fictional multi-platform records into this same graph."""
        records = synthetic_demo_records()
        written = self.store.import_synthetic_records(records)
        return {
            "status": "loaded",
            "synthetic_only": True,
            "records_processed": written,
            "synthetic_records": self.store.synthetic_record_count(),
            "coverage": self.store.summary(),
        }

    def connections(self) -> dict[str, object]:
        return {
            "calculated": self.store.calculated_connections(),
            "ai_suggested": self.store.ai_suggestions(),
            "limitation": (
                "Connections are exploratory and do not establish that activity caused a profile "
                "entry or explain ad delivery."
            ),
        }

    def suggest_connections(self) -> dict[str, object]:
        return self.agent.suggest_connections()

    def review_connection(self, suggestion_id: str, status: str) -> bool:
        return self.store.review_ai_suggestion(suggestion_id, status)

    def evidence(self, record_id: str) -> dict[str, object] | None:
        """Retrieve a source locator through the persisted graph relationship."""
        return self.store.evidence_for(record_id)

    def graph(self) -> dict[str, list[dict[str, object]]]:
        """Expose a curated graph generated by Relate traversals."""
        return self.store.graph()

    def answer(
        self,
        question: str,
        mode: str = "deterministic",
        cloud_api_key: str | None = None,
        cloud_model: str | None = None,
    ) -> dict[str, object]:
        """Answer using the selected deterministic, local, or cloud synthesis mode."""
        return self.agent.answer(
            question,
            mode=mode,
            cloud_api_key=cloud_api_key,
            cloud_model=cloud_model,
        )
