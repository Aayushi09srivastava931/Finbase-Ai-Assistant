"""Numerical accuracy check: every figure in an answer must come from the sources."""

from __future__ import annotations

import re
from typing import Iterable

_NUMBER = re.compile(r"(?<![A-Za-z0-9])\d[\d,]*(?:\.\d+)?")
_LIST_MARKER = re.compile(r"(?m)^\s*\d{1,2}[.)]\s+")
_SCALED = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(lakhs?|crores?)\b", re.IGNORECASE)

_NUMBER_WORDS = {
    word: str(value)
    for value, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
    )
}
_NUMBER_WORDS.update(
    {"thirty": "30", "forty": "40", "fifty": "50", "sixty": "60", "ninety": "90", "nil": "0"}
)


def _canonical(number: str) -> str:
    value = number.replace(",", "")
    if "." in value:
        value = value.rstrip("0").rstrip(".")
    if value.startswith("0."):
        return value
    return value.lstrip("0") or "0"


def figures(text: str) -> set[str]:
    return {_canonical(match) for match in _NUMBER.findall(_LIST_MARKER.sub("", text))}


def _supported_figures(sources: Iterable[str]) -> set[str]:
    supported: set[str] = set()
    for source in sources:
        supported |= {_canonical(match) for match in _NUMBER.findall(source)}
        # "₹1 lakh" also supports "₹1,00,000".
        for amount, unit in _SCALED.findall(source):
            scale = 100_000 if unit.lower().startswith("lakh") else 10_000_000
            supported.add(_canonical(f"{float(amount.replace(',', '')) * scale:.2f}"))
        # "two business days" also supports "2 business days".
        words = set(re.findall(r"[a-z]+", source.lower()))
        supported |= {digit for word, digit in _NUMBER_WORDS.items() if word in words}
    return supported


def unsupported_figures(answer: str, sources: Iterable[str]) -> set[str]:
    return figures(answer) - _supported_figures(sources)
