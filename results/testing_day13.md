# Testing Day 13 - Pharma/healthcare and energy

Run 2026-12-23T06:04:29.773285+00:00 by ARA-1 (live tools, deterministic mock planner, no API key). One shared registry across cases (in-memory tool cache, as in a real session); fresh agent, budget and circuit breaker per case. Checks are mechanical: status, steps, citations, figures traceable to retrieved payloads, recomputed growth arithmetic, gaps disclosed. Failures are recorded, not hidden.

## Pfizer risk and profitability

Query: "Analyse Pfizer (PFE) revenue growth, profitability and key risks"

Status **completed**, query type `risk_assessment`, tickers ['PFE'], 7 tool calls, 11.1s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3931 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($62.58bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth -1.6% appears in report | PASS | found |

- profile: PFIZER INC (PFE), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-26, report date 2025-12-31
- sentiment: 8 headlines, overall=neutral

## Eli Lilly earnings

Query: "Analyse Eli Lilly (LLY) latest earnings, revenue growth and profitability"

Status **completed**, query type `earnings_analysis`, tickers ['LLY'], 7 tool calls, 12.3s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4201 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($65.18bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth 44.7% appears in report | PASS | found |

- profile: ELI LILLY & Co (LLY), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-12, report date 2025-12-31
- sentiment: 5 headlines, overall=positive

## Exxon Mobil vs Chevron comparison

Query: "Compare Exxon Mobil (XOM) and Chevron (CVX) on revenue growth, margins and competitive position"

Status **completed_with_gaps**, query type `comparison`, tickers ['XOM', 'CVX'], 12 tool calls, 53.1s, 2 disclosed gaps, 1 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed_with_gaps |
| every plan step done, or failure disclosed as a gap | PASS | 11/11 steps done; gaps=2 |
| report generated and substantive (>500 chars) | PASS | 5699 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=['sec_filing_search']; recoveries=1 |
| financial payload for XOM carries revenue, or its absence is a disclosed gap | PASS | no revenue; disclosed as gap |
| latest revenue ($184.43bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth -4.6% appears in report | PASS | found |

- profile: ExxonMobil Holdings Corp (XOM), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- profile: CHEVRON CORP (CVX), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-24, report date 2025-12-31
- sentiment: 7 headlines, overall=neutral
- disclosed gaps:
  - Step 3 (financial_data_api) returned no annual income_statement rows for XOM (registrant ExxonMobil Holdings Corporation, CIK 2115436); quantitative findings for it are a disclosed gap, not evidence - no figures were borrowed from a predecessor registrant or another company.
  - Step 4 (sec_filing_search) did not succeed as planned; evidence recovered via fallback web_search (Tier 4 context only). Substitute evidence is lower-confidence and labelled as such.

## UnitedHealth profile

Query: "Give a company profile of UnitedHealth Group (UNH) with its financial performance and outlook"

Status **completed**, query type `company_profile`, tickers ['UNH'], 7 tool calls, 7.8s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4428 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($447.57bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth 11.8% appears in report | PASS | found |

- profile: UNITEDHEALTH GROUP INC (UNH), sector as derived from SIC: 'Finance, Insurance and Real Estate' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-02, report date 2025-12-31
- sentiment: 6 headlines, overall=neutral

## ConocoPhillips risk

Query: "Analyse ConocoPhillips (COP) revenue growth, profitability and key risks"

Status **completed**, query type `risk_assessment`, tickers ['COP'], 7 tool calls, 5.7s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3947 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($51.82bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth 4.9% appears in report | PASS | found |

- profile: CONOCOPHILLIPS (COP), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-17, report date 2025-12-31
- sentiment: 8 headlines, overall=positive

## Merck profile

Query: "Give a company profile of Merck (MRK) with its financial performance and outlook"

Status **completed**, query type `company_profile`, tickers ['MRK'], 7 tool calls, 7.4s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4003 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($65.01bn, period ended 2025-12-31) appears in report | PASS | found |
| recomputed YoY revenue growth 1.3% appears in report | PASS | found |

- profile: Merck & Co., Inc. (MRK), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-24, report date 2025-12-31
- sentiment: 8 headlines, overall=positive

## Day summary

55/55 mechanical checks passed across 6 cases.
