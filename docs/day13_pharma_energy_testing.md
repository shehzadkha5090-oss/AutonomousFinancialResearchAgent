# Day 13 — Testing: Pharma/Healthcare and Energy (simple-English notes)

Done 23 Dec 2026. Build is complete; Days 11–15 are testing only,
one segment per day, fixes only — no new features.

## What was tested

Six real problems, run live (real SEC EDGAR data, no API key),
checked mechanically by `run_testing.py` — status, every step done,
sources cited by tier, no mock evidence, and each report's revenue
figure and growth percentage recomputed from the retrieved
statements and matched against the report text.

First run: **54/55 checks** — the Exxon Mobil side of the
comparison carried no revenue figure and nothing in the report
said so. After the fix below, the full day was re-run live:
**55/55 checks**.

| Case | Result after fix | Key figure checked |
|---|---|---|
| Pfizer (PFE) risk + profitability | 9/9 checks | revenue $62.58bn, −1.6% |
| Eli Lilly (LLY) earnings | 9/9 checks | revenue $65.18bn, +44.7% |
| Exxon Mobil (XOM) vs Chevron (CVX) | 10/10 checks | CVX $184.43bn −4.6%; XOM annual data disclosed as a gap (below) |
| UnitedHealth (UNH) profile | 9/9 checks | revenue $447.57bn, +11.8% |
| ConocoPhillips (COP) risk | 9/9 checks | revenue $51.82bn, +4.9% |
| Merck (MRK) profile | 9/9 checks | revenue $65.01bn, +1.3% |

Full records: `results/testing_day13_before_fix.md` (the failing
first run, kept) and `results/testing_day13.md` (post-fix re-run).

## Bug found and fixed

**An empty financial payload passed as silent success.** Exxon
reorganised in 2026: ticker XOM now resolves in EDGAR to a new
successor registrant, ExxonMobil Holdings Corp (CIK 2115436),
which has filed only 10-Qs — no 10-K yet. The old registrant
(Exxon Mobil Corp, CIK 34088) holds the annual history but no
longer carries the ticker. So the annual income-statement call
succeeded with zero statement rows, and two holes hid it:

1. Synthesis counted the empty payload itself as "statements
   present", so no synthesis gap was raised — and synthesis gaps
   were never rendered into the report markdown at all (they lived
   only in the result dict).
2. The executor recorded no result gap for an empty financial
   payload, so the comparison could read as two-sided while one
   side had no quantitative evidence. The same root cause also
   failed the XOM 10-K filing search (recovered via fallback web
   search, disclosed as lower-confidence).

Fix, in three parts — disclosure, not borrowed data:

1. `agent/core.py`: a live `financial_data_api` call returning zero
   statement rows now records a named result gap (ticker,
   registrant, CIK), which reaches the report's data-gaps section
   and makes the run `completed_with_gaps`.
2. `synthesis/engine.py`: synthesis requires actual statement
   rows with line items before claiming quantitative evidence,
   and synthesis gaps are now rendered in the report.
3. `run_testing.py`: the revenue check now passes only if revenue
   is present **or** its absence is a disclosed gap in both the
   result and the report — silent absence still fails.

No figures were taken from the predecessor registrant: mixing its
annual history into the successor's series without a verified
successor mapping would be exactly the silent data-borrowing the
evidence discipline forbids. XOM quarterly data exists under the
new registrant; the annual comparison is honestly one-sided until
its first 10-K.

## Honest limitations recorded

- **Sector labels are SIC divisions, not industries:** Pfizer,
  Lilly, Merck, Exxon, Chevron and ConocoPhillips all show
  "Manufacturing", UnitedHealth shows "Finance, Insurance and
  Real Estate" — same derived-label caveat as Days 11–12; the
  filed SIC description carries the real industry.
- **Successor-registrant annual data** (XOM above) stays a
  disclosed gap; peer-comparison metrics for XOM are likewise
  null with named gaps, not estimated.
- Latency: 6–12s single-company, 53s for the comparison (the
  failed 10-K search plus fallback web search costs the extra
  time; it is disclosed, not hidden).

## Tests

221/221 offline tests pass (217 + 4 new Day 13 regressions in
`tests/test_day13_pharma_energy_testing.py`). Nothing committed or
submitted — local only, per Khurram's rules.

**Next:** Day 14 (24 Dec) — retail/consumer plus comparison and
vague/ambiguous queries.
