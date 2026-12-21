"""Local embeddings for long-term memory (spec Section 7, Day 6).

The spec names ``sentence-transformers/all-MiniLM-L6-v2`` (384
dimensions, local, free). That package is not installed in every
environment a reviewer may use, and the bare-clone rule from Days 2-5
says the test-suite and demo must run on the standard library alone.
So this module has two embedders behind one interface:

``SentenceTransformerEmbedder``
    Used automatically when ``sentence-transformers`` is installed.
    Real semantic embeddings, model named in every payload.

``HashingEmbedder`` (fallback)
    Deterministic stdlib hashing embedder, also 384 dimensions:
    word unigrams + bigrams hashed into a signed vector, L2
    normalised, cosine similarity on top. It captures lexical
    overlap, not true semantics - weaker than MiniLM, and it says so
    in its ``name`` so a hashing score never masquerades as a model
    score (same labelling discipline as Day 5 sentiment).

Both are free, on-device and need no API key.
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol, Sequence

#: Matches all-MiniLM-L6-v2 so stored vectors keep one shape.
EMBEDDING_DIM = 384
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

_TOKEN = re.compile(r"[a-z0-9][a-z0-9.\-]*")
_STOPWORDS = frozenset(
    "a an and are as at be by for from in is it of on or that the "
    "this to was were will with".split()
)


def tokenize(text: str) -> list[str]:
    """Lowercase word tokens, stopwords removed, numbers kept."""
    return [t for t in _TOKEN.findall(text.lower()) if t not in _STOPWORDS]


class Embedder(Protocol):
    name: str
    dim: int

    def embed(self, text: str) -> list[float]: ...


class HashingEmbedder:
    """Stdlib fallback: signed feature hashing, 384-d, normalised."""

    name = "hashing-embedder-stdlib-fallback (lexical, not semantic)"
    dim = EMBEDDING_DIM

    def embed(self, text: str) -> list[float]:
        tokens = tokenize(text)
        features = list(tokens)
        features += [f"{a} {b}" for a, b in zip(tokens, tokens[1:])]
        vector = [0.0] * self.dim
        for feature in features:
            digest = hashlib.md5(feature.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "little") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            # Bigrams carry phrase meaning, so weight them a little more.
            vector[index] += sign * (1.5 if " " in feature else 1.0)
        norm = math.sqrt(sum(v * v for v in vector))
        if norm == 0.0:
            return vector  # empty/stopword-only text: honest zero vector
        return [v / norm for v in vector]


class SentenceTransformerEmbedder:
    """Real MiniLM embeddings; only constructed when the package exists."""

    name = MODEL_NAME
    dim = EMBEDDING_DIM

    def __init__(self, model: object | None = None) -> None:
        if model is None:  # pragma: no cover - needs optional package
            from sentence_transformers import SentenceTransformer

            model = SentenceTransformer(MODEL_NAME)
        self._model = model

    def embed(self, text: str) -> list[float]:
        raw = self._model.encode(text, normalize_embeddings=True)
        return [float(v) for v in raw]


def get_embedder(prefer_model: bool = True) -> Embedder:
    """Best available embedder; hashing fallback, never a crash."""
    if prefer_model:
        try:
            return SentenceTransformerEmbedder()
        except Exception:
            pass  # not installed / model unavailable: degrade, labelled
    return HashingEmbedder()


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    """Cosine of two vectors; 0.0 when either is the zero vector."""
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)
