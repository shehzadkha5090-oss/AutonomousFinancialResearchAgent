# Day 8 — Synthesis, Conflict Resolution and Reliability (simple-English notes)

Built 18 Dec 2026, on schedule. Day 8 of the plan (spec Sections 9
and 10) is "synthesis engine, conflict resolver, narrative;
Challenge 5", plus this run's reliability hardening: retries,
fallback chains and the circuit breaker, wired into the executor.

## The idea in one line

**Gathering data is the easy half; synthesis is where research
quality is decided** — and when sources disagree or tools fail, the
agent documents what it did instead of silently picking a side or
inventing a number.

## What was built

| File | What it is |
|---|---|
| `synthesis/engine.py` | Deterministic synthesis: themed findings (growth, profitability, balance sheet, cash), sentiment–fact alignment, original calculations with inputs shown, cross-source point counting (AD-2/AD-3 proxies). Mock evidence is excluded and named. |
| `synthesis/conflict_resolver.py` | The six-step protocol: identify → temporal check → restatement → tier → triangulation (2 of 3) → document. Corrected tier hierarchy as configuration (`TIER_WEIGHTS`). |
| `agent/reliability.py` | Transient/permanent error classification, exponential backoff with jitter (injectable sleeper), per-tool circuit breaker (closed → open → half-open, injectable clock), fallback chains for every evidence tool ending at memory. |
| `agent/core.py` | Executor now retries transient failures, falls back on permanent ones, respects the breaker, spends retries/fallbacks from the same budget, records recoveries, and feeds synthesis into the report step. A recovered step still records the degradation as a gap. |
| `tests/test_day8_synthesis_reliability.py` | 23 new tests (177 total, all passing, no network). |
| `results/challenge_5.md` | Palantir contradictory-data report from live data. |
| `demo.py` | Day 8 section (resolver, fallback chain, breaker, synthesis). |

## How the pieces behave

- **Retries:** only transient failures (timeout, HTTP 429/502/503/
  504, connection problems) retry, up to 5 attempts, delay doubling
  from 1s plus jitter. A validation error or handler bug is
  permanent — retrying it would only burn budget.
- **Fallbacks:** each evidence tool has at least two substitutes in
  descending tier order (e.g. financials → 10-K → web → memory).
  A fallback that duplicates a call already made or planned later
  is skipped. Using one is disclosed in the trace, the recoveries
  list and the report methodology, with the confidence reduction
  labelled.
- **Circuit breaker:** 3 consecutive failures open the breaker for
  60s; calls route straight to fallbacks. After cooldown, one
  trial call (half-open) decides. This is the mechanism Challenge
  8's 50% failure simulation will exercise.
- **Synthesis:** every sentence is assembled from retrieved payload
  values — no LLM — so each number traces to an envelope and each
  judgement to a stated rule. Sentiment–fact divergence is a
  finding, not an embarrassment to average away.
- **Conflict resolution:** different periods are different facts,
  not a conflict; a later Tier 1 filing supersedes an earlier one
  (restatement); otherwise the higher tier wins; two of three
  agreeing triangulates, unless a filing dissents (coverage cannot
  outvote a filing); three-way disagreement presents the range.
  Confidence is capped at 0.95 — agreement never makes a figure
  certain, and same-source arithmetic cross-checks are labelled
  as such.

## Challenge 5 — Palantir (live, 18 Dec 2026)

Agent plan 7 steps, all done, no recoveries needed. The
contradiction dissolves once period, base and valuation are
separated:

- **Filed record (Tier 1):** revenue $4.48bn for the year ended
  2025-12-31, +56.2% year on year, 32.9%/yr CAGR from the
  loss-making $1.91bn base (2022); operating margin 31.6%
  (+20.8 points year on year), net margin 36.3%, current ratio
  7.11, liabilities/equity 0.19, operating cash flow $2.13bn.
- **Coverage (Tier 4):** tone neutral (0.062 over 9 headlines);
  the critical strand is valuation — "bubble stock" headlines,
  price/sales 104.9x on latest annual revenue (calculation_engine,
  inputs shown), P/E 309.2 vs Microsoft 24.5 / ServiceNow 47.4 in
  the peer matrix, while Palantir grows fastest of the set.
- **Synthesis verdict:** alignment **mixed** (neutral tone against
  strongly positive facts — neither clean confirmation nor clean
  divergence, reported as such); 2 cross-source points, 7 original
  calculations; growth/margins cross-checked between the peer tool
  and synthesis derivation (agreed, labelled same-XBRL arithmetic
  check); revenue claim fact-checked **supported** (0.9).
- **Honest gaps:** stock-based compensation is not retrieved by
  the financial tool, so it is not assessed; quarterly figures are
  not in the report, so coverage citing quarterly growth is a
  different period (protocol step 2), not a contradiction.

## How to run it

```bash
python3 demo.py                                # Days 1–8, mock + offline Day 8 demo
python3 demo.py --live                         # all twelve tools real
python3 run_challenges.py 5                    # Palantir report
python3 -m unittest discover -s tests -t . -v  # 177 tests, no network
```

## Viva one-liners

- *Why not retry every failure?* A validation error fails the same
  way every time; retrying burns the tool-call budget. Only
  transient causes (timeout, 429, 503) get backoff retries.
- *What stops one dead API eating the whole run?* The circuit
  breaker: after 3 consecutive failures calls route straight to
  fallbacks for a cooling-off period, then one trial call tests
  recovery.
- *Is fallback evidence as good as the planned evidence?* No, and
  the report says so: recovered steps keep a disclosed gap naming
  the substitute and its confidence reduction.
- *News says struggling, filings show growth — who wins?* Each
  governs what it is evidence for. Filings govern the numbers;
  coverage tells you what the debate is (here, valuation). The
  engine investigates base, margin, period and multiple instead of
  declaring a winner.
- *Why is synthesis deterministic instead of an LLM?* Every
  sentence traces to a retrieved value and a stated rule, which a
  reviewer can verify line by line; an LLM layer can sit behind
  the same interface later without changing the evidence rules.
- *Why cap confidence at 0.95?* Filings get restated and sources
  share underlying data; agreement raises confidence, it never
  makes a figure certain.
