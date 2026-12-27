"""PDF extraction, cleaning, chunking and indexing."""

from conftest import FakeEmbedder, make_pdf

from app.ingest import build_chunks, sync_index
from app.services.document_loader import load_pdf, table_to_lines
from app.services.preprocessing import clean_pages, normalize_text
from app.services.vector_store import VectorStore


def test_pages_and_tables_are_extracted(data_dir):
    pages = load_pdf(data_dir / "sample_5.pdf")

    assert [page.number for page in pages] == [1, 2, 3]
    rows = [line.text for line in pages[1].lines if line.is_table_row]
    assert rows == [
        "Plan: Basic; Joining fee: Nil; Annual fee: Rs 199",
        "Plan: Plus; Joining fee: Rs 99; Annual fee: Rs 499",
    ]
    # Table cells must not also appear as loose lines.
    assert not any(line.text.strip() == "Joining fee" for line in pages[1].lines)


def test_table_rows_keep_headers_with_values():
    rows = [["Tenure", "Rate"], ["1 year", "7.50%"]]
    assert table_to_lines(rows) == ["Tenure: 1 year; Rate: 7.50%"]


def test_cleaning_keeps_figures_and_repairs_rupee_symbol():
    text = "  Limit:  ■1,00,000   at 3.49% per month,\u00a0T+2 business days "
    assert normalize_text(text) == "Limit: ₹1,00,000 at 3.49% per month, T+2 business days"


def test_headers_and_page_numbers_are_removed(data_dir):
    text = " ".join(block.text for block in clean_pages(load_pdf(data_dir / "sample_5.pdf")))

    assert "running header" not in text
    assert "Page 2" not in text
    assert "3% of the outstanding amount" in text


def test_wrapped_lines_are_joined(data_dir):
    blocks = clean_pages(load_pdf(data_dir / "sample_5.pdf"))
    paragraph = next(b for b in blocks if "foreclosure" in b.text and b.kind == "paragraph")

    assert paragraph.text.startswith("The widget foreclosure charge is 3%")
    assert paragraph.text.endswith("applies to this charge.")


def test_chunks_carry_section_page_and_clause(data_dir, settings):
    chunks = build_chunks(data_dir / "sample_5.pdf", settings)
    charge = next(c for c in chunks if "foreclosure charge" in c.text)

    assert charge.metadata == {
        "source": "sample_5.pdf",
        "category": "personal_loans",
        "page": 1,
        "section": "1. Widget plan charges",
        "clause": "TS-WD-01",
    }
    assert charge.text.startswith("Personal loans | 1. Widget plan charges\n")
    assert len({c.id for c in chunks}) == len(chunks)


def test_faq_answer_stays_with_its_question(data_dir, settings):
    chunks = build_chunks(data_dir / "sample_5.pdf", settings)
    faq = next(c for c in chunks if "be paused?" in c.text)

    assert "paused for 2 months" in faq.text


def test_reindexing_does_not_duplicate_and_picks_up_changes(data_dir, settings):
    store = VectorStore(settings.vector_db_path)
    first = sync_index(settings, store, FakeEmbedder())
    second = sync_index(settings, store, FakeEmbedder())

    assert first.indexed == ["sample_5.pdf"]
    assert second.indexed == [] and second.unchanged == ["sample_5.pdf"]
    assert second.total_chunks == first.total_chunks > 0

    make_pdf(data_dir / "sample_5.pdf", "The widget foreclosure charge is 4% of the amount.")
    third = sync_index(settings, store, FakeEmbedder())
    texts = [chunk.text for chunk in store.all_chunks()]

    assert third.indexed == ["sample_5.pdf"]
    assert any("4%" in text for text in texts)
    assert not any("3%" in text for text in texts)

    (data_dir / "sample_5.pdf").unlink()
    assert sync_index(settings, store, FakeEmbedder()).total_chunks == 0
