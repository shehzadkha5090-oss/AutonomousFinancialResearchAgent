"""Structure-aware chunking for long-term memory (spec Section 7).

Chunking respects document structure rather than fixed character
counts: filings by section heading, transcripts by speaker turn
(Q&A kept together), news by paragraph with the headline attached,
everything else by paragraph. Oversized pieces are split on sentence
boundaries. Every chunk is bounded and carries its section label, so
a retrieved chunk can be cited back to where it came from.

Financial statements are deliberately *not* chunked for semantic
search: numbers are looked up exactly by metadata filter (spec
Section 7), so ``chunk_document`` returns structured JSON as one
chunk for ``financial_data``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_CHUNK_CHARS = 1800

_HEADING = re.compile(
    r"^(item\s+\d+[a-z]?\b.*|risk factors|management.s discussion.*|"
    r"business|properties|legal proceedings|quantitative.*|"
    r"financial statements.*|notes to .*)$",
    re.IGNORECASE,
)
_SPEAKER = re.compile(r"^([A-Z][A-Za-z .'\-]{1,40}):\s+(.*)$")
_SENTENCE = re.compile(r"(?<=[.!?])\s+")


@dataclass(frozen=True)
class Chunk:
    text: str
    section: str = ""
    index: int = 0


def _split_long(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    pieces, current = [], ""
    for sentence in _SENTENCE.split(text):
        if current and len(current) + 1 + len(sentence) > max_chars:
            pieces.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
        while len(current) > max_chars:  # one huge sentence: hard cut
            pieces.append(current[:max_chars])
            current = current[max_chars:]
    if current:
        pieces.append(current)
    return pieces


def _pack(paragraphs: list[str], section: str,
          max_chars: int) -> list[Chunk]:
    chunks: list[Chunk] = []
    current = ""
    for para in paragraphs:
        for piece in _split_long(para.strip(), max_chars):
            if not piece:
                continue
            if current and len(current) + 2 + len(piece) > max_chars:
                chunks.append(Chunk(current, section))
                current = piece
            else:
                current = f"{current}\n\n{piece}".strip()
    if current:
        chunks.append(Chunk(current, section))
    return chunks


def _numbered(chunks: list[Chunk]) -> list[Chunk]:
    return [Chunk(c.text, c.section, i) for i, c in enumerate(chunks)]


def chunk_filing(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[Chunk]:
    """Split a filing on section headings, then pack paragraphs."""
    sections: list[tuple[str, list[str]]] = [("", [])]
    for para in re.split(r"\n\s*\n", text):
        stripped = para.strip()
        if not stripped:
            continue
        first_line = stripped.splitlines()[0].strip()
        if len(first_line) <= 90 and _HEADING.match(first_line):
            sections.append((first_line, [stripped]))
        else:
            sections[-1][1].append(stripped)
    chunks: list[Chunk] = []
    for section, paragraphs in sections:
        chunks.extend(_pack(paragraphs, section, max_chars))
    return _numbered(chunks)


def chunk_transcript(text: str,
                     max_chars: int = MAX_CHUNK_CHARS) -> list[Chunk]:
    """One chunk per speaker turn; a question stays with its answer."""
    turns: list[tuple[str, str]] = []
    for line in text.splitlines():
        match = _SPEAKER.match(line.strip())
        if match:
            turns.append((match.group(1), match.group(2)))
        elif turns and line.strip():
            speaker, body = turns[-1]
            turns[-1] = (speaker, f"{body} {line.strip()}")
    if not turns:
        return chunk_text(text, max_chars)
    chunks: list[Chunk] = []
    pending_question = ""
    for speaker, body in turns:
        turn = f"{speaker}: {body}"
        if body.rstrip().endswith("?"):
            pending_question = turn
            continue
        if pending_question:
            turn = f"{pending_question}\n{turn}"
            pending_question = ""
        for piece in _split_long(turn, max_chars):
            chunks.append(Chunk(piece, f"speaker:{speaker}"))
    if pending_question:
        chunks.append(Chunk(pending_question, "speaker:question"))
    return _numbered(chunks)


def chunk_news(text: str, headline: str = "",
               max_chars: int = MAX_CHUNK_CHARS) -> list[Chunk]:
    """Paragraph chunks, headline attached to each for context."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks = _pack(paragraphs, "news", max_chars)
    if headline:
        chunks = [Chunk(f"{headline}\n\n{c.text}", c.section)
                  for c in chunks]
    return _numbered(chunks)


def chunk_text(text: str, max_chars: int = MAX_CHUNK_CHARS) -> list[Chunk]:
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    if not paragraphs and text.strip():
        paragraphs = [text.strip()]
    return _numbered(_pack(paragraphs, "", max_chars))


def chunk_document(content: str, source_type: str = "note",
                   headline: str = "",
                   max_chars: int = MAX_CHUNK_CHARS) -> list[Chunk]:
    """Dispatch on source type (spec Section 7 chunking rules)."""
    if source_type == "filing":
        return chunk_filing(content, max_chars)
    if source_type == "transcript":
        return chunk_transcript(content, max_chars)
    if source_type == "news":
        return chunk_news(content, headline, max_chars)
    if source_type == "financial_data":
        # Exact lookup, not semantic search: one structured chunk.
        return [Chunk(content.strip(), "structured_json", 0)] \
            if content.strip() else []
    return chunk_text(content, max_chars)
