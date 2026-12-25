"""Loopback-friendly FastAPI app for the first local Instagram vertical slice."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from typing import Literal
from pydantic import BaseModel, Field, SecretStr, field_validator

from opentrace.config import Settings
from opentrace.instagram.adapters import SUPPORTED_FILES
from opentrace.instagram.input import InputRejected, MAX_SOURCE_BYTES
from opentrace.instagram.local_agent import CloudConfigMissing, LocalAgentError
from opentrace.instagram.service import InstagramService

settings = Settings()
service = InstagramService(
    settings.relate_store_path or settings.data_dir / "opentrace-relate",
    ollama_url=settings.ollama_url,
    ollama_model=settings.ollama_model,
    cloud_api_key=settings.cloud_api_key,
    cloud_model=settings.cloud_model,
    cloud_base_url=settings.cloud_base_url,
)
app = FastAPI(title="OpenTrace local API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class QuestionRequest(BaseModel):
    """Bound the question and explicitly select its processing mode."""

    question: str = Field(min_length=1, max_length=500)
    mode: Literal["deterministic", "local", "cloud"] = "deterministic"
    cloud_api_key: SecretStr | None = Field(default=None, repr=False)
    cloud_model: str | None = Field(default=None, max_length=100)

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question must not be blank")
        return value


class ConnectionReviewRequest(BaseModel):
    status: Literal["accepted", "dismissed"]


@app.get("/api/health")
def health() -> dict[str, str]:
    """Report that the local API process is responsive without touching the store."""
    return {"status": "ok"}


@app.get("/api/overview")
def overview() -> dict[str, object]:
    """Return current local Relate coverage and deterministic insights."""
    return service.overview()


@app.get("/api/graph")
def graph() -> dict[str, list[dict[str, object]]]:
    """Return a small local graph for interactive evidence exploration."""
    return service.graph()


@app.post("/api/demo/load")
def load_demo() -> dict[str, object]:
    """Import the built-in fictional cross-platform bundle into the current graph."""
    return service.load_synthetic_demo()


@app.get("/api/connections")
def connections() -> dict[str, object]:
    """Return calculated and reviewed AI-suggested source-backed connections."""
    return service.connections()


@app.post("/api/connections/suggest")
def suggest_connections() -> dict[str, object]:
    """Run one bounded local model pass over a curated graph record slice."""
    try:
        return service.suggest_connections()
    except LocalAgentError as error:
        raise HTTPException(status_code=503, detail=str(error)) from error


@app.post("/api/connections/{suggestion_id}/review")
def review_connection(suggestion_id: str, request: ConnectionReviewRequest) -> dict[str, object]:
    """Record a user's acceptance or dismissal without modifying source records."""
    if len(suggestion_id) > 80:
        raise HTTPException(status_code=422, detail="invalid_suggestion_id")
    found = service.review_connection(suggestion_id, request.status)
    if not found:
        raise HTTPException(status_code=404, detail="suggestion_not_found")
    return {"status": request.status, "suggestion_id": suggestion_id}


async def _read_upload(request: Request, filename: str) -> bytes:
    if filename not in SUPPORTED_FILES:
        raise HTTPException(status_code=400, detail="unsupported_file")
    chunks = bytearray()
    async for chunk in request.stream():
        if len(chunks) + len(chunk) > MAX_SOURCE_BYTES:
            raise HTTPException(status_code=413, detail="file_too_large")
        chunks.extend(chunk)
    if not chunks:
        raise HTTPException(status_code=400, detail="empty_file")
    return bytes(chunks)


@app.post("/api/preview")
async def preview(request: Request, filename: str) -> dict[str, object]:
    """Validate one source and return counts without persisting record data."""
    data = await _read_upload(request, filename)
    try:
        result = service.preview(filename, data)
    except InputRejected as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {
        "status": result.status,
        "source_file": result.source_file,
        "format_id": result.format_id,
        "records_seen": result.seen,
        "records_ready": len(result.records),
        "records_skipped": result.skipped,
        "issues": list(result.issues),
        "evidence_classes": sorted({record.evidence_class for record in result.records}),
    }


@app.post("/api/import")
async def import_source(request: Request, filename: str) -> dict[str, object]:
    """Import one supported loose JSON file into the stable local Relate store."""
    data = await _read_upload(request, filename)
    result = service.safe_import_file(filename, data)
    if result["status"] == "rejected":
        issues = result.get("issues", [])
        detail = issues[0] if isinstance(issues, list) and issues else "invalid_source"
        raise HTTPException(status_code=400, detail=detail)
    if result["status"] == "empty":
        raise HTTPException(status_code=422, detail="no_records_to_import")
    return result


@app.post("/api/ask")
def ask(request: QuestionRequest) -> dict[str, object]:
    """Answer from fixed Relate traversals using the explicitly selected mode."""
    if request.cloud_api_key and len(request.cloud_api_key.get_secret_value()) > 500:
        raise HTTPException(status_code=422, detail="cloud_api_key_too_long")
    try:
        return service.answer(
            request.question,
            mode=request.mode,
            cloud_api_key=(
                request.cloud_api_key.get_secret_value()
                if request.mode == "cloud" and request.cloud_api_key
                else None
            ),
            cloud_model=(request.cloud_model.strip() or None if request.cloud_model else None),
        )
    except LocalAgentError as error:
        status = 400 if isinstance(error, CloudConfigMissing) else 503
        raise HTTPException(status_code=status, detail=str(error)) from error


@app.get("/api/assistant-options")
def assistant_options() -> dict[str, object]:
    """Expose mode availability without revealing secrets or probing local services."""
    return {
        "modes": ["deterministic", "local", "cloud"],
        "cloud_configured": bool(settings.cloud_api_key),
        "cloud_model": settings.cloud_model,
        "local_model": settings.ollama_model,
    }


@app.get("/api/evidence/{record_id}")
def evidence(record_id: str) -> dict[str, object]:
    """Follow the graph's SUPPORTED_BY edge to a source locator."""
    record = service.evidence(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="evidence_not_found")
    return record
