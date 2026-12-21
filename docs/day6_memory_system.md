# Day 6 — Memory System: Vector Store, Context Manager, Episodic Log (simple-English notes)

Built 16 Dec 2026, on schedule. Day 6 of the plan (spec Section 16) is
"memory system: Chroma store, context manager, episodic log". This is
the day the agent stops re-researching from zero: it can now store a
finding, find it again in a later session, keep one session inside a
token budget, and remember which tools worked.

## The idea in one line

**Three layers, three jobs** (spec Section 7) — short-term memory is
the current session under a budget, long-term memory is findings that
survive across sessions, episodic memory is process experience (what
worked, what failed), not facts.

## What was built

| File | What it is |
|---|---|
| `memory/embeddings.py` | MiniLM embeddings when installed; labelled stdlib hashing fallback (384-d, same shape) |
| `memory/chunking.py` | Structure-aware chunking: filings by section, transcripts by speaker turn, news by paragraph + headline |
| `memory/vector_store.py` | Long-term store: Chroma when installed, labelled local JSON store otherwise; `vector_db_search`/`vector_db_store` handlers |
| `memory/context_manager.py` | Short-term memory: 40/30/20/10 budget, step summarisation, figures kept verbatim |
| `memory/episodic.py` | JSON-Lines episode log + reliability/error statistics |
| `tests/test_memory.py` | 31 new tests (127 total) |
| `tools/live.py` | Memory tools now real in the live registry (6 live, 6 Day 7 stubs left) |
| `demo.py` | New Day 6 section: store → search → context → episode, running |

## Honest backend labelling (the Day 5 pattern, again)

`chromadb` and `sentence-transformers` are **not installed** in this
environment, and the bare-clone rule says the demo and tests must run
on the standard library alone. So, exactly like Day 5 sentiment
(VADER-or-lexicon) and web search (key-or-degraded):

- If `chromadb` is installed, the store is a local Chroma collection
  persisted under `chroma_db/`; if `sentence-transformers` is
  installed, embeddings are real `all-MiniLM-L6-v2`.
- Otherwise the store is a local JSON file with cosine search in
  Python, and embeddings are a deterministic hashing embedder
  (word unigrams + bigrams, 384 dimensions to match MiniLM).
- **Every payload names its backend and embedder.** A hashing score
  never masquerades as a semantic model score, and the fallback
  store's name literally says "not Chroma".

Installing the two packages from `requirements.txt` upgrades both
automatically — no code change.

## The three layers

**Long-term (semantic).** Findings are chunked by structure, not by
fixed character counts: a filing splits on section headings (Risk
Factors stays together), a transcript keeps each question with its
answer, news paragraphs carry their headline, and financial
statements are stored as one structured JSON chunk because numbers
are looked up exactly, not approximately. Every document carries
ticker / source_type / date / session metadata and a `verified`
flag that defaults to **False** — memory is written after
verification (spec Section 5), so an unverified claim can never
quietly become a "retrieved fact". Duplicate content is refused
(the schema rule) and returns the existing document ID. Search hits
carry similarity, `age_days` and a `stale` flag (>90 days): old
memory must be refreshed externally, never treated as current.
Empty memory returns zero hits with a note saying "research
externally" — never invented chunks. The local store writes
atomically (temp file + rename), so a crash cannot half-write it.

**Short-term (working).** `ContextManager` budgets context as the
spec says — 40% primary data, 30% supporting, 20% system/tools, 10%
generation reserved. Completed steps are summarised, but selective
retention keeps exact figures, dates and citations verbatim: a
summary that drops "$331.84bn" or "2026-06-30" is worse than none.
Large tool outputs are chunked and only the chunks relevant to the
sub-question enter context; the full text belongs in long-term
memory. Token counts are a labelled estimate (~4 chars/token), not
a fake exact number.

**Episodic.** One JSON line per research task: query type, tools
used/failed, fallbacks, plan revisions, errors, gaps, memory hits.
`stats()` turns that into tool success rates, recurring errors and
best tools per query type — the raw material for Day 13 optimisation
and the Day 14 trace gallery. A corrupt line is skipped and counted,
never fatal. Memory utilisation uses the corrected AB-4 formula
(hits ÷ external calls, spec Section 11).

## How to run it

```bash
python3 demo.py                                # Days 1-6, mock + memory demo
python3 -m unittest discover -s tests -t . -v  # 127 tests, no network
```

Or from Python:

```python
from memory import LocalVectorStore, MemoryTools
from memory.embeddings import HashingEmbedder

tools = MemoryTools(store=LocalVectorStore(
    embedder=HashingEmbedder(), in_memory=True))
tools.vector_db_store({"content": "Azure growth drove Microsoft FY2026.",
    "metadata": {"ticker": "MSFT", "source_type": "report",
                 "date": "2026-12-16"}})
print(tools.vector_db_search({"query": "Azure growth"})["chunks"])
```

In the live registry (`build_live_registry()`), `vector_db_search`
and `vector_db_store` are now real (`mock=False`); the store is built
lazily, so constructing a registry never touches disk. The all-stub
registry stays network- and disk-free for tests and the mock demo.

## Honest limits of Day 6

- In this environment the running backend is the local fallback, not
  Chroma, and embeddings are lexical (hashing), not semantic — both
  labelled in every payload. Challenge 7 (Day 10, sector themes from
  memory) is the real test; if memory-utilisation metrics are weak,
  installing Chroma/MiniLM is the Day 13 optimisation.
- Memory is not yet auto-written by the agent loop after each run,
  and episodes are not yet auto-recorded — the handlers and log
  exist and are tested; wiring them into `agent/core.py` write-back
  belongs with the Day 7 report/fact-checker flow, because only
  verified findings should be stored as verified.
- No cross-encoder re-ranking yet (spec Section 8 allows embedding
  similarity + tier weighting first).

## Viva one-liners

- *Why three memory layers?* Session context, stored findings and
  process experience have different lifetimes and different failure
  modes; mixing them is how agents hallucinate "remembered" facts.
- *Why is `verified` False by default?* Memory is written after
  fact-checking; an unverified figure stored today becomes a
  retrieved fact tomorrow (spec Section 7).
- *Why chunk by section/speaker instead of fixed size?* A risk
  factor or a Q&A pair split in half loses its meaning and its
  citation context.
- *What if Chroma is not installed?* A labelled local JSON store
  with the same contract runs instead — memory works on a bare
  clone, and the payload says which backend answered.
- *How do you stop stale memory being reported as current?* Every
  hit carries age and a stale flag; the tool note tells the agent
  to refresh stale facts externally.
- *What is episodic memory for?* Learning which tools work for
  which query types, so Day 13 optimisation is evidence-based.
