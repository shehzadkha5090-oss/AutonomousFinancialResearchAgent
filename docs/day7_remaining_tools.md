# Day 7 — Remaining Tools: Transcript, Profile, Peers, Calculator, Fact-Checker, Report (simple-English notes)

Built 17 Dec 2026, on schedule. Day 7 of the plan (spec Section 16) is
"remaining tools + Challenges 3–4". **All twelve tools are now real**
in the live registry — there are no stubs left outside the deliberate
all-mock default registry used for tests/demo.

## The idea in one line

**Every tool returns retrieved evidence or a disclosed gap — never a
plausible invention.** Day 7 is where that rule gets tested hardest,
because transcripts, executives and market prices have no clean free
API.

## What was built

| File | What it is |
|---|---|
| `tools/transcript.py` | `earnings_transcript`: web-search for a real transcript page (speaker-turn gate), else EDGAR 8-K earnings-release fallback, labelled NOT a transcript |
| `tools/profile.py` | `company_profile` + `peer_comparison`: EDGAR identity/SIC/HQ, XBRL metrics, free price (Stooq → Yahoo chart fallback), derived market cap/P/E with inputs shown |
| `tools/calculator.py` | `calculation_engine`: ratio, growth/CAGR, margin, DCF (assumptions echoed), statistics — every step shown |
| `tools/fact_checker.py` | `fact_checker`: claim parsed, checked Tier 1 (EDGAR) first; web snippets are Tier 4 context and can never alone "support" a claim |
| `tools/report.py` | `report_generator`: template checklists, missing sections disclosed as gaps, unsourced-number warning, numbered citations |
| `tools/edgar.py` | Item 1 / Item 1A section extraction (risk-factor chunking for Challenge 3); recent-filings list for the 8-K scan |
| `tools/financial_data.py` | Concepts merged across years; labelled derivations (gross profit, total liabilities) for filers that never tag them |
| `tests/test_day7_tools.py` | 27 new tests (154 total, all passing, no network) |
| `results/challenge_3.md` | Tesla risk assessment from live data |
| `results/challenge_4.md` | AWS vs Azure vs Google Cloud comparison from live data |
| `demo.py` | New Day 7 section (calculator, fact-checker, peer comparison) |

## Honest limits, found live (not hidden)

- **Transcripts:** there is no free transcript API. Live check for
  Apple Q4 2026: no free transcript page passed the speaker-turn
  gate, so the tool returned Apple's actual 8-K Ex-99.1 earnings
  release (filed 2026-11-02) labelled as fallback, `found: False`.
  No call dialogue is reconstructed from news snippets.
- **Executives:** `yfinance` is not installed here and DEF 14A proxy
  parsing is not implemented, so officers are a disclosed gap in
  every profile. Installing `yfinance` enriches profile fields
  automatically and the payload names it as the source.
- **Price:** Stooq's quote CSV returned HTTP 404 in this
  environment, so the fallback chain (spec Section 10) used Yahoo's
  chart API — the same endpoint `yfinance` uses — and every payload
  names the actual price source and date. Market cap is always
  price × shares outstanding, computed locally with both inputs
  shown (shares from the EDGAR `dei` cover-page fact, us-gaap
  fallback for multi-class filers like Alphabet).
- **Peer selection** is a small curated map in `tools/profile.py`,
  disclosed in every payload. Peer *metrics* are all retrieved.
  A ticker outside the map returns an honest empty peer list.
- **Segment data (Challenge 4):** AWS/Azure/Google Cloud revenue is
  not uniformly XBRL-tagged and the three segment definitions
  differ, so the matrix is company-level and no cloud market share
  is invented (spec Section 15 mitigation).

## Challenges 3–4 (live results, 17 Dec 2026)

**Challenge 3 — Tesla risk.** Agent plan 7 steps, all done. FY2025
(period ended 2025-12-31, 10-K filed 2026-01-29): revenue $94.83bn
(−2.9% YoY), operating margin 4.6%, net margin 4.0%,
liabilities/equity 0.67 (calculation_engine, inputs shown),
current ratio 2.16. Risk categories quote Tesla's own Item 1A
sentences (Tier 1); categorisation is the agent's, wording is the
filing's. A revenue claim built from the statement was fact-checked
back against EDGAR: **supported**, confidence 0.9.

**Challenge 4 — Cloud comparison.** Agent plan 14 steps, all done.
Company-level matrix (latest annual): revenue growth MSFT 17.8% >
GOOGL 15.1% > AMZN 12.4%; operating margin MSFT 46.8% > GOOGL
32.0% > AMZN 11.2%; market cap GOOGL $3,270bn, MSFT $3,136bn,
AMZN $2,706bn (derived, price dated 2026-12-16). Fiscal year-ends
differ (Microsoft June, others December) and are shown per row.

## How to run it

```bash
python3 demo.py                                # Days 1–7, mock + local tools
python3 demo.py --live                         # all twelve tools real
python3 run_challenges.py 3                    # Tesla risk report
python3 run_challenges.py 4                    # cloud comparison report
python3 -m unittest discover -s tests -t . -v  # 154 tests, no network
```

## Viva one-liners

- *Why is the transcript tool allowed to return `found: False`?*
  Because a fake transcript is worse than a disclosed gap; the 8-K
  earnings release is primary-source commentary, labelled as not a
  transcript.
- *Where does market cap come from?* Price (free quote, source and
  date named) × shares outstanding (EDGAR cover-page fact),
  multiplied locally so a reviewer can re-derive it.
- *How does the fact-checker decide?* Supported only on a Tier 1
  EDGAR match within 2%; contradicted when no filed period matches
  and the latest annual differs by >10%; otherwise unverifiable.
  Web snippets alone never support a claim.
- *Why curated peers?* Peer selection is judgement; hiding it inside
  a black-box API would be less honest than a readable map. All
  metrics are still retrieved live.
- *What did Day 7 fix in Day 5 code?* Concept merging across years
  (Alphabet's newest revenue was under a different XBRL tag) and
  labelled derivations for gross profit / total liabilities that
  Amazon and Alphabet never tag directly.
