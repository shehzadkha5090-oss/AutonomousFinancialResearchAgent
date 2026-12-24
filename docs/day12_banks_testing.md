# Day 12 — Testing: Banks and Financials (simple-English notes)

Done 22 Dec 2026. Build is complete; Days 11–15 are testing only,
one segment per day, fixes only — no new features.

## What was tested

Five real problems, run live (real SEC EDGAR data, no API key),
checked mechanically by `run_testing.py` — status, every step done,
sources cited by tier, no mock evidence, and each report's revenue
figure and growth percentage recomputed from the retrieved
statements and matched against the report text.

First run: **41/44 checks** — Goldman Sachs, Morgan Stanley and
Wells Fargo reports carried no revenue figure at all. After the fix
below, the full day was re-run live: **47/47 checks**.

| Case | Result after fix | Key figure checked |
|---|---|---|
| JPMorgan Chase (JPM) risk + profitability | 9/9 checks | revenue $182.45bn, +2.8% |
| Bank of America (BAC) earnings | 9/9 checks | revenue $113.10bn, +6.8% |
| Goldman Sachs (GS) vs Morgan Stanley (MS) | 11/11 checks | GS $58.28bn +8.9%; MS $70.64bn +14.4% |
| Visa (V) profile | 9/9 checks | revenue $45.90bn, +14.8% |
| Wells Fargo (WFC) risk | 9/9 checks | revenue $83.70bn, +1.7% |

Full records: `results/testing_day12_before_fix.md` (the failing
first run, kept) and `results/testing_day12.md` (post-fix re-run).

## Bug found and fixed

**Banks' revenue was silently missing.** Banks do not report
revenue like technology companies. Their total net revenue (net
interest income + noninterest income) is tagged in EDGAR as
`RevenuesNetOfInterestExpense`, a concept the financial-data tool
never looked for. Goldman Sachs files no current `Revenues` at
all; Morgan Stanley last filed it for 2014 and Wells Fargo for
2019 — so their reports simply had no revenue, with no gap
disclosed. JPMorgan and Bank of America passed only because they
still tag `Revenues`.

Fix, in two parts (`tools/financial_data.py`):

1. `RevenuesNetOfInterestExpense` added to the revenue concepts,
   after `Revenues`, so a filer reporting both for the same period
   (JPMorgan: identical values) keeps its existing figure.
2. **Stale-concept masking closed generally:** any line item with
   no value for the latest returned period is now a named gap in
   the payload ("newest reported period ended …"), instead of
   `concepts_used` claiming it is present while every returned
   statement lacks it. This protects every segment, not just banks.

The recovered figures cross-check exactly against the filed
components (e.g. Wells Fargo net interest income $47.48bn +
noninterest income $36.22bn = $83.70bn).

## Honest limitations recorded

- **Bank income statements are thinner in this tool:** banks file
  no cost of revenue, gross profit, R&D, SG&A or operating income
  under the standard concepts, so those stay disclosed payload
  gaps and gross/operating margins are not computed for banks.
  Net income, EPS, net margin and balance-sheet ratios still work.
- **One transient failure, handled as designed:** on the JPMorgan
  re-run, `news_sentiment` failed and the agent recovered via
  fallback web search, disclosing the lower-confidence substitute
  (`completed_with_gaps`). Recorded, not hidden.
- **Latency improved** versus Day 11: 8–19s single-company,
  ~38s for the comparison (bank 10-K payloads are smaller, and
  the Day 11 duplicate-download fix is in effect).
- Visa's sector label is "Services" from its filed SIC division,
  same derived-label caveat as Day 11; the four banks correctly
  show "Finance, Insurance and Real Estate".

## Tests

217/217 offline tests pass (214 + 3 new Day 12 regressions in
`tests/test_day12_banks_testing.py`). Nothing committed or
submitted — local only, per Khurram's rules.

**Next:** Day 13 (23 Dec) — pharma/healthcare and energy segment.
