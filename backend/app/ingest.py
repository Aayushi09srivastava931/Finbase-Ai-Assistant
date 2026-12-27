"""Builds or updates the vector index.

    python -m app.ingest              index new or changed PDFs
    python -m app.ingest --rebuild    rebuild everything
    python -m app.ingest --inspect    also print sample chunks for checking
"""

from __future__ import annotations

import argparse
import hashlib
import logging
from dataclasses import dataclass, field
from pathlib import Path

from app.config import Settings, get_settings
from app.services.chunking import Chunk, chunk_document
from app.services.document_loader import list_documents, load_pdf
from app.services.embeddings import Embedder, create_embedder
from app.services.preprocessing import clean_pages
from app.services.vector_store import VectorStore

logger = logging.getLogger(__name__)

# Bump when extraction, cleaning or chunking code changes, to force a re-index.
PIPELINE_VERSION = 2


@dataclass
class IndexReport:
    documents: list[str] = field(default_factory=list)
    indexed: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    total_chunks: int = 0


def build_chunks(path: Path, settings: Settings) -> list[Chunk]:
    """Extract, clean and chunk one PDF."""
    blocks = clean_pages(load_pdf(path))
    return chunk_document(blocks, path.name, settings.chunk_size, settings.chunk_overlap)


def sync_index(
    settings: Settings, store: VectorStore, embedder: Embedder, rebuild: bool = False
) -> IndexReport:
    """Make the index match the PDFs in the data folder, without duplicates."""
    paths = list_documents(settings.data_dir)
    configuration = {
        "embedding_model": settings.embedding_model,
        "chunk_size": settings.chunk_size,
        "chunk_overlap": settings.chunk_overlap,
        "pipeline_version": PIPELINE_VERSION,
    }
    manifest = store.read_manifest()
    if rebuild or manifest.get("configuration") != configuration or store.count() == 0:
        store.reset()
        manifest = {}
    indexed_hashes: dict[str, str] = manifest.get("files", {})
    report = IndexReport(documents=[path.name for path in paths])

    for name in sorted(set(indexed_hashes) - set(report.documents)):
        store.delete_source(name)
        report.removed.append(name)

    hashes: dict[str, str] = {}
    for path in paths:
        hashes[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        if indexed_hashes.get(path.name) == hashes[path.name]:
            report.unchanged.append(path.name)
            continue
        chunks = build_chunks(path, settings)
        vectors = embedder.embed_documents([chunk.text for chunk in chunks]) if chunks else []
        store.replace_source(path.name, chunks, vectors)
        report.indexed.append(path.name)
        logger.info("Indexed %s: %d chunks", path.name, len(chunks))

    store.write_manifest({"configuration": configuration, "files": hashes})
    report.total_chunks = store.count()
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rebuild", action="store_true", help="re-index every document")
    parser.add_argument("--inspect", action="store_true", help="print sample chunks")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    settings = get_settings()
    store = VectorStore(settings.vector_db_path)
    report = sync_index(settings, store, create_embedder(settings), rebuild=args.rebuild)

    if not report.documents:
        raise SystemExit(f"No PDFs found in {settings.data_dir}")
    print(
        f"Documents: {len(report.documents)} | indexed: {len(report.indexed)} | "
        f"unchanged: {len(report.unchanged)} | removed: {len(report.removed)} | "
        f"chunks: {report.total_chunks}"
    )
    if args.inspect:
        for path in list_documents(settings.data_dir):
            chunks = build_chunks(path, settings)
            print(f"\n===== {path.name}: {len(chunks)} chunks =====")
            for chunk in chunks[:: max(1, len(chunks) // 3)][:3]:
                print(f"\n--- {chunk.metadata}\n{chunk.text}")


if __name__ == "__main__":
    main()
