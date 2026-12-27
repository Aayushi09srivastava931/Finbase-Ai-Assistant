"""Builds the long-lived objects once, at start-up."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import Settings
from app.ingest import sync_index
from app.services.embeddings import create_embedder
from app.services.llm_service import GeminiClient, LLMClient
from app.services.memory import ConversationMemory
from app.services.rag_pipeline import RagPipeline
from app.services.retriever import Retriever
from app.services.vector_store import VectorStore


@dataclass
class Services:
    settings: Settings
    store: VectorStore
    pipeline: RagPipeline
    documents: list[str]


def build_services(settings: Settings, llm: LLMClient | None = None) -> Services:
    embedder = create_embedder(settings)
    store = VectorStore(settings.vector_db_path)
    # Indexes only new or changed PDFs, so a normal restart does no work.
    report = sync_index(settings, store, embedder)
    llm = llm or GeminiClient(
        settings.llm_api_key, settings.llm_model, settings.llm_timeout_seconds
    )
    pipeline = RagPipeline(
        Retriever(store, embedder, settings),
        llm,
        ConversationMemory(max_turns=settings.history_turns),
    )
    return Services(settings, store, pipeline, report.documents)
