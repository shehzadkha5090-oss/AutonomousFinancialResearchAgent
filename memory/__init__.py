"""ARA-1 three-layer memory (spec Section 7, built Day 6).

Short-term: ``ContextManager`` (budgeted working memory).
Long-term: ``build_vector_store`` - Chroma when installed, labelled
stdlib local store otherwise; MiniLM embeddings when installed,
labelled hashing embedder otherwise.
Episodic: ``EpisodicLog`` (JSON Lines process experience).

Memory is checked before external calls and written after
verification; unverified findings are stored ``verified=False`` and
stale hits are flagged for external refresh, never treated as
current fact.
"""

from memory.chunking import Chunk, chunk_document
from memory.context_manager import ContextManager, summarise_step
from memory.embeddings import HashingEmbedder, get_embedder
from memory.episodic import EpisodicLog
from memory.vector_store import (
    LocalVectorStore,
    MemoryTools,
    build_vector_store,
)

__all__ = [
    "Chunk",
    "ContextManager",
    "EpisodicLog",
    "HashingEmbedder",
    "LocalVectorStore",
    "MemoryTools",
    "build_vector_store",
    "chunk_document",
    "get_embedder",
    "summarise_step",
]
