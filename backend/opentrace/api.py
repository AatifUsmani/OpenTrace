"""Loopback-friendly FastAPI app for the first local Instagram vertical slice."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from opentrace.config import Settings
from opentrace.instagram.adapters import SUPPORTED_FILES
from opentrace.instagram.input import InputRejected, MAX_SOURCE_BYTES
from opentrace.instagram.service import InstagramService

settings = Settings()
service = InstagramService(settings.relate_store_path or settings.data_dir / "opentrace-relate")
app = FastAPI(title="OpenTrace local API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class QuestionRequest(BaseModel):
    """Bound the local question text; no hosted model receives this value."""

    question: str = Field(min_length=1, max_length=500)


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
def ask(question: QuestionRequest) -> dict[str, object]:
    """Answer supported deterministic intents using fixed graph queries only."""
    return service.answer(question.question)


@app.get("/api/evidence/{record_id}")
def evidence(record_id: str) -> dict[str, object]:
    """Follow the graph's SUPPORTED_BY edge to a source locator."""
    record = service.evidence(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="evidence_not_found")
    return record
