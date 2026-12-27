"""Reads the PDFs with PyMuPDF, keeping page numbers, font styles and tables."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

CATEGORIES = {
    "sample_1.pdf": "fixed_deposits_wealth",
    "sample_2.pdf": "payments_upi",
    "sample_3.pdf": "credit_cards",
    "sample_4.pdf": "savings_banking",
    "sample_5.pdf": "personal_loans",
    "sample_6.pdf": "kyc_security",
}
_BOLD_FLAG = 16
# The text fonts in these PDFs have no rupee glyph. It was drawn as a black square
# from the ZapfDingbats symbol font, which extracts as a plain letter before the amount.
_SYMBOL_FONT = "Dingbats"
_SQUARE_TEXT = frozenset({"I", "■"})
_SQUARE_IN_CELL = re.compile(r"(?<![A-Za-z0-9])[I■](?=\d)")


@dataclass(frozen=True)
class Line:
    text: str
    size: float = 10.0
    bold: bool = False
    block: int = 0
    # Vertical position as a fraction of page height, used to spot headers and footers.
    top: float = 0.5
    is_table_row: bool = False


@dataclass(frozen=True)
class Page:
    source: str
    number: int
    lines: tuple[Line, ...]


def list_documents(data_dir: Path) -> list[Path]:
    return sorted(data_dir.glob("*.pdf")) if data_dir.is_dir() else []


def _cell(value: str | None) -> str:
    return " ".join((value or "").split())


def table_to_lines(rows: list[list[str | None]]) -> list[str]:
    """Turn each table row into "Header: value" text so it can be read on its own."""
    cleaned = [[_cell(value) for value in row] for row in rows]
    cleaned = [row for row in cleaned if any(row)]
    if len(cleaned) < 2:
        return [" | ".join(filter(None, row)) for row in cleaned]
    header, *body = cleaned
    return [
        "; ".join(
            f"{name}: {value}" if name else value
            for name, value in zip(header, row)
            if value
        )
        for row in body
    ]


def _line_text(spans: list[dict]) -> str:
    """Join a line's spans, restoring rupee signs drawn with the symbol font."""
    parts = []
    for index, span in enumerate(spans):
        following = spans[index + 1]["text"].lstrip() if index + 1 < len(spans) else ""
        missing_rupee = (
            _SYMBOL_FONT in span["font"]
            and span["text"].strip() in _SQUARE_TEXT
            and following[:1].isdigit()
        )
        parts.append("₹" if missing_rupee else span["text"])
    return "".join(parts)


def _find_tables(
    page: pymupdf.Page, headers: dict[tuple[int, ...], list], restore_rupee: bool
) -> list[tuple[pymupdf.Rect, list[str]]]:
    """Return the page's tables as text rows.

    ``headers`` carries shaded header rows forward, so that the rows of a table
    that continues on the next page keep their column names.
    """
    shaded = [
        drawing["rect"]
        for drawing in page.get_drawings()
        if drawing.get("fill") and max(drawing["fill"]) < 0.99
    ]
    tables = []
    for table in sorted(page.find_tables().tables, key=lambda item: item.bbox[1]):
        # Bordered notes are often detected as one-cell tables; keep those as text.
        if table.col_count < 2:
            continue
        rows = table.extract()
        if restore_rupee:
            rows = [[_SQUARE_IN_CELL.sub("₹", cell or "") for cell in row] for row in rows]

        first = pymupdf.Rect(table.rows[0].bbox)
        layout = tuple(round(cell[0]) for cell in table.rows[0].cells if cell)
        centre = pymupdf.Point((first.x0 + first.x1) / 2, (first.y0 + first.y1) / 2)
        if any(centre in rect for rect in shaded):
            headers[layout] = rows[0]
        elif layout in headers and table.bbox[1] < page.rect.height * 0.15:
            rows = [headers[layout], *rows]

        if len(rows) >= 2:
            tables.append((pymupdf.Rect(table.bbox), table_to_lines(rows)))
    return tables


def _extract_lines(page: pymupdf.Page, headers: dict[tuple[int, ...], list]) -> list[Line]:
    height = page.rect.height or 1.0
    content = page.get_text("dict", sort=True)["blocks"]
    restore_rupee = any(
        _SYMBOL_FONT in span["font"] and span["text"].strip() in _SQUARE_TEXT
        for block in content
        for line in block.get("lines", [])
        for span in line["spans"]
    )
    tables = _find_tables(page, headers, restore_rupee)
    pending = list(tables)
    lines: list[Line] = []
    block_number = 0

    def add_table(rect: pymupdf.Rect, rows: list[str]) -> None:
        nonlocal block_number
        block_number += 1
        lines.extend(
            Line(row, block=block_number, top=rect.y0 / height, is_table_row=True) for row in rows
        )

    for block in content:
        if block["type"] != 0:
            continue
        while pending and pending[0][0].y0 <= block["bbox"][1]:
            add_table(*pending.pop(0))
        block_number += 1
        for line in block["lines"]:
            spans = [span for span in line["spans"] if span["text"].strip()]
            if not spans:
                continue
            rect = pymupdf.Rect(line["bbox"])
            centre = pymupdf.Point((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2)
            if any(centre in table_rect for table_rect, _ in tables):
                continue
            lines.append(
                Line(
                    text=_line_text(line["spans"]),
                    size=round(max(span["size"] for span in spans), 1),
                    bold=all(
                        span["flags"] & _BOLD_FLAG or "bold" in span["font"].lower()
                        for span in spans
                    ),
                    block=block_number,
                    top=rect.y0 / height,
                )
            )
    for table in pending:
        add_table(*table)
    return lines


def load_pdf(path: Path) -> list[Page]:
    headers: dict[tuple[int, ...], list] = {}
    with pymupdf.open(path) as document:
        return [
            Page(path.name, number, tuple(_extract_lines(page, headers)))
            for number, page in enumerate(document, start=1)
        ]
