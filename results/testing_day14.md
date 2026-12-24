# Testing Day 14 - Retail/consumer, comparison and vague/ambiguous queries

Run 2026-12-24T06:01:31.377741+00:00 by ARA-1 (live tools, deterministic mock planner, no API key). One shared registry across cases (in-memory tool cache, as in a real session); fresh agent, budget and circuit breaker per case. Checks are mechanical: status, steps, citations, figures traceable to retrieved payloads, recomputed growth arithmetic, gaps disclosed. Failures are recorded, not hidden.

## Walmart risk and profitability

Query: "Analyse Walmart (WMT) revenue growth, profitability and key risks"

Status **completed**, query type `risk_assessment`, tickers ['WMT'], 7 tool calls, 13.9s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4349 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == False | PASS | needed=False, ambiguity=0.05 |
| assumed scope == none | PASS | assumed=none, plan tickers=['WMT'] |
| latest revenue ($706.41bn, period ended 2026-01-31) appears in report | PASS | found |
| recomputed YoY revenue growth 4.7% appears in report | PASS | found |

- profile: Walmart Inc. (WMT), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-13, report date 2026-01-31
- sentiment: 6 headlines, overall=neutral

## Costco earnings

Query: "Analyse Costco Wholesale (COST) latest earnings, revenue growth and profitability"

Status **completed**, query type `earnings_analysis`, tickers ['COST'], 7 tool calls, 6.8s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4604 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == False | PASS | needed=False, ambiguity=0.2 |
| assumed scope == none | PASS | assumed=none, plan tickers=['COST'] |
| latest revenue ($303.15bn, period ended 2026-08-30) appears in report | PASS | found |
| recomputed YoY revenue growth 10.1% appears in report | PASS | found |

- profile: COSTCO WHOLESALE CORP /NEW (COST), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-10-07, report date 2026-08-30
- sentiment: 2 headlines, overall=neutral

## Home Depot vs Lowe's comparison

Query: "Compare Home Depot (HD) and Lowe's (LOW) on revenue growth, margins and competitive position"

Status **completed**, query type `comparison`, tickers ['HD', 'LOW'], 11 tool calls, 32.0s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 11/11 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 7808 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == False | PASS | needed=False, ambiguity=0.05 |
| assumed scope == none | PASS | assumed=none, plan tickers=['HD', 'LOW'] |
| latest revenue ($164.68bn, period ended 2026-02-01) appears in report | PASS | found |
| recomputed YoY revenue growth 3.2% appears in report | PASS | found |
| latest revenue ($86.29bn, period ended 2026-01-30) appears in report | PASS | found |
| recomputed YoY revenue growth 3.1% appears in report | PASS | found |

- profile: HOME DEPOT, INC. (HD), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-18, report date 2026-02-01
- profile: LOWES COMPANIES INC (LOW), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-23, report date 2026-01-30
- sentiment: 2 headlines, overall=neutral

## Nike profile

Query: "Give a company profile of Nike (NKE) with its financial performance and outlook"

Status **completed**, query type `company_profile`, tickers ['NKE'], 7 tool calls, 7.0s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3966 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == False | PASS | needed=False, ambiguity=0.05 |
| assumed scope == none | PASS | assumed=none, plan tickers=['NKE'] |
| latest revenue ($46.40bn, period ended 2026-05-31) appears in report | PASS | found |
| recomputed YoY revenue growth 0.2% appears in report | PASS | found |

- profile: NIKE, Inc. (NKE), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-07-15, report date 2026-05-31
- sentiment: 12 headlines, overall=neutral

## Vague: the retail companies

Query: "How are the retail companies doing?"

Status **completed_with_gaps**, query type `sector`, tickers ['WMT', 'COST', 'TGT', 'HD'], 18 tool calls, 12.2s, 1 disclosed gaps, 1 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed_with_gaps |
| every plan step done, or failure disclosed as a gap | PASS | 17/17 steps done; gaps=1 |
| report generated and substantive (>500 chars) | PASS | 15313 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=['news_sentiment']; recoveries=1 |
| disambiguation needed == True | PASS | needed=True, ambiguity=0.9 |
| assumed scope == ['WMT', 'COST', 'TGT', 'HD'] | PASS | assumed=['WMT', 'COST', 'TGT', 'HD'], plan tickers=['WMT', 'COST', 'TGT', 'HD'] |
| report states interpretation and clarifying questions | PASS | present |
| assumed companies flagged as not named in query | PASS | flagged |
| latest revenue ($706.41bn, period ended 2026-01-31) appears in report | PASS | found |
| recomputed YoY revenue growth 4.7% appears in report | PASS | found |
| latest revenue ($303.15bn, period ended 2026-08-30) appears in report | PASS | found |
| recomputed YoY revenue growth 10.1% appears in report | PASS | found |
| latest revenue ($104.78bn, period ended 2026-01-31) appears in report | PASS | found |
| recomputed YoY revenue growth -1.7% appears in report | PASS | found |
| latest revenue ($164.68bn, period ended 2026-02-01) appears in report | PASS | found |
| recomputed YoY revenue growth 3.2% appears in report | PASS | found |

- profile: Walmart Inc. (WMT), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-13, report date 2026-01-31
- profile: COSTCO WHOLESALE CORP /NEW (COST), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-10-07, report date 2026-08-30
- profile: TARGET CORP (TGT), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-11, report date 2026-01-31
- profile: HOME DEPOT, INC. (HD), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-18, report date 2026-02-01
- disclosed gaps:
  - Step 15 (news_sentiment) did not succeed as planned; evidence recovered via fallback web_search (Tier 4 context; tone not scored). Substitute evidence is lower-confidence and labelled as such.

## Vague: US retail (geography, not a ticker)

Query: "What is happening in US retail?"

Status **completed_with_gaps**, query type `sector`, tickers ['WMT', 'COST', 'TGT', 'HD'], 18 tool calls, 1.1s, 1 disclosed gaps, 1 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed_with_gaps |
| every plan step done, or failure disclosed as a gap | PASS | 17/17 steps done; gaps=1 |
| report generated and substantive (>500 chars) | PASS | 15309 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=['news_sentiment']; recoveries=1 |
| disambiguation needed == True | PASS | needed=True, ambiguity=0.8 |
| assumed scope == ['WMT', 'COST', 'TGT', 'HD'] | PASS | assumed=['WMT', 'COST', 'TGT', 'HD'], plan tickers=['WMT', 'COST', 'TGT', 'HD'] |
| report states interpretation and clarifying questions | PASS | present |
| assumed companies flagged as not named in query | PASS | flagged |
| latest revenue ($706.41bn, period ended 2026-01-31) appears in report | PASS | found |
| recomputed YoY revenue growth 4.7% appears in report | PASS | found |
| latest revenue ($303.15bn, period ended 2026-08-30) appears in report | PASS | found |
| recomputed YoY revenue growth 10.1% appears in report | PASS | found |
| latest revenue ($104.78bn, period ended 2026-01-31) appears in report | PASS | found |
| recomputed YoY revenue growth -1.7% appears in report | PASS | found |
| latest revenue ($164.68bn, period ended 2026-02-01) appears in report | PASS | found |
| recomputed YoY revenue growth 3.2% appears in report | PASS | found |

- profile: Walmart Inc. (WMT), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-13, report date 2026-01-31
- profile: COSTCO WHOLESALE CORP /NEW (COST), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-10-07, report date 2026-08-30
- profile: TARGET CORP (TGT), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-11, report date 2026-01-31
- profile: HOME DEPOT, INC. (HD), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-03-18, report date 2026-02-01
- disclosed gaps:
  - Step 15 (news_sentiment) did not succeed as planned; evidence recovered via fallback web_search (Tier 4 context; tone not scored). Substitute evidence is lower-confidence and labelled as such.

## Vague: pronoun with no company

Query: "Should I invest in it?"

Status **completed**, query type `full_investment_report`, tickers [], 4 tool calls, 1.6s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 4/4 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3381 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == True | PASS | needed=True, ambiguity=0.65 |
| assumed scope == none | PASS | assumed=none, plan tickers=none |
| report states interpretation and clarifying questions | PASS | present |
| no company evidence invented for unresolved query | PASS | company tools=none, plan tickers=none |

- sentiment: 0 headlines, overall=None

## Vague: biotech is not big tech

Query: "How are biotech companies doing?"

Status **completed**, query type `sector`, tickers [], 4 tool calls, 1.6s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 4/4 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3365 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == True | PASS | needed=True, ambiguity=1.0 |
| assumed scope == none | PASS | assumed=none, plan tickers=none |
| report states interpretation and clarifying questions | PASS | present |
| no company evidence invented for unresolved query | PASS | company tools=none, plan tickers=none |

- sentiment: 9 headlines, overall=positive

## Day summary

106/106 mechanical checks passed across 8 cases.
