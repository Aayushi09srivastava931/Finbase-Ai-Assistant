"""Shared fixtures.

The PDF built here is a small test fixture about an imaginary product. It is not
FinBase policy data and is never indexed by the application.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

import pymupdf
import pytest

from app.config import Settings
from app.services.llm_service import GroundedAnswer, StandaloneQuestion
from app.services.retriever import tokenize

PARAGRAPH = (
    "The widget foreclosure charge is 3% of the outstanding amount if the plan is closed "
    "within 24 months. Reference TS-WD-01 applies to this charge."
)


class FakeEmbedder:
    """Deterministic bag-of-words vectors, so unit tests need no model."""

    model_name = "fake"

    def embed_documents(self, texts):
        vectors = []
        for text in texts:
            vector = [0.0] * 128
            for token in tokenize(text):
                vector[int(hashlib.md5(token.encode()).hexdigest(), 16) % 128] += 1.0
            length = math.sqrt(sum(v * v for v in vector)) or 1.0
            vectors.append([v / length for v in vector])
        return vectors

    def embed_query(self, text):
        return self.embed_documents([text])[0]


class FakeLLM:
    """Returns queued replies and records the prompts it was given."""

    configured = True

    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts: list[str] = []

    def generate(self, system, prompt, schema):
        self.prompts.append(prompt)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        assert isinstance(reply, schema), f"expected {schema.__name__}"
        return reply


def answer(text: str, *source_ids: int, supported: bool = True) -> GroundedAnswer:
    return GroundedAnswer(supported=supported, answer=text, source_ids=list(source_ids))


def rewrite(question: str) -> StandaloneQuestion:
    return StandaloneQuestion(question=question)


def make_pdf(path: Path, paragraph: str = PARAGRAPH) -> Path:
    document = pymupdf.open()
    for number in range(1, 4):
        page = document.new_page()
        page.insert_text((60, 40), "Test fixture - running header", fontsize=8)
        page.insert_text((290, 820), f"Page {number}", fontsize=8)
    first = document[0]
    first.insert_text((60, 100), "1. Widget plan charges", fontsize=15, fontname="hebo")
    first.insert_textbox((60, 120, 480, 200), paragraph, fontsize=10)

    second = document[1]
    second.insert_text((60, 100), "2. Widget fee schedule", fontsize=15, fontname="hebo")
    rows = [["Plan", "Joining fee", "Annual fee"], ["Basic", "Nil", "Rs 199"], ["Plus", "Rs 99", "Rs 499"]]
    xs, ys = [60, 200, 340, 480], [130, 150, 170, 190]
    for x in xs:
        second.draw_line((x, ys[0]), (x, ys[-1]))
    for y in ys:
        second.draw_line((xs[0], y), (xs[-1], y))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            second.insert_text((xs[c] + 5, ys[r] + 14), value, fontsize=10)

    third = document[2]
    third.insert_text((60, 100), "3. Frequently asked questions", fontsize=15, fontname="hebo")
    third.insert_text((60, 130), "Q1. Can a widget plan be paused?", fontsize=10, fontname="hebo")
    third.insert_text((60, 150), "A: Yes, a widget plan can be paused for 2 months.", fontsize=10)
    document.save(path)
    document.close()
    return path


@pytest.fixture
def data_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "data"
    directory.mkdir()
    make_pdf(directory / "sample_5.pdf")
    return directory


@pytest.fixture
def settings(tmp_path: Path, data_dir: Path) -> Settings:
    return Settings(
        data_dir=data_dir,
        vector_db_path=tmp_path / "store",
        log_dir=tmp_path / "logs",
        min_similarity=0.2,
    )
