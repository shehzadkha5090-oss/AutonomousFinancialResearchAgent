# Day 2 — Tool Registry (simple-English notes)

Built 11 Dec 2026, one day ahead of the plan (Day 2 was scheduled for
12 Dec). This document explains what was built and why, in plain words,
so it can be explained in a viva without reading the code first.

## The idea in one line

The agent has 12 tools (spec Section 6). The **registry** is the single
doorway to all of them: the agent never calls a tool directly, it asks
the registry. The registry checks the request, runs the tool, and hands
back the answer in one standard package (the "envelope").

Think of a hospital reception desk: you do not walk into any room you
like. Reception checks your form, sends you to the right room, and every
report comes back in the same folder format.

## What was built

| File | What it is |
|---|---|
| `tools/schemas/*.json` (12 files) | One contract per tool: name, description, and the exact inputs it accepts |
| `tools/schemas/__init__.py` | Loader: `load_schemas()` returns all 12 contracts |
| `tools/tool_registry.py` | The registry: validation, cache, rate limit, dispatch, envelope |
| `tools/stubs.py` | Temporary fake handlers for all 12 tools + `build_default_registry()` |
| `tools/__init__.py` | Public exports (`ToolRegistry`, `build_default_registry`, …) |
| `tests/test_tools.py` | 23 unit tests |

The 12 tools: `sec_filing_search`, `web_search`, `earnings_transcript`,
`financial_data_api`, `news_sentiment`, `vector_db_search`,
`vector_db_store`, `company_profile`, `peer_comparison`,
`report_generator`, `fact_checker`, `calculation_engine`.

## The schema (contract) of each tool

Each JSON file follows the OpenAI function-calling convention:
`name`, `description`, `parameters`. Two details matter:

1. **The description says when to use the tool AND when not to.**
   Example: `web_search` says do not use it for structured numbers that
   `financial_data_api` answers authoritatively. The planner model reads
   these descriptions to choose tools, so the "do not" half prevents the
   classic mistake of Googling a revenue figure instead of reading the
   filing.
2. **`additionalProperties: false`.** If the model invents an argument
   the tool does not have, the request is rejected instead of silently
   ignored. Required fields, types, allowed values (`enum`, e.g.
   `filing_type` can only be `10-K`, `10-Q`, `8-K`, `DEF 14A`) and
   ranges (e.g. `num_results` 1–20) are all in the contract.

## Validation — check before running

`registry.call(name, arguments)` first validates the arguments against
the schema. Only if they pass does the handler run. The validator is
small code we wrote ourselves (no extra library — `requirements.txt`
has no JSON-Schema package and the free-stack rule says not to add a
heavy dependency for a small job). It checks: required fields, types,
enums, number ranges, string lengths, array sizes and item types,
nested objects, and extra properties. It collects **all** problems, not
just the first, so the planner can fix everything in one retry.

One trap it handles: in Python, `True` counts as the integer `1`. The
validator explicitly rejects a boolean where a number is expected, so
`year: true` cannot slip through.

## The envelope — one package shape for every answer

Every call returns the same dictionary, success or failure:

```python
{
    "tool": "sec_filing_search",     # which tool answered
    "source": "SEC EDGAR (mock)",    # where the data came from
    "retrieved_at": "2026-12-11T...",# when (UTC, ISO-8601)
    "reliability_tier": 1,           # 1 = SEC filing … 5 = social media
    "data": {...},                   # the payload, or None on failure
    "error": None,                   # or {"code", "message", "details"}
    "cached": False,                 # served from cache?
    "mock": True,                    # stub data? (Day 2: always True)
}
```

Why this matters: later parts of the agent (synthesis, fact-checker)
never need to know which API produced a result — only how much to trust
it (tier, spec Section 9.1) and how fresh it is (`retrieved_at`).

**Failures never crash the agent.** Unknown tool, bad arguments, rate
limit, even a handler that crashes — all come back as an envelope with
`error` set and a machine-readable `code` (`unknown_tool`,
`validation_error`, `rate_limited`, `tool_error`). The agent can then
retry, switch tools, or report the gap honestly. That is the
"graceful degradation" the brief asks for.

## Cache and rate limit

- **Cache:** the same tool with the same arguments within 5 minutes
  returns the stored envelope (`cached: True`) without running the
  handler again. This saves API quota and time — important because
  free sources like yfinance rate-limit aggressively. One exception:
  `vector_db_store` is never cached, because a write must always
  actually happen.
- **Rate limit:** each tool has a per-minute cap (e.g. `web_search`
  20/min). Past the cap, calls get a `rate_limited` error envelope
  instead of hammering the source. Cache hits do not count against
  the limit.

## Register / unregister — dynamic unlock

Tools can be added and removed at runtime. `registry.unregister(name)`
hides a tool from the planner and drops its cached results. This is how
the agent will later "unlock" tools in stages — for example, only
offering `report_generator` once evidence has been gathered.
`registry.describe_tools()` returns the planner-facing list (name,
description, parameters) in OpenAI function format;
`registry.list_tools()` returns just the names.

## Stubs — honest fake data

Real wiring is Day 5 (EDGAR, yfinance, web, sentiment) and Day 7
(earnings, profile, peers, calculator, fact-checker, report). Today's
handlers return the correct *shape* with clearly-labelled mock content:
`"mock": True` in both the payload and the envelope, a note saying
"Do not cite", `None` where a real number will go, and no network calls
or API keys at all. A stub result can never be mistaken for evidence.
This lets the agent loop (Day 4) and synthesis (Day 8) be built against
the real contract before any real API is connected.

Reliability tiers assigned today follow Section 9.1: SEC filings 1,
structured financial data and company profile/peers 2, earnings
transcripts 3, web/news 4. Internal or derived tools (memory, report,
fact-checker, calculator) are Tier 2 for now; when wired for real,
their tier will be computed from the tiers of their inputs.

## How to run the tests

From the project root (`AutonomousFinancialResearchAgent/`):

```bash
python3 -m unittest discover -s tests -t . -v
```

No installs needed — the tests use Python's built-in `unittest`, and
they also run under pytest once `requirements.txt` is installed
(`python3 -m pytest`). Result on 11 Dec 2026: **23 tests, all passing**
(0.015 s). They cover: all 12 schemas load and have the right shape;
validation rejects missing required fields, wrong types, booleans as
integers, bad enums (including inside arrays), extra properties,
out-of-range numbers, bad nested objects and non-numeric calculator
inputs; all 12 tools dispatch with the exact envelope shape; tiers
match the spec; unknown tool and handler crash return error envelopes;
cache hit avoids a second handler call and expires after its TTL;
rate limit refuses politely; unregister hides the tool; duplicate
registration raises; `vector_db_store` is not cached.

Quick manual check:

```python
from tools import build_default_registry

registry = build_default_registry()
print(registry.list_tools())                       # the 12 names
print(registry.call("company_profile", {"ticker": "MSFT"}))
print(registry.call("company_profile", {"ticker": "MSFT", "oops": 1}))  # validation_error
```

## Viva one-liners

- *Why a registry?* One doorway = validation, caching, rate limits and
  a standard envelope in exactly one place, instead of repeated in
  12 tools.
- *Why validate before running?* A malformed call should cost nothing —
  no API quota, no half-written memory — and the planner gets every
  problem listed at once so it can fix the call in one retry.
- *Why an envelope?* Synthesis only needs trust (tier) and freshness
  (timestamp), not knowledge of each API.
- *Why stubs first?* The contract is fixed and tested today; Day 5/7
  swap handler internals without changing any caller.
- *Why no JSON-Schema library?* Our schemas use a small subset;
  ~70 lines of our own validator keeps the free stack light and is
  fully explainable.
