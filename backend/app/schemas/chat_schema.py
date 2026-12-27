"""Request and response bodies of the chat API."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

MAX_QUESTION_CHARS = 500
CONVERSATION_ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"


class ChatRequest(BaseModel):
    question: str
    conversation_id: str | None = Field(default=None, pattern=CONVERSATION_ID_PATTERN)

    @field_validator("question")
    @classmethod
    def check_question(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("Please enter a question.")
        if len(value) > MAX_QUESTION_CHARS:
            raise ValueError(f"Please keep your question under {MAX_QUESTION_CHARS} characters.")
        return value


class Source(BaseModel):
    document: str
    category: str
    section: str
    page: int
    clause: str
    relevance: float
    snippet: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    grounded: bool
    conversation_id: str
    standalone_question: str


class HealthResponse(BaseModel):
    status: str
    indexed_chunks: int
    documents: list[str]
    llm_configured: bool
    llm_model: str
