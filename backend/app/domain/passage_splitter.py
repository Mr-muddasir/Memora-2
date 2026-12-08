"""Clean text and split into ordered passages for semantic indexing (FR-M4-08/09, PRD §9.2).

Rules:
- Collapse repeated horizontal whitespace and strip trailing spaces per line.
- Collapse 3+ consecutive newlines into a single blank line (`\\n\\n`).
- Split into passages of ~`target_words` words with ~`overlap_words` overlap,
  preferring sentence boundaries (`.`, `!`, `?`, or paragraph break) so passages
  read naturally when shown as sources.
"""

from __future__ import annotations

import re

_HORIZONTAL_SPACE = re.compile(r"[^\S\n]+")
_MULTI_BLANK = re.compile(r"\n{3,}")
_SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+|\n\n+")


def normalize_text(raw: str) -> str:
    """Normalize whitespace and drop repeated blank lines (FR-M4-08)."""
    unix = raw.replace("\r\n", "\n").replace("\r", "\n")
    lines = [_HORIZONTAL_SPACE.sub(" ", line).strip() for line in unix.split("\n")]
    joined = "\n".join(lines).strip()
    return _MULTI_BLANK.sub("\n\n", joined)


def _split_long_unit(unit: str, target_words: int) -> list[str]:
    """Break a single run-on sentence that exceeds `target_words` into word chunks."""
    words = unit.split()
    if len(words) <= target_words:
        return [unit]
    return [" ".join(words[i : i + target_words]) for i in range(0, len(words), target_words)]


def split_into_passages(
    raw: str,
    *,
    target_words: int = 160,
    overlap_words: int = 20,
) -> list[str]:
    """Clean `raw` and divide into ordered passage strings (index = `position`)."""
    if overlap_words >= target_words:
        raise ValueError("overlap_words must be smaller than target_words")

    cleaned = normalize_text(raw)
    if not cleaned:
        return []

    raw_units = [u.strip() for u in _SENTENCE_SPLIT.split(cleaned) if u.strip()]
    units: list[str] = []
    for u in raw_units:
        units.extend(_split_long_unit(u, target_words))

    passages: list[str] = []
    current_units: list[str] = []
    current_words = 0

    for unit in units:
        unit_words = len(unit.split())
        if current_units and current_words + unit_words > target_words:
            passages.append(" ".join(current_units))
            # Carry trailing sentences up to `overlap_words` into the next passage.
            overlap: list[str] = []
            overlap_count = 0
            for prev in reversed(current_units):
                w = len(prev.split())
                if overlap and overlap_count + w > overlap_words:
                    break
                if w <= overlap_words or not overlap:
                    overlap.insert(0, prev)
                    overlap_count += w
                if overlap_count >= overlap_words:
                    break
            # If the single carried sentence was itself >= target_words, trim to tail words.
            if overlap_count >= target_words:
                tail_words = overlap[-1].split()[-overlap_words:] if overlap_words > 0 else []
                overlap = [" ".join(tail_words)] if tail_words else []
                overlap_count = len(tail_words)
            current_units = overlap
            current_words = overlap_count

        current_units.append(unit)
        current_words += unit_words

    if current_units:
        last = " ".join(current_units)
        if not passages or passages[-1] != last:
            passages.append(last)

    return passages
