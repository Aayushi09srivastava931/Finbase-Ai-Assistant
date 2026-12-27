"""Cleans extracted lines and groups them into headings, paragraphs and table rows."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, replace

from app.services.document_loader import Line, Page

# Some PDF fonts lack the rupee glyph and extract it as a box or a backtick.
_BROKEN_RUPEE = re.compile(r"[■□▯\ufffd`](?=\s?\d)")
# Markdown left in the source text: bold markers, code ticks and contents-page links.
_MARKDOWN = re.compile(r"\*\*|`")
_CONTENTS_LINK = re.compile(r"^[•●▪◦*\-\s]*\[[^\]]*\]\(#[^)]*\)$")
# A running number after an FAQ question, such as "(Payment incident case 12)".
_SERIAL_LABEL = re.compile(r"(?<=\?)\s*\([^()]*\d+\)$")
# Identifiers that differ between otherwise identical copies of the same text.
# Amounts, rates and time limits are never masked.
_POLICY_CODE = re.compile(r"\b[A-Z]{2,}(?:-[A-Z]+)+-\d+\b|\b[A-Z]{2,}-(?:\d{4}|\d{2})\b")
_SERIAL_NUMBER = re.compile(
    r"\b(section|guideline|protocol|rule|clause|standards?|q)\s*\d+(?:\.\d+)*", re.IGNORECASE
)
_PAGE_NUMBER = re.compile(r"^(page\s*)?\d+(\s*(of|/|\|)\s*\d+)?$", re.IGNORECASE)
_NAMED_HEADING = re.compile(
    r"^(section|part|chapter|annexure|appendix|schedule)\s+[0-9IVXA-Z]+\b", re.IGNORECASE
)
_NUMBERED_HEADING = re.compile(r"^\d+(\.\d+)*\.?\s+[A-Z]")
_QUESTION = re.compile(r"^(Q\s*\d*\s*[:.)\-]|FAQ\b)", re.IGNORECASE)
_LIST_ITEM = re.compile(r"^([•●▪◦*\-–]\s|\(?[0-9a-z]{1,2}[.)]\s|(A|Ans(wer)?)\s*[:.]\s)")
MARGIN = 0.09  # top and bottom share of a page where running headers sit


@dataclass(frozen=True)
class Block:
    kind: str  # "heading", "paragraph" or "table_row"
    text: str
    page: int
    size: float = 10.0


def normalize_text(text: str) -> str:
    """Tidy spacing and glyphs without altering numbers, symbols or percentages."""
    text = unicodedata.normalize("NFKC", text).replace("\u00ad", "")
    text = _MARKDOWN.sub("", _BROKEN_RUPEE.sub("₹", text))
    return " ".join(text.split())


def is_question(text: str) -> bool:
    return bool(_QUESTION.match(text)) and text.endswith("?")


def _identity(text: str) -> str:
    """Text with serial numbers masked, used to recognise repeated content."""
    masked = _SERIAL_NUMBER.sub(r"\1 #", _POLICY_CODE.sub("#", text))
    return " ".join(masked.lower().split())


def remove_repeats(blocks: list[Block]) -> list[Block]:
    """Keep the first copy of content that a document repeats with new serial numbers.

    An FAQ entry is its question, answer and footnotes. It is dropped as a whole
    when the question and answer repeat an earlier entry, so the same question
    with a different answer is kept.
    """
    seen: set[tuple[str, str]] = set()
    kept: list[Block] = []
    section = ""
    index = 0
    while index < len(blocks):
        block = blocks[index]
        if block.kind == "heading":
            section = _identity(block.text)
            kept.append(block)
            index += 1
            continue
        end = index + 1
        compared = [block]
        if is_question(block.text):
            while end < len(blocks) and blocks[end].kind != "heading" and not is_question(blocks[end].text):
                end += 1
            compared = blocks[index : min(end, index + 2)]
        key = (section, _identity(" ".join(item.text for item in compared)))
        if key not in seen:
            seen.add(key)
            kept.extend(blocks[index:end])
        index = end
    return kept


def _running_key(text: str) -> str:
    return re.sub(r"\d+", "#", text.lower())


def _find_running_lines(pages: list[list[Line]]) -> set[str]:
    """Headers and footers: lines repeated in the margins of at least half of the pages.

    A line that also appears in the body of a page is content, not a header.
    """
    counts: Counter[str] = Counter()
    for lines in pages:
        counts.update(
            {_running_key(l.text) for l in lines if l.top < MARGIN or l.top > 1 - MARGIN}
        )
    in_body = {
        _running_key(l.text) for lines in pages for l in lines if MARGIN <= l.top <= 1 - MARGIN
    }
    needed = max(3, len(pages) // 2)
    return {key for key, count in counts.items() if count >= needed and key not in in_body}


def _body_size(pages: list[list[Line]]) -> float:
    sizes: Counter[float] = Counter()
    for lines in pages:
        for line in lines:
            if not line.is_table_row:
                sizes[line.size] += len(line.text)
    return sizes.most_common(1)[0][0] if sizes else 10.0


def is_heading(line: Line, body_size: float) -> bool:
    text = line.text
    if line.is_table_row or len(text) > 140 or _QUESTION.match(text) or text.endswith("?"):
        return False
    if _LIST_ITEM.match(text) and not _NUMBERED_HEADING.match(text):
        return False
    if line.size >= body_size + 1:
        return True
    ends_sentence = text.endswith((".", ";", ","))
    if line.bold and len(text) <= 100 and not ends_sentence and not text.endswith(":"):
        return True
    return bool(_NAMED_HEADING.match(text)) and len(text) <= 90 and not ends_sentence


def clean_pages(pages: list[Page]) -> list[Block]:
    normalised = [
        [replace(line, text=normalize_text(line.text)) for line in page.lines] for page in pages
    ]
    running = _find_running_lines(normalised)
    body_size = _body_size(normalised)

    blocks: list[Block] = []
    previous: Line | None = None
    for page, lines in zip(pages, normalised):
        for line in lines:
            in_margin = line.top < MARGIN or line.top > 1 - MARGIN
            if not line.text or _CONTENTS_LINK.match(line.text) or (
                in_margin and (_running_key(line.text) in running or _PAGE_NUMBER.match(line.text))
            ):
                continue

            if line.is_table_row:
                blocks.append(Block("table_row", line.text, page.number))
            elif _wraps_question(blocks, previous, line):
                blocks[-1] = replace(blocks[-1], text=f"{blocks[-1].text} {line.text}")
            elif is_heading(line, body_size):
                last = blocks[-1] if blocks else None
                # A heading wrapped over two lines.
                if (
                    last
                    and last.kind == "heading"
                    and previous
                    and previous.block == line.block
                    and last.size == line.size
                    and not _NUMBERED_HEADING.match(line.text)
                ):
                    blocks[-1] = replace(last, text=f"{last.text} {line.text}")
                else:
                    blocks.append(Block("heading", line.text, page.number, line.size))
            elif _continues(blocks, previous, line):
                last = blocks[-1]
                joiner = "" if last.text.endswith("-") else " "
                blocks[-1] = replace(last, text=f"{last.text}{joiner}{line.text}")
            else:
                blocks.append(Block("paragraph", line.text, page.number, line.size))
            previous = line

    blocks = [
        replace(block, text=_SERIAL_LABEL.sub("", block.text))
        if _QUESTION.match(block.text)
        else block
        for block in blocks
    ]
    return remove_repeats(blocks)


def _wraps_question(blocks: list[Block], previous: Line | None, line: Line) -> bool:
    """Whether a line is the second line of a long FAQ question, in the same style."""
    return (
        bool(blocks)
        and previous is not None
        and blocks[-1].kind == "paragraph"
        and bool(_QUESTION.match(blocks[-1].text))
        and not _QUESTION.match(line.text)
        and (previous.block, previous.size, previous.bold) == (line.block, line.size, line.bold)
    )


def _continues(blocks: list[Block], previous: Line | None, line: Line) -> bool:
    """Whether a line is the wrapped remainder of the paragraph before it."""
    if not blocks or previous is None or blocks[-1].kind != "paragraph":
        return False
    if _LIST_ITEM.match(line.text) or _QUESTION.match(line.text):
        return False
    last = blocks[-1].text
    if is_question(last) and not line.text.startswith("("):
        return False  # keep an FAQ question and its answer on separate lines
    unfinished = not last.endswith((".", "?", "!", ":"))
    if previous.block == line.block:
        return not (previous.bold and not line.bold)
    return unfinished and line.text[0].islower()
