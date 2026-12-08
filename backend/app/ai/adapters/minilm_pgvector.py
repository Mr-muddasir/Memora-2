"""`sentence-transformers` (`all-MiniLM-L6-v2`) + `pgvector` SemanticIndex (PRD §2.1, §9.3).

Every SQL query against `passage_embeddings` binds `owner_id = :owner_id` so one
patient's embeddings can never be searched or deleted by another user (FR-M5-05).
"""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import bindparam, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.ai.circuit_breaker import CircuitBreaker
from app.ai.interfaces import PassageHit
from app.common.logging import get_logger
from app.domain.models import TextPassage

_log = get_logger(__name__)
_EXPECTED_DIM = 384


def _format_pgvector(values: Sequence[float]) -> str:
    """Serialize a 384-dim float vector into pgvector's `[0.1,0.2,...]` text literal."""
    if len(values) != _EXPECTED_DIM:
        raise ValueError(f"Expected {_EXPECTED_DIM}-dim embedding, got {len(values)}")
    return "[" + ",".join(f"{v:.6f}" for v in values) + "]"


class MiniLmPgvectorSemanticIndex:
    """Production semantic index storing normalized 384-dim vectors in `passage_embeddings`."""

    def __init__(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        model_name: str = "all-MiniLM-L6-v2",
        max_concurrent: int = 4,
        breaker: CircuitBreaker | None = None,
    ) -> None:
        """Configure the Postgres session factory, model name, concurrency cap, and breaker."""
        self._sessions = session_factory
        self._model_name = model_name
        self._semaphore = asyncio.Semaphore(max_concurrent)
        self._breaker = breaker or CircuitBreaker()
        self._encoder: Any = None
        self._load_lock = asyncio.Lock()

    async def _ensure_encoder(self) -> Any:
        """Lazy-load the SentenceTransformer model once per process under an async lock."""
        if self._encoder is not None:
            return self._encoder
        async with self._load_lock:
            if self._encoder is None:
                # Offload blocking model weights loading to a worker thread.
                self._encoder = await asyncio.to_thread(self._load_sync)
                _log.info("embedding_model_loaded", model=self._model_name)
        return self._encoder

    def _load_sync(self) -> Any:
        """Synchronous helper that imports and initializes SentenceTransformer on CPU."""
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415

        return SentenceTransformer(self._model_name, device="cpu")

    async def _embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Encode texts into L2-normalized 384-dim vectors, bounded by `_semaphore`."""
        encoder = await self._ensure_encoder()
        async with self._semaphore:
            # `normalize_embeddings=True` makes pgvector cosine distance match 1 - dot product.
            matrix = await asyncio.to_thread(
                encoder.encode,
                list(texts),
                normalize_embeddings=True,
                convert_to_numpy=True,
            )
        return [[float(x) for x in row] for row in matrix]

    async def index_passages(
        self,
        owner_id: UUID,
        memory_id: UUID,
        passages: Sequence[TextPassage],
    ) -> None:
        """Embed passages with MiniLM and atomically replace rows in `passage_embeddings`."""
        async def _run() -> None:
            # Compute embeddings outside/before the DB transaction writes.
            vectors = await self._embed([p.text for p in passages]) if passages else []
            async with self._sessions() as session:
                # Delete stale vectors for this memory first, then insert the new ones.
                await session.execute(
                    text(
                        "DELETE FROM passage_embeddings "
                        "WHERE owner_id = :owner_id AND memory_id = :memory_id"
                    ),
                    {"owner_id": owner_id, "memory_id": memory_id},
                )
                for passage, vec in zip(passages, vectors, strict=True):
                    await session.execute(
                        text(
                            "INSERT INTO passage_embeddings "
                            "(passage_id, owner_id, memory_id, embedding) "
                            "VALUES (:passage_id, :owner_id, :memory_id, CAST(:vec AS vector))"
                        ),
                        {
                            "passage_id": passage.passage_id,
                            "owner_id": owner_id,
                            "memory_id": memory_id,
                            "vec": _format_pgvector(vec),
                        },
                    )
                await session.commit()

        await self._breaker.call(_run)

    async def search(
        self,
        owner_id: UUID,
        query: str,
        *,
        top_k: int = 10,
        min_score: float = 0.35,
        allowed_memory_ids: frozenset[UUID] | None = None,
    ) -> list[PassageHit]:
        """Run cosine-similarity search strictly scoped to `owner_id`'s embeddings."""
        if allowed_memory_ids is not None and not allowed_memory_ids:
            return []

        async def _run() -> list[PassageHit]:
            # Embed the user's query string into a 384-dim vector.
            q_vec = _format_pgvector((await self._embed([query]))[0])
            # Fetch extra candidate passages so best-passage-per-memory still fills top_k.
            candidate_limit = max(top_k * 4, 20)
            # `<=>` is pgvector's cosine distance operator (0 = identical, 2 = opposite),
            # so `1 - distance` gives cosine similarity in [-1, 1].
            if allowed_memory_ids is None:
                stmt = text(
                    "SELECT passage_id, memory_id, "
                    "1 - (embedding <=> CAST(:qvec AS vector)) AS score "
                    "FROM passage_embeddings "
                    "WHERE owner_id = :owner_id "
                    "ORDER BY embedding <=> CAST(:qvec AS vector) ASC "
                    "LIMIT :lim"
                )
                params: dict[str, Any] = {
                    "owner_id": owner_id,
                    "qvec": q_vec,
                    "lim": candidate_limit,
                }
            else:
                stmt = text(
                    "SELECT passage_id, memory_id, "
                    "1 - (embedding <=> CAST(:qvec AS vector)) AS score "
                    "FROM passage_embeddings "
                    "WHERE owner_id = :owner_id AND memory_id IN :mids "
                    "ORDER BY embedding <=> CAST(:qvec AS vector) ASC "
                    "LIMIT :lim"
                ).bindparams(bindparam("mids", expanding=True))
                params = {
                    "owner_id": owner_id,
                    "qvec": q_vec,
                    "mids": list(allowed_memory_ids),
                    "lim": candidate_limit,
                }

            async with self._sessions() as session:
                rows = (await session.execute(stmt, params)).mappings().all()

            return [
                PassageHit(
                    passage_id=row["passage_id"],
                    memory_id=row["memory_id"],
                    score=float(row["score"]),
                )
                for row in rows
                if float(row["score"]) >= min_score
            ][:candidate_limit]

        return await self._breaker.call(_run)

    async def delete_for_memory(self, owner_id: UUID, memory_id: UUID) -> None:
        """Delete all embedding rows for a single memory."""
        async with self._sessions() as session:
            await session.execute(
                text(
                    "DELETE FROM passage_embeddings "
                    "WHERE owner_id = :owner_id AND memory_id = :memory_id"
                ),
                {"owner_id": owner_id, "memory_id": memory_id},
            )
            await session.commit()

    async def delete_for_owner(self, owner_id: UUID) -> None:
        """Delete all embedding rows belonging to `owner_id` (used on account deletion)."""
        async with self._sessions() as session:
            await session.execute(
                text("DELETE FROM passage_embeddings WHERE owner_id = :owner_id"),
                {"owner_id": owner_id},
            )
            await session.commit()
