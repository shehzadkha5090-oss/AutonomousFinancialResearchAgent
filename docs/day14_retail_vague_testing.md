# Day 14 — Testing: Retail/Consumer, Comparison and Vague Queries (simple-English notes)

Done 24 Dec 2026. Build is complete; Days 11–15 are testing only,
one segment per day, fixes only — no new features.

## What was tested

Eight real problems, run live (real SEC EDGAR data, no API key),
checked mechanically by `run_testing.py` — status, every step done,
sources cited by tier, no mock evidence, each report's revenue
figure and growth percentage recomputed from the retrieved
statements and matched against the report text. Day 14 added
disambiguation checks: a precise query must need no assumptions; a
vague query must state its interpretation, assumptions and
clarifying questions in the report, flag assumed companies as not
named in the query, and an unresolved query must invent no company
evidence at all.

First run: **96/106 checks** — all four precise retail cases and
"How are the retail companies doing?" passed fully; three vague
probes failed (bugs below). After the fixes, the full day was
re-run live: **106/106 checks**.

| Case | Result after fix | Key figure / behaviour checked |
|---|---|---|
| Walmart (WMT) risk + profitability | 11/11 checks | revenue $706.41bn, +4.7% |
| Costco (COST) earnings | 11/11 checks | revenue $303.15bn, +10.1% |
| Home Depot (HD) vs Lowe's (LOW) | 13/13 checks | HD $164.68bn +3.2%; LOW $86.29bn +3.1% |
| Nike (NKE) profile | 11/11 checks | revenue $46.40bn, +0.2% |
| "How are the retail companies doing?" | 19/19 checks | assumed scope WMT/COST/TGT/HD stated, flagged not user-named; TGT $104.78bn −1.7% |
| "What is happening in US retail?" | 19/19 checks | same assumed retail scope; "US" read as geography (below) |
| "Should I invest in it?" | 11/11 checks | no company resolved, none invented; thematic scan with clarifying questions |
| "How are biotech companies doing?" | 11/11 checks | no segment assumed (below); thematic scan, clarifying questions |

Full records: `results/testing_day14_before_fix.md` (the failing
first run, kept) and `results/testing_day14.md` (post-fix re-run).

## Bugs found and fixed

All three let a vague query be silently treated as precise — the
exact failure disambiguation exists to prevent:

1. **"US" was read as a ticker.** "What is happening in US
   retail?" resolved a bare ticker `US`, ambiguity scored 0.20, no
   disambiguation ran, and the agent fetched company profile,
   statements and a 10-K for a geography (all failed, disclosed as
   gaps, but the retail question was never answered). Fix:
   `US`/`UK`/`EU` are geography terms, never tickers
   (`agent/query_analyzer.py`).
2. **The pronoun "I" was read as a ticker.** "Should I invest in
   it?" resolved ticker `I` and gathered company evidence for it,
   with no interpretation or clarifying questions. Fix: bare
   `I`/`A` are English words; they count as tickers only in
   explicit parenthesised form, e.g. "Agilent (A)". The trailing
   pronoun in "invest in it?" also escaped the padded-substring
   pronoun check; pronouns now match on word boundaries.
3. **"Biotech" substring-matched the "tech" segment.** "How are
   biotech companies doing?" assumed Microsoft, Apple, Alphabet
   and NVIDIA and produced a full big-tech report for a biotech
   question. Fix: segment keywords match whole words with stated
   variants (`retailers`, `technologies`, `pharmaceutical`,
   `banks`/`bank`), never substrings (`agent/disambiguation.py`).
   An unmapped segment now stays honestly unresolved — thematic
   scan plus clarifying questions, no invented scope.

## Honest limitations recorded

- **Sector labels are SIC divisions, not industries:** the
  retailers correctly show "Retail Trade"; Nike shows
  "Manufacturing" — same derived-label caveat as Days 11–13; the
  filed SIC description carries the real industry.
- **Assumed retail scope is a stated choice, not the segment:**
  WMT/COST/TGT/HD excludes e-commerce-led and smaller retailers;
  the report says so and asks which companies were meant.
- **Unresolved vague queries get context, not answers:** the
  pronoun and biotech cases returned news/web thematic scans with
  clarifying questions — correct behaviour, but no quantitative
  findings until a company or known segment is named.
- The two four-company retail runs completed with one disclosed
  gap each: the combined news-sentiment step failed and evidence
  was recovered via fallback web search, labelled lower-confidence.
- Latency: 7–14s single-company, 32s for the comparison, ~1–2s
  for unresolved thematic scans (cached evidence made the second
  retail-scope run 1.1s).

## Tests

227/227 offline tests pass (221 + 6 new Day 14 regressions in
`tests/test_day14_retail_vague_testing.py`). Nothing committed or
submitted — local only, per Khurram's rules.

**Next:** Day 15 (25 Dec) — edge cases, failure injection, final
full test suite and package verification; then the complete
submission package is presented to Khurram for his permission
before anything is submitted.
