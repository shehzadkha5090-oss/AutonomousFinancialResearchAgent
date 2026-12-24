# Project 1A — Autonomous Financial Research Agent (ARA-1)

**Author:** Khurram Shehzad Khan — BS Artificial Intelligence, University of Haripur
**Programme:** ZeTheta Agentic AI Role, Project 1A of 4
**Status:** COMPLETE — build finished Day 10 (20 December 2026);
testing Days 11–15 completed 21–24 December 2026.
All twelve tools real, three-layer memory, synthesis with conflict
resolution, reliability (retries/fallbacks/circuit breaker),
disambiguation, the 22-metric evaluation framework, and all eight
challenges generated from live data — including Challenge 8, a full
NVIDIA report under 50% simulated tool failure, scored against a
no-fault control. 234 tests passing, no network. Testing days
(technology, banks, pharma/energy, retail/vague queries, edge cases
and failure injection) each found defects that were fixed and
re-verified live — see `results/testing_day11.md` …
`results/testing_day15.md` and Section 5 of
`docs/submission_report.md`.

## Overview

ARA-1 is an autonomous AI agent that replicates the research workflow of a junior financial
analyst. Given a research query, it formulates its own plan, gathers data from SEC EDGAR
filings, structured financial data, earnings call transcripts, news, and web search, resolves
conflicting information using a source-reliability hierarchy, recovers from tool failures
through fallback chains, and produces a structured investment research report in which every
numerical claim is cited to its source — without step-by-step human guidance.

Key design decisions (full reasoning in
[`docs/architecture_specification.md`](docs/architecture_specification.md), diagram in
[`docs/architecture_diagram.svg`](docs/architecture_diagram.svg)):

- **Reasoning:** Plan-and-Execute at the top level, with a bounded ReAct
  (Thought → Action → Observation) loop inside each plan step.
- **Tools:** all 12 tools from the brief's registry — SEC filing search, web search,
  earnings transcripts, financial data, news sentiment, vector memory search/store, company
  profile, peer comparison, report generator, fact checker, calculation engine.
- **Memory:** three layers — short-term session context, long-term semantic memory in a
  local Chroma vector database, and episodic memory of strategies and errors.
- **Synthesis:** tiered source reliability (SEC filings > financial APIs > transcripts >
  major news > social media), explicit conflict resolution, quantitative triangulation.
- **Error handling:** schema validation, retry with backoff, fallback chains, circuit
  breaker, and graceful degradation — data gaps are disclosed, never filled with invented
  figures.
- **Evaluation:** 22 quality metrics across factual accuracy, completeness, analytical
  depth, coherence, and agent behaviour, validated over 8 progressive research challenges.

## Free Stack and Mock Mode

The agent is built to run with **no paid API keys**:

- SEC EDGAR (free, no key) for filings and XBRL financial statements
  (Day 5: EDGAR is the primary statement source — it is the audited Tier 1
  record the numbers were filed in; Day 7 profiles/peers use EDGAR
  identity facts + XBRL metrics with a free market price (Stooq,
  Yahoo chart fallback), and `yfinance` only enriches when installed)
- Local Chroma + `sentence-transformers` embeddings for memory
- News sentiment computed locally (VADER when installed, otherwise a
  built-in finance lexicon scorer); headlines from Bing News RSS
- Optional OpenAI/Anthropic key for LLM reasoning; **without a key the agent runs in
  deterministic demo/mock mode** — same plans, same real tool calls, same traces, same cited
  report assembly, so any reviewer can clone and run the full pipeline for free.

## Setup

**Prerequisite:** Python 3.11 or newer. Nothing else — no paid account, no API key.

```bash
# 1. Clone and enter the project
git clone https://github.com/shehzadkha5090-oss/AutonomousFinancialResearchAgent.git
cd AutonomousFinancialResearchAgent

# 2. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Install dependencies (needed for the real tool integrations)
pip install -r requirements.txt

# 4. Configuration (optional)
cp .env.example .env             # Windows: copy .env.example .env
```

Step 4 is genuinely optional: with no `.env` file at all, the agent uses safe defaults and
runs in mock mode. If you do create `.env`, fill in only the keys you have — every key is
optional, and `.env` is git-ignored so keys are never committed. Keys are read only from
environment variables, are never hard-coded, and are never printed or logged (the config
module reports only *whether* a key is present, and can scrub key values out of error text
before it reaches a log).

### Configuration reference

All settings are loaded by [`agent/config.py`](agent/config.py); see
[`.env.example`](.env.example) for the annotated template.

| Variable | Default | Meaning |
|---|---|---|
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` | *(blank)* | Optional LLM reasoning engine. Set one to enable live mode. |
| `TAVILY_API_KEY`, `BRAVE_SEARCH_API_KEY`, `NEWSAPI_KEY`, `SERPAPI_KEY` | *(blank)* | Optional search/news free tiers, tried in that order. |
| `ALPHA_VANTAGE_API_KEY` | *(blank)* | Optional secondary financial-data source (25 requests/day free). |
| `SEC_EDGAR_USER_AGENT` | `ARA1-ResearchAgent …` | Declared User-Agent the SEC requires (`"AppName contact-email"`). |
| `ARA1_MODE` | `auto` | `auto` = LLM if a key is set, else mock. `mock` = always demo planner. `live` = ask for LLM, degrade to mock with a warning if no key. |
| `ARA1_MAX_TOOL_CALLS` | `25` | Tool-call budget per research run. |
| `ARA1_LOG_LEVEL` | `INFO` | `DEBUG` / `INFO` / `WARNING` / `ERROR` / `CRITICAL`. |
| `ARA1_LOG_FILE` | *(blank)* | Blank = console only. Set a path (e.g. `logs/ara1.log`) to also write structured JSON log lines. |
| `ARA1_CACHE_TTL_SECONDS` | `300` | Tool-result cache lifetime. |
| `ARA1_REQUEST_TIMEOUT_SECONDS` | `30` | Per-request HTTP timeout. |

Real environment variables take precedence over values in `.env`.

### Logging

[`agent/logging_setup.py`](agent/logging_setup.py) gives two views of the same events:
short human lines on the console for following a run live, and — when `ARA1_LOG_FILE` is
set — one JSON object per line in the file, so traces can be filtered and counted by
machine during evaluation. Timestamps are UTC ISO-8601, matching the tool-result envelope.
Events are logged with stable names and key=value fields
(`log_event(logger, "plan_created", steps=6)`).

## Running the Tests

Configuration, logging and the test-suite use only the Python standard library, so the
tests pass from a bare clone — even before `pip install`:

```bash
python3 -m unittest discover -s tests -t . -v
```

After installing `requirements.txt`, `python3 -m pytest` works too. Current result
(24 December 2026): **234 tests, all passing, no network** — tool registry (Day 2),
configuration/logging (Day 3), core loop/prompts/parser (Day 4), real integrations
with fake-transport fixtures (Day 5), memory system (Day 6), remaining tools
(Day 7), synthesis/reliability (Day 8), disambiguation/evaluation (Day 9),
Challenge 8 fault injection/degradation (Day 10) and testing-day regressions
(Days 11–15).

## Quick Smoke Check

The core loop (Day 4) plans and executes a research query by itself. In mock mode
(no keys) the deterministic rule-based planner drives the Day 2 stub tools:

```python
from agent import ResearchAgent, load_settings, setup_logging
from tools import build_default_registry

settings = load_settings()
setup_logging(settings)
agent = ResearchAgent(build_default_registry(), settings=settings)
result = agent.run("Create a comprehensive profile of Microsoft")
print(result.render_text())     # plan, Thought/Action/Observation trace, gaps
print(result.report_markdown)   # assembled report, mock data clearly labelled
```

Or simply run `python3 demo.py`. Expected result (mock mode, no keys): a 7-step plan
(memory first, filing/statements before web search, report last), every step `done`,
status `completed`, 7 of 25 budget calls used, and a report whose evidence is labelled
`MOCK, do not cite`.

Since Day 5, `python3 demo.py --live` runs the same plan against the live registry,
and since Day 7 **all twelve tools are real**: EDGAR filings/financials, web
search, news sentiment, vector memory (Chroma + MiniLM when installed; a clearly
labelled local store + hashing embedder otherwise), earnings transcript (web
search with an EDGAR 8-K earnings-release fallback, honestly labelled when no
transcript is found), company profile, peer comparison, calculation engine,
fact checker and report generator. Individual payloads still disclose their own
gaps (e.g. executives without `yfinance`). `python3 run_challenges.py all`
regenerates `results/challenge_1.md` … `challenge_8.md` from live evidence —
Microsoft profile, Apple earnings, Tesla risk assessment, AWS/Azure/Google
Cloud comparison, Palantir contradictory data, the ambiguous "banks" query,
sector themes from memory, and the NVIDIA full report under 50% simulated
tool failure (with a no-fault control comparison) — with every figure
traceable to a tool payload and every missing piece listed as a data gap.
`python3 run_challenges.py eval` regenerates the scored Challenges 6–8 plus
the 22-metric dashboard in `results/evaluation_report.md`.
`python3 trace_gallery.py` regenerates `docs/trace_gallery.md` (six real
offline traces: standard run, disambiguation, retry, fallback, circuit
breaker, all-tools-down degradation).

## Build Progress

Following the 15-day plan in the architecture specification, Section 16:

| Day | Date | Focus | Status |
|---|---|---|---|
| 1 | 11 Dec | Architecture specification, diagram, error log, repo structure | ✅ Done |
| 2 | 12 Dec | Tool registry: 12 schemas, validation, cache, rate limit, stubs, tests | ✅ Done (built 11 Dec) |
| 3 | 13 Dec | Environment, configuration, logging, README setup instructions | ✅ Done |
| 4 | 14 Dec | Core planner/executor loop, system prompt, parser, budgets | ✅ Done |
| 5 | 15 Dec | Real integrations: EDGAR, financial data, web search, sentiment; Challenges 1–2 | ✅ Done |
| 6 | 16 Dec | Memory system: vector store, context manager, episodic log | ✅ Done |
| 7 | 17 Dec | Remaining tools: transcript, profile, peers, calculator, fact-checker, report; Challenges 3–4 | ✅ Done |
| 8 | 18 Dec | Synthesis + conflict resolution, reliability hardening; Challenge 5 | ✅ Done |
| 9 | 19 Dec | Disambiguation, 22-metric evaluation framework; Challenges 6–7 scored | ✅ Done |
| 10 | 20 Dec | Challenge 8 (50% tool failure + control), trace gallery, final docs, submission report draft — **build complete** | ✅ Done |
| 11–15 | 21–25 Dec | Testing only: technology, banks/financials, pharma/energy, retail/ambiguous, edge cases + package verification | Planned |
| — | 26 Dec | Submission (extended date 10 Jan 2027), only after the full package is reviewed and approved | Planned |

Plain-English day notes (written for viva preparation):
[Day 2 — tool registry](docs/day2_tool_registry.md) ·
[Day 3 — environment & configuration](docs/day3_environment_config.md) ·
[Day 4 — core planner/executor loop](docs/day4_core_loop.md) ·
[Day 5 — real integrations](docs/day5_real_integrations.md) ·
[Day 6 — memory system](docs/day6_memory_system.md) ·
[Day 7 — remaining tools](docs/day7_remaining_tools.md) ·
[Day 8 — synthesis & reliability](docs/day8_synthesis_reliability.md) ·
[Day 9 — disambiguation & evaluation](docs/day9_disambiguation_evaluation.md) ·
[Day 10 — Challenge 8 & final docs](docs/day10_challenge8_final_docs.md) ·
[Trace gallery](docs/trace_gallery.md) ·
[Submission report (draft)](docs/submission_report.md)

## Repository Structure

```text
AutonomousFinancialResearchAgent/
├── README.md
├── ERROR_LOG.md                  # 7 deliberate errors found in the brief
├── .zetheta-project.json
├── .env.example                  # annotated config template (copy to .env)
├── requirements.txt
├── agent/                        # config/logging (Day 3); core loop, prompts,
│   ├── config.py                 #   parser (Day 4); query analysis +
│   ├── core.py                   #   disambiguation (Day 9); reliability
│   ├── prompts.py                #   (Day 8); fault injection (Day 10)
│   ├── parser.py
│   ├── query_analyzer.py
│   ├── disambiguation.py
│   ├── reliability.py
│   ├── fault_injection.py
│   └── logging_setup.py
├── run_challenges.py             # Challenges 1-8 live report generation
├── trace_gallery.py              # regenerates docs/trace_gallery.md
├── demo.py                       # Days 1-10 demo (mock or --live)
├── tools/                        # 12-tool registry and implementations
│   └── schemas/                  # JSON schemas per tool
├── memory/                       # Chroma vector store, context manager, episodic memory
├── synthesis/                    # synthesis engine, conflict resolver, narrative
├── evaluation/                   # 22 metrics, benchmarks, dashboard
│   └── benchmarks/
├── results/                      # challenge_1.md … challenge_8.md, evaluation reports
├── docs/                         # architecture specification, diagram, day
│                                 #   notes, trace gallery, submission report
└── tests/                        # unit tests (stdlib unittest; pytest-compatible)
```

## Deliberate Errors in the Brief

The brief contains exactly 7 deliberate factual/logical errors. All seven identified on
Day 1 are documented with corrections in [`ERROR_LOG.md`](ERROR_LOG.md), including the
AB-4 memory-utilisation formula (multiplication instead of division) and the reversed
Tier 4/Tier 5 source hierarchy. The architecture implements the corrected versions.

## AI Tools Used (Disclosure)

As required by Part E5.3 of the project brief, I disclose the AI assistance used:

- **Muse (Meta AI assistant)** — used from Day 1 to help analyse the project brief,
  identify candidate deliberate errors, structure the architecture specification, and draft
  documentation; on Days 2–10 to help implement the tool registry, configuration/logging,
  core loop, real integrations, memory system, remaining tools, synthesis/reliability,
  disambiguation/evaluation and Challenge 8 fault injection, plus their tests and the
  challenge reports. Architectural decisions are my own, reviewed and adopted by me,
  and all AI-assisted material is validated against the brief before inclusion. Code
  produced with AI assistance is tested (217 unit tests, all passing, no network) and
  understood by me. Days 11–15 testing and any fixes will be disclosed the same way.

## Disclaimer

Reports produced by this agent are research exercises for an educational project. They are
not investment advice.
