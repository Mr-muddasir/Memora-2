"""Deterministic item-location question classifier & normalizer (PRD §7.2, §8.1, FR-M5-09).

Recognizes English questions asking where a household/personal item is (e.g.,
"Where are my keys?", "Have you seen my reading glasses?", "Where did I leave
the TV remote?") without calling an LLM, and normalizes the extracted item name
to a canonical `item_key`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from types import MappingProxyType

# Canonical item_key mapping for synonyms and plurals (PRD §7.2).
DEFAULT_SYNONYMS: MappingProxyType[str, str] = MappingProxyType(
    {
        "key": "key",
        "keys": "key",
        "house key": "key",
        "house keys": "key",
        "car key": "key",
        "car keys": "key",
        "front door key": "key",
        "front door keys": "key",
        "door key": "key",
        "door keys": "key",
        "glasses": "glasses",
        "eyeglasses": "glasses",
        "spectacles": "glasses",
        "reading glasses": "glasses",
        "sunglasses": "glasses",
        "wallet": "wallet",
        "purse": "wallet",
        "billfold": "wallet",
        "phone": "phone",
        "mobile": "phone",
        "mobile phone": "phone",
        "cell phone": "phone",
        "cellphone": "phone",
        "smartphone": "phone",
        "telephone": "phone",
        "remote": "remote control",
        "remote control": "remote control",
        "tv remote": "remote control",
        "television remote": "remote control",
        "medicine": "medicine bottle",
        "medicine bottle": "medicine bottle",
        "pill bottle": "medicine bottle",
        "pills": "medicine bottle",
        "tablets": "medicine bottle",
        "medication": "medicine bottle",
        "inhaler": "inhaler",
        "hearing aid": "hearing aid",
        "hearing aids": "hearing aid",
        "cane": "cane",
        "walking stick": "cane",
        "cup": "cup",
        "mug": "cup",
        "teacup": "cup",
        "bag": "bag",
        "handbag": "bag",
        "backpack": "bag",
        "tote bag": "bag",
        "book": "book",
        "notebook": "notebook",
        "umbrella": "umbrella",
        "watch": "watch",
        "wristwatch": "watch",
        "charger": "charger",
        "phone charger": "charger",
        "hat": "hat",
        "cap": "hat",
        "scarf": "scarf",
        "coat": "coat",
        "jacket": "coat",
        "shoes": "shoes",
        "slippers": "slippers",
    }
)

_STRIP_PUNCT = re.compile(r"[^\w\s\-']")
_LEADING_DETERMINER = re.compile(r"^(?:my|the|our|a|an|that|those|these|some)\s+", re.IGNORECASE)
_TRAILING_FILLER = re.compile(
    r"\s+(?:right now|now|today|again|please|at|go|gone|kept|stored|placed|put|left)$",
    re.IGNORECASE,
)

# Deterministic patterns ordered from most specific to general.
_ITEM_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"^(?:hey\s+memora[,\s]+|please\s+)?"
        r"where\s+(?:did|have)\s+i\s+(?:put|leave|left|place|placed|keep|kept|set|drop|dropped)\s+"
        r"(?P<item>.+)$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:hey\s+memora[,\s]+|please\s+)?"
        r"where\s+(?:can|could|do)\s+i\s+(?:find|look\s+for|get)\s+(?P<item>.+)$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:hey\s+memora[,\s]+|please\s+)?"
        r"where\s+(?:is|are|'s|'re|was|were)\s+(?P<item>.+)$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^where(?:'s|'re)\s+(?P<item>.+)$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:have\s+you\s+seen|did\s+you\s+see|do\s+you\s+know\s+where)\s+(?P<item>.+?)(?:\s+(?:is|are|went))?$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^(?:i\s+(?:can't|cannot|cant)\s+find|i\s+lost|i'm\s+looking\s+for|i\s+am\s+looking\s+for|help\s+me\s+find|find)\s+"
        r"(?:my|the)\s+(?P<item>.+)$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^what\s+did\s+i\s+do\s+with\s+(?:my|the)\s+(?P<item>.+)$",
        re.IGNORECASE,
    ),
    re.compile(
        r"^last\s+(?:place|spot|photo|sighting)\s+(?:of|for)\s+(?P<item>.+)$",
        re.IGNORECASE,
    ),
)

# Non-item places/events/people that might start with "Where is..." (must route to semantic search).
_NON_ITEM_WORDS: frozenset[str] = frozenset(
    {
        "appointment",
        "doctor",
        "hospital",
        "clinic",
        "office",
        "pharmacy",
        "meeting",
        "visit",
        "consultation",
        "address",
        "building",
        "room",
    }
)


@dataclass(frozen=True, slots=True)
class ItemQuestionMatch:
    raw_item: str
    item_key: str


def normalize_item_key(
    raw_name: str,
    synonyms: MappingProxyType[str, str] | dict[str, str] = DEFAULT_SYNONYMS,
) -> str:
    """Normalize a raw item phrase ('my reading glasses!') to a canonical `item_key` ('glasses')."""
    cleaned = _STRIP_PUNCT.sub(" ", raw_name).lower()
    cleaned = " ".join(cleaned.split())
    while True:
        next_cleaned = _LEADING_DETERMINER.sub("", cleaned)
        next_cleaned = _TRAILING_FILLER.sub("", next_cleaned).strip()
        if next_cleaned == cleaned:
            break
        cleaned = next_cleaned

    if not cleaned:
        return ""
    if cleaned in synonyms:
        return synonyms[cleaned]
    # Simple singularization fallback for regular English plurals (not ending in 'ss' like glasses).
    if cleaned.endswith("ies") and len(cleaned) > 4:  # noqa: PLR2004
        singular = cleaned[:-3] + "y"
        return synonyms.get(singular, singular)
    if cleaned.endswith("s") and not cleaned.endswith("ss") and len(cleaned) > 3:  # noqa: PLR2004
        singular = cleaned[:-1]
        return synonyms.get(singular, singular)
    return cleaned


def classify_item_question(
    query: str,
    synonyms: MappingProxyType[str, str] | dict[str, str] = DEFAULT_SYNONYMS,
) -> ItemQuestionMatch | None:
    """Return `ItemQuestionMatch` if `query` asks where an item is, else `None`."""
    stripped = " ".join(_STRIP_PUNCT.sub(" ", query).split())
    if not stripped:
        return None

    for pattern in _ITEM_PATTERNS:
        m = pattern.match(stripped)
        if m is None:
            continue
        raw_candidate = m.group("item").strip()
        key = normalize_item_key(raw_candidate, synonyms=synonyms)
        if not key or len(key.split()) > 4:  # noqa: PLR2004
            continue
        first_words = set(key.split())
        if first_words & _NON_ITEM_WORDS:
            return None
        display = _LEADING_DETERMINER.sub("", raw_candidate).strip()
        display = _TRAILING_FILLER.sub("", display).strip() or key
        return ItemQuestionMatch(raw_item=display.lower(), item_key=key)

    return None
