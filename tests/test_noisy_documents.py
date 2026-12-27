"""Handling of awkward source PDFs: missing glyphs, split tables and repeated text.

All content here is about an imaginary product; it is not FinBase policy data.
"""

from pathlib import Path

import pymupdf

from app.services.chunking import chunk_document
from app.services.document_loader import Line, Page, _line_text, load_pdf
from app.services.preprocessing import Block, clean_pages, remove_repeats
from app.services.retriever import split_question


def _page(number: int, *lines: Line) -> Page:
    return Page("sample_5.pdf", number, lines)


def test_rupee_drawn_with_a_symbol_font_is_restored():
    spans = [
        {"text": "Fee of ", "font": "Helvetica"},
        {"text": "I", "font": "ZapfDingbats"},
        {"text": "199 and I2 type", "font": "Helvetica"},
    ]
    assert _line_text(spans) == "Fee of ₹199 and I2 type"


def _draw_table(page: pymupdf.Page, top: float, rows: list[list[str]], shaded_header: bool) -> None:
    xs = [60, 260, 460]
    ys = [top + 20 * index for index in range(len(rows) + 1)]
    if shaded_header:
        page.draw_rect((xs[0], ys[0], xs[-1], ys[1]), color=None, fill=(0.93, 0.95, 0.97))
    for x in xs:
        page.draw_line((x, ys[0]), (x, ys[-1]))
    for y in ys:
        page.draw_line((xs[0], y), (xs[-1], y))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            page.insert_text((xs[c] + 5, ys[r] + 14), value, fontsize=10)


def test_table_continued_on_the_next_page_keeps_its_headers(tmp_path: Path):
    document = pymupdf.open()
    _draw_table(document.new_page(), 700, [["Plan", "Fee"], ["Basic", "Rs 10"]], True)
    _draw_table(document.new_page(), 40, [["Plus", "Rs 20"], ["Max", "Rs 30"]], False)
    path = tmp_path / "split.pdf"
    document.save(path)

    rows = [line.text for page in load_pdf(path) for line in page.lines if line.is_table_row]

    assert rows == ["Plan: Basic; Fee: Rs 10", "Plan: Plus; Fee: Rs 20", "Plan: Max; Fee: Rs 30"]


def test_markdown_contents_links_and_serial_labels_are_removed():
    blocks = clean_pages(
        [
            _page(
                1,
                Line("• [Section 1: Widgets](#section-1)", block=1),
                Line("The fee is **0.50% p.a.** via `help@example.com`.", block=2),
                Line("Q001: Can a widget be paused? (Support case 1)", bold=True, block=3),
                Line("Yes, for 2 months.", block=4),
            )
        ]
    )

    assert [block.text for block in blocks] == [
        "The fee is 0.50% p.a. via help@example.com.",
        "Q001: Can a widget be paused?",
        "Yes, for 2 months.",
    ]


def test_a_line_repeated_in_page_bodies_is_not_treated_as_a_header():
    footnote = "• Audit note: reviewed yearly."
    pages = [
        _page(number, Line(footnote, top=0.05, block=1), Line(footnote, top=0.5, block=2))
        for number in range(1, 5)
    ]

    assert any("Audit note" in block.text for block in clean_pages(pages))


def _faq(number: int, answer: str) -> list[Block]:
    return [
        Block("paragraph", f"Q{number:03d}: How long is the widget trial?", 1),
        Block("paragraph", f"{answer} [Clause WDG-POL-{number:03d}].", 1),
        Block("paragraph", f"• Audit reference WDG-AUD-{number:04d}.", 1),
    ]


def test_repeats_are_dropped_but_different_answers_are_kept():
    blocks = [
        Block("heading", "Section 1: Widget Standards 1", 1),
        Block("paragraph", "• Rule 1.1: The limit is 5 units.", 1),
        Block("heading", "Section 2: Widget Standards 2", 1),
        Block("paragraph", "• Rule 2.1: The limit is 5 units.", 1),
        Block("paragraph", "• Rule 2.2: The limit is 9 units.", 1),
        Block("heading", "Section 3: FAQ", 1),
        *_faq(1, "The trial is 7 days."),
        *_faq(2, "The trial is 7 days."),
        *_faq(3, "The trial is 14 days."),
    ]

    text = " ".join(block.text for block in remove_repeats(blocks))

    assert text.count("The limit is 5 units") == 1
    assert "The limit is 9 units" in text
    assert text.count("The trial is 7 days") == 1
    assert "The trial is 14 days" in text
    assert "WDG-AUD-0002" not in text  # footnotes go with their repeated entry


def test_each_faq_entry_gets_its_own_chunk():
    blocks = [
        Block("heading", "Section 3: FAQ", 1),
        *_faq(1, "The trial is 7 days."),
        *_faq(2, "The trial is 14 days."),
    ]

    chunks = chunk_document(blocks, "sample_5.pdf")

    assert len(chunks) == 2
    assert "7 days" in chunks[0].text and "14 days" not in chunks[0].text


def test_only_two_part_questions_are_split():
    assert split_question("Is there a charge for widget transfers, and how fast are refunds paid?") == [
        "Is there a charge for widget transfers",
        "how fast are refunds paid",
    ]
    assert split_question("What are the terms and conditions for widgets?") == []
    assert split_question("How do the Basic and Plus widget fees differ?") == []
