"""Draws architecture.png. Run from backend/: python scripts/make_architecture.py"""

from pathlib import Path

import pymupdf

OUTPUT = Path(__file__).resolve().parents[2] / "architecture.png"


def rgb(value: str) -> tuple[float, ...]:
    return tuple(int(value[i : i + 2], 16) / 255 for i in (1, 3, 5))


NAVY, INK, MUTED = rgb("#0f4c81"), rgb("#1c2733"), rgb("#5d6b7a")
FILL, ALT = rgb("#e8f1fa"), rgb("#fff6e5")
WIDTH, HEIGHT = 1600, 1100
BOX_W, BOX_H = 340, 108
XS = [40, 434, 828, 1222]

document = pymupdf.open()
page = document.new_page(width=WIDTH, height=HEIGHT)


def centred(x: float, y: float, text: str, size: int, colour, font: str = "helv") -> None:
    width = pymupdf.get_text_length(text, fontname=font, fontsize=size)
    page.insert_text((x - width / 2, y), text, fontsize=size, fontname=font, color=colour)


def box(x: float, y: float, title: str, detail: str, fill=FILL) -> None:
    rect = pymupdf.Rect(x, y, x + BOX_W, y + BOX_H)
    page.draw_rect(rect, color=NAVY, fill=fill, width=2, radius=0.12)
    centred(x + BOX_W / 2, y + 40, title, 23, INK, "hebo")
    for number, line in enumerate(detail.split("\n")):
        centred(x + BOX_W / 2, y + 69 + 23 * number, line, 17, MUTED)


def arrow(start: tuple[float, float], end: tuple[float, float]) -> None:
    (x1, y1), (x2, y2) = start, end
    length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    ux, uy = (x2 - x1) / length, (y2 - y1) / length
    base = (x2 - 13 * ux, y2 - 13 * uy)
    page.draw_line(start, base, color=NAVY, width=3)
    head = [end, (base[0] - 7 * uy, base[1] + 7 * ux), (base[0] + 7 * uy, base[1] - 7 * ux), end]
    page.draw_polyline(head, color=NAVY, fill=NAVY, closePath=True)


def heading(y: float, text: str) -> None:
    page.insert_text((40, y), text, fontsize=26, fontname="hebo", color=NAVY)


heading(64, "A. Document ingestion (at build time, or when a PDF changes)")
ingestion = [
    ("Six FinBase PDFs", "Deposits, UPI, cards,\nsavings, loans, KYC"),
    ("PDF extraction", "PyMuPDF: text, headings,\ntables, page numbers"),
    ("Preprocessing", "Clean text, keep figures,\nlabel table rows"),
    ("Chunking + metadata", "Section-aware, 700/100,\nsource, page, clause"),
]
for i, (title, detail) in enumerate(ingestion):
    box(XS[i], 100, title, detail)
    if i:
        arrow((XS[i - 1] + BOX_W, 154), (XS[i], 154))

box(XS[3], 280, "Embedding model", "all-MiniLM-L6-v2,\n384-dimension vectors")
box(XS[2], 280, "ChromaDB", "Vectors, metadata\nand file hashes", ALT)
arrow((XS[3] + BOX_W / 2, 208), (XS[3] + BOX_W / 2, 280))
arrow((XS[3], 334), (XS[2] + BOX_W, 334))

heading(458, "B. Customer query (every question)")
box(XS[0], 500, "React interface", "Question, answer,\nsource cards")
box(XS[1], 500, "FastAPI", "POST /api/chat: validation,\nerrors, logging")
box(XS[2], 500, "Follow-up rewrite", "Session history resolves\nreferences only")
box(XS[3], 500, "Query embedding", "Same model as ingestion")
for i in range(3):
    arrow((XS[i] + BOX_W, 554), (XS[i + 1], 554))

box(XS[3], 690, "Hybrid retrieval", "Vector + BM25, category filter,\ntop 4, relevance threshold")
arrow((XS[3] + BOX_W / 2, 608), (XS[3] + BOX_W / 2, 690))
# ChromaDB to retrieval, routed down the right edge.
page.draw_polyline(
    [(XS[2] + BOX_W / 2, 388), (XS[2] + BOX_W / 2, 420), (1582, 420), (1582, 744)],
    color=NAVY,
    width=3,
    closePath=False,
)
arrow((1582, 744), (XS[3] + BOX_W, 744))

box(XS[2], 690, "Gemini + grounded prompt", "Answers only from the\nretrieved passages")
box(XS[1], 690, "Safeguards", "Figures checked against\nsources, otherwise abstain")
box(XS[0], 690, "Answer + citations", "Citations built from\nstored metadata")
for i in (3, 2, 1):
    arrow((XS[i], 744), (XS[i - 1] + BOX_W, 744))
arrow((XS[0] + BOX_W / 2, 690), (XS[0] + BOX_W / 2, 608))

box(XS[3], 880, "Not relevant enough", "Skip the model and say the\ninformation was not found", ALT)
arrow((XS[3] + BOX_W / 2, 798), (XS[3] + BOX_W / 2, 880))

page.insert_text(
    (40, 1060),
    "Embeddings run locally. Gemini receives only the question, recent conversation "
    "and retrieved passages.",
    fontsize=19,
    color=MUTED,
)
page.get_pixmap(alpha=False).save(OUTPUT)
print(f"Wrote {OUTPUT}")
