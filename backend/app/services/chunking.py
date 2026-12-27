"""Section-aware chunking: a chunk never crosses a section boundary.

Paragraphs, table rows and FAQ answers stay whole where they fit, and every
chunk starts with its product and section heading so it can be read on its own.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.services.document_loader import CATEGORIES
from app.services.preprocessing import Block, is_question

CATEGORY_LABELS = {
    "fixed_deposits_wealth": "Fixed deposits and wealth products",
    "payments_upi": "Payments, UPI and refunds",
    "credit_cards": "Credit cards",
    "savings_banking": "Savings accounts and banking",
    "personal_loans": "Personal loans",
    "kyc_security": "KYC, compliance and security",
    "general": "General",
}
# Policy references such as FB-PL-FC-01 or FB/CC/2026/04.
CLAUSE_CODE = re.compile(r"\b[A-Z]{2,}(?:[-/][A-Z0-9]+)+[-/]\d+[A-Z]?\b")
MIN_BODY_SIZE = 200


@dataclass(frozen=True)
class Chunk:
    id: str
    text: str
    metadata: dict[str, Any]


@dataclass
class _Section:
    title: str
    text: str = ""
    is_faq: bool = False
    # (start offset in text, page) for each block, to recover page numbers.
    offsets: list[tuple[int, int]] = field(default_factory=list)

    def append(self, block: Block, separator: str) -> None:
        if self.text:
            self.text += separator
        self.offsets.append((len(self.text), block.page))
        self.text += block.text

    def page_at(self, offset: int) -> int:
        page = self.offsets[0][1]
        for start, number in self.offsets:
            if start > offset:
                break
            page = number
        return page


def _heading_level(block: Block) -> int:
    number = re.match(r"^(\d+(?:\.\d+)*)\.?\s", block.text)
    if number:
        return 1 + number.group(1).count(".")
    return 1


def _split_sections(blocks: list[Block]) -> list[_Section]:
    sections: list[_Section] = []
    titles: list[tuple[int, str]] = []
    current: _Section | None = None
    previous_kind = ""

    for block in blocks:
        if block.kind == "heading":
            level = _heading_level(block)
            titles = [(l, t) for l, t in titles if l < level] + [(level, block.text)]
            current = None
        else:
            # Each FAQ entry gets its own chunk, so one answer does not blur into the next.
            if current is None or is_question(block.text):
                title = " > ".join(t for _, t in titles) or "General"
                current = _Section(title, is_faq=is_question(block.text))
                sections.append(current)
                previous_kind = ""
            table_rows = block.kind == "table_row" and previous_kind == "table_row"
            answer = previous_kind == "question"
            current.append(block, "\n" if table_rows or answer else "\n\n")
            previous_kind = "question" if block.text.endswith("?") else block.kind
    return sections


def chunk_document(
    blocks: list[Block], source: str, chunk_size: int = 700, chunk_overlap: int = 100
) -> list[Chunk]:
    category = CATEGORIES.get(source, "general")
    label = CATEGORY_LABELS[category]
    chunks: list[Chunk] = []
    seen_bodies: set[str] = set()

    for section in _split_sections(blocks):
        header = f"{label} | {section.title}"
        body_size = max(MIN_BODY_SIZE, chunk_size - len(header) - 1)
        # An FAQ entry stays whole unless it is much longer than a normal chunk.
        if section.is_faq and len(section.text) <= chunk_size * 3 // 2:
            body_size = max(body_size, len(section.text))
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=body_size,
            chunk_overlap=min(chunk_overlap, body_size // 2),
            separators=["\n\n", "\n", ". ", "; ", " ", ""],
            keep_separator="end",
            add_start_index=True,
        )
        for piece in splitter.create_documents([section.text]):
            body = piece.page_content.strip()
            key = " ".join(body.lower().split())
            if not key or key in seen_bodies:  # exact repeats only
                continue
            seen_bodies.add(key)
            page = section.page_at(max(0, piece.metadata["start_index"]))
            clause = CLAUSE_CODE.search(body) or CLAUSE_CODE.search(section.title)
            chunks.append(
                Chunk(
                    id=f"{source}-{len(chunks):04d}",
                    text=f"{header}\n{body}",
                    metadata={
                        "source": source,
                        "category": category,
                        "page": page,
                        "section": section.title,
                        "clause": clause.group(0) if clause else "",
                    },
                )
            )
    return chunks
