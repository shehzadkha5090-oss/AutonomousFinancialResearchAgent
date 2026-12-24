# Day 15 — Testing: Edge Cases and Failure Injection (simple-English notes)

Done 24 Dec 2026, one day early at Khurram's instruction ("Test ajh
he Kro or submit kr du" — do the testing today itself and submit).
Build complete since Day 10; Days 11–15 testing only, fixes only —
no new features. This is the final testing day.

## What was tested

Eleven cases run live (real SEC EDGAR data, no API key), checked
mechanically by `run_testing.py` — status, every step done or
disclosed as a gap, sources cited by tier, no mock evidence, revenue
figures and growth percentages recomputed from retrieved statements
and matched against the report, disambiguation expectations, and
(for fault cases) simulated-failure statistics. Failure injection
used the Day 10 `FaultInjectingRegistry` (seed 15); the retry
sleeper was a no-op so test time stayed bounded — backoff timing
itself is unit-tested on Days 8/10, the recovery behaviour is what
was exercised live.

First run: **92/111 checks** — all edge cases passed except the
seven-ticker comparison, and one fault case exposed a disclosure
bug (below). After the fixes, the full day was re-run live:
**111/111 checks**.

| Case | Result after fix | Behaviour checked |
|---|---|---|
| Empty query | 1/1 | Clean `ValueError` before planning; no run, no invented report |
| Whitespace-only query | 1/1 | Same clean rejection |
| Unknown ticker ZZZZZ | 10/10 | Completed with 4 disclosed gaps, 3 fallback recoveries; no invented figures |
| Unknown company "Flibberty Gibbet" | 11/11 | Never guessed into a ticker; unresolved, clarifying questions, no company evidence invented |
| Duplicate ticker (AAPL named twice) | 11/11 | De-duplicated to one AAPL; revenue $478.83bn, +15.1% traceable |
| Unicode/emoji query | 11/11 | No crash; honestly unresolved, no company invented |
| Non-English (Urdu) query | 11/11 | No crash; honestly unresolved, no company invented |
| Seven-ticker comparison (AAPL, MSFT, GOOGL, AMZN, META, NVDA, TSLA) | 23/23 | Report delivered naming all seven, every revenue/growth figure traceable; 1 web-search step skipped as a disclosed gap to preserve the report in the 25-call budget; 45.7s |
| Fault: 50% financial/SEC failure, Apple | 11/11 | 1 injected of 3 attempts (seed 15); recovered by retry, recovery now on record; 0 gaps |
| Fault: 100% financial/SEC failure, Microsoft | 10/10 | 6 injected of 6 attempts; completed with 3 disclosed gaps, fallback evidence labelled lower-confidence; no figures invented |
| Fault: 100% news/web failure, NVIDIA profile | 11/11 | 6 injected of 6 attempts; completed with 2 disclosed gaps, recovered via memory fallback, labelled |

Full records: `results/testing_day15_before_fix.md` (the failing
first run, kept) and `results/testing_day15.md` (post-fix re-run).

## Bugs found and fixed

1. **Budget exhaustion skipped the report step itself.** The
   seven-ticker comparison spent all 25 task-budget calls on
   evidence; step 26 (`report_generator`) was skipped, so a run
   with full evidence for seven companies produced **no report at
   all** (status `budget_exhausted`, 5/23 checks). Fix: the budget
   reserves one call per remaining report step (`Budget.reserved`
   in `agent/core.py`); evidence steps that would eat the reserve
   are skipped as disclosed gaps instead. Status is now
   `completed_with_gaps` when a report is delivered, and
   `budget_exhausted` only when the budget ran out before any
   report was assembled. One pre-existing test
   (`test_budget_exhaustion_is_disclosed_not_silent`) was updated to
   the new intended semantics.
2. **Retry recoveries left no record.** In the 50% fault case, a
   `sec_filing_search` call failed once and succeeded on retry; the
   errored observation sat in the run with `recoveries=0` and
   `gaps=0`, so the failure looked undisclosed. Fix: a call that
   succeeds after failed attempts now appends a recovery record
   (`fallback_tool: "<tool> (retry)"`, same shape as fallback
   recoveries, original error attached). This also matches the
   AB-2 correction proposed in the submission report.

## Honest limitations recorded

- **Seven-ticker comparison is near the budget ceiling:** 25/25
  calls, one evidence step skipped. Eight or more tickers would
  skip more evidence (disclosed), and latency was 45.7s even with
  cached filings for some companies.
- **Non-English queries are not understood:** the Urdu query was
  handled safely (no crash, no invention) but not answered — the
  agent asks clarifying questions in English. Same for the
  unicode/emoji query.
- **Unknown-ticker handling leans on fallbacks:** ZZZZZ produced a
  report built from Tier 4 web context with every quantitative
  finding a disclosed gap — honest, but a reader must heed the gap
  labels.
- **100% financial/SEC failure means no numbers:** the Microsoft
  report under total Tier 1 failure contains no revenue figure at
  all (correct — none was invented), only labelled lower-tier
  context and disclosed gaps.
- Fault-case latencies of 0.0s reflect the shared-registry cache
  from earlier cases in the same session (as in a real session);
  injected failures still occurred and are counted in the stats.

## Tests

234/234 offline tests pass (227 + 7 new Day 15 regressions in
`tests/test_day15_edge_failure_testing.py`). Nothing committed or
pushed — local only, per Khurram's commit-approval rule.

**Next:** submission package (`docs/submission_package.md`) —
report PDF + GitHub link + declaration on ZeTheta, at Khurram's
instruction of 24 Dec 2026.
