# Day 5 — Real Integrations: EDGAR, Financial Data, Web, Sentiment (simple-English notes)

Built 15 Dec 2026, on schedule. Day 5 of the plan (spec Section 16) is
"real integrations: EDGAR, financial data, web search, sentiment;
Challenges 1–2". This is the day the agent stops reading mock data and
starts reading the real world: real SEC filings, real financial
statements, real headlines. Every number in the two challenge reports
came from a live tool call on 15 Dec 2026.

## The idea in one line

**Same registry, real handlers** — and a live result can never be
confused with a mock one. `build_default_registry()` (Day 2) stays
all-stub and network-free for tests and the mock demo.
`build_live_registry()` registers the four Day 5 tools as real
(`mock=False`) and keeps the other eight as labelled stubs, so a
report mixes live evidence with disclosed mock gaps.

## What was built

| File | What it is |
|---|---|
| `tools/http_client.py` | Tiny stdlib HTTP layer; transport is injectable so tests use fixtures, never the network |
| `tools/edgar.py` | SEC EDGAR: ticker → CIK, filing history, filing document → clean text |
| `tools/financial_data.py` | Income/balance/cash-flow/ratios from EDGAR XBRL company facts |
| `tools/web_search.py` | Tavily/Brave if a key is set; otherwise labelled degraded mode (Bing News RSS) |
| `tools/sentiment.py` | Real headlines (Bing News RSS) scored locally: VADER if installed, else a built-in finance lexicon |
| `tools/live.py` | `build_live_registry()` — 4 real tools + 8 mock-labelled stubs |
| `run_challenges.py` | Runs Challenges 1–2 through the agent and writes the reports |
| `results/challenge_1.md` | Microsoft profile from live evidence |
| `results/challenge_2.md` | Apple earnings analysis from live evidence |
| `tests/test_integrations.py` | 27 new tests (96 total) |
| `demo.py` | New `--live` mode |

Everything is Python standard library only — no `pip install`, no API
keys — so the bare-clone rule from Days 2–4 still holds.

## The four tools

**`sec_filing_search` (Tier 1).** Ticker → CIK from the SEC's company
list, filing history from the submissions API, then the filing
document itself, stripped from HTML to text (the hidden inline-XBRL
header is removed first, or every excerpt starts with metadata junk).
The excerpt is bounded at 60,000 characters and the bound is disclosed
(`text_total_chars`, `text_truncated`) with the full-document URL.

**`financial_data_api` (Tier 1).** Statements come from EDGAR XBRL
company facts — the audited numbers as filed. The spec named
`yfinance` primary with EDGAR as fallback; this build inverts that,
recorded honestly in the module docstring: EDGAR is the Tier 1 source
itself, needs no extra package, and every figure carries its form,
period and filing date for citation accuracy. `yfinance` stays for
Day 7 profile/peer data, where EDGAR has no equivalent. Selection
discipline is the real work:

- Annual = 10-K, fiscal-year period, ~1-year duration. A quarter can
  never pose as a year.
- Quarterly = ~90-day duration from 10-Q **or** 10-K (Q4 lives in
  the 10-K).
- Q4 is usually not XBRL-tagged standalone, so it is **derived**:
  fiscal year minus nine-month year-to-date, labelled `derived` in
  the payload. EPS is never derived (share-count weighting makes the
  subtraction inexact) — it shows as not reported.
- Restatements: same period end, latest filed value wins.
- A concept a company does not report is a listed gap, never a zero.
  (Microsoft reports SG&A as two concepts; the tool sums them and
  labels the sum in `concepts_used`.)
- Ratios (margins, growth, current ratio, leverage, ROE/ROA) are
  computed locally with inputs shown, so anyone can re-derive them.

**`web_search` (Tier 4).** Tavily or Brave when the user configured a
key; otherwise degraded mode over Bing News RSS, labelled
`bing_news_rss_degraded_no_key` in every payload. Bing's HTML results
page was tried first and returned navigational home-page results
regardless of query in this environment — that failure is recorded in
the module docstring, and the HTML parser remains only as a fallback.
Snippets are context, never a source for numbers.

**`news_sentiment` (Tier 4).** Real headlines with source and date,
scored locally on headline + summary. VADER when installed, otherwise
a built-in finance lexicon with negation handling ("not strong"
scores negative) and VADER-style normalisation. The payload names the
method used. No articles in the lookback window = sentiment `None`
(a gap), never fake-neutral.

## Challenges 1–2 (live results, 15 Dec 2026)

**Challenge 1 — Microsoft profile.** FY2026 (ended 2026-06-30, 10-K
filed 2026-07-29): revenue $331.84bn (+17.8% YoY), gross margin
67.9%, net margin 40.3%, free cash flow $66.99bn — all from EDGAR
XBRL, calculations shown. News tone over the last 30 days was
**negative** (−0.53) because of Azure outage coverage — a clean
sentiment–fact divergence: Tier 1 financials strong, Tier 4 tone
weak, and the report says exactly that instead of averaging them.

**Challenge 2 — Apple earnings.** Latest quarter ended 2026-09-26
(Q4 derived from the 10-K filed 2026-11-03, labelled as derived):
revenue $114.48bn (+11.7% vs the same quarter a year earlier), net
income $30.71bn (+11.8%), gross margin 47.9% vs 47.2%. No consensus
beat/miss is claimed — there is no free consensus source (spec
Section 15), so the comparison is versus Apple's own prior-year
filing, and the gap is disclosed. Transcript and profile gaps are
disclosed too (Day 7 tools).

## Honest limits of Day 5

- Web search and sentiment share one degraded source family (Bing
  News) until a Tavily/Brave key is configured; source diversity
  (CO-2) improves on Day 7.
- Filing text is a bounded excerpt, not section-chunked retrieval —
  that is Day 6 memory work; risk-factor extraction is Challenge 3.
- No retry/backoff or fallback chains yet (Day 9): a failed source
  becomes a disclosed gap and the run continues.
- The lexicon scorer is weaker than VADER/TextBlob; it is labelled,
  and installing `vaderSentiment` upgrades it automatically.

## How to run it

```bash
python3 demo.py --live        # agent + real EDGAR/news data
python3 run_challenges.py     # regenerate results/challenge_1.md, challenge_2.md
python3 -m unittest discover -s tests -t . -v   # 96 tests, no network
```

Or from Python:

```python
from tools import build_live_registry
registry = build_live_registry()
envelope = registry.call("financial_data_api",
    {"ticker": "MSFT", "statement_type": "income_statement",
     "period": "annual", "years": 3})
print(envelope["mock"], envelope["source"])   # False, SEC EDGAR XBRL
```

Result on 15 Dec 2026: **96 tests, all passing** (69 from Days 2–4 +
27 new). The new tests pin: HTTP error handling; ticker resolution
and unknown-ticker honesty; latest-filing and year selection; HTML
stripping; annual-vs-quarterly period discipline; restatement wins;
Q4 derivation; missing concepts as gaps; ratio arithmetic; Bing
parsing and redirect unwrapping; degraded-mode labelling; Tavily
provider path; lexicon scoring, negation and labels; RSS parsing and
lookback filtering; empty news as a gap; and the live registry's
mock/live labelling.

## Viva one-liners

- *Why EDGAR XBRL instead of yfinance for statements?* It is the
  audited Tier 1 record itself, free with no key or extra package,
  and every figure carries form/period/filed-date for citations.
  yfinance is an unofficial scrape; it is kept for Day 7 data EDGAR
  does not have.
- *How do you stop a quarter being reported as a year?* Period
  selection filters on form, fiscal period and duration together —
  annual needs a 10-K fiscal year of ~365 days.
- *Where does Q4 come from if it is not tagged?* Derived as
  fiscal-year minus nine-months, labelled derived, EPS excluded.
- *What happens with no search API key?* Degraded mode over Bing
  News RSS, labelled in the payload — real results, honestly named,
  never mock data dressed as search.
- *Why score sentiment locally?* Free, private, reproducible; the
  method is named in the payload so a lexicon score never masquerades
  as a model score.
- *Why keep the all-stub registry?* Tests and the mock demo must be
  deterministic and network-free; live and mock are separate
  registries so they can never be confused.
