"""Connects memory, retrieval, generation, safeguards and citations."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from app.services.grounding import unsupported_figures
from app.services.llm_service import (
    REWRITE_PROMPT,
    SYSTEM_PROMPT,
    GroundedAnswer,
    LLMClient,
    LLMError,
    StandaloneQuestion,
    build_answer_prompt,
    build_rewrite_prompt,
)
from app.services.memory import ConversationMemory, Turn
from app.services.retriever import Retrieval, RetrievedChunk, Retriever

logger = logging.getLogger(__name__)

ABSTAIN_MESSAGE = (
    "I couldn't find information about that in the FinBase knowledge base. "
    "Please contact FinBase customer support for clarification."
)
SNIPPET_LENGTH = 320


@dataclass(frozen=True)
class SourceReference:
    document: str
    category: str
    section: str
    page: int
    clause: str
    relevance: float
    snippet: str


@dataclass(frozen=True)
class RagAnswer:
    answer: str
    grounded: bool
    standalone_question: str
    sources: list[SourceReference] = field(default_factory=list)
    retrieval: Retrieval | None = None


def build_citations(chunks: list[RetrievedChunk]) -> list[SourceReference]:
    """Build references from stored metadata only; the model cannot invent them."""
    references: list[SourceReference] = []
    seen: set[tuple[str, int, str]] = set()
    # List a policy section or schedule ahead of an FAQ entry that repeats it.
    for chunk in sorted(chunks, key=lambda item: "faq" in item.metadata["section"].lower()):
        meta = chunk.metadata
        key = (meta["source"], meta["page"], meta["section"])
        if key in seen:
            continue
        seen.add(key)
        body = chunk.text.split("\n", 1)[-1].strip()
        snippet = body if len(body) <= SNIPPET_LENGTH else body[:SNIPPET_LENGTH].rstrip() + "…"
        references.append(
            SourceReference(
                document=meta["source"],
                category=meta["category"],
                section=meta["section"],
                page=meta["page"],
                clause=meta.get("clause", ""),
                relevance=round(max(0.0, min(1.0, chunk.similarity)), 3),
                snippet=snippet,
            )
        )
    return references


class RagPipeline:
    def __init__(self, retriever: Retriever, llm: LLMClient, memory: ConversationMemory) -> None:
        self.retriever = retriever
        self.llm = llm
        self.memory = memory

    def ask(self, question: str, conversation_id: str) -> RagAnswer:
        history = self.memory.history(conversation_id)
        standalone = self._standalone_question(question, history) if history else question
        retrieval = self.retriever.retrieve(standalone)
        result = self._answer(question, standalone, retrieval)
        self.memory.add(conversation_id, Turn(standalone, result.answer))
        return result

    def _standalone_question(self, question: str, history: list[Turn]) -> str:
        try:
            rewritten = self.llm.generate(
                REWRITE_PROMPT, build_rewrite_prompt(question, history), StandaloneQuestion
            ).question.strip()
            return rewritten or question
        except LLMError as error:
            logger.warning("Follow-up rewrite failed: %s", error.message)
            return f"{history[-1].question} {question}"

    def _answer(self, question: str, standalone: str, retrieval: Retrieval) -> RagAnswer:
        abstention = RagAnswer(ABSTAIN_MESSAGE, False, standalone, [], retrieval)
        chunks = retrieval.chunks
        if not chunks:
            return abstention

        prompt = build_answer_prompt(standalone, chunks)
        allowed_text = [chunk.text for chunk in chunks] + [question, standalone]
        feedback = ""
        for _ in range(2):
            reply = self.llm.generate(SYSTEM_PROMPT, prompt + feedback, GroundedAnswer)
            if not reply.supported or not reply.answer.strip():
                return abstention

            cited = [chunks[i - 1] for i in dict.fromkeys(reply.source_ids) if 0 < i <= len(chunks)]
            invented = unsupported_figures(reply.answer, allowed_text)
            if cited and not invented:
                return RagAnswer(
                    reply.answer.strip(), True, standalone, build_citations(cited), retrieval
                )

            problem = (
                f"these figures are not in the passages: {', '.join(sorted(invented))}"
                if invented
                else "source_ids did not list any passage that exists"
            )
            logger.warning("Rejected an answer: %s", problem)
            feedback = f"\n\nYour previous answer was rejected because {problem}. Correct it."
        return abstention
