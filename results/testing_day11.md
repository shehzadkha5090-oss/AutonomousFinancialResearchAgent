# Testing Day 11 - Technology companies

Run 2026-12-21T05:59:32.786368+00:00 by ARA-1 (live tools, deterministic mock planner, no API key). One shared registry across cases (in-memory tool cache, as in a real session); fresh agent, budget and circuit breaker per case. Checks are mechanical: status, steps, citations, figures traceable to retrieved payloads, recomputed growth arithmetic, gaps disclosed. Failures are recorded, not hidden.

## Alphabet risk and profitability

Query: "Analyse Alphabet (GOOGL) revenue growth, profitability and key risks"

Status **completed**, query type `risk_assessment`, tickers ['GOOGL'], 7 tool calls, 42.5s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4425 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($402.84bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth 15.1% appears in report | PASS | found |

- profile: Alphabet Inc. (GOOGL), sector as derived from SIC: 'Services' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-05, report date 2025-12-31
- sentiment: 5 headlines, overall=positive

## Meta earnings

Query: "Analyse Meta Platforms (META) latest earnings, revenue growth and profitability"

Status **completed**, query type `earnings_analysis`, tickers ['META'], 7 tool calls, 46.3s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4514 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($200.97bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth 22.2% appears in report | PASS | found |

- profile: Meta Platforms, Inc. (META), sector as derived from SIC: 'Services' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-01-29, report date 2025-12-31
- sentiment: 8 headlines, overall=neutral

## AMD vs Intel comparison

Query: "Compare AMD (AMD) and Intel (INTC) on revenue growth, margins and competitive position"

Status **completed**, query type `comparison`, tickers ['AMD', 'INTC'], 11 tool calls, 227.6s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 11/11 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 5640 chars |
| report names every expected ticker | **FAIL** | missing=['INTC'] |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($34.64bn, period ended 2025-12-27) appears in report | PASS | found |
| recomputed YoY revenue growth 34.3% appears in report | PASS | found |
| latest revenue ($52.85bn, period ended 2025-12-27) appears in report | **FAIL** | NOT in report |
| recomputed YoY revenue growth -0.5% appears in report | **FAIL** | NOT in report |

- profile: ADVANCED MICRO DEVICES INC (AMD), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-04, report date 2025-12-27
- profile: INTEL CORP (INTC), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-01-23, report date 2025-12-27
- sentiment: 6 headlines, overall=positive

## Salesforce profile

Query: "Give a company profile of Salesforce (CRM) with its financial performance and outlook"

Status **completed**, query type `company_profile`, tickers ['CRM'], 7 tool calls, 42.7s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4392 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($41.52bn, period ended 2026-01-31) appears in report | PASS | found |
| recomputed YoY revenue growth 9.6% appears in report | PASS | found |

- profile: Salesforce, Inc. (CRM), sector as derived from SIC: 'Services' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-02, report date 2026-01-31
- sentiment: 8 headlines, overall=neutral

## Shopify (foreign filer edge case)

Query: "Analyse Shopify (SHOP) revenue growth, profitability and key risks"

Status **completed**, query type `risk_assessment`, tickers ['SHOP'], 7 tool calls, 43.3s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4249 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($11.56bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth 30.1% appears in report | PASS | found |

- profile: SHOPIFY INC. (SHOP), sector as derived from SIC: 'Services' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-11, report date 2025-12-31
- sentiment: 3 headlines, overall=positive

## Day summary

44/47 mechanical checks passed across 5 cases.

## Fixes made from Day 11 findings, and verification

1. **Second company vanished from comparison reports (the 3 FAILs
   above).** Synthesis ran for the first plan ticker only, so Intel's
   gathered evidence never reached the report. Fix in
   `agent/core.py`: multi-ticker plans synthesise each named company
   separately (never pooled) and merge ticker-labelled findings;
   sentiment/fact-check envelopes, which name the primary company,
   are not borrowed for the others - their alignment gap is stated.
   Evidence lines in the report now name the ticker each payload is
   about. Regression tests:
   `tests/test_day11_technology_testing.py`.
2. **Same 10-K downloaded twice per run** (`company_profile`
   description + `sec_filing_search` step). Fix in
   `tools/edgar.py`: parsed filing payload cached per
   (ticker, form, year); failed downloads are not cached.

Verification: full offline suite 214/214 (211 + 3 new). Live re-run
of the AMD vs Intel case after the fix: **11/11 checks pass**,
report 7,577 chars (was 5,640 without Intel), Intel revenue
$52.85bn and -0.5% growth now in the report - see
`results/testing_day11_rerun.md`. Effective Day 11 result after
fixes: 47/47 checks.

Known limitation recorded, not fixed today: latency. Single-company
live runs took 42-46s and the comparison 218-228s, dominated by SEC
EDGAR large-payload downloads (ticker map, submissions, company
facts, full 10-K HTML per company, plus peer profiles). The filing
cache removed one duplicate download; the rest is inherent to the
free live sources and is disclosed rather than hidden. Sector
labels are SIC-division derived ('Services' for Alphabet/Meta/
Salesforce/Shopify, 'Manufacturing' for AMD/Intel) with the filed
SIC industry description alongside - accurate to the filing, not a
market sector taxonomy, and labelled as derived in every profile.
