# ERROR_LOG.md — Deliberate Errors Found in the Project Brief

**Author:** Khurram Shehzad Khan
**Project:** ZeTheta Project 1A — Autonomous Financial Research Agent
**Brief note (Section A4):** "This document contains exactly 7 deliberate factual or logical
errors embedded throughout Parts A through E… You must document each error you find in your
submission's ERROR_LOG.md file."

This log records the seven errors I identified on Day 1 (11 December 2026), each with the
brief section, what the brief says, why it is wrong, the correct version, and my confidence.
Where I am not certain an item is one of the seven deliberate errors, I mark it **Suspected**
rather than claiming certainty I do not have. Errors are ordered by where they appear in the
brief.

| # | Brief section | Error in one line | Confidence |
|---|---------------|-------------------|------------|
| 1 | A5.2 (metric AB-4) | Memory-utilisation formula says *multiplied*; a ratio requires division | Confirmed |
| 2 | A6.2 | Source hierarchy ranks social media (Tier 4) above major news (Tier 5) | Confirmed |
| 3 | A7.3 | First SCAP bank stress tests dated 2007 "following the Dodd-Frank Act" | Confirmed |
| 4 | C3.2 | "Industry average" hallucination rate of 45–60% for unverified financial agents | Suspected |
| 5 | C4.2 | Indian companies said to file annual returns on Form 20-F with the MCA | Confirmed |
| 6 | E2.2 | `text-embedding-3-large` stated as 1,024 dimensions | Confirmed |
| 7 | E3.1 | GPT-4o limits of 500 RPM / 30,000 TPM described as the "free tier" | Confirmed |

---

## Error 1 — AB-4 Memory Utilisation formula (Section A5.2)

**What the brief says:** AB-4 is defined as "the ratio of memory hits to total external API
calls (higher is better, target: >= 0.3)", but the note immediately after states: "This
metric is calculated as memory_hits **multiplied by** total_api_calls."

**Why it is wrong:** A ratio is a quotient, not a product. With, say, 10 memory hits and 20
external calls, the ratio is 10 / 20 = 0.5, which sits sensibly against the ≥ 0.3 target.
The brief's formula gives 10 × 20 = 200 — a number that cannot be compared with a 0.3 target
and that *increases* when the agent makes more external calls, rewarding the exact behaviour
(ignoring memory, re-researching everything) that the metric exists to discourage.

**Correct version:** `AB-4 = memory_hits / total_external_api_calls`, target ≥ 0.3. This is
the formula implemented in this project (see architecture specification, Section 11).

**Confidence:** Confirmed — the brief contradicts itself within the same bullet.

## Error 2 — Source-reliability hierarchy reversed at Tiers 4–5 (Section A6.2)

**What the brief says:** Tier 4 is "Social media posts and anonymous forum discussions –
crowd-sourced but unverified", while Tier 5 is "Major news outlets (Reuters, Bloomberg News,
Financial Times) – professional journalism with editorial oversight".

**Why it is wrong:** The brief's own descriptions prove the ordering is backwards. A Reuters
or Financial Times report, produced under editorial oversight with corrections policies and
legal accountability, is plainly more reliable than an anonymous forum post. Ranking social
media above major news would make the conflict-resolution protocol prefer a tweet over a
wire-service report whenever the two disagreed — the opposite of the protocol's intent in
Section A6.3 ("prefer the highest-tier source").

**Correct version:** Tier 4 = major news outlets; Tier 5 = social media and anonymous
forums (usable only as a signal to investigate, never as evidence for a number). Implemented
in this project's synthesis engine (architecture specification, Section 9.1).

**Confidence:** Confirmed.

## Error 3 — SCAP stress tests dated 2007, "following the Dodd-Frank Act" (Section A7.3)

**What the brief says:** "Note: The first US bank stress tests under SCAP were conducted in
2007 following the Dodd-Frank Act."

**Why it is wrong:** Both halves of the sentence are wrong, and together they are impossible.
The Supervisory Capital Assessment Program (SCAP) was the Federal Reserve's stress test of
the 19 largest US bank holding companies conducted in **2009**, in response to the financial
crisis. The Dodd-Frank Act was signed into law in **July 2010** — after SCAP, not before it.
A 2007 test "following" a 2010 law reverses cause and effect. (The surrounding paragraph's
other anchor is also shaky: the European Banking Authority itself was only established in
2011, so a 2007 query could not have referred to "the European Banking Authority's stress
test programme" either; the EBA's first EU-wide stress test was in 2011. I count this as part
of the same planted error cluster rather than a separate eighth error.)

**Correct version:** SCAP was conducted in 2009; Dodd-Frank followed in 2010 and later
formalised annual stress testing (CCAR/DFAST).

**Confidence:** Confirmed.

## Error 4 — "Industry average" hallucination rate of 45–60% (Section C3.2)

**What the brief says:** In the Alpha Research Labs case study, after reporting a 23%
hallucination rate for the naive agent: "Note: Industry average hallucination rates for
unverified financial agents are typically around 45-60%."

**Why I believe it is wrong:** No source is given, and the figure is implausible on the
brief's own terms. The same case study presents 23% as a disastrous result that forced a
redesign, and the executive summary sets the project target below 2% — if the industry
average were truly 45–60%, a 23% agent would be far better than average, not a cautionary
tale, and the redesigned 1.2% would be an almost unbelievable outlier rather than a
well-engineered result. Published evaluations of LLM factuality in finance do show serious
hallucination problems, but nothing supports a blanket "typically 45–60%" average for
financial agents as a class.

**Correct version:** There is no established industry-average figure of 45–60%; hallucination
rates vary widely by model, task, and measurement method, and any such claim needs a cited
benchmark. The honest statement is that unverified agents hallucinate at rates high enough to
be dangerous in finance — which the case study's own 23% already demonstrates.

**Confidence:** Suspected. This has the shape of a planted error (a precise-sounding,
unsourced statistic that contradicts the surrounding narrative), but unlike Errors 1–3 it
cannot be disproved by arithmetic or a single authoritative date, so I record it as suspected
rather than confirmed.

## Error 5 — Form 20-F filed with India's MCA (Section C4.2)

**What the brief says:** "Indian companies file annual returns using Form 20-F with the MCA
(Ministry of Corporate Affairs), similar to the 10-K filing in the US system."

**Why it is wrong:** Form 20-F is a **US SEC** form — the annual report filed by foreign
private issuers whose securities trade in the United States. It is filed with the SEC, not
with India's Ministry of Corporate Affairs. Indian companies file their annual return with
the MCA/Registrar of Companies on **Form MGT-7** (and financial statements on Form AOC-4)
under the Companies Act, 2013. The brief appears to have swapped the jurisdictions: it
attributes an SEC form to the Indian regulator, in a section whose whole point is that Indian
filings differ from US ones and need their own tooling.

**Correct version:** Form 20-F → SEC (foreign private issuers in the US). Indian annual
return → MCA Form MGT-7; financial statements → Form AOC-4.

**Confidence:** Confirmed.

## Error 6 — `text-embedding-3-large` dimensions (Section E2.2)

**What the brief says:** "OpenAI text-embedding-3-large: **1024 dimensions**, $0.13 per
million tokens."

**Why it is wrong:** `text-embedding-3-large` returns **3,072 dimensions** by default. The
price ($0.13 per million tokens) and the neighbouring figures are correct —
`text-embedding-3-small` is 1,536 dimensions at $0.02, Cohere embed-v3 is 1,024, and
all-MiniLM-L6-v2 is 384 — which makes the single wrong number stand out: 1,024 is Cohere's
figure from the very next bullet, apparently copied onto the OpenAI model. (The model does
support shortening vectors via a `dimensions` parameter, so 1,024 is an *obtainable* size —
but it is not the model's dimension, and a student who created a vector index expecting
1,024-dimensional vectors from the default API response would get insertion errors.)

**Correct version:** `text-embedding-3-large` = 3,072 dimensions by default (reducible via
the `dimensions` parameter). This project uses local MiniLM embeddings (384 dimensions) and
avoids the issue entirely.

**Confidence:** Confirmed.

## Error 7 — GPT-4o rate limits described as "free tier" (Section E3.1)

**What the brief says:** "Rate Limits: GPT-4o: 500 RPM (requests per minute), 30,000 TPM
(tokens per minute) **on free tier**", alongside "New accounts receive $5 in free credits."

**Why it is wrong:** 500 RPM / 30,000 TPM for GPT-4o are OpenAI's **Tier 1** limits, and
Tier 1 is reached by making a first payment of at least $5 — it is a paid tier, not the free
tier. Free-tier API accounts have far lower limits and do not get standard GPT-4o access at
those rates. The brief has taken the paid tier's numbers and labelled them free, which would
mislead a student into designing around capacity they do not have — for example, planning
parallel challenge runs that would immediately hit 429 errors on a genuinely free account.

**Correct version:** GPT-4o 500 RPM / 30,000 TPM = Tier 1 (after a $5 payment). Free-tier
limits are much lower. This is one reason this project's architecture treats the LLM as
optional, with a deterministic mock mode, instead of assuming free GPT-4o capacity
(architecture specification, Section 13).

**Confidence:** Confirmed, based on OpenAI's published usage-tier structure (Tier 1 unlocks
at the first $5 payment and carries exactly these GPT-4o limits).

---

## Checks that came back clean

To be thorough, I also verified several other figures in the brief that could have hidden
errors, and found them correct — so they are **not** counted among the seven:

- **Glossary formulas (Appendix):** EBITDA margin = EBITDA / Revenue; FCF = operating cash
  flow − capital expenditures; P/E = price / EPS; ROE = net income / shareholders' equity;
  market cap = share price × shares outstanding; 100 bps = 1 percentage point. All correct.
- **Scoring matrix (Section B3.1):** every row and column sums correctly to the stated
  700-point total (205 + 165 + 190 + 140 = 700). Metric count in Section A5.2 is 22, so
  "20+ metrics" is accurate.
- **API free tiers (Part E):** EDGAR 10 requests/second with a mandatory User-Agent; Alpha
  Vantage 25 requests/day; Financial Modeling Prep 250 requests/day; Tavily 1,000
  searches/month; SerpAPI 100 searches/month; NewsAPI 100 requests/day. All match the
  providers' published free tiers.
- **Context windows (Appendix):** GPT-4o 128K tokens; Claude Sonnet 4 200K tokens. Correct.
- **Case-study figures:** BloombergGPT at ~50 billion parameters, Kensho's acquisition by
  S&P Global for $550 million in 2018, and Bridgewater at roughly $150 billion AUM are all
  consistent with public reporting.

If further review during the build suggests any of the seven above is not one of the planted
errors — most plausibly Error 4, the only one marked Suspected — I will update this log with
the replacement candidate and the reasoning, rather than silently changing it.
