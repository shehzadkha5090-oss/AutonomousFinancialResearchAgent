"""Short-term (working) memory: the context manager (spec Section 7).

One session's query, plan steps and observations must fit a model
context window. Three techniques, straight from the spec:

1. **Step summarisation** - a completed step is compressed to a
   compact finding when the next step begins.
2. **Selective retention** - exact figures, dates and citations are
   kept verbatim while narrative is compressed. A summary that drops
   "$331.84bn" or "filed 2026-07-29" is worse than no summary.
3. **Chunking** - large tool outputs enter context as relevant
   chunks only; the full text belongs in long-term memory.

Budget (spec Section 7): roughly 40% primary data, 30% supporting
evidence, 20% system prompt/tool descriptions, 10% generation.
Token counts are estimated at ~4 chars/token (labelled an estimate;
no tokenizer dependency on a bare clone).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from memory.chunking import chunk_text
from memory.embeddings import HashingEmbedder, cosine_similarity

BUDGET_FRACTIONS = {"primary": 0.40, "supporting": 0.30,
                    "system": 0.20, "generation": 0.10}

_FIGURE = re.compile(
    r"\$?\d[\d,]*\.?\d*\s*(?:%|bn|billion|million|m\b|x\b)?", re.IGNORECASE)
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b(?:19|20)\d{2}\b")
_CITATION = re.compile(r"\[[^\]]{2,80}\]|https?://\S+|accession[:\s]*[\d\-]+",
                       re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


def estimate_tokens(text: str) -> int:
    """Rough token estimate (~4 chars/token); labelled, not exact."""
    return max(1, len(text) // 4) if text else 0


def extract_verbatim(text: str) -> dict[str, list[str]]:
    """Figures, dates and citations that must survive summarisation."""
    def unique(pattern: re.Pattern) -> list[str]:
        seen: list[str] = []
        for match in pattern.findall(text):
            value = match.strip() if isinstance(match, str) else match
            if value and value not in seen:
                seen.append(value)
        return seen

    return {"figures": unique(_FIGURE), "dates": unique(_DATE),
            "citations": unique(_CITATION)}


def summarise_step(text: str, max_chars: int = 600) -> str:
    """Compress narrative, keep figures/dates/citations verbatim."""
    text = " ".join(text.split())
    if len(text) <= max_chars:
        return text
    sentences = _SENTENCE.split(text)
    # Keep sentences carrying figures/dates/citations first, in order.
    kept, used = [], 0
    for sentence in sentences:
        if _FIGURE.search(sentence) or _DATE.search(sentence) \
                or _CITATION.search(sentence):
            if used + len(sentence) + 1 <= max_chars:
                kept.append(sentence)
                used += len(sentence) + 1
    if not kept:  # no hard facts: keep the opening, honestly truncated
        return text[:max_chars].rsplit(" ", 1)[0] + " …[summarised]"
    summary = " ".join(kept)
    verbatim = extract_verbatim(text)
    missing = [v for group in verbatim.values() for v in group
               if v not in summary]
    if missing:
        summary += " [kept verbatim: " + "; ".join(missing[:12]) + "]"
    return summary


@dataclass
class ContextEntry:
    kind: str            # primary | supporting | system
    label: str
    text: str
    summarised: bool = False

    @property
    def tokens(self) -> int:
        return estimate_tokens(self.text)


@dataclass
class ContextManager:
    """Working memory for one research session, under a token budget."""

    max_tokens: int = 32000
    query: str = ""
    entries: list[ContextEntry] = field(default_factory=list)

    def budget(self, kind: str) -> int:
        return int(self.max_tokens * BUDGET_FRACTIONS[kind])

    def usage(self) -> dict[str, Any]:
        used = {kind: sum(e.tokens for e in self.entries if e.kind == kind)
                for kind in ("primary", "supporting", "system")}
        return {"max_tokens": self.max_tokens, "used": used,
                "budget": {k: self.budget(k) for k in used},
                "generation_reserved": self.budget("generation"),
                "total_used": sum(used.values()),
                "token_estimate": "~4 chars/token (estimate)"}

    def add(self, kind: str, label: str, text: str) -> ContextEntry:
        """Add an entry, summarising it if its budget slice is full."""
        if kind not in ("primary", "supporting", "system"):
            raise ValueError(f"unknown context kind: {kind!r}")
        entry = ContextEntry(kind, label, text)
        room = self.budget(kind) - sum(
            e.tokens for e in self.entries if e.kind == kind)
        if entry.tokens > room:
            # Compress to fit what is left (min 200 chars of finding).
            entry = ContextEntry(
                kind, label,
                summarise_step(text, max(200, room * 4)),
                summarised=True)
        self.entries.append(entry)
        return entry

    def add_large_output(self, label: str, text: str, relevance_query: str,
                         kind: str = "supporting",
                         max_chunks: int = 3) -> list[ContextEntry]:
        """Chunk a large tool output; only relevant chunks enter context.

        The caller stores the full text in long-term memory; here we
        rank chunks against the sub-question and keep the best few.
        """
        chunks = chunk_text(text)
        embedder = HashingEmbedder()
        query_vector = embedder.embed(relevance_query)
        ranked = sorted(
            chunks,
            key=lambda c: cosine_similarity(
                query_vector, embedder.embed(c.text)),
            reverse=True)[:max_chunks]
        ranked.sort(key=lambda c: c.index)  # back to document order
        return [self.add(kind, f"{label} [chunk {c.index}]", c.text)
                for c in ranked]

    def complete_step(self, label: str, observation: str) -> ContextEntry:
        """Record a finished plan step as a compact primary finding."""
        return self.add("primary", label, summarise_step(observation))

    def assemble(self) -> str:
        """Context text: primary first, then supporting, then system."""
        order = {"primary": 0, "supporting": 1, "system": 2}
        parts = [f"Query: {self.query}"] if self.query else []
        for entry in sorted(self.entries, key=lambda e: order[e.kind]):
            tag = " (summarised; figures verbatim)" if entry.summarised else ""
            parts.append(f"[{entry.kind}] {entry.label}{tag}\n{entry.text}")
        return "\n\n".join(parts)
