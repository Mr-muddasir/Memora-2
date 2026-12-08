"""Unit tests for passage splitting (FR-M4-08/09) and local storage path-traversal guards."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest

from app.domain.errors import NotFoundError, ValidationFailedError
from app.domain.passage_splitter import normalize_text, split_into_passages
from app.repositories.files import LocalFileStorage, build_storage_key


def test_normalize_text_collapses_spaces_and_repeated_blank_lines() -> None:
    raw = "  Doctor said:   take   10mg.\r\n\r\n\r\n\r\nNext   visit  in  May.  \n  "
    assert normalize_text(raw) == "Doctor said: take 10mg.\n\nNext visit in May."


def test_split_into_passages_respects_sentence_boundaries_and_overlap() -> None:
    sentences = [f"Sentence number {i} has six clear words." for i in range(1, 25)]
    text = " ".join(sentences)
    passages = split_into_passages(text, target_words=30, overlap_words=7)
    assert len(passages) >= 4
    # Each sentence has 7 words -> 4 sentences (28 words) fit in passage 0;
    # overlap carries sentence 4 (sentences[3]) into passage 1.
    assert sentences[3] in passages[0]
    assert sentences[3] in passages[1]


def test_split_into_passages_handles_long_unpunctuated_run_and_empty() -> None:
    assert split_into_passages("   \n\n  ") == []
    long_run = " ".join(f"w{i}" for i in range(95))
    chunks = split_into_passages(long_run, target_words=40, overlap_words=10)
    assert len(chunks) >= 3
    with pytest.raises(ValueError, match="overlap_words"):
        split_into_passages("hello", target_words=20, overlap_words=20)


@pytest.mark.asyncio
async def test_local_file_storage_roundtrip_and_path_traversal_guard(tmp_path: Path) -> None:
    store = LocalFileStorage(tmp_path)
    owner = uuid4()
    mem_id = uuid4()
    key = build_storage_key("memora-photos", owner, mem_id, "jpg")

    await store.put(key, b"photo-bytes", content_type="image/jpeg")
    assert await store.get(key) == b"photo-bytes"

    # Any path traversal or client-supplied path is rejected
    for bad in ("../secret.txt", "memora-photos/../../etc/passwd", "plain.txt"):
        with pytest.raises(ValidationFailedError):
            await store.get(bad)

    await store.delete_for_owner(owner)
    with pytest.raises(NotFoundError):
        await store.get(key)
