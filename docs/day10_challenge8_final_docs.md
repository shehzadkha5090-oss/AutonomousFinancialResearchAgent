# Day 10 — Challenge 8, Trace Gallery, Final Docs: BUILD COMPLETE (simple-English notes)

Built 20 Dec 2026, on schedule. Day 10 of the compressed plan is
"Challenge 8 (50% simulated tool failure) + final documentation,
trace gallery, submission report draft, demo preparation. BUILD
COMPLETE at end of Day 10." Days 11–15 (21–25 Dec) are testing only.

## The idea in one line

**Break the tools on purpose, in a controlled and labelled way, and
prove the report stays complete, cited and honest — measured against
a no-fault control run, not just claimed.**

## What was built

| File | What it is |
|---|---|
| `agent/fault_injection.py` | Wrapper between agent and registry: fails a seeded 50% of calls to `financial_data_api` + `sec_filing_search` with simulated HTTP 503 envelopes (labelled simulated, never mistaken for a real outage). Per-attempt failure, so retries face the same rate as a flaky API. Records realised failure rate. Planner view unchanged. |
| `run_challenges.py` `challenge_8` | NVIDIA full report (same shape as Challenge 1) under 50% failure, plus the identical assembly at 0% failure as control (cache cleared between). Extra evidence calls use `resilient_call` — same retry/fallback discipline as the agent — so the report is not undegraded by construction. Resilience comparison appended after scoring. |
| `agent/core.py` (2 fixes) | Defects found by the trace gallery, see below. |
| `trace_gallery.py` → `docs/trace_gallery.md` | Six real offline traces: standard run, disambiguation, retry, fallback, circuit breaker, all-tools-down. Mock payloads labelled; behaviour is real. |
| `docs/submission_report.md` | Full submission report draft: abstract, architecture, challenges, evaluation, errors, defects, limitations, deliverables map, AI disclosure, declaration with signature lines. Marked DRAFT; testing results to be added Days 11–15. |
| `README.md`, `demo.py` | Finalised to build-complete state; demo gained a Day 10 fault-injection section (offline). |
| `tests/test_day10_challenge8.py` | 16 new tests (211 total, all passing, no network): fault wrapper, resilient calls, assembly at 0%/50%/100% failure, both reliability fixes. |

## Challenge 8 — NVIDIA under 50% tool failure (live, 20 Dec 2026)

- **9 injected failures in 14 faulted-tool attempts** (configured
  50%, realised 64%, seed 8). Every failure recovered by retry with
  backoff; no fallback was needed; circuit breaker stayed closed.
- Agent status `completed`, **7/7 plan steps done, 0 disclosed
  gaps**. Filed record retrieved in full: revenue $215.94bn,
  operating income $130.39bn, net income $120.07bn, year ended
  2026-01-25 (10-K filed 2026-02-25).
- **Score 0.836** (22/22 scored, 16 targets met) vs **0.884**
  no-fault control (21/22, 17 met). FA/CO/CS categories 1.000 in
  both; FA-5 hallucination 0/272 tokens. The measured cost of 50%
  failure is 0.048 overall, concentrated in agent-behaviour metrics.
- Honest metric finding: **AB-2 = 0** despite 9/9 failures
  recovered, because AB-2 as defined counts only fallback
  recoveries, not retry recoveries. The report states both paths;
  the submission report proposes the corrected definition. Same
  spirit as the AB-4 correction.
- AD-1/AD-2/AD-3 below target again (insight density, cross-source
  points, calculations) — analytical depth remains the weak
  category, now confirmed on three scored runs.
- Challenges 6 and 7 re-ran in the same eval batch and reproduced
  their Day 9 scores exactly (**0.925**, **0.903**); dashboard
  regenerated with all three scored runs.

## Two reliability defects found and fixed

Building the trace gallery exposed what unit tests had not:

1. **Fallbacks could never spend after transient failures.** Step
   budget (5) = max retry attempts (5), so retries exhausted the
   step before the fallback chain ran. Fix: step budget counts
   logical calls; retries count toward the task budget only.
2. **Retry loop ignored an opened circuit breaker.** It kept
   hammering a known-dead tool and burned the task budget before
   the report step could run. Fix: open breaker stops retries,
   routes to fallbacks. All-tools-down now completes with gaps and
   an assembled report (19 calls) instead of `budget_exhausted`.

Both have regression tests. This is the testing-days method working
early: run the system, read the trace, fix what the trace proves.

## Build-complete checklist (brief deliverables)

- Architecture specification + diagram ✅ (Day 1)
- 12 tools real, registry with schemas/validation/cache ✅
- Three-layer memory ✅ · synthesis + conflict resolution ✅
- Reliability: retries, fallbacks, circuit breaker, degradation ✅
- Disambiguation with stated assumptions ✅
- 22-metric evaluation + dashboard ✅
- Challenges 1–8 live reports ✅ · trace gallery ✅
- Error log (7 deliberate errors) ✅ · 211 tests ✅
- README, demo, submission report draft ✅
- Remaining: Days 11–15 testing (segment per day), final package
  verification Day 15, present whole package to Khurram, submit
  only after his explicit permission (gate, 13 Dec order).

## How to run it

```bash
python3 run_challenges.py 8     # Challenge 8 fault + control (~1 min)
python3 run_challenges.py eval  # Challenges 6+7+8 + dashboard (~3 min)
python3 trace_gallery.py        # regenerate docs/trace_gallery.md
python3 demo.py                 # Days 1-10 demo, offline
python3 -m unittest discover -s tests -t .  # 211 tests, no network
```

## Viva one-liners

- *How is the 50% failure simulated honestly?* A seeded wrapper
  between agent and registry fails half the calls to the two named
  tools with labelled simulated 503s. Real tools, real agent, real
  data — only the failures are injected, and the seed is disclosed.
- *Why per-attempt failure instead of per-call?* That is how a flaky
  API behaves, and it tests retries and fallbacks both. Failing
  whole calls would test only the fallback chain.
- *AB-2 is 0 — did recovery fail?* No: 9/9 failures recovered by
  retry, 7/7 steps done, 0 gaps. AB-2 counts only fallback
  recoveries, so it cannot see retry recovery. The definition
  needs correcting, like AB-4 did.
- *What did failure cost?* 0.836 vs 0.884 overall against a
  no-fault control of the identical assembly; factual accuracy,
  completeness and coherence stayed at 1.000. Latency and tool
  efficiency are where failure shows.
- *What bugs did Day 10 find?* Fallbacks starved by the step
  budget, and retries ignoring an open circuit breaker. Both found
  by reading real traces, both fixed with regression tests.
- *Is the project submitted?* No. Build is complete; Days 11–15 are
  testing, then the whole package is presented first and submitted
  only with explicit permission.
