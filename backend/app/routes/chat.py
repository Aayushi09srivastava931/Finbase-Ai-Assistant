"""HTTP endpoints."""

from __future__ import annotations

import logging
import re
import time
import uuid
from dataclasses import asdict

from fastapi import APIRouter, HTTPException, Path, Request, Response
from fastapi.responses import FileResponse

from app.schemas.chat_schema import (
    CONVERSATION_ID_PATTERN,
    ChatRequest,
    ChatResponse,
    HealthResponse,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")


def _redact(text: str) -> str:
    """Keep account, card and phone numbers out of the logs."""
    return re.sub(r"\d(?:[ -]?\d){7,}", "[number]", text)


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, request: Request) -> ChatResponse:
    services = request.app.state.services
    if services.store.count() == 0:
        raise HTTPException(503, "The knowledge base is empty. Add the PDFs and re-index.")

    conversation_id = body.conversation_id or uuid.uuid4().hex
    started = time.perf_counter()
    result = services.pipeline.ask(body.question, conversation_id)
    logger.info(
        "question=%r grounded=%s sources=%s best_similarity=%.3f latency_ms=%d",
        _redact(result.standalone_question),
        result.grounded,
        [f"{s.document}:{s.page}" for s in result.sources],
        result.retrieval.best_similarity if result.retrieval else 0.0,
        (time.perf_counter() - started) * 1000,
    )
    return ChatResponse(
        answer=result.answer,
        sources=[asdict(source) for source in result.sources],
        grounded=result.grounded,
        conversation_id=conversation_id,
        standalone_question=result.standalone_question,
    )


@router.delete("/chat/{conversation_id}", status_code=204)
def reset_conversation(
    request: Request, conversation_id: str = Path(pattern=CONVERSATION_ID_PATTERN)
) -> Response:
    request.app.state.services.pipeline.memory.reset(conversation_id)
    return Response(status_code=204)


@router.get("/health", response_model=HealthResponse)
def health(request: Request) -> HealthResponse:
    services = request.app.state.services
    chunks = services.store.count()
    configured = bool(getattr(services.pipeline.llm, "configured", True))
    return HealthResponse(
        status="ok" if chunks and configured else "degraded",
        indexed_chunks=chunks,
        documents=services.documents,
        llm_configured=configured,
        llm_model=services.settings.llm_model,
    )


@router.get("/documents/{name}")
def document(name: str, request: Request) -> FileResponse:
    """Serve an indexed PDF so that citations can link to it."""
    services = request.app.state.services
    # Only exact names of indexed files are served, which rules out path traversal.
    if name not in services.documents:
        raise HTTPException(404, "Document not found.")
    return FileResponse(
        services.settings.data_dir / name,
        media_type="application/pdf",
        content_disposition_type="inline",
        filename=name,
    )
