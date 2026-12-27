"""Persistent ChromaDB storage for chunks, their embeddings and metadata."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import chromadb
import numpy as np
from chromadb.config import Settings as ChromaSettings

from app.services.chunking import Chunk

COLLECTION_NAME = "finbase"
MANIFEST_NAME = "manifest.json"


@dataclass(frozen=True)
class StoredChunk:
    id: str
    text: str
    metadata: dict[str, Any]
    embedding: np.ndarray


class VectorStore:
    def __init__(self, path: Path) -> None:
        path.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False)
        )
        self._collection = self._create_collection()

    def _create_collection(self):
        # Cosine space: distance = 1 - cosine similarity (lower is better).
        return self._client.get_or_create_collection(
            COLLECTION_NAME, metadata={"hnsw:space": "cosine"}, embedding_function=None
        )

    def count(self) -> int:
        return self._collection.count()

    def reset(self) -> None:
        self._client.delete_collection(COLLECTION_NAME)
        self._collection = self._create_collection()
        self._manifest_path.unlink(missing_ok=True)

    def replace_source(
        self, source: str, chunks: Sequence[Chunk], embeddings: Sequence[list[float]]
    ) -> None:
        """Delete a document's old chunks, then insert the new ones."""
        self.delete_source(source)
        if not chunks:
            return
        self._collection.add(
            ids=[chunk.id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            embeddings=list(embeddings),
            metadatas=[chunk.metadata for chunk in chunks],
        )

    def delete_source(self, source: str) -> None:
        self._collection.delete(where={"source": source})

    def all_chunks(self) -> list[StoredChunk]:
        data = self._collection.get(include=["documents", "metadatas", "embeddings"])
        return [
            StoredChunk(id_, text, dict(metadata), np.asarray(embedding, dtype=np.float32))
            for id_, text, metadata, embedding in zip(
                data["ids"], data["documents"], data["metadatas"], data["embeddings"]
            )
        ]

    def query(
        self, embedding: list[float], n_results: int, category: str | None = None
    ) -> list[tuple[str, float]]:
        """Return (chunk id, cosine similarity) pairs, best first."""
        if self.count() == 0:
            return []
        result = self._collection.query(
            query_embeddings=[embedding],
            n_results=n_results,
            where={"category": category} if category else None,
            include=["distances"],
        )
        return [(id_, 1.0 - float(d)) for id_, d in zip(result["ids"][0], result["distances"][0])]

    @property
    def _manifest_path(self) -> Path:
        return self.path / MANIFEST_NAME

    def read_manifest(self) -> dict[str, Any]:
        try:
            return json.loads(self._manifest_path.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            return {}

    def write_manifest(self, manifest: dict[str, Any]) -> None:
        self._manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True))
