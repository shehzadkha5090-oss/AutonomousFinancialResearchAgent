# Day 9 — Disambiguation, Evaluation Framework, Challenges 6–7 (simple-English notes)

Built 19 Dec 2026, on schedule. Day 9 of the compressed plan is
"disambiguation + Challenges 6–7 + evaluation framework (22 metrics,
scored runs)" (spec Sections 4 and 11).

## The idea in one line

**A vague question gets a focused answer with its assumptions
printed on the report, and every run is then scored on 22 metrics —
including the ones it fails.**

## What was built

| File | What it is |
|---|---|
| `agent/query_analyzer.py` | Classifies every query before planning: type, entities resolved to tickers (Google → GOOGL with the GOOG note; AWS/Azure → parent, labelled segment), ambiguity score with a reason for every point, missing parameters, temporal sensitivity, complexity. Unknown companies are never guessed into a ticker. |
| `agent/disambiguation.py` | For ambiguous queries: most likely interpretation, stated assumptions, alternatives considered and set aside, clarifying questions for a human requester, focused scope. Assumed entities are flagged `assumed=True` everywhere. Unresolvable queries invent no segment. |
| `agent/core.py` | Planner now analyses + disambiguates before planning; assumed scope is planned and labelled "(assumed scope)"; analysis/disambiguation travel in plan, trace (`analysis` event first) and report; run latency recorded (AB-5). |
| `evaluation/metrics.py` | All 22 metrics (FA-1..5, CO-1..4, AD-1..4, CS-1..4, AB-1..5) computed from the run's own artefacts. Unscorable metrics are `n/a` with the reason, never passed or zeroed. Judgement metrics are labelled automated proxies. AB-4 uses the corrected division formula (ERROR_LOG Error 1). |
| `evaluation/dashboard.py` | Scored runs side by side: category scores, all 22 metrics, `n/a` shown. |
| `evaluation/benchmarks/` | Reference key-point summaries for Microsoft, Apple, Tesla, taken from the Challenge 1–3 reports (not memory), plus a coverage checker. |
| `synthesis/engine.py` | Fix found by Day 9 multi-company plans: synthesis now filters statements/profile to the anchor ticker instead of pooling companies. |
| `tests/test_day9_disambiguation_evaluation.py` | 18 new tests (195 total, all passing, no network). Two Day 4 tests updated to the new contract (assumed tickers flagged; analysis trace first). |
| `results/challenge_6.md`, `results/challenge_7.md`, `results/evaluation_report.md` | Live reports with scorecards, plus the dashboard. |
| `demo.py` | Day 9 section (banks disambiguation + evaluation, offline). |

## Challenge 6 — "What's happening with the banks?" (live, 19 Dec 2026)

Ambiguity score **1.00** (no entity, vague wording, no period,
geography or focus). Interpreted — assumptions printed in the
report — as large US money-centre banks **JPM, BAC, WFC, C**, most
recent annual period plus 30 days of coverage, focus earnings /
profitability / credit quality. Clarifying questions and rejected
alternatives (worldwide, regional, refuse) are in the report.

- Agent plan 17 steps, all done, no failures, 90.9s.
- Filed record (year ended 2025-12-31): JPM revenue $182.45bn,
  net income $57.05bn; BAC $113.10bn / $30.51bn; C $85.22bn /
  $14.31bn; WFC net income $21.34bn with revenue **n/a** — Wells
  Fargo does not tag the revenue concepts the tool retrieves, so
  it is disclosed, not estimated (its growth/net-margin cells are
  n/a in the peer matrix too).
- Peer matrix: revenue growth BAC 6.8%, C 5.6%, JPM 2.8%; ROE
  JPM 15.7% highest of the assumed scope; GS/MS appear only as
  labelled peer-tool additions (investment banks, outside scope).
- Honest gaps: credit-quality ratios (NPLs, charge-offs, CET1)
  are not retrieved by the current tool concepts; gross/operating
  margin reported not-applicable for banks; memory returned no
  hits for this new segment.
- **Score: overall 0.925, 21/22 scored, 18 targets met.** Below
  target: AD-2 cross-source points 3/5, AD-3 calculations 9/10,
  AB-4 memory 0 (new segment, stated). AB-2 not scored — no tool
  error occurred, so recovery was not exercised.

## Challenge 7 — Sector themes from memory (live, 19 Dec 2026)

Corpus = the agent's own Challenge 1–5 reports, seeded through
`vector_db_store` (51 chunks; backend and hashing embedder labelled
in the report), retrieved theme by theme, then latest filed
figures re-retrieved externally as the staleness check. Memory is
prior research, never primary evidence.

- **AB-4 = 35 memory hits / 7 external calls = 5.00** (target
  ≥0.30) — with the disclosed caveat that `vector_db_search`
  returns top-k chunks with no relevance floor, so hit counts
  overstate quality; top similarities were 0.13–0.51 (lexical
  hashing embedder, not semantic), printed in the theme table.
- Themes: growth, margins, cloud/AI, cash flow, valuation, risk —
  each tied to quoted chunks with company and report date.
- **Score: overall 0.903, 20/22 scored, 17 targets met.** Below
  target: AD-1 insight density, AD-2 cross-source, AD-3
  calculations — the synthesis engine does not yet run over
  memory themes, which is exactly the improvement the metrics
  exist to surface. FA-4 not scored (no tickers named in the
  query); AB-2 not scored (no errors).

## Evaluation honesty rules

- `n/a` is shown, never hidden, and excluded from averages.
- CS-1..4, AB-3 and exact FA-1/FA-5 are labelled proxies; the
  deciding assessment is a rubric judge pass plus human reading.
- FA-5 catches numbers absent from the evidence entirely; it
  cannot catch a real number attributed to the wrong company.
- Scorecards are appended after scoring so their own numbers do
  not pollute traceability metrics.
- Overall = mean of the five category means.

## How to run it

```bash
python3 demo.py                                # Days 1–9, mock + offline Day 9 demo
python3 run_challenges.py eval                 # Challenges 6+7 live + dashboard (~2 min)
python3 -m unittest discover -s tests -t . -v  # 195 tests, no network
```

## Viva one-liners

- *Why not ask the user to clarify "the banks"?* The brief asks
  for a focused analysis with stated assumptions; the clarifying
  questions are recorded in the report as the correction path.
- *How do you know the assumed banks are not presented as
  user-named?* They carry `assumed=True` from disambiguation
  through plan, trace and report, and `extract_tickers` still
  returns nothing for the raw query.
- *Why is AB-2 sometimes n/a instead of 100%?* No error occurred,
  so recovery was not exercised; counting it as a pass would
  flatter the agent.
- *AB-4 = 5.00 — is memory really that good?* The ratio is real
  arithmetic on returned chunks, but top-k retrieval has no
  relevance floor and similarities were low; the report says so.
  The metric measures utilisation, not retrieval quality.
- *What did evaluation find that building did not?* Analytical
  depth is the weak category (AD-2/AD-3 below target on both
  runs): synthesis findings join too few sources and original
  calculations are short of target. That is the Day 10 / testing
  improvement list, measured instead of guessed.
