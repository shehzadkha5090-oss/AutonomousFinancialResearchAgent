# Testing Day 15 - Edge cases and failure injection (final day)

Run 2026-12-24T11:17:07.289026+00:00 by ARA-1 (live tools, deterministic mock planner, no API key). One shared registry across cases (in-memory tool cache, as in a real session); fresh agent, budget and circuit breaker per case. Checks are mechanical: status, steps, citations, figures traceable to retrieved payloads, recomputed growth arithmetic, gaps disclosed. Failures are recorded, not hidden.

## Edge: empty query

Query: ""

Raised **ValueError: research query must not be empty** immediately, as designed - no plan, no tool calls, no invented report.

| Check | Result | Detail |
|---|---|---|
| empty/whitespace query rejected cleanly | PASS | ValueError before planning |

## Edge: whitespace-only query

Query: "   "

Raised **ValueError: research query must not be empty** immediately, as designed - no plan, no tool calls, no invented report.

| Check | Result | Detail |
|---|---|---|
| empty/whitespace query rejected cleanly | PASS | ValueError before planning |

## Edge: unknown ticker ZZZZZ

Query: "Analyse ZZZZZ revenue growth, profitability and risks"

Status **completed_with_gaps**, query type `risk_assessment`, tickers ['ZZZZZ'], 10 tool calls, 12.4s, 4 disclosed gaps, 3 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed_with_gaps |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=4 |
| report generated and substantive (>500 chars) | PASS | 3708 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=['company_profile', 'financial_data_api', 'sec_filing_search']; recoveries=3 |
| disambiguation needed == False | PASS | needed=False, ambiguity=0.05 |
| assumed scope == none | PASS | assumed=none, plan tickers=['ZZZZZ'] |
| at least 1 disclosed gap(s) (failure disclosed, not hidden or invented over) | PASS | gaps=4 |

- sentiment: 0 headlines, overall=None
- disclosed gaps:
  - Step 2 (company_profile) did not succeed as planned; evidence recovered via fallback web_search (Tier 4 context only). Substitute evidence is lower-confidence and labelled as such.
  - Step 3 (financial_data_api) did not succeed as planned; evidence recovered via fallback web_search (Tier 4 context only; never a source for a number a filing answers). Substitute evidence is lower-confidence and labelled as such.
  - Step 3 (financial_data_api) returned no annual statement rows for the company (registrant unknown, CIK unknown); quantitative findings for it are a disclosed gap, not evidence - no figures were borrowed from a predecessor registrant or another company.
  - Step 4 (sec_filing_search) did not succeed as planned; evidence recovered via fallback web_search (Tier 4 context only). Substitute evidence is lower-confidence and labelled as such.

## Edge: unknown company name

Query: "Analyse Flibberty Gibbet revenue growth and risks"

Status **completed**, query type `risk_assessment`, tickers [], 4 tool calls, 2.2s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 4/4 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3383 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == True | PASS | needed=True, ambiguity=0.35 |
| assumed scope == none | PASS | assumed=none, plan tickers=none |
| report states interpretation and clarifying questions | PASS | present |
| no company evidence invented for unresolved query | PASS | company tools=none, plan tickers=none |

- sentiment: 0 headlines, overall=None

## Edge: duplicate ticker named twice

Query: "Analyse Apple (AAPL) and Apple (AAPL) revenue growth, profitability and key risks"

Status **completed**, query type `risk_assessment`, tickers ['AAPL'], 7 tool calls, 9.6s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4475 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == False | PASS | needed=False, ambiguity=0.05 |
| assumed scope == none | PASS | assumed=none, plan tickers=['AAPL'] |
| latest revenue ($478.83bn, period ended 2026-09-26) appears in report | PASS | found |
| recomputed YoY revenue growth 15.1% appears in report | PASS | found |

- profile: Apple Inc. (AAPL), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-11-03, report date 2026-09-26
- sentiment: 11 headlines, overall=positive

## Edge: unicode and emoji query

Query: "Analyse téchnology cömpanies — revenue € growth 📈"

Status **completed**, query type `sector`, tickers [], 4 tool calls, 2.5s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 4/4 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3324 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == True | PASS | needed=True, ambiguity=0.6 |
| assumed scope == none | PASS | assumed=none, plan tickers=none |
| report states interpretation and clarifying questions | PASS | present |
| no company evidence invented for unresolved query | PASS | company tools=none, plan tickers=none |

- sentiment: 0 headlines, overall=None

## Edge: non-English (Urdu) query

Query: "اپپل کمپنی کا تجزیہ کریں"

Status **completed**, query type `sector`, tickers [], 4 tool calls, 2.8s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 4/4 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 3274 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == True | PASS | needed=True, ambiguity=0.85 |
| assumed scope == none | PASS | assumed=none, plan tickers=none |
| report states interpretation and clarifying questions | PASS | present |
| no company evidence invented for unresolved query | PASS | company tools=none, plan tickers=none |

- sentiment: 0 headlines, overall=None

## Edge: seven-ticker comparison (budget stress)

Query: "Compare AAPL, MSFT, GOOGL, AMZN, META, NVDA and TSLA on revenue growth and margins"

Status **budget_exhausted**, query type `comparison`, tickers ['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'NVDA', 'TSLA'], 25 tool calls, 47.3s, 1 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | **FAIL** | status=budget_exhausted |
| every plan step done, or failure disclosed as a gap | PASS | 25/26 steps done; gaps=1 |
| report generated and substantive (>500 chars) | **FAIL** | 0 chars |
| report names every expected ticker | **FAIL** | missing=['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'NVDA', 'TSLA'] |
| report cites sources by reliability tier | **FAIL** | no tier citation found |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| disambiguation needed == False | PASS | needed=False, ambiguity=0.05 |
| assumed scope == none | PASS | assumed=none, plan tickers=['AAPL', 'MSFT', 'GOOGL', 'AMZN', 'META', 'NVDA', 'TSLA'] |
| latest revenue ($478.83bn, period ended 2026-09-26) appears in report | **FAIL** | NOT in report |
| recomputed YoY revenue growth 15.1% appears in report | **FAIL** | NOT in report |
| latest revenue ($331.84bn, period ended 2026-06-30) appears in report | **FAIL** | NOT in report |
| recomputed YoY revenue growth 17.8% appears in report | **FAIL** | NOT in report |
| latest revenue ($402.84bn, period ended 2025-12-31) appears in report | **FAIL** | NOT in report |
| recomputed YoY revenue growth 15.1% appears in report | **FAIL** | NOT in report |
| latest revenue ($716.92bn, period ended 2025-12-31) appears in report | **FAIL** | NOT in report |
| recomputed YoY revenue growth 12.4% appears in report | **FAIL** | NOT in report |
| latest revenue ($200.97bn, period ended 2025-12-31) appears in report | **FAIL** | NOT in report |
| recomputed YoY revenue growth 22.2% appears in report | **FAIL** | NOT in report |
| latest revenue ($215.94bn, period ended 2026-01-25) appears in report | **FAIL** | NOT in report |
| recomputed YoY revenue growth 65.5% appears in report | **FAIL** | NOT in report |
| latest revenue ($94.83bn, period ended 2025-12-31) appears in report | **FAIL** | NOT in report |
| recomputed YoY revenue growth -2.9% appears in report | **FAIL** | NOT in report |

- profile: Apple Inc. (AAPL), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-11-03, report date 2026-09-26
- profile: MICROSOFT CORP (MSFT), sector as derived from SIC: 'Services' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-07-29, report date 2026-06-30
- profile: Alphabet Inc. (GOOGL), sector as derived from SIC: 'Services' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-05, report date 2025-12-31
- profile: AMAZON COM INC (AMZN), sector as derived from SIC: 'Retail Trade' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-06, report date 2025-12-31
- profile: Meta Platforms, Inc. (META), sector as derived from SIC: 'Services' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-01-29, report date 2025-12-31
- profile: NVIDIA CORP (NVDA), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-25, report date 2026-01-25
- profile: Tesla, Inc. (TSLA), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-01-29, report date 2025-12-31
- sentiment: 3 headlines, overall=negative
- disclosed gaps:
  - Step 26 (report_generator) skipped: task budget exhausted (25 tool calls).

## Fault: 50% financial/SEC failure, Apple

Query: "Analyse Apple (AAPL) revenue growth, profitability and key risks"

Status **completed**, query type `risk_assessment`, tickers ['AAPL'], 8 tool calls, 0.0s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 4516 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | **FAIL** | errored tools=['sec_filing_search']; recoveries=0 |
| disambiguation needed == False | PASS | needed=False, ambiguity=0.05 |
| assumed scope == none | PASS | assumed=none, plan tickers=['AAPL'] |
| latest revenue ($478.83bn, period ended 2026-09-26) appears in report | PASS | found |
| recomputed YoY revenue growth 15.1% appears in report | PASS | found |

- simulated failure: 1 injected of 3 attempts on ['financial_data_api', 'sec_filing_search'] (configured 50%, seed 15, realised 0.333); retry sleeper was a no-op to bound test time
- profile: Apple Inc. (AAPL), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-11-03, report date 2026-09-26
- sentiment: 11 headlines, overall=positive

## Fault: 100% financial/SEC failure, Microsoft

Query: "Analyse Microsoft (MSFT) revenue growth, profitability and key risks"

Status **completed_with_gaps**, query type `risk_assessment`, tickers ['MSFT'], 13 tool calls, 4.8s, 3 disclosed gaps, 2 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed_with_gaps |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=3 |
| report generated and substantive (>500 chars) | PASS | 3937 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=['financial_data_api', 'financial_data_api', 'financial_data_api', 'sec_filing_search', 'sec_filing_search', 'sec_filing_search']; recoveries=2 |
| disambiguation needed == False | PASS | needed=False, ambiguity=0.0 |
| assumed scope == none | PASS | assumed=none, plan tickers=['MSFT'] |
| at least 1 disclosed gap(s) (failure disclosed, not hidden or invented over) | PASS | gaps=3 |

- simulated failure: 6 injected of 6 attempts on ['financial_data_api', 'sec_filing_search'] (configured 100%, seed 15, realised 1.0); retry sleeper was a no-op to bound test time
- profile: MICROSOFT CORP (MSFT), sector as derived from SIC: 'Services' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- sentiment: 12 headlines, overall=neutral
- disclosed gaps:
  - Step 3 (financial_data_api) did not succeed as planned; evidence recovered via fallback web_search (Tier 4 context only; never a source for a number a filing answers). Substitute evidence is lower-confidence and labelled as such.
  - Step 3 (financial_data_api) returned no annual statement rows for the company (registrant unknown, CIK unknown); quantitative findings for it are a disclosed gap, not evidence - no figures were borrowed from a predecessor registrant or another company.
  - Step 4 (sec_filing_search) did not succeed as planned; evidence recovered via fallback web_search (Tier 4 context only). Substitute evidence is lower-confidence and labelled as such.

## Fault: 100% news/web failure, NVIDIA profile

Query: "Give a company profile of NVIDIA (NVDA) with its financial performance and outlook"

Status **completed_with_gaps**, query type `company_profile`, tickers ['NVDA'], 13 tool calls, 0.0s, 2 disclosed gaps, 2 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed_with_gaps |
| every plan step done, or failure disclosed as a gap | PASS | 7/7 steps done; gaps=2 |
| report generated and substantive (>500 chars) | PASS | 5100 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=['news_sentiment', 'news_sentiment', 'news_sentiment', 'web_search', 'web_search', 'web_search']; recoveries=2 |
| disambiguation needed == False | PASS | needed=False, ambiguity=0.0 |
| assumed scope == none | PASS | assumed=none, plan tickers=['NVDA'] |
| latest revenue ($215.94bn, period ended 2026-01-25) appears in report | PASS | found |
| recomputed YoY revenue growth 65.5% appears in report | PASS | found |

- simulated failure: 6 injected of 6 attempts on ['news_sentiment', 'web_search'] (configured 100%, seed 15, realised 1.0); retry sleeper was a no-op to bound test time
- profile: NVIDIA CORP (NVDA), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-25, report date 2026-01-25
- disclosed gaps:
  - Step 5 (news_sentiment) did not succeed as planned; evidence recovered via fallback vector_db_search (memory is prior research, not fresh evidence; confidence reduced and labelled). Substitute evidence is lower-confidence and labelled as such.
  - Step 6 (web_search) did not succeed as planned; evidence recovered via fallback vector_db_search (memory is prior research, not fresh evidence; confidence reduced and labelled). Substitute evidence is lower-confidence and labelled as such.

## Day summary

92/111 mechanical checks passed across 11 cases.
