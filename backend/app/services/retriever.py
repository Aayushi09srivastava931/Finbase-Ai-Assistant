"""Finds the chunks most relevant to a question.

Vector similarity is fused with BM25 keyword search (reciprocal rank fusion) so
that exact terms such as policy codes and product names are not missed. A
two-part question is also searched one part at a time, so that each part gets its
own best passage. An optional category filter applies only when a question
clearly concerns one product.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import chain, zip_longest
from typing import Any

import numpy as np
from rank_bm25 import BM25Okapi

from app.config import Settings
from app.services.embeddings import Embedder
from app.services.vector_store import StoredChunk, VectorStore

CANDIDATES = 20
RRF_K = 60
# Individual chunks may sit slightly below the best-match threshold.
CHUNK_FLOOR_MARGIN = 0.10

# Only terms that belong to one document. "Loan", "ATM" or "IMPS" alone do not:
# farmland loans, for example, are excluded in the wealth products document.
CATEGORY_PATTERNS: dict[str, str] = {
    "fixed_deposits_wealth": r"\b(fixed deposits?|fds?|recurring deposits?|mutual funds?)\b",
    "payments_upi": r"\bupi\b",
    "credit_cards": r"\b(credit ?cards?)\b",
    "savings_banking": r"\b(savings? (account|bank)s?|savings interest|debit cards?)\b",
    "personal_loans": r"\b(personal loans?|foreclos\w*|pre-?pay\w*)\b",
    "kyc_security": r"\b(kyc|pan|aadhaar|phishing|fraud\w*|video verification)\b",
}

# Where one question ends and a second one begins.
_PART_BREAK = re.compile(
    r"\?\s+|,?\s+and\s+(?=(?:what|how|when|where|which|who|is|are|do|does|can|will)\b)",
    re.IGNORECASE,
)
MIN_PART_WORDS = 4

STOPWORDS = frozenset(
    "a an and are as at be by can do does for from how i if in is it its me my of on or "
    "our the their there this to was we what when where which who will with you your".split()
)


@dataclass(frozen=True)
class RetrievedChunk:
    id: str
    text: str
    metadata: dict[str, Any]
    similarity: float


@dataclass(frozen=True)
class Retrieval:
    chunks: list[RetrievedChunk]
    category: str | None
    best_similarity: float


def detect_category(question: str) -> str | None:
    """Return a category only when exactly one product is mentioned."""
    text = question.lower()
    matches = [name for name, pattern in CATEGORY_PATTERNS.items() if re.search(pattern, text)]
    return matches[0] if len(matches) == 1 else None


def split_question(question: str) -> list[str]:
    """Return the parts of a two-part question, or nothing for a single question."""
    parts = [part.strip(" ?.") for part in _PART_BREAK.split(question)]
    parts = [part for part in parts if len(part.split()) >= MIN_PART_WORDS]
    return parts if len(parts) > 1 else []


def tokenize(text: str) -> list[str]:
    tokens = re.findall(r"[a-z0-9]+(?:\.\d+)?", text.lower().replace(",", ""))
    # Light plural stemming so that "charges" matches "charge".
    return [
        t[:-1] if len(t) > 3 and t.endswith("s") and not t.endswith("ss") else t
        for t in tokens
        if t not in STOPWORDS
    ]


def _duplicate_key(text: str) -> str:
    """Text with policy codes removed; values are kept, so different figures differ."""
    body = re.sub(r"\b[A-Z]{2,}(?:[-/][A-Z0-9]+)+\b", "", text)
    return " ".join(body.lower().split())


class Retriever:
    def __init__(self, store: VectorStore, embedder: Embedder, settings: Settings) -> None:
        self._store = store
        self._embedder = embedder
        self._settings = settings
        self._chunks: dict[str, StoredChunk] = {}
        self._ids: list[str] = []
        self._bm25: BM25Okapi | None = None
        self.refresh()

    def refresh(self) -> None:
        """Reload the keyword index after the vector store changes."""
        chunks = self._store.all_chunks()
        self._chunks = {chunk.id: chunk for chunk in chunks}
        self._ids = [chunk.id for chunk in chunks]
        self._bm25 = BM25Okapi([tokenize(c.text) for c in chunks]) if chunks else None

    def retrieve(self, question: str, top_k: int | None = None) -> Retrieval:
        top_k = top_k or self._settings.top_k
        category = detect_category(question) if self._settings.use_category_filter else None
        if not self._chunks:
            return Retrieval([], category, 0.0)

        query = self._embedder.embed_query(question)
        vector_hits = self._store.query(query, CANDIDATES, category)
        if category and not vector_hits:
            category = None
            vector_hits = self._store.query(query, CANDIDATES)
        best = vector_hits[0][1] if vector_hits else 0.0
        if best < self._settings.min_similarity:
            return Retrieval([], category, best)

        rankings = [self._rank(question, query, vector_hits, category)]
        for part in split_question(question) if self._settings.split_questions else []:
            vector = self._embedder.embed_query(part)
            hits = self._store.query(vector, CANDIDATES, category)
            rankings.append(self._rank(part, vector, hits, category))

        ranked: list[RetrievedChunk] = []
        seen: set[str] = set()
        floor = self._settings.min_similarity - CHUNK_FLOOR_MARGIN
        # Take turns, so that the best match for each part of the question is included.
        for chunk_id, similarity in chain.from_iterable(zip_longest(*rankings, fillvalue=("", 0.0))):
            if not chunk_id or similarity < floor:
                continue
            stored = self._chunks[chunk_id]
            key = _duplicate_key(stored.text)
            if key in seen:
                continue
            seen.add(key)
            ranked.append(RetrievedChunk(chunk_id, stored.text, stored.metadata, similarity))
            if len(ranked) == top_k:
                break
        return Retrieval(ranked, category, best)

    def _rank(
        self,
        question: str,
        query: np.ndarray,
        vector_hits: list[tuple[str, float]],
        category: str | None,
    ) -> list[tuple[str, float]]:
        """Candidate chunk ids for one query, best first, with their similarity to it."""
        scores: dict[str, float] = {}
        for rank, (chunk_id, _) in enumerate(vector_hits, start=1):
            scores[chunk_id] = 1.0 / (RRF_K + rank)
        if self._settings.search_mode == "hybrid":
            for rank, chunk_id in enumerate(self._keyword_search(question, category), start=1):
                scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (RRF_K + rank)

        similarities = dict(vector_hits)
        ranked = []
        for chunk_id in sorted(scores, key=scores.__getitem__, reverse=True):
            similarity = similarities.get(chunk_id)
            if similarity is None:  # found by keyword search only
                similarity = float(np.dot(query, self._chunks[chunk_id].embedding))
            ranked.append((chunk_id, similarity))
        return ranked

    def _keyword_search(self, question: str, category: str | None) -> list[str]:
        if self._bm25 is None:
            return []
        scores = self._bm25.get_scores(tokenize(question))
        order = np.argsort(scores)[::-1]
        hits: list[str] = []
        for index in order:
            if scores[index] <= 0 or len(hits) == CANDIDATES:
                break
            chunk_id = self._ids[index]
            if category is None or self._chunks[chunk_id].metadata.get("category") == category:
                hits.append(chunk_id)
        return hits
