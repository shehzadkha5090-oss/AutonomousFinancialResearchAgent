"""Long-term (semantic) memory: the vector store (spec Section 7).

Two backends behind one interface, same labelling discipline as
Days 5's sentiment/search tools:

``ChromaVectorStore``
    The spec's store: local Chroma collection, persisted under
    ``chroma_db/`` (gitignored). Used automatically when ``chromadb``
    is installed.

``LocalVectorStore`` (fallback)
    Stdlib-only store: documents + embeddings in one JSON file
    (atomic write), cosine search in Python. Weaker at scale, exact
    same contract, and its ``backend`` name says what it is. This is
    what runs on a bare clone, so memory works with no install and
    no API key - and a fallback result is never dressed as Chroma.

Discipline (spec Sections 5 and 7): memory is checked before
external calls and written after verification. Every document
carries ticker / source_type / date / verified / session metadata;
``verified`` defaults to ``False`` and only a fact-checked finding
should be stored with ``True``. Duplicate content is not stored
twice (schema rule): re-storing returns the existing document ID.
Search results carry similarity, age in days and a ``stale`` flag so
old memory is refreshed externally, never treated as current.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import uuid
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from memory.chunking import chunk_document
from memory.embeddings import Embedder, cosine_similarity, get_embedder

#: News/facts older than this are flagged stale on retrieval.
STALE_AFTER_DAYS = 90
DEFAULT_PERSIST_DIR = Path(__file__).resolve().parent.parent / "chroma_db"


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _age_days(date_str: str | None, today: date | None = None) -> int | None:
    if not date_str:
        return None
    try:
        stored = date.fromisoformat(str(date_str)[:10])
    except ValueError:
        return None
    return ((today or _today()) - stored).days


def _document_id(content: str, metadata: dict[str, Any]) -> str:
    key = content + "|" + json.dumps(metadata, sort_keys=True, default=str)
    return "doc-" + hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


class LocalVectorStore:
    """JSON-file vector store (stdlib fallback for Chroma)."""

    backend = "local-json-vector-store (stdlib fallback, not Chroma)"

    def __init__(self, persist_dir: str | Path | None = None,
                 embedder: Embedder | None = None,
                 in_memory: bool = False) -> None:
        self.embedder = embedder or get_embedder()
        self.in_memory = in_memory
        self.path = None if in_memory else (
            Path(persist_dir or DEFAULT_PERSIST_DIR) / "local_memory.json")
        self._docs: list[dict[str, Any]] = self._load()

    # -- persistence -------------------------------------------------
    def _load(self) -> list[dict[str, Any]]:
        if self.path is None or not self.path.is_file():
            return []
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            return list(data.get("documents", []))
        except (ValueError, OSError):
            return []  # corrupt store = empty memory, disclosed by count

    def _save(self) -> None:
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"backend": self.backend,
                              "embedder": self.embedder.name,
                              "documents": self._docs})
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(tmp, self.path)  # atomic: no half-written store
        except BaseException:
            if os.path.exists(tmp):
                os.unlink(tmp)
            raise

    # -- core operations ---------------------------------------------
    def count(self) -> int:
        return len(self._docs)

    def store(self, content: str,
              metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        metadata = dict(metadata or {})
        chunks = chunk_document(content, metadata.get("source_type", "note"),
                                headline=metadata.get("headline", ""))
        if not chunks:
            return {"stored": False, "document_id": None, "chunks": 0,
                    "duplicate": False, "note": "Empty content; nothing stored."}
        parent_id = _document_id(content, metadata)
        existing = [d for d in self._docs if d["parent_id"] == parent_id]
        if existing:
            return {"stored": False, "document_id": parent_id,
                    "chunks": len(existing), "duplicate": True,
                    "note": "Already in memory; duplicate not stored."}
        stored_at = datetime.now(timezone.utc).isoformat()
        for chunk in chunks:
            self._docs.append({
                "id": f"{parent_id}#{chunk.index}",
                "parent_id": parent_id,
                "content": chunk.text,
                "section": chunk.section,
                "embedding": self.embedder.embed(chunk.text),
                "metadata": {
                    "ticker": (metadata.get("ticker") or "").upper() or None,
                    "source_type": metadata.get("source_type", "note"),
                    "date": metadata.get("date"),
                    "verified": bool(metadata.get("verified", False)),
                    "session_id": metadata.get("session_id"),
                    "confidence": metadata.get("confidence"),
                },
                "stored_at": stored_at,
            })
        self._save()
        return {"stored": True, "document_id": parent_id,
                "chunks": len(chunks), "duplicate": False}

    def search(self, query: str, top_k: int = 5,
               filter: dict[str, Any] | None = None,
               min_similarity: float = 0.0) -> list[dict[str, Any]]:
        filter = filter or {}
        query_vector = self.embedder.embed(query)
        scored = []
        for doc in self._docs:
            meta = doc["metadata"]
            if filter.get("ticker") and \
                    meta.get("ticker") != str(filter["ticker"]).upper():
                continue
            if filter.get("source_type") and \
                    meta.get("source_type") != filter["source_type"]:
                continue
            if "verified" in filter and \
                    meta.get("verified") != bool(filter["verified"]):
                continue
            score = cosine_similarity(query_vector, doc["embedding"])
            if score < min_similarity:
                continue
            age = _age_days(meta.get("date") or doc["stored_at"][:10])
            scored.append({
                "content": doc["content"],
                "similarity_score": round(score, 4),
                "section": doc["section"],
                "metadata": meta,
                "document_id": doc["parent_id"],
                "stored_at": doc["stored_at"],
                "age_days": age,
                "stale": age is not None and age > STALE_AFTER_DAYS,
            })
        scored.sort(key=lambda r: r["similarity_score"], reverse=True)
        return scored[:top_k]

    def delete(self, document_id: str) -> int:
        before = len(self._docs)
        self._docs = [d for d in self._docs
                      if d["parent_id"] != document_id]
        removed = before - len(self._docs)
        if removed:
            self._save()
        return removed


class ChromaVectorStore:  # pragma: no cover - needs optional package
    """Spec backend: local Chroma collection (when chromadb installed)."""

    backend = "chromadb (local persistent collection)"

    def __init__(self, persist_dir: str | Path | None = None,
                 embedder: Embedder | None = None) -> None:
        import chromadb

        self.embedder = embedder or get_embedder()
        path = Path(persist_dir or DEFAULT_PERSIST_DIR)
        path.mkdir(parents=True, exist_ok=True)
        client = chromadb.PersistentClient(path=str(path))
        self._collection = client.get_or_create_collection(
            "ara1_long_term_memory", metadata={"hnsw:space": "cosine"})

    def count(self) -> int:
        return self._collection.count()

    def store(self, content: str,
              metadata: dict[str, Any] | None = None) -> dict[str, Any]:
        metadata = dict(metadata or {})
        chunks = chunk_document(content, metadata.get("source_type", "note"),
                                headline=metadata.get("headline", ""))
        if not chunks:
            return {"stored": False, "document_id": None, "chunks": 0,
                    "duplicate": False, "note": "Empty content; nothing stored."}
        parent_id = _document_id(content, metadata)
        existing = self._collection.get(where={"parent_id": parent_id})
        if existing["ids"]:
            return {"stored": False, "document_id": parent_id,
                    "chunks": len(existing["ids"]), "duplicate": True,
                    "note": "Already in memory; duplicate not stored."}
        stored_at = datetime.now(timezone.utc).isoformat()
        self._collection.add(
            ids=[f"{parent_id}#{c.index}" for c in chunks],
            documents=[c.text for c in chunks],
            embeddings=[self.embedder.embed(c.text) for c in chunks],
            metadatas=[{
                "parent_id": parent_id, "section": c.section,
                "ticker": (metadata.get("ticker") or "").upper(),
                "source_type": metadata.get("source_type", "note"),
                "date": metadata.get("date") or "",
                "verified": bool(metadata.get("verified", False)),
                "session_id": metadata.get("session_id") or "",
                "stored_at": stored_at,
            } for c in chunks],
        )
        return {"stored": True, "document_id": parent_id,
                "chunks": len(chunks), "duplicate": False}

    def search(self, query: str, top_k: int = 5,
               filter: dict[str, Any] | None = None,
               min_similarity: float = 0.0) -> list[dict[str, Any]]:
        if self.count() == 0:
            return []
        where: dict[str, Any] = {}
        filter = filter or {}
        if filter.get("ticker"):
            where["ticker"] = str(filter["ticker"]).upper()
        if filter.get("source_type"):
            where["source_type"] = filter["source_type"]
        result = self._collection.query(
            query_embeddings=[self.embedder.embed(query)],
            n_results=min(top_k, self.count()),
            where=where or None)
        hits = []
        for doc, meta, distance in zip(
                result["documents"][0], result["metadatas"][0],
                result["distances"][0]):
            score = 1.0 - float(distance)  # cosine distance -> similarity
            if score < min_similarity:
                continue
            age = _age_days(meta.get("date") or meta.get("stored_at", "")[:10])
            hits.append({
                "content": doc, "similarity_score": round(score, 4),
                "section": meta.get("section", ""),
                "metadata": {"ticker": meta.get("ticker") or None,
                             "source_type": meta.get("source_type"),
                             "date": meta.get("date") or None,
                             "verified": bool(meta.get("verified")),
                             "session_id": meta.get("session_id") or None},
                "document_id": meta.get("parent_id"),
                "stored_at": meta.get("stored_at"),
                "age_days": age,
                "stale": age is not None and age > STALE_AFTER_DAYS,
            })
        return hits

    def delete(self, document_id: str) -> int:
        existing = self._collection.get(where={"parent_id": document_id})
        if existing["ids"]:
            self._collection.delete(ids=existing["ids"])
        return len(existing["ids"])


def build_vector_store(persist_dir: str | Path | None = None,
                       embedder: Embedder | None = None,
                       in_memory: bool = False):
    """Chroma when installed, labelled local fallback otherwise."""
    if not in_memory:
        try:
            return ChromaVectorStore(persist_dir, embedder)
        except Exception:
            pass  # chromadb absent: degrade, backend name discloses it
    return LocalVectorStore(persist_dir, embedder, in_memory=in_memory)


class MemoryTools:
    """Registry handlers for vector_db_search / vector_db_store.

    The store is built lazily on first use, so constructing a
    registry (tests, demo) never touches disk.
    """

    def __init__(self, store: Any | None = None,
                 persist_dir: str | Path | None = None,
                 session_id: str | None = None) -> None:
        self._store = store
        self._persist_dir = persist_dir
        self.session_id = session_id or f"session-{uuid.uuid4().hex[:8]}"

    @property
    def store(self):
        if self._store is None:
            self._store = build_vector_store(self._persist_dir)
        return self._store

    def vector_db_search(self, args: dict[str, Any]) -> dict[str, Any]:
        chunks = self.store.search(args["query"],
                                   top_k=args.get("top_k", 5),
                                   filter=args.get("filter") or {})
        return {
            "query": args["query"],
            "top_k": args.get("top_k", 5),
            "filter": args.get("filter", {}),
            "chunks": chunks,
            "memory_hits": len(chunks),
            "documents_in_memory": self.store.count(),
            "backend": self.store.backend,
            "embedder": self.store.embedder.name,
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "note": ("No prior research in memory for this query; "
                     "research externally." if not chunks else
                     "Check age_days/stale: refresh stale facts externally."),
        }

    def vector_db_store(self, args: dict[str, Any]) -> dict[str, Any]:
        metadata = dict(args.get("metadata") or {})
        metadata.setdefault("session_id", self.session_id)
        result = self.store.store(args["content"], metadata)
        return {**result, "metadata": metadata,
                "backend": self.store.backend,
                "embedder": self.store.embedder.name,
                "documents_in_memory": self.store.count()}
