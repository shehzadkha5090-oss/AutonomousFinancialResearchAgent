# Autonomous Financial Research Agent (ARA-1) — Submission Report

**Author:** Khurram Shehzad Khan — BS Artificial Intelligence, University of Haripur
**Programme:** ZeTheta Agentic AI Role, Project 1A of 4
**Date:** 24 December 2026 (build complete 20 December; testing Days 11–15 completed 21–24 December)
**Repository:** https://github.com/shehzadkha5090-oss/AutonomousFinancialResearchAgent

> **Final report — 24 December 2026.** Build completed 20 December;
> five testing days (Days 11–15) were completed 21–24 December and
> their results, defects and fixes are recorded in Section 5.

## Abstract

ARA-1 is an autonomous agent that replicates the research workflow of
a junior financial analyst. Given a research query, it analyses and
disambiguates the question, formulates its own plan, gathers evidence
from SEC EDGAR filings and XBRL financial statements, company
profiles, peer comparison, earnings materials, news sentiment, web
search and its own long-term memory, resolves conflicting information
under a source-reliability hierarchy, recovers from tool failures
through retries, fallback chains and a circuit breaker, and produces
a structured research report in which every numerical claim traces to
a retrieved source — and every missing piece is disclosed as a gap
instead of being invented. It runs on a completely free stack with no
paid API keys: SEC EDGAR needs no key, sentiment is scored locally,
memory is local, and without an LLM key the agent runs a deterministic
planner through exactly the same tools, traces and report assembly,
so any reviewer can clone and run the full pipeline for free.

The build was completed in 10 days (11–20 December 2026) under a
compressed schedule, leaving five days for testing (completed 21–24 December, one day early at the author's instruction). All eight
progressive challenges were executed against live data. The three
scored runs (Challenges 6–8) reached overall evaluation scores of
0.925, 0.903 and 0.836 on a 22-metric framework, with factual
accuracy, completeness and coherence categories at 1.000 on every
scored run. Challenge 8 — a full NVIDIA report while the
financial-data and SEC tools failed at a simulated 50% rate (9
injected failures in 14 attempts, a realised 64%) — still completed
all 7 plan steps with zero disclosed gaps, at a measured quality cost
of 0.836 versus 0.884 for a no-fault control run of the identical
assembly.

## 1. Architecture

Full reasoning is in `docs/architecture_specification.md` (written
Day 1, before code), diagram in `docs/architecture_diagram.svg`.
The load-bearing decisions:

- **Plan-and-Execute with bounded ReAct steps.** The planner produces
  an explicit, inspectable plan (memory first, high-tier sources
  before web search, report last, dependencies stated); each step
  runs as a Thought → Action → Observation loop under strict budgets
  (5 logical tool calls per step, 25 attempts per task). The plan and
  every trace event are recorded, which is what makes the trace
  gallery and the evaluation framework possible.
- **Query analysis and disambiguation before planning** (spec
  Section 4). Every query is classified, entities resolved to
  tickers (unknown companies are never guessed into a ticker),
  ambiguity scored with a reason for every point. Ambiguous queries
  proceed with a focused scope whose assumptions are printed in the
  report and flagged `assumed` end to end, with the clarifying
  questions a human requester would have been asked recorded as the
  correction path.
- **Twelve tools behind one registry.** SEC filing search, financial
  data, web search, news sentiment, vector memory search/store,
  earnings transcript, company profile, peer comparison, report
  generator, fact checker, calculation engine. Every call is
  schema-validated, rate-limited, cached and wrapped in a standard
  envelope (source, reliability tier, retrieval time, mock flag,
  structured error). Mock evidence is labelled and excluded from
  synthesis and citation — it can never be laundered into a finding.
  Tools can be registered or withheld at runtime, satisfying the
  brief's capability-unlock narrative.
- **Three-layer memory.** Short-term session context with a token
  budget, long-term semantic memory (Chroma + sentence-transformers
  when installed; a clearly labelled local store with a hashing
  embedder otherwise — the backend and embedder are named in every
  payload), and an episodic log of strategies and errors.
- **Synthesis with conflict resolution.** Evidence is threaded by
  theme; numerical conflicts are resolved under the tier hierarchy
  (SEC filings > financial APIs > transcripts > major news > social),
  distinguishing true conflicts from temporal differences and
  restatements; sentiment is checked against facts, and divergence is
  reported rather than averaged. Original calculations show their
  inputs.
- **Reliability as a subsystem, not an afterthought.** Transient
  failures retry with exponential backoff and jitter (up to five
  attempts); permanent failures go straight to per-tool fallback
  chains (at least two substitutes, descending tiers, ending at
  memory, confidence reduction labelled); a per-tool circuit breaker
  stops routing to repeatedly failing tools; loop and budget guards
  cap runaway behaviour; whatever still cannot be obtained becomes a
  disclosed gap. Two defects in this machinery were found and fixed
  on Day 10 (Section 5 below).

## 2. The eight challenges (live data)

Each report is in `results/challenge_<n>.md`, assembled from actual
tool payloads; re-running `python3 run_challenges.py` refreshes them
with then-current data.

| # | Challenge | What it tested | Outcome |
|---|---|---|---|
| 1 | Microsoft company profile | Basic orchestration | Full profile from 10-K + XBRL statements, derived ratios with inputs, gaps disclosed (profile/transcript tools were later days) |
| 2 | Apple earnings analysis | Quarterly derivation, year-on-year | Latest quarter vs year-earlier from filings; consensus gap disclosed (no free source), EPS derivation limits stated |
| 3 | Tesla risk assessment | Item 1A extraction, CO-4 | Four risk categories quoted from Tesla's own 10-K, categorisation the agent's, wording the filing's |
| 4 | AWS vs Azure vs Google Cloud | Multi-entity comparison | Company-level peer matrix from EDGAR; segment figures not invented where definitions differ |
| 5 | Palantir contradictory data | Conflict resolution | "Struggling" coverage vs growing filed record separated by period, base and valuation; alignment verdict documented |
| 6 | "What's happening with the banks?" | Disambiguation | Ambiguity 1.00 → stated assumed scope (JPM, BAC, WFC, C); WFC revenue n/a disclosed (concept not tagged), credit-quality gap named. **Score 0.925** |
| 7 | Sector themes from memory | Long-term memory, AB-4 | Corpus of Challenges 1–5 seeded and retrieved theme by theme, staleness-checked against fresh filings; AB-4 = 5.00 with similarity caveats printed. **Score 0.903** |
| 8 | NVIDIA full report, 50% tool failure | Fallbacks, breaker, degradation | 9/14 attempts failed (simulated, seed 8); all recovered by retries; 7/7 steps, 0 gaps. **Score 0.836 vs 0.884 no-fault control** |

## 3. Evaluation (22 metrics)

`evaluation/metrics.py` computes all 22 metrics (FA-1..5, CO-1..4,
AD-1..4, CS-1..4, AB-1..5) from each run's own artefacts. Honesty
rules: unscorable metrics are `n/a` with the reason, excluded from
averages, never passed or zeroed; judgement metrics are labelled
automated proxies; scorecards are appended after scoring so their
own numbers cannot pollute traceability. Dashboard:
`results/evaluation_report.md`.

| Run | FA | CO | AD | CS | AB | Overall | Scored | Targets met |
|---|---|---|---|---|---|---|---|---|
| Challenge 6 (banks) | 1.000 | 1.000 | 0.875 | 1.000 | 0.750 | **0.925** | 21/22 | 18 |
| Challenge 7 (memory themes) | 1.000 | 1.000 | 0.515 | 1.000 | 1.000 | **0.903** | 20/22 | 17 |
| Challenge 8 (NVIDIA, 50% failure) | 1.000 | 1.000 | 0.659 | 1.000 | 0.522 | **0.836** | 22/22 | 16 |

What the metrics found, stated plainly:

- **Factual accuracy is the strength.** FA-5 (untraceable numbers)
  was 0 on every scored run — 0 of 272 numeric tokens untraceable in
  Challenge 8. The agent does not invent figures; gaps are disclosed.
- **Analytical depth is the weakness.** AD-2 (cross-source synthesis
  points) and AD-3 (original calculations) are below target on every
  scored run: synthesis joins too few sources and calculations fall
  short of ten per report. This is the first improvement item for the
  testing days, measured rather than guessed.
- **AB-2 measures fallbacks, not recovery.** Challenge 8 recovered
  from all 9 injected failures by retrying — every faulted logical
  call eventually returned evidence — yet AB-2 scores 0 because the
  metric as defined counts only fallback recoveries. The report
  records both paths so the metric is not read alone; a corrected
  definition (retry + fallback recovery over error events) is
  proposed in Section 6.
- **AB-4 is 0 when memory has nothing relevant** (new segment in
  Challenge 6, unresearched company in Challenge 8) and 5.00 when
  the corpus is seeded (Challenge 7), with the caveat that top-k
  retrieval has no relevance floor, so hit counts overstate quality;
  similarities are printed.

## 4. Deliberate errors in the brief

All seven deliberate errors were identified on Day 1 and documented
with corrections in `ERROR_LOG.md`, including the AB-4 formula
(multiplication stated where the ratio requires division — implemented
corrected) and the reversed Tier 4/Tier 5 source hierarchy. The
architecture implements the corrected versions throughout.

## 5. Defects found by testing the build itself

Day 10's trace-gallery work exposed two reliability defects that
unit tests had not, both fixed with regression tests:

1. **Fallbacks could never spend after transient failures.** The
   per-step budget (5) equalled the maximum retry attempts (5), so
   five failed attempts exhausted the step before the fallback chain
   ran. Fix: the step budget counts logical calls (planned call plus
   each fallback); retry attempts count toward the task budget only.
   The task budget still caps every attempt, so runaway protection
   is unchanged.
2. **The retry loop ignored an opened circuit breaker.** A tool
   whose breaker opened mid-step kept being retried, burning the
   task budget before later steps — including the report — could
   run. Fix: an open breaker stops retries immediately and routes to
   fallbacks. The all-tools-down scenario now completes with
   disclosed gaps and an assembled report instead of exhausting its
   budget.

Day 11 segment testing (technology companies: Alphabet, Meta,
AMD vs Intel, Salesforce, Shopify - `results/testing_day11.md`)
found a third defect the same way: synthesis ran for the first plan
ticker only, so in a comparison the second company's gathered
evidence silently vanished from the report (Intel: 3 of 47 mechanical
checks failed). Fix: multi-ticker plans synthesise each named
company separately and merge ticker-labelled findings, without
borrowing the primary company's sentiment. The same day's latency
observation (42-46s single-company, ~220s comparison, dominated by
SEC large-payload downloads) led to caching the parsed filing so
`company_profile` and `sec_filing_search` no longer download the
same 10-K twice. Live re-run after the fix: 11/11 checks pass;
effective Day 11 result 47/47.

### Testing Days 12–15 (21–24 December)

Each day ran the live agent on real problems from one segment, with
mechanical checks (status, steps, tier citations, no mock evidence,
revenue figures and recomputed growth matched against the report,
gaps disclosed). Failing first runs are kept in the repository
(`results/testing_day<N>_before_fix.md`); fixes only, no new features.

| Day | Segment | First run | After fixes | Defects found and fixed |
|---|---|---|---|---|
| 11 (21 Dec) | Technology | 44/47 | 47/47 | Multi-ticker synthesis dropped the second company; duplicate 10-K download (latency) |
| 12 (22 Dec) | Banks/financials | 41/44 | 47/47 | Bank revenue concept (`RevenuesNetOfInterestExpense`); stale-item gap disclosure |
| 13 (23 Dec) | Pharma/healthcare + energy | 54/55 | 55/55 | Successor registrant (XOM) empty statements payload passed silently; now a disclosed gap |
| 14 (24 Dec) | Retail/consumer + vague queries | 96/106 | 106/106 | "US" and pronoun "I" read as tickers; "biotech" substring-matched the tech segment |
| 15 (24 Dec) | Edge cases + failure injection | 92/111 | 111/111 | Budget exhaustion skipped the report step itself (no report despite full evidence); retry recoveries left no record |

Day 15 detail: empty/whitespace queries are rejected cleanly with a
`ValueError` before planning; an unknown ticker (ZZZZZ) completes
with four disclosed gaps and no invented figures; an unknown company
name, a unicode/emoji query and a non-English (Urdu) query stay
honestly unresolved with clarifying questions and no invented
company evidence; a duplicated ticker is de-duplicated; a
seven-ticker comparison (AAPL, MSFT, GOOGL, AMZN, META, NVDA, TSLA)
now delivers a report naming all seven with traceable revenue
figures, skipping one web-search step as a disclosed gap to preserve
the report within the 25-call budget. Failure injection (seed 15):
50% financial/SEC failure on Apple recovered by retry (1 injected of
3 attempts); 100% financial/SEC failure on Microsoft (6 of 6)
completed with gaps and fallback evidence labelled lower-confidence;
100% news/web failure on NVIDIA (6 of 6) completed with gaps,
recovered via memory fallback. Retry backoff timing was a no-op
sleeper in these live runs to bound test time; the timing logic
itself is unit-tested.

Test suite: **234 tests, all passing, no network** (fake-transport
fixtures for integrations; seeded fault injection for degradation).
234 = 211 at build completion + 23 testing-day regressions
(Days 11–15: 3 + 3 + 4 + 6 + 7).

## 6. Limitations and proposed corrections

- Analytical depth (AD-2/AD-3) below target — synthesis should join
  more sources per finding and the report should carry at least ten
  original calculations.
- AB-2 should count retry recoveries as recoveries; as defined it
  rewards fallback use over successful retrying.
- No analyst-consensus source (no free tier), so beat/miss versus
  consensus is never claimed; segment revenue is not uniformly
  XBRL-tagged, so segment mix is not quantified; bank credit-quality
  ratios (NPLs, charge-offs, CET1) are outside the retrieved XBRL
  concepts. Each is disclosed in the affected report.
- Memory retrieval has no relevance floor and the fallback embedder
  is lexical, not semantic; similarities are printed so weak matches
  can be discounted.
- Without an LLM key the planner is deterministic rule-based; the
  LLM planner path exists behind the same interface but was not the
  path exercised in the scored runs.

## 7. How to run

```bash
python3 -m unittest discover -s tests -t .   # 234 tests, no network
python3 demo.py                              # Days 1-10 demo, mock mode
python3 demo.py --live                       # same plan, live tools
python3 run_challenges.py eval               # Challenges 6-8 + dashboard
python3 run_challenges.py 8                  # Challenge 8 + control only
python3 trace_gallery.py                     # regenerate trace gallery
```

No API key is required for any of the above. Optional keys
(`.env.example`) enable LLM planning and search providers.

## 8. Deliverables map

| Deliverable | Location |
|---|---|
| Architecture specification + diagram | `docs/architecture_specification.md`, `docs/architecture_diagram.svg` |
| Agent, tools, memory, synthesis, evaluation | `agent/`, `tools/`, `memory/`, `synthesis/`, `evaluation/` |
| Challenge reports 1–8 (live) | `results/challenge_1.md` … `challenge_8.md` |
| Evaluation dashboard | `results/evaluation_report.md` |
| Trace gallery | `docs/trace_gallery.md` |
| Error log (7 deliberate errors) | `ERROR_LOG.md` |
| Day-by-day viva notes | `docs/day2_*.md` … `docs/day15_*.md` |
| Tests (234) | `tests/` |
| Testing-day results (Days 11–15) | `results/testing_day11.md` … `testing_day15.md` (+ `_before_fix` first runs) |
| This report | `docs/submission_report.md` |

## 9. AI tools used (disclosure, Part E5.3)

- **Muse (Meta AI assistant)** — used from Day 1 to help analyse the
  project brief, identify candidate deliberate errors, structure the
  architecture specification, and draft documentation; on Days 2–10
  to help implement the tool registry, configuration/logging, core
  loop, real integrations, memory system, remaining tools,
  synthesis/reliability, disambiguation/evaluation and Challenge 8
  fault injection, plus their tests and the challenge reports.
  Architectural decisions are my own, reviewed and adopted by me, and
  all AI-assisted material is validated against the brief before
  inclusion. Code produced with AI assistance is tested (234 unit
  tests, all passing, no network) and understood by me. Days 11–15
  testing (21–24 December) and the fixes it produced were done the
  same way and are disclosed here.

## 10. Declaration

I declare that this project is my own work, that AI assistance is
disclosed above, that no figure in any report was invented (gaps are
disclosed where evidence could not be obtained), and that submitted
work becomes ZeTheta intellectual property as stated in the brief.

Name: Khurram Shehzad Khan
Signature: ______________________
Date: 24 December 2026

*Research exercise only — not investment advice.*
