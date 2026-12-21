# Testing Day 11 - Technology companies

Run 2026-12-21T06:09:37.661626+00:00 by ARA-1 (live tools, deterministic mock planner, no API key). One shared registry across cases (in-memory tool cache, as in a real session); fresh agent, budget and circuit breaker per case. Checks are mechanical: status, steps, citations, figures traceable to retrieved payloads, recomputed growth arithmetic, gaps disclosed. Failures are recorded, not hidden.

## AMD vs Intel comparison

Query: "Compare AMD (AMD) and Intel (INTC) on revenue growth, margins and competitive position"

Status **completed**, query type `comparison`, tickers ['AMD', 'INTC'], 11 tool calls, 217.5s, 0 disclosed gaps, 0 recoveries.

| Check | Result | Detail |
|---|---|---|
| run completed (not budget-exhausted / crashed) | PASS | status=completed |
| every plan step done, or failure disclosed as a gap | PASS | 11/11 steps done; gaps=0 |
| report generated and substantive (>500 chars) | PASS | 7577 chars |
| report names every expected ticker | PASS | missing=none |
| report cites sources by reliability tier | PASS | tier mentions present |
| no mock payload used as evidence | PASS | mock observations=0 |
| tool errors, if any, are disclosed (gaps or recoveries) | PASS | errored tools=none; recoveries=0 |
| latest revenue ($34.64bn, period ended 2025-12-27) appears in report | PASS | found |
| recomputed YoY revenue growth 34.3% appears in report | PASS | found |
| latest revenue ($52.85bn, period ended 2025-12-27) appears in report | PASS | found |
| recomputed YoY revenue growth -0.5% appears in report | PASS | found |

- profile: ADVANCED MICRO DEVICES INC (AMD), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-02-04, report date 2025-12-27
- profile: INTEL CORP (INTC), sector as derived from SIC: 'Manufacturing' - Derived from the SIC code's standard division range; industry is the filed SIC description.
- filing: 10-K filed 2026-01-23, report date 2025-12-27
- sentiment: 6 headlines, overall=positive

## Day summary

11/11 mechanical checks passed across 1 cases.
