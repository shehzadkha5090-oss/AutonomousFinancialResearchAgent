# Testing Day 12 - Banks and financials

Run 2026-12-22T05:56:53.534790+00:00 by ARA-1 (live tools, deterministic mock planner, no API key). One shared registry across cases (in-memory tool cache, as in a real session); fresh agent, budget and circuit breaker per case. Checks are mechanical: status, steps, citations, figures traceable to retrieved payloads, recomputed growth arithmetic, gaps disclosed. Failures are recorded, not hidden.

## JPMorgan Chase risk and profitability

Query: "Analyse JPMorgan Chase (JPM) revenue growth, profitability and key risks"

Status **completed**, query type `risk_assessment`, tickers ['JPM'], 7 tool calls, 23.0s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3711 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($182.45bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth 2.8% appears in report | PASS | found |

- profile: JPMORGAN CHASE & CO (JPM), sector as derived from SIC: 'Finance, Insurance and Real Estate' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-13, report date 2025-12-31
- sentiment: 7 headlines, overall=neutral

## Bank of America earnings

Query: "Analyse Bank of America (BAC) latest earnings, revenue growth and profitability"

Status **completed**, query type `earnings_analysis`, tickers ['BAC'], 7 tool calls, 17.1s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3991 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($113.10bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth 6.8% appears in report | PASS | found |

- profile: BANK OF AMERICA CORP /DE/ (BAC), sector as derived from SIC: 'Finance, Insurance and Real Estate' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-25, report date 2025-12-31
- sentiment: 5 headlines, overall=positive

## Goldman Sachs vs Morgan Stanley comparison

Query: "Compare Goldman Sachs (GS) and Morgan Stanley (MS) on revenue growth, margins and competitive position"

Status **completed**, query type `comparison`, tickers ['GS', 'MS'], 11 tool calls, 39.5s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 11/11 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3797 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| financial payload carries revenue figures | **FAIL** | no statement with revenue |
| financial payload carries revenue figures | **FAIL** | no statement with revenue |

- profile: GOLDMAN SACHS GROUP INC (GS), sector as derived from SIC: 'Finance, Insurance and Real Estate' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-25, report date 2025-12-31
- profile: MORGAN STANLEY (MS), sector as derived from SIC: 'Finance, Insurance and Real Estate' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-19, report date 2025-12-31
- sentiment: 5 headlines, overall=positive

## Visa profile

Query: "Give a company profile of Visa (V) with its financial performance and outlook"

Status **completed**, query type `company_profile`, tickers ['V'], 7 tool calls, 10.7s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4274 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($45.90bn, period ended 2026-09-30) appears in report | PASS | found |
| recomputed YoY revenue growth 14.8% appears in report | PASS | found |

- profile: VISA INC. (V), sector as derived from SIC: 'Services' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-11-05, report date 2026-09-30
- sentiment: 2 headlines, overall=positive

## Wells Fargo risk

Query: "Analyse Wells Fargo (WFC) revenue growth, profitability and key risks"

Status **completed**, query type `risk_assessment`, tickers ['WFC'], 7 tool calls, 9.8s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 2733 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| financial payload carries revenue figures | **FAIL** | no statement with revenue |

- profile: WELLS FARGO & COMPANY/MN (WFC), sector as derived from SIC: 'Finance, Insurance and Real Estate' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-24, report date 2025-12-31
- sentiment: 4 headlines, overall=neutral

## Day summary

41/44 mechanical checks passed across 5 cases.
